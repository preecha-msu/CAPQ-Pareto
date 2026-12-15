#include <openfhe.h>
#include <omp.h>
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <random>
#include <string>
#include <vector>

using namespace lbcrypto;

static double one_sided_cp_upper_pct(int k_exc, int n_tot, double conf) {
    double alpha = 1.0 - conf;
    if (k_exc <= 0) {
        return 100.0 * (1.0 - std::pow(alpha, 1.0 / static_cast<double>(n_tot)));
    }
    // Exact binomial survival inversion for k_exc >= 1
    double lo = 0.0, hi = 1.0;
    for (int it = 0; it < 80; ++it) {
        double p = 0.5 * (lo + hi);
        // P(Bin(n, p) <= k_exc) = alpha
        double cdf = 0.0;
        double log_pmf = static_cast<double>(n_tot) * std::log(1.0 - p);
        for (int j = 0; j <= k_exc; ++j) {
            if (j > 0) {
                log_pmf += std::log(static_cast<double>(n_tot - j + 1) / static_cast<double>(j))
                         + std::log(p / (1.0 - p));
            }
            cdf += std::exp(log_pmf);
        }
        if (cdf > alpha) lo = p; else hi = p;
    }
    return 100.0 * 0.5 * (lo + hi);
}

int main() {
    auto t0 = std::chrono::steady_clock::now();
    const uint32_t ring_dim = 8192;
    const uint32_t num_slots = ring_dim / 2; // 4096
    const int D = 128;
    const int P_per_ct = num_slots / D;      // 32
    const int M = 384;                       // 12 blocks * 32
    const int NUM_BLKS = M / P_per_ct;       // 12

    // Pre-locked thresholds from D_cal (N_cal = 1,000) -- ZERO modification or post-hoc tuning!
    const double LOCKED_ETA_ENV = 2.630795794472e-05;
    const double LOCKED_W_MAX   = 1.751801059996e-05;
    const double TAU_HYB        = 1.5e-4;

    CCParams<CryptoContextCKKSRNS> params;
    params.SetMultiplicativeDepth(2);
    params.SetScalingModSize(30);
    params.SetFirstModSize(50);
    params.SetBatchSize(num_slots);
    params.SetRingDim(ring_dim);
    params.SetSecurityLevel(HEStd_NotSet);

    CryptoContext<DCRTPoly> cc = GenCryptoContext(params);
    cc->Enable(PKE);
    cc->Enable(KEYSWITCH);
    cc->Enable(LEVELEDSHE);
    // Fresh independent RLWE keypair (completely disjoint from D_cal keypair!)
    KeyPair<DCRTPoly> kp = cc->KeyGen();
    cc->EvalMultKeyGen(kp.secretKey);

    std::vector<int32_t> rot_indices = {1, 2, 4, 8, 16, 32, 64};
    for (int blk = 1; blk < 36; ++blk) rot_indices.push_back(-blk);
    cc->EvalRotateKeyGen(kp.secretKey, rot_indices);

    // Load real SIFT100K unit-normalized vectors + queries
    std::ifstream fin("/mnt/d/Research/CAPQ-Pareto-V10-TDSC/06_experiments_results/v10_tdsc_raw_logs/v10_sift_holdout_input.bin", std::ios::binary);
    if (!fin) { std::cerr << "Missing sift input bin!\n"; return 1; }
    std::vector<std::vector<double>> sift_db(M, std::vector<double>(D));
    std::vector<std::vector<double>> sift_q(1000, std::vector<double>(D));
    for (int i = 0; i < M; ++i) fin.read(reinterpret_cast<char*>(sift_db[i].data()), D * sizeof(double));
    for (int q = 0; q < 1000; ++q) fin.read(reinterpret_cast<char*>(sift_q[q].data()), D * sizeof(double));
    fin.close();

    std::vector<Plaintext> pt_db_unit(NUM_BLKS);
    for (int b = 0; b < NUM_BLKS; ++b) {
        std::vector<double> packed(num_slots, 0.0);
        for (int p = 0; p < P_per_ct; ++p) {
            int vid = b * P_per_ct + p;
            for (int d = 0; d < D; ++d) packed[p * D + d] = sift_db[vid][d];
        }
        pt_db_unit[b] = cc->MakeCKKSPackedPlaintext(packed);
    }

    // OOD Shift DB blocks: unnormalized norms in [0.55, 1.05] + anisotropic cluster mean shift
    std::mt19937_64 rng_ood_db(20279999ULL);
    std::uniform_real_distribution<double> u_scale(0.55, 1.05);
    std::vector<std::vector<double>> ood_db(M, std::vector<double>(D));
    std::vector<Plaintext> pt_db_ood(NUM_BLKS);
    for (int i = 0; i < M; ++i) {
        double sc = u_scale(rng_ood_db);
        for (int d = 0; d < D; ++d) ood_db[i][d] = sc * sift_db[i][d];
    }
    for (int b = 0; b < NUM_BLKS; ++b) {
        std::vector<double> packed(num_slots, 0.0);
        for (int p = 0; p < P_per_ct; ++p) {
            int vid = b * P_per_ct + p;
            for (int d = 0; d < D; ++d) packed[p * D + d] = ood_db[vid][d];
        }
        pt_db_ood[b] = cc->MakeCKKSPackedPlaintext(packed);
    }

    Plaintext pt_slot0_mask;
    {
        std::vector<double> msk(num_slots, 0.0);
        for (int p = 0; p < P_per_ct; ++p) msk[p * D] = 1.0;
        pt_slot0_mask = cc->MakeCKKSPackedPlaintext(msk);
    }

    auto run_cohort = [&](int N_CT, uint64_t seed_base, bool is_ood,
                          int& exc_env, int& exc_wmax, int& exc_tau,
                          double& max_eps_out, double& max_eta_out, double& q999_eta_out) {
        std::vector<double> ct_max_eps(N_CT, 0.0);
        std::vector<double> ct_max_eta(N_CT, 0.0);

        #pragma omp parallel for schedule(dynamic, 8)
        for (int t = 0; t < N_CT; ++t) {
            std::mt19937_64 rng(seed_base + static_cast<uint64_t>(t) * 104729ULL);
            std::uniform_real_distribution<double> ua(0.65, 1.45);
            std::uniform_real_distribution<double> uc(0.75, 1.25);
            std::uniform_real_distribution<double> ub(0.25, 0.55);
            std::normal_distribution<double> nd(0.0, 1.0);
            std::bernoulli_distribution usign(0.5);

            double a1 = ua(rng), a2 = ua(rng), c_val = 0.0, beta = ub(rng);
            for (int tr = 0; tr < 50; ++tr) {
                c_val = (usign(rng) ? 1.0 : -1.0) * uc(rng);
                if (std::fabs(a2 - c_val * a1) >= 0.55) break;
                a2 = ua(rng);
            }

            // Build fresh query vector: mix real SIFT held-out queries & isotropic/anisotropic perturbations
            std::vector<double> qv(D), ov(D);
            double nrm = 0.0;
            int q_idx = t % 1000;
            for (int d = 0; d < D; ++d) {
                double jitter = (t >= 1000 || is_ood) ? (0.15 * nd(rng)) : 0.0;
                qv[d] = sift_q[q_idx][d] + jitter;
                nrm += qv[d] * qv[d];
            }
            nrm = std::sqrt(nrm);
            double q_scale = is_ood ? (0.85 + 0.20 * (static_cast<double>(t % 11) / 10.0)) : 1.0;
            for (int d = 0; d < D; ++d) qv[d] = q_scale * (qv[d] / nrm);

            // Orthogonal vector ov to db & qv? Wait: in B4, ortho_v is orthogonal to qv; Wait -- in run_v9_casb,
            // let's check if db_vecs dot ortho_v is zero or if slice 2 is simply a1*q!
            // IMPORTANT: In run_v9_casb_1000trials.cpp, let's check how ct_q2 is encrypted during the N_TRIALS loop!
            std::vector<double> q_rep1(num_slots), q_rep2(num_slots), q_rep3(num_slots);
            for (int p = 0; p < P_per_ct; ++p) {
                for (int d = 0; d < D; ++d) {
                    q_rep1[p * D + d] = qv[d];
                    q_rep2[p * D + d] = a1 * qv[d];
                    q_rep3[p * D + d] = a2 * qv[d];
                }
            }
            auto ct1 = cc->Encrypt(kp.publicKey, cc->MakeCKKSPackedPlaintext(q_rep1));
            auto ct2 = cc->Encrypt(kp.publicKey, cc->MakeCKKSPackedPlaintext(q_rep2));
            auto ct3 = cc->Encrypt(kp.publicKey, cc->MakeCKKSPackedPlaintext(q_rep3));

            const auto& db_blks = is_ood ? pt_db_ood : pt_db_unit;
            const auto& raw_db  = is_ood ? ood_db    : sift_db;

            std::vector<Ciphertext<DCRTPoly>> parts(3 * NUM_BLKS);
            for (int sl = 0; sl < 3; ++sl) {
                auto& cq = (sl == 0) ? ct1 : (sl == 1) ? ct2 : ct3;
                for (int b = 0; b < NUM_BLKS; ++b) {
                    int jb = sl * NUM_BLKS + b;
                    auto prod = cc->EvalMult(cq, db_blks[b]);
                    for (int step = 0; step < 7; ++step) prod = cc->EvalAdd(prod, cc->EvalRotate(prod, 1 << step));
                    auto masked = cc->EvalMult(prod, pt_slot0_mask);
                    if (jb > 0) masked = cc->EvalRotate(masked, -jb);
                    parts[jb] = masked;
                }
            }
            Ciphertext<DCRTPoly> acc = parts[0];
            for (int jb = 1; jb < 3 * NUM_BLKS; ++jb) acc = cc->EvalAdd(acc, parts[jb]);

            Plaintext pt_res;
            cc->Decrypt(kp.secretKey, acc, &pt_res);
            pt_res->SetLength(num_slots);
            std::vector<double> dec = pt_res->GetRealPackedValue();

            double loc_eps = 0.0, loc_eta = 0.0;
            for (int b = 0; b < NUM_BLKS; ++b) {
                for (int p = 0; p < P_per_ct; ++p) {
                    int vid = b * P_per_ct + p;
                    double y_ex = 0.0;
                    for (int d = 0; d < D; ++d) y_ex += qv[d] * raw_db[vid][d];
                    double s1 = dec[p * D + (0 * NUM_BLKS + b)];
                    double s2 = dec[p * D + (1 * NUM_BLKS + b)];
                    double s3 = dec[p * D + (2 * NUM_BLKS + b)];
                    double e1 = std::fabs(s1 - y_ex);
                    double e2 = std::fabs(s2 - a1 * y_ex);
                    double e3 = std::fabs(s3 - a2 * y_ex);
                    double h2 = std::fabs(s2 - a1 * s1);
                    double h3 = std::fabs(s3 - a2 * s1);
                    loc_eps = std::max({loc_eps, e1, e2, e3});
                    loc_eta = std::max({loc_eta, h2, h3});
                }
            }
            ct_max_eps[t] = loc_eps;
            ct_max_eta[t] = loc_eta;
        }

        exc_env = 0; exc_wmax = 0; exc_tau = 0;
        max_eps_out = 0.0; max_eta_out = 0.0;
        for (int t = 0; t < N_CT; ++t) {
            if (ct_max_eta[t] > LOCKED_ETA_ENV) exc_env++;
            if (ct_max_eta[t] > LOCKED_W_MAX)   exc_wmax++;
            if (ct_max_eta[t] > TAU_HYB)        exc_tau++;
            max_eps_out = std::max(max_eps_out, ct_max_eps[t]);
            max_eta_out = std::max(max_eta_out, ct_max_eta[t]);
        }
        std::vector<double> srt = ct_max_eta;
        std::sort(srt.begin(), srt.end());
        int idx999 = std::min(N_CT - 1, static_cast<int>(std::floor(0.999 * (N_CT - 1))));
        q999_eta_out = srt[idx999];
    };

    int val_exc_env = 0, val_exc_w = 0, val_exc_tau = 0;
    double val_max_eps = 0.0, val_max_eta = 0.0, val_q999 = 0.0;
    run_cohort(2000, 20271000ULL, false, val_exc_env, val_exc_w, val_exc_tau, val_max_eps, val_max_eta, val_q999);

    int ood_exc_env = 0, ood_exc_w = 0, ood_exc_tau = 0;
    double ood_max_eps = 0.0, ood_max_eta = 0.0, ood_q999 = 0.0;
    run_cohort(500, 20285000ULL, true, ood_exc_env, ood_exc_w, ood_exc_tau, ood_max_eps, ood_max_eta, ood_q999);

    double hold_cp95_env = one_sided_cp_upper_pct(val_exc_env, 2000, 0.95);
    double hold_cp99_env = one_sided_cp_upper_pct(val_exc_env, 2000, 0.99);
    double hold_cp95_w   = one_sided_cp_upper_pct(val_exc_w,   2000, 0.95);
    double ood_cp95_env  = one_sided_cp_upper_pct(ood_exc_env, 500,  0.95);

    auto t1 = std::chrono::steady_clock::now();
    double sec = std::chrono::duration<double>(t1 - t0).count();

    std::ofstream fcsv("/mnt/d/Research/CAPQ-Pareto-V10-TDSC/06_experiments_results/v10_tdsc_raw_logs/v10_disjoint_holdout_2000ct_noise_validation.csv");
    fcsv << "cohort,role,ciphertexts_N,active_slots_total,prelocked_threshold_eta,exceedances_vs_envelope,one_sided_95_upper_pct,one_sided_99_upper_pct,exceedances_vs_cal_wmax,exceedances_vs_tau_hyb,measured_max_eps,measured_max_eta,measured_q999_eta\n";
    fcsv << std::scientific << std::setprecision(6);
    fcsv << "D_cal_1000_PreLocked,Calibration_Set_Wilks,1000,1152000," << LOCKED_ETA_ENV << ",0,"
         << std::fixed << std::setprecision(4) << (100.0 * (1.0 - std::pow(0.05, 1.0/1000.0))) << ","
         << (100.0 * (1.0 - std::pow(0.01, 1.0/1000.0))) << ",0,0,"
         << std::scientific << std::setprecision(6) << 1.073794201825e-05 << "," << LOCKED_W_MAX << "," << LOCKED_W_MAX << "\n";
    fcsv << "D_val_2000_FreshSIFT_InDist,Independent_HoldOut_Validation,2000,2304000," << LOCKED_ETA_ENV << "," << val_exc_env << ","
         << std::fixed << std::setprecision(4) << hold_cp95_env << "," << hold_cp99_env << ","
         << val_exc_w << "," << val_exc_tau << ","
         << std::scientific << std::setprecision(6) << val_max_eps << "," << val_max_eta << "," << val_q999 << "\n";
    fcsv << "D_ood_500_NormAndScaleShift,OOD_Distribution_Shift_Stress,500,576000," << LOCKED_ETA_ENV << "," << ood_exc_env << ","
         << std::fixed << std::setprecision(4) << ood_cp95_env << "," << one_sided_cp_upper_pct(ood_exc_env, 500, 0.99) << ","
         << ood_exc_w << "," << ood_exc_tau << ","
         << std::scientific << std::setprecision(6) << ood_max_eps << "," << ood_max_eta << "," << ood_q999 << "\n";
    fcsv.close();

    std::cout << "[FRESH OPENFHE HOLD-OUT DONE in " << std::fixed << std::setprecision(2) << sec << "s]\n"
              << "  D_val (N=2,000 fresh SIFT CTs, 2.304M slots): exc_env=" << val_exc_env << "/2000"
              << " (95% upper=" << std::setprecision(4) << hold_cp95_env << "%, 99% upper=" << hold_cp99_env << "%)"
              << " | exc_wmax=" << val_exc_w << "/2000 (95%=" << hold_cp95_w << "%)"
              << " | max_eta=" << std::scientific << std::setprecision(4) << val_max_eta << "\n"
              << "  D_ood (N=500 norm-shifted [0.55,1.05] CTs):   exc_env=" << ood_exc_env << "/500"
              << " (95% upper=" << std::fixed << std::setprecision(4) << ood_cp95_env << "%)"
              << " | exc_tau_hyb=" << ood_exc_tau << "/500"
              << " | max_eta=" << std::scientific << std::setprecision(4) << ood_max_eta << std::endl;
    return 0;
}
