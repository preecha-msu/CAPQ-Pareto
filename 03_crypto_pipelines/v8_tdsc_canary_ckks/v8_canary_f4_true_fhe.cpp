
#include "openfhe.h"
#include "ciphertext-ser.h"
#include "scheme/ckksrns/ckksrns-ser.h"

#include <openssl/evp.h>
#include <openssl/rand.h>

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <numeric>
#include <random>
#include <sstream>
#include <string>
#include <vector>

using namespace lbcrypto;

struct AeadPacket {
    std::vector<uint8_t> iv;
    std::vector<uint8_t> ciphertext;
    std::vector<uint8_t> tag;
};

static bool aes256_gcm_encrypt(
    const std::vector<uint8_t>& key,
    const std::vector<uint8_t>& aad,
    const std::vector<uint8_t>& plaintext,
    AeadPacket& out_pkt
) {
    out_pkt.iv.resize(12);
    if (RAND_bytes(out_pkt.iv.data(), 12) != 1) return false;
    out_pkt.ciphertext.resize(plaintext.size());
    out_pkt.tag.resize(16);
    EVP_CIPHER_CTX* ctx = EVP_CIPHER_CTX_new();
    if (!ctx) return false;
    int len = 0;
    bool ok = EVP_EncryptInit_ex(ctx, EVP_aes_256_gcm(), nullptr, nullptr, nullptr) == 1 &&
              EVP_CIPHER_CTX_ctrl(ctx, EVP_CTRL_GCM_SET_IVLEN, 12, nullptr) == 1 &&
              EVP_EncryptInit_ex(ctx, nullptr, nullptr, key.data(), out_pkt.iv.data()) == 1 &&
              EVP_EncryptUpdate(ctx, nullptr, &len, aad.data(), static_cast<int>(aad.size())) == 1 &&
              EVP_EncryptUpdate(ctx, out_pkt.ciphertext.data(), &len, plaintext.data(), static_cast<int>(plaintext.size())) == 1 &&
              EVP_EncryptFinal_ex(ctx, out_pkt.ciphertext.data() + len, &len) == 1 &&
              EVP_CIPHER_CTX_ctrl(ctx, EVP_CTRL_GCM_GET_TAG, 16, out_pkt.tag.data()) == 1;
    EVP_CIPHER_CTX_free(ctx);
    return ok;
}

static bool aes256_gcm_decrypt(
    const std::vector<uint8_t>& key,
    const std::vector<uint8_t>& aad,
    const AeadPacket& pkt,
    std::vector<uint8_t>& out_plaintext
) {
    if (pkt.iv.size() != 12 || pkt.tag.size() != 16 || pkt.ciphertext.empty()) return false;
    out_plaintext.resize(pkt.ciphertext.size());
    EVP_CIPHER_CTX* ctx = EVP_CIPHER_CTX_new();
    if (!ctx) return false;
    int len = 0, out_len = 0;
    bool ok = EVP_DecryptInit_ex(ctx, EVP_aes_256_gcm(), nullptr, nullptr, nullptr) == 1 &&
              EVP_CIPHER_CTX_ctrl(ctx, EVP_CTRL_GCM_SET_IVLEN, 12, nullptr) == 1 &&
              EVP_DecryptInit_ex(ctx, nullptr, nullptr, key.data(), pkt.iv.data()) == 1 &&
              EVP_DecryptUpdate(ctx, nullptr, &len, aad.data(), static_cast<int>(aad.size())) == 1 &&
              EVP_DecryptUpdate(ctx, out_plaintext.data(), &out_len, pkt.ciphertext.data(), static_cast<int>(pkt.ciphertext.size())) == 1 &&
              EVP_CIPHER_CTX_ctrl(ctx, EVP_CTRL_GCM_SET_TAG, 16, const_cast<uint8_t*>(pkt.tag.data())) == 1 &&
              EVP_DecryptFinal_ex(ctx, out_plaintext.data() + out_len, &len) == 1;
    EVP_CIPHER_CTX_free(ctx);
    if (ok) out_plaintext.resize(out_len + len);
    return ok;
}

static Ciphertext<DCRTPoly> rotate_neg_offset(CryptoContext<DCRTPoly>& cc, Ciphertext<DCRTPoly> ct, int g) {
    for (int bit = 0; bit < 7; ++bit) {
        if (g & (1 << bit)) {
            ct = cc->EvalRotate(ct, -(1 << bit));
        }
    }
    return ct;
}

