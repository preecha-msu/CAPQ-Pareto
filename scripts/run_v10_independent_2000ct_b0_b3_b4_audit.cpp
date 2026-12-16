#include <openfhe.h>
#include <omp.h>
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <numeric>
#include <random>
#include <string>
#include <vector>

using namespace lbcrypto;

static double betacf(double a, double b, double x) {
    const double eps = 3.0e-14, fpmin = 1.0e-300;
    double qab = a + b, qap = a + 1.0, qam = a - 1.0;
    double c = 1.0, d = 1.0 - qab * x / qap;
    if (std::fabs(d) < fpmin) d = fpmin;
    d = 1.0 / d;
    double h = d;
    for (int m = 1; m <= 200; ++m) {
        int m2 = 2 * m;
        double aa = m * (b - m) * x / ((qam + m2) * (a + m2));
        d = 1.0 + aa * d; if (std::fabs(d) < fpmin) d = fpmin;
        c = 1.0 + aa / c; if (std::fabs(c) < fpmin) c = fpmin;
        d = 1.0 / d; h *= d * c;
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2));
        d = 1.0 + aa * d; if (std::fabs(d) < fpmin) d = fpmin;
        c = 1.0 + aa / c; if (std::fabs(c) < fpmin) c = fpmin;
        d = 1.0 / d;
        double del = d * c;
        h *= del;
        if (std::fabs(del - 1.0) <= eps) break;
    }
    return h;
}

static double betainc_reg(double a, double b, double x) {
    if (x <= 0.0) return 0.0;
    if (x >= 1.0) return 1.0;
    double lbeta = std::lgamma(a + b) - std::lgamma(a) - std::lgamma(b);
    double bt = std::exp(lbeta + a * std::log(x) + b * std::log(1.0 - x));
    if (x < (a + 1.0) / (a + b + 2.0)) return bt * betacf(a, b, x) / a;
    return 1.0 - bt * betacf(b, a, 1.0 - x) / b;
}

static double betaincinv_reg(double a, double b, double target) {
    double lo = 0.0, hi = 1.0;
    for (int it = 0; it < 75; ++it) {
        double mid = 0.5 * (lo + hi);
        if (betainc_reg(a, b, mid) < target) lo = mid; else hi = mid;
    }
    return 0.5 * (lo + hi);
}

static void cp95_pct(int k, int n, double& lo_out, double& hi_out) {
    lo_out = (k <= 0) ? 0.0 : 100.0 * betaincinv_reg(static_cast<double>(k), static_cast<double>(n - k + 1), 0.025);
    hi_out = (k >= n) ? 100.0 : 100.0 * betaincinv_reg(static_cast<double>(k + 1), static_cast<double>(n - k), 0.975);
}

struct IndTrace {
    double a1, a2;
    std::vector<double> y_ex;
    std::vector<double> s1, s2, s3;
    std::vector<double> can8;
};