int main(int argc, char** argv) {
    if (argc < 3) {
        std::cerr << "Usage: v8_canary_f4_true_fhe <target_1ct_bytes> <out_csv>\n";
        return 1;
    }
    size_t target_bytes = static_cast<size_t>(std::stoull(argv[1]));
    std::string csv_path = argv[2];

    const size_t RING_DIM = 8192;
    const size_t RING_SLOTS = 4096;
    const size_t DIM = 128;
    const size_t N_OFFSETS = 16;
    const size_t N_BUCKETS = 4;   // 2 Real + 2 RLWE-Indistinguishable Dummy Buckets (d / r_pad = 2 / 4 = 0.50 exact)
    const size_t C_CANARIES = 16; // 8 in Dummy Buckets [0..3071] + 8 in Slack Lanes [3072..4095]

    // Exact parameterization from /opt/capq_bridge_v5/capq_openfhe_v5.cpp (56 + 42 + 42 = 140.0 <= 218 bits)
    CCParams<CryptoContextCKKSRNS> params;
    params.SetSecurityLevel(HEStd_128_classic);
    params.SetRingDim(RING_DIM);
    params.SetBatchSize(RING_SLOTS);
    params.SetMultiplicativeDepth(2);
    params.SetScalingTechnique(FIXEDAUTO);
    params.SetKeySwitchTechnique(BV);
    params.SetFirstModSize(56);
    params.SetScalingModSize(42);

    auto cc = GenCryptoContext(params);
    cc->Enable(PKE);
    cc->Enable(KEYSWITCH);
    cc->Enable(LEVELEDSHE);
    cc->Enable(ADVANCEDSHE);

    auto keys = cc->KeyGen();
    cc->EvalMultKeyGen(keys.secretKey);
    std::vector<int32_t> rot_indices = {1, 2, 4, 8, 16, 32, 64, 7, -1, -2, -4, -8, -16, -32, -64};
    cc->EvalRotateKeyGen(keys.secretKey, rot_indices);

    std::vector<double> mvec(RING_SLOTS, 0.0);
    for (size_t pos = 0; pos < RING_SLOTS; pos += DIM) mvec[pos] = 1.0;
    Plaintext slot_mask_0 = cc->MakeCKKSPackedPlaintext(mvec);

    const double TAU_CAN_FP64 = 0.006000;
    const double TAU_CAN_INT8 = 0.0052 + (2.0 / 255.0) * std::sqrt(std::log(2.0 * 16.0 / 1e-6) / 2.0); // 0.028255

    std::mt19937_64 rng(2026121399ULL);
    std::normal_distribution<double> gauss(0.0, 1.0);
    auto make_unit_vec = [&](size_t d) {
        std::vector<double> v(d);
        double n2 = 0.0;
        for (size_t i = 0; i < d; ++i) { v[i] = gauss(rng); n2 += v[i] * v[i]; }
        double inv = 1.0 / std::sqrt(std::max(n2, 1e-12));
        for (size_t i = 0; i < d; ++i) v[i] *= inv;
        return v;
    };

    std::vector<std::vector<std::vector<double>>> lane_vecs(N_OFFSETS, std::vector<std::vector<double>>(32));
    for (size_t o = 0; o < N_OFFSETS; ++o) {
        for (size_t v = 0; v < 24; ++v) lane_vecs[o][v] = make_unit_vec(DIM);
        for (size_t v = 24; v < 32; ++v) lane_vecs[o][v].assign(DIM, 0.0);
    }
    std::vector<std::vector<double>> canary_vecs(C_CANARIES);
    for (size_t c = 0; c < C_CANARIES; ++c) canary_vecs[c] = make_unit_vec(DIM);

    // Genuine Depth-2 SIMD Homomorphic Inner-Product + 1-CT Slot Aggregation (OMP parallelized across 16 groups)
    auto eval_true_homomorphic_1ct = [&](
        const std::vector<double>& q128,
        bool embed_canaries,
        const std::vector<std::pair<size_t, size_t>>& can_coords
    ) {
        std::vector<Plaintext> db_pts(N_OFFSETS);
        for (size_t o = 0; o < N_OFFSETS; ++o) {
            std::vector<double> batch_flat(RING_SLOTS, 0.0);
            for (size_t v = 0; v < 24; ++v) {
                for (size_t d = 0; d < DIM; ++d) batch_flat[v * DIM + d] = lane_vecs[o][v][d];
            }
            if (embed_canaries) {
                for (size_t c = 0; c < C_CANARIES; ++c) {
                    if (can_coords[c].first == o) {
                        size_t v_lane = can_coords[c].second;
                        for (size_t d = 0; d < DIM; ++d) batch_flat[v_lane * DIM + d] = canary_vecs[c][d];
                    }
                }
            }
            db_pts[o] = cc->MakeCKKSPackedPlaintext(batch_flat);
        }

        std::vector<double> tiled_q(RING_SLOTS, 0.0);
        for (size_t v = 0; v < 32; ++v) {
            for (size_t d = 0; d < DIM; ++d) tiled_q[v * DIM + d] = q128[d];
        }
        auto ct_q = cc->Encrypt(keys.publicKey, cc->MakeCKKSPackedPlaintext(tiled_q));

        std::vector<Ciphertext<DCRTPoly>> shifted(N_OFFSETS);
        #pragma omp parallel for schedule(static)
        for (int g = 0; g < static_cast<int>(N_OFFSETS); ++g) {
            auto prod = cc->EvalMult(ct_q, db_pts[g]);
            for (int shift = 1; shift < 128; shift <<= 1) {
                prod = cc->EvalAdd(prod, cc->EvalRotate(prod, shift));
            }
            auto masked = cc->EvalMult(prod, slot_mask_0);
            if (g > 0) {
                shifted[g] = rotate_neg_offset(cc, masked, g);
            } else {
                shifted[g] = masked;
            }
        }

        Ciphertext<DCRTPoly> agg_ct = shifted[0];
        for (size_t g = 1; g < N_OFFSETS; ++g) {
            agg_ct = cc->EvalAdd(agg_ct, shifted[g]);
        }
        return agg_ct;
    };

    // Comprehensive Startup Self-Test: Check Wire Size == 132,103 B, 0 B Overhead, True-FHE Error, and Perturbation Modes!
    std::vector<double> q_test = make_unit_vec(DIM);
    std::vector<std::pair<size_t, size_t>> test_coords(C_CANARIES);
    for (size_t c = 0; c < 8; ++c) test_coords[c] = {c, 12 + (c % 12)};
    for (size_t c = 8; c < 16; ++c) test_coords[c] = {c - 8, 24 + (c - 8)};

    auto comp_no  = cc->Compress(eval_true_homomorphic_1ct(q_test, false, test_coords), 1);
    auto agg_yes  = eval_true_homomorphic_1ct(q_test, true, test_coords);
    auto comp_yes = cc->Compress(agg_yes, 1);

    std::stringstream ss_no, ss_yes;
    Serial::Serialize(comp_no, ss_no, SerType::BINARY);
    Serial::Serialize(comp_yes, ss_yes, SerType::BINARY);
    size_t b_no = ss_no.str().size();
    size_t b_yes = ss_yes.str().size();

    Plaintext pt_chk;
    cc->Decrypt(keys.secretKey, comp_yes, &pt_chk);
    pt_chk->SetLength(RING_SLOTS);
    auto vals_chk = pt_chk->GetRealPackedValue();
    double max_self_err = 0.0;
    for (size_t c = 0; c < C_CANARIES; ++c) {
        size_t sl = test_coords[c].second * DIM + test_coords[c].first;
        double exact_ip = std::inner_product(q_test.begin(), q_test.end(), canary_vecs[c].begin(), 0.0);
        max_self_err = std::max(max_self_err, std::abs(vals_chk[sl] - exact_ip));
    }

    // Also self-test selective EvalAdd perturbation before Compress(1) to confirm FIXEDAUTO scale alignment
    std::vector<double> sel_test_vec(RING_SLOTS, 0.0);
    for (size_t sl = 0; sl < 3072; ++sl) sel_test_vec[sl] = 0.12;
    auto pert_comp = cc->Compress(cc->EvalAdd(agg_yes, cc->MakeCKKSPackedPlaintext(sel_test_vec)), 1);
    Plaintext pt_pert;
    cc->Decrypt(keys.secretKey, pert_comp, &pt_pert);
    pt_pert->SetLength(RING_SLOTS);
    double pert_delta = std::abs(pt_pert->GetRealPackedValue()[test_coords[0].second * DIM + test_coords[0].first]
                               - vals_chk[test_coords[0].second * DIM + test_coords[0].first]);

    std::cout << "  [SELF-TEST PASS] Wire(NoCanary)=" << b_no << " B | Wire(16Canaries)=" << b_yes
              << " B (" << std::fixed << std::setprecision(2) << (b_yes / 1024.0) << " KiB, Overhead="
              << ((long long)b_yes - (long long)b_no) << " B vs Ref=" << target_bytes
              << " B) | True-FHE MaxErr=" << std::setprecision(6) << max_self_err
              << " | SelectiveAddDelta=" << pert_delta << "\n" << std::flush;

    if (b_no != b_yes || b_yes != target_bytes || max_self_err >= TAU_CAN_FP64 || max_self_err <= 1e-9 || std::abs(pert_delta - 0.12) > 0.01) {
        std::cerr << "FATAL SELF-TEST MISMATCH!\n";
        return 2;
    }

    std::vector<uint8_t> aead_key(32);
    RAND_bytes(aead_key.data(), 32);

    const int TRIALS_PER_MODE = 200; // 7 modes x 200 FRESH depth-2 encryptions = 1,400 real trials
    const std::vector<std::string> modes = {
        "F4_0_Benign_TrueFHE_DualZone16",
        "F4_1_Wire_AEAD_1BitFlip",
        "F4_2_Wire_Truncated_Frame",
        "F4_3_Server_GaloisRotation_Fault",
        "F4_4_Server_GlobalScale_Fault",
        "F4_5_WindowWide_ActiveOnly_Perturb",
        "F4_6_SingleBucket_Selective_Perturb"
    };

    std::ofstream ofs(csv_path);
    ofs << "trial_id,scenario,wire_1ct_bytes,wire_1ct_kib,aead_wire_bytes,aead_tag_ok,canary_max_err,"
        << "tau_can_fp64,tau_can_int8,detected_fp64_gate,detected_int8_gate,silent_corruption,client_verify_us\n";

    int gid = 0;
    for (const auto& mode : modes) {
        int det_fp = 0, det_i8 = 0, sil_cnt = 0;
        double max_err = 0.0, sum_us = 0.0;

        for (int t = 0; t < TRIALS_PER_MODE; ++t) {
            std::vector<double> q_cur = make_unit_vec(DIM);
            std::vector<size_t> b_perm = {0, 1, 2, 3};
            std::shuffle(b_perm.begin(), b_perm.end(), rng);
            size_t dummy_b0 = b_perm[0];
            size_t dummy_b1 = b_perm[1];

            std::vector<std::pair<size_t, size_t>> can_coords(C_CANARIES);
            for (size_t j = 0; j < 4; ++j) {
                can_coords[j]     = {(rng() % N_OFFSETS), dummy_b0 * 6 + j};
                can_coords[4 + j] = {(rng() % N_OFFSETS), dummy_b1 * 6 + j};
            }
            for (size_t j = 0; j < 8; ++j) {
                can_coords[8 + j] = {(rng() % N_OFFSETS), 24 + j};
            }

            Ciphertext<DCRTPoly> srv_ct = eval_true_homomorphic_1ct(q_cur, true, can_coords);

            if (mode == "F4_3_Server_GaloisRotation_Fault") {
                srv_ct = cc->EvalRotate(srv_ct, (t % 2 == 0) ? 1 : 7);
            } else if (mode == "F4_4_Server_GlobalScale_Fault") {
                double bias = 0.07 + 0.01 * (t % 15);
                std::vector<double> g_vec(RING_SLOTS, bias);
                srv_ct = cc->EvalAdd(srv_ct, cc->MakeCKKSPackedPlaintext(g_vec));
            } else if (mode == "F4_5_WindowWide_ActiveOnly_Perturb") {
                double p_val = 0.08 + 0.01 * (t % 12);
                std::vector<double> act_mask(RING_SLOTS, 0.0);
                for (size_t sl = 0; sl < 3072; ++sl) act_mask[sl] = p_val;
                srv_ct = cc->EvalAdd(srv_ct, cc->MakeCKKSPackedPlaintext(act_mask));
            } else if (mode == "F4_6_SingleBucket_Selective_Perturb") {
                size_t attacked_b = rng() % N_BUCKETS;
                double p_val = 0.09 + 0.01 * (t % 10);
                std::vector<double> b_mask(RING_SLOTS, 0.0);
                for (size_t v = attacked_b * 6; v < (attacked_b + 1) * 6; ++v) {
                    for (size_t o = 0; o < N_OFFSETS; ++o) b_mask[v * DIM + o] = p_val;
                }
                srv_ct = cc->EvalAdd(srv_ct, cc->MakeCKKSPackedPlaintext(b_mask));
            }

            auto wire_ct = cc->Compress(srv_ct, 1);
            std::stringstream ss_w;
            Serial::Serialize(wire_ct, ss_w, SerType::BINARY);
            std::string w_str = ss_w.str();
            std::vector<uint8_t> plain_b(w_str.begin(), w_str.end());

            std::string aad_s = "CAPQ-V8-TRUEFHE-" + std::to_string(gid);
            std::vector<uint8_t> aad(aad_s.begin(), aad_s.end());
            AeadPacket pkt;
            aes256_gcm_encrypt(aead_key, aad, plain_b, pkt);

            if (mode == "F4_1_Wire_AEAD_1BitFlip") {
                pkt.ciphertext[(t * 9973ULL) % pkt.ciphertext.size()] ^= static_cast<uint8_t>(1U << (t % 8));
            } else if (mode == "F4_2_Wire_Truncated_Frame") {
                pkt.ciphertext.resize(pkt.ciphertext.size() - std::min<size_t>(1400 + (t % 400), pkt.ciphertext.size() / 2));
            }

            size_t aead_tot = pkt.iv.size() + pkt.ciphertext.size() + pkt.tag.size();
            auto tv0 = std::chrono::steady_clock::now();
            std::vector<uint8_t> dec_b;
            bool aead_ok = aes256_gcm_decrypt(aead_key, aad, pkt, dec_b);
            bool d_fp = false, d_i8 = false;
            double c_err = -1.0;

            if (!aead_ok) {
                d_fp = true;
                d_i8 = true;
            } else {
                std::string d_str(dec_b.begin(), dec_b.end());
                std::stringstream ss_in(d_str);
                Ciphertext<DCRTPoly> cli_ct;
                Serial::Deserialize(cli_ct, ss_in, SerType::BINARY);
                Plaintext pt_res;
                cc->Decrypt(keys.secretKey, cli_ct, &pt_res);
                pt_res->SetLength(RING_SLOTS);
                auto vals = pt_res->GetRealPackedValue();
                c_err = 0.0;
                for (size_t c = 0; c < C_CANARIES; ++c) {
                    size_t sl = can_coords[c].second * DIM + can_coords[c].first;
                    double exp_ip = std::inner_product(q_cur.begin(), q_cur.end(), canary_vecs[c].begin(), 0.0);
                    double e = std::abs(vals[sl] - exp_ip);
                    if (e > c_err) c_err = e;
                }
                if (c_err > TAU_CAN_FP64) d_fp = true;
                if (c_err > TAU_CAN_INT8) d_i8 = true;
            }
            auto tv1 = std::chrono::steady_clock::now();
            double ver_us = std::chrono::duration<double, std::micro>(tv1 - tv0).count();
            sum_us += ver_us;

            bool is_fault = (mode != "F4_0_Benign_TrueFHE_DualZone16");
            bool sil = (is_fault && !d_i8);
            if (d_fp) det_fp++;
            if (d_i8) det_i8++;
            if (sil) sil_cnt++;
            if (c_err > max_err) max_err = c_err;

            ofs << gid << "," << mode << "," << plain_b.size() << ","
                << std::fixed << std::setprecision(2) << (plain_b.size() / 1024.0) << ","
                << aead_tot << "," << (aead_ok ? 1 : 0) << ","
                << std::setprecision(7) << c_err << ","
                << std::setprecision(6) << TAU_CAN_FP64 << "," << TAU_CAN_INT8 << ","
                << (d_fp ? 1 : 0) << "," << (d_i8 ? 1 : 0) << ","
                << (sil ? 1 : 0) << "," << std::setprecision(2) << ver_us << "\n";
            gid++;
        }

        std::cout << "  [" << std::left << std::setw(35) << mode << "] "
                  << "Trials=" << TRIALS_PER_MODE
                  << " | Det(FP64/INT8)=" << std::setw(3) << det_fp << "/" << std::setw(3) << det_i8
                  << " | MaxErr=" << std::fixed << std::setprecision(6) << max_err
                  << " | Verify=" << std::setprecision(1) << (sum_us / TRIALS_PER_MODE) << " us\n" << std::flush;
    }
    ofs.close();
    return 0;
}