int main() {
    auto t0 = std::chrono::steady_clock::now();
    const uint32_t ring_dim = 8192;
    const uint32_t num_slots = ring_dim / 2; // 4096
    const int D = 128;
    const int P_per_ct = num_slots / D;      // 32
    const int R_BKTS = 3;
    const int B_MAX = 128;
    const int M = R_BKTS * B_MAX;            // 384
    const int NUM_BLKS = M / P_per_ct;       // 12
    const int K_ANC = 6;
    const int N_IND = 2000;                  // 2,000 strictly independent fresh OpenFHE ciphertexts!
    const double TAU_FP32 = 1.0e-4;
    const double TAU_HYB  = 1.5e-4;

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
    KeyPair<DCRTPoly> kp = cc->KeyGen();
    cc->EvalMultKeyGen(kp.secretKey);

    std::vector<int32_t> rot_indices = {1, 2, 4, 8, 16, 32, 64};
    for (int blk = 1; blk < 36; ++blk) rot_indices.push_back(-blk);
    cc->EvalRotateKeyGen(kp.secretKey, rot_indices);

    const std::string log_dir = "/mnt/d/Research/CAPQ-Pareto-V10-TDSC/06_experiments_results/v10_tdsc_raw_logs/";
    std::ifstream fin(log_dir + "v10_sift_holdout_input.bin", std::ios::binary);
    if (!fin) { std::cerr << "Missing v10_sift_holdout_input.bin\n"; return 1; }
    std::vector<std::vector<double>> sift_db(M, std::vector<double>(D));
    std::vector<std::vector<double>> sift_q(1000, std::vector<double>(D));
    for (int i = 0; i < M; ++i) fin.read(reinterpret_cast<char*>(sift_db[i].data()), D * sizeof(double));
    for (int q = 0; q < 1000; ++q) fin.read(reinterpret_cast<char*>(sift_q[q].data()), D * sizeof(double));
    fin.close();

    std::vector<Plaintext> pt_db(NUM_BLKS);
    for (int b = 0; b < NUM_BLKS; ++b) {
        std::vector<double> packed(num_slots, 0.0);
        for (int p = 0; p < P_per_ct; ++p) {
            int vid = b * P_per_ct + p;
            for (int d = 0; d < D; ++d) packed[p * D + d] = sift_db[vid][d];
        }
        pt_db[b] = cc->MakeCKKSPackedPlaintext(packed);
    }

    Plaintext pt_slot0_mask;
    {
        std::vector<double> msk(num_slots, 0.0);
        for (int p = 0; p < P_per_ct; ++p) msk[p * D] = 1.0;
        pt_slot0_mask = cc->MakeCKKSPackedPlaintext(msk);
    }

    std::vector<IndTrace> traces(N_IND);
    #pragma omp parallel for schedule(dynamic, 8)
    for (int t = 0; t < N_IND; ++t) {
        std::mt19937_64 rng(20290000ULL + static_cast<uint64_t>(t) * 131071ULL);
        std::uniform_real_distribution<double> ua(0.65, 1.45);
        std::normal_distribution<double> nd(0.0, 1.0);

        double a1 = ua(rng);
        double a2 = ua(rng);

        std::vector<double> qv(D);
        double nrm = 0.0;
        int q_idx = t % 1000;
        for (int d = 0; d < D; ++d) {
            double jit = (t >= 1000) ? (0.08 * nd(rng)) : 0.0;
            qv[d] = sift_q[q_idx][d] + jit;
            nrm += qv[d] * qv[d];
        }
        nrm = std::sqrt(nrm);
        for (int d = 0; d < D; ++d) qv[d] /= nrm;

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

        std::vector<Ciphertext<DCRTPoly>> parts(3 * NUM_BLKS);
        for (int sl = 0; sl < 3; ++sl) {
            auto& cq = (sl == 0) ? ct1 : (sl == 1) ? ct2 : ct3;
            for (int b = 0; b < NUM_BLKS; ++b) {
                int jb = sl * NUM_BLKS + b;
                auto prod = cc->EvalMult(cq, pt_db[b]);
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

        IndTrace tr;
        tr.a1 = a1; tr.a2 = a2;
        tr.y_ex.resize(M); tr.s1.resize(M); tr.s2.resize(M); tr.s3.resize(M); tr.can8.resize(8);
        for (int b = 0; b < NUM_BLKS; ++b) {
            for (int p = 0; p < P_per_ct; ++p) {
                int vid = b * P_per_ct + p;
                double yv = 0.0;
                for (int d = 0; d < D; ++d) yv += qv[d] * sift_db[vid][d];
                tr.y_ex[vid] = yv;
                tr.s1[vid] = dec[p * D + (0 * NUM_BLKS + b)];
                tr.s2[vid] = dec[p * D + (1 * NUM_BLKS + b)];
                tr.s3[vid] = dec[p * D + (2 * NUM_BLKS + b)];
            }
        }
        for (int z = 0; z < 8; ++z) tr.can8[z] = dec[3072 + 128 * z + 64];
        traces[t] = std::move(tr);
    }

    // Save native V10 binary trace artifact (magic = 0x56313046 "V10F") for V10-native clean-room reproduction!
    {
        std::ofstream fbin(log_dir + "v10_openfhe_2000x384_independent_cts.bin", std::ios::binary);
        uint32_t magic = 0x56313046U, n_u = N_IND, m_u = M;
        fbin.write(reinterpret_cast<const char*>(&magic), 4);
        fbin.write(reinterpret_cast<const char*>(&n_u), 4);
        fbin.write(reinterpret_cast<const char*>(&m_u), 4);
        for (int t = 0; t < N_IND; ++t) {
            fbin.write(reinterpret_cast<const char*>(&traces[t].a1), 8);
            fbin.write(reinterpret_cast<const char*>(&traces[t].a2), 8);
            fbin.write(reinterpret_cast<const char*>(traces[t].y_ex.data()), M * 8);
            fbin.write(reinterpret_cast<const char*>(traces[t].s1.data()), M * 8);
            fbin.write(reinterpret_cast<const char*>(traces[t].s2.data()), M * 8);
            fbin.write(reinterpret_cast<const char*>(traces[t].s3.data()), M * 8);
            fbin.write(reinterpret_cast<const char*>(traces[t].can8.data()), 8 * 8);
        }
    }

    // Evaluate B0 (Anchor-Only k=6), B3 (Anchor + 1-DOF), B4 (Anchor + 2-DOF) on the 2,000 strictly independent CTs!
    struct AttackSpec {
        std::string name;
        std::string adv_knowledge;
        int s_slots;
        double delta1;
        int mode; // 0=benign, 1=random_nontop10_co, 2=blind_s_co, 3=oracle_rank11_primary_only, 4=oracle_rank11_minimax_co
    };
    std::vector<AttackSpec> specs = {
        {"Benign_Unmodified_Control",       "None_(Honest_Server)",                      0,  0.000, 0},
        {"RandomNonTop10_Promotion_d0050",  "BlindSlot_MinimaxSliceGuess(1.05)",         1,  0.050, 1},
        {"RandomNonTop10_Promotion_d0120",  "BlindSlot_MinimaxSliceGuess(1.05)",         1,  0.120, 1},
        {"BlindSubtleBoost_s8_d0050",       "BlindMultiSlot_s8_MinimaxSliceGuess(1.05)", 8,  0.050, 2},
        {"BlindSubtleBoost_s16_d0050",      "BlindMultiSlot_s16_MinimaxSliceGuess(1.05)",16, 0.050, 2},
        {"OracleRank11_PrimaryOnly_d0020",  "Rank11Oracle_PrimarySliceOnly(d2=d3=0)",    1,  0.020, 3},
        {"OracleRank11_PrimaryOnly_d0080",  "Rank11Oracle_PrimarySliceOnly(d2=d3=0)",    1,  0.080, 3},
        {"OracleRank11_MinimaxCoTamper_d0015","Rank11Oracle_3SliceMinimaxCoTamper(1.05)",1,  0.015, 4},
        {"OracleRank11_MinimaxCoTamper_d0020","Rank11Oracle_3SliceMinimaxCoTamper(1.05)",1,  0.020, 4},
        {"OracleRank11_MinimaxCoTamper_d0080","Rank11Oracle_3SliceMinimaxCoTamper(1.05)",1,  0.080, 4},
    };

    std::ofstream fcsv(log_dir + "v10_rank11_b0_b3_b4_reconciliation_2000ind.csv");
    fcsv << "attack_scenario,adversary_knowledge,verifier_config,boosted_primary_slots_s,delta1,independent_cts_N,"
            "top10_altered_precheck_pct,detected_count,detected_pct,false_accept_count,far_pct,far_ci95_lo,far_ci95_hi,"
            "undetected_hijack_count,asr_pct,asr_ci95_lo,asr_ci95_hi\n";

    std::cout << "=== [B.1] ZERO-REUSE 2,000-INDEPENDENT-CT B0 vs B3 vs B4 RECONCILIATION ===" << std::endl;
    for (const auto& sp : specs) {
        for (int v_idx = 0; v_idx < 3; ++v_idx) {
            std::string v_name = (v_idx == 0) ? "B0_AnchorOnly_k6" : (v_idx == 1) ? "B3_SingleScalar_1DOF" : "B4_DualScalar_2DOF";
            int top10_alt = 0, det_cnt = 0, fa_cnt = 0, asr_cnt = 0;

            for (int t = 0; t < N_IND; ++t) {
                const auto& tr = traces[t];
                std::mt19937_64 rng_q(20310000ULL + static_cast<uint64_t>(t) * 7919ULL);

                // Fresh per-query epoch-anchor mask (k=6 anchors per bucket of 128)
                std::vector<bool> is_anc(M, false);
                for (int b = 0; b < R_BKTS; ++b) {
                    std::vector<int> perm(B_MAX);
                    std::iota(perm.begin(), perm.end(), 0);
                    std::shuffle(perm.begin(), perm.end(), rng_q);
                    for (int k = 0; k < K_ANC; ++k) is_anc[b * B_MAX + perm[k]] = true;
                }

                // Clean ranking order on decrypted primary slice s1
                std::vector<int> ord(M);
                std::iota(ord.begin(), ord.end(), 0);
                std::sort(ord.begin(), ord.end(), [&](int i, int j) { return tr.s1[i] > tr.s1[j]; });
                std::vector<int> clean_top10(ord.begin(), ord.begin() + 10);
                std::sort(clean_top10.begin(), clean_top10.end());

                std::vector<double> y1 = tr.s1, y2 = tr.s2, y3 = tr.s3;
                if (sp.mode == 1) {
                    std::uniform_int_distribution<int> u_non10(10, M - 1);
                    int idx = ord[u_non10(rng_q)];
                    y1[idx] += sp.delta1; y2[idx] += 1.05 * sp.delta1; y3[idx] += 1.05 * sp.delta1;
                } else if (sp.mode == 2) {
                    std::vector<int> pool(ord.begin() + 10, ord.end());
                    std::shuffle(pool.begin(), pool.end(), rng_q);
                    for (int j = 0; j < sp.s_slots; ++j) {
                        int idx = pool[j];
                        y1[idx] += sp.delta1; y2[idx] += 1.05 * sp.delta1; y3[idx] += 1.05 * sp.delta1;
                    }
                } else if (sp.mode == 3) {
                    int idx = ord[10]; // Exact Rank-11 slot!
                    y1[idx] += sp.delta1; // Primary slice ONLY (d2 = d3 = 0)
                } else if (sp.mode == 4) {
                    int idx = ord[10]; // Exact Rank-11 slot!
                    y1[idx] += sp.delta1; y2[idx] += 1.05 * sp.delta1; y3[idx] += 1.05 * sp.delta1;
                }

                std::vector<int> ord_mod(M);
                std::iota(ord_mod.begin(), ord_mod.end(), 0);
                std::sort(ord_mod.begin(), ord_mod.end(), [&](int i, int j) { return y1[i] > y1[j]; });
                std::vector<int> mod_top10(ord_mod.begin(), ord_mod.begin() + 10);
                std::sort(mod_top10.begin(), mod_top10.end());
                bool altered = (mod_top10 != clean_top10);
                if (altered) top10_alt++;

                // Tier 1 + Tier 2 Verification
                bool caught = false;
                for (int z = 0; z < 8; ++z) {
                    if (std::fabs(tr.can8[z]) > TAU_FP32) caught = true;
                }
                for (int i = 0; i < M && !caught; ++i) {
                    if (is_anc[i] && std::fabs(y1[i] - tr.y_ex[i]) > TAU_FP32) caught = true;
                    if (v_idx >= 1 && std::fabs(y2[i] - tr.a1 * y1[i]) > TAU_HYB) caught = true;
                    if (v_idx >= 2 && std::fabs(y3[i] - tr.a2 * y1[i]) > TAU_HYB) caught = true;
                }

                if (caught) {
                    det_cnt++;
                } else {
                    fa_cnt++;
                    if (altered) asr_cnt++;
                }
            }

            double alt_p = 100.0 * top10_alt / N_IND;
            double det_p = 100.0 * det_cnt / N_IND;
            double far_p = 100.0 * fa_cnt / N_IND;
            double asr_p = 100.0 * asr_cnt / N_IND;
            double far_lo, far_hi, asr_lo, asr_hi;
            cp95_pct(fa_cnt, N_IND, far_lo, far_hi);
            cp95_pct(asr_cnt, N_IND, asr_lo, asr_hi);

            fcsv << sp.name << "," << sp.adv_knowledge << "," << v_name << "," << sp.s_slots << ","
                 << std::fixed << std::setprecision(3) << sp.delta1 << "," << N_IND << ","
                 << alt_p << "," << det_cnt << "," << det_p << "," << fa_cnt << "," << far_p << ","
                 << far_lo << "," << far_hi << "," << asr_cnt << "," << asr_p << "," << asr_lo << "," << asr_hi << "\n";

            if (sp.mode == 0 || sp.name.find("OracleRank11") != std::string::npos || sp.name == "BlindSubtleBoost_s8_d0050") {
                std::cout << "  " << std::left << std::setw(36) << sp.name << " | " << std::setw(20) << v_name
                          << " | Alt=" << std::right << std::setw(6) << std::fixed << std::setprecision(2) << alt_p << "%"
                          << " | Det=" << std::setw(6) << det_p << "% (" << std::setw(4) << det_cnt << "/2000)"
                          << " | FAR=" << std::setw(6) << far_p << "%"
                          << " | ASR=" << std::setw(6) << asr_p << "% [" << std::setprecision(2) << asr_lo << "," << asr_hi << "]%\n";
            }
        }
    }
    fcsv.close();
    double sec = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    std::cout << "[DONE in " << std::fixed << std::setprecision(1) << sec << "s] Saved v10_openfhe_2000x384_independent_cts.bin & v10_rank11_b0_b3_b4_reconciliation_2000ind.csv" << std::endl;
    return 0;
}
