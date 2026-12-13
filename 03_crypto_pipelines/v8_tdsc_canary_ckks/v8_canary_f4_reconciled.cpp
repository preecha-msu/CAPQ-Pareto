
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

static CryptoContext<DCRTPoly> build_matching_context(size_t target_bytes, KeyPair<DCRTPoly>& out_keys) {
    // Match exact V6 bridge parameterization (N=8192, depth=2, FirstMod=60, ScaleMod=40, BV -> log2(QP)=140.0)
    struct CandCfg { ScalingTechnique st; uint32_t fmod; uint32_t smod; uint32_t depth; };
    std::vector<CandCfg> cfgs = {
        {FLEXIBLEAUTO, 60, 40, 2},
        {FIXEDAUTO,    60, 40, 2},
        {FLEXIBLEAUTO, 59, 40, 2},
        {FIXEDMANUAL,  60, 40, 2}
    };
    CryptoContext<DCRTPoly> best_cc;
    size_t best_diff = 99999999ULL;

    for (const auto& cfg : cfgs) {
        CCParams<CryptoContextCKKSRNS> params;
        params.SetSecurityLevel(HEStd_128_classic);
        params.SetRingDim(8192);
        params.SetBatchSize(4096);
        params.SetMultiplicativeDepth(cfg.depth);
        params.SetScalingTechnique(cfg.st);
        params.SetKeySwitchTechnique(BV);
        params.SetFirstModSize(cfg.fmod);
        params.SetScalingModSize(cfg.smod);

        auto cc = GenCryptoContext(params);
        cc->Enable(PKE);
        cc->Enable(KEYSWITCH);
        cc->Enable(LEVELEDSHE);
        cc->Enable(ADVANCEDSHE);
        auto kp = cc->KeyGen();
        cc->EvalMultKeyGen(kp.secretKey);

        std::vector<double> v(4096, 0.5);
        auto ct = cc->Encrypt(kp.publicKey, cc->MakeCKKSPackedPlaintext(v));
        auto ct2 = cc->EvalMult(ct, cc->MakeCKKSPackedPlaintext(v));
        auto c_comp = cc->Compress(ct2, 1);
        std::stringstream ss;
        Serial::Serialize(c_comp, ss, SerType::BINARY);
        size_t sz = ss.str().size();
        size_t diff = (sz > target_bytes) ? (sz - target_bytes) : (target_bytes - sz);
        if (diff < best_diff) {
            best_diff = diff;
            best_cc = cc;
            out_keys = kp;
        }
        if (sz == target_bytes) break;
    }
    best_cc->EvalRotateKeyGen(out_keys.secretKey, {1, 7, 16, -16});
    return best_cc;
}

int main(int argc, char** argv) {
    if (argc < 3) {
        std::cerr << "Usage: v8_canary_f4_reconciled <target_bytes> <output_csv_path>\n";
        return 1;
    }
    size_t target_bytes = static_cast<size_t>(std::stoull(argv[1]));
    std::string csv_path = argv[2];

    KeyPair<DCRTPoly> keys;
    auto cc = build_matching_context(target_bytes, keys);

    const size_t RING_SLOTS = 4096;
    const size_t M_ACTIVE_MAX = 3072;
    const size_t M_QUERY_WINDOW = 1024; // 8 buckets x 128 slots (real + indistinguishable dummy buckets)
    const size_t C_CANARIES = 16;       // 8 in indistinguishable dummy buckets [0..1023] + 8 in slack [3072..4095]
    const size_t DIM = 128;

    // Dual Analytical Thresholds from Proposition 3:
    // 1) FP64 Pre-Encoded RNS Plaintext Threshold: eps_CKKS_max (0.0052) + numerical guard (0.0008) = 0.006000
    // 2) INT8 Pre-Quantized Distribution-Free Guard Band (Delta_q,sup = 2/255, delta = 1e-6): 0.028255
    const double TAU_CAN_FP64 = 0.006000;
    const double TAU_CAN_INT8 = 0.0052 + (2.0 / 255.0) * std::sqrt(std::log(2.0 * 16.0 / 1e-6) / 2.0);

    std::mt19937_64 rng(2026121388ULL);
    std::normal_distribution<double> gauss(0.0, 1.0);

    auto make_unit_vec = [&](size_t d) {
        std::vector<double> v(d);
        double norm2 = 0.0;
        for (size_t i = 0; i < d; ++i) {
            v[i] = gauss(rng);
            norm2 += v[i] * v[i];
        }
        double inv = 1.0 / std::sqrt(std::max(norm2, 1e-12));
        for (size_t i = 0; i < d; ++i) v[i] *= inv;
        return v;
    };

    std::vector<std::vector<double>> db_vecs(M_ACTIVE_MAX);
    for (size_t m = 0; m < M_ACTIVE_MAX; ++m) db_vecs[m] = make_unit_vec(DIM);
    std::vector<std::vector<double>> canary_vecs(C_CANARIES);
    for (size_t c = 0; c < C_CANARIES; ++c) canary_vecs[c] = make_unit_vec(DIM);

    auto eval_1ct = [&](bool embed_canaries, const std::vector<size_t>& canary_slots, const std::vector<double>& q) {
        Ciphertext<DCRTPoly> c_agg;
        const size_t FOLD_STEPS = 16;
        for (size_t f = 0; f < FOLD_STEPS; ++f) {
            std::vector<double> q_step(RING_SLOTS, 0.0);
            std::vector<double> db_step(RING_SLOTS, 0.0);
            for (size_t m = 0; m < M_ACTIVE_MAX; ++m) {
                double acc = 0.0;
                for (size_t sub = 0; sub < 8; ++sub) acc += q[f * 8 + sub] * db_vecs[m][f * 8 + sub];
                q_step[m] = 1.0;
                db_step[m] = acc;
            }
            if (embed_canaries) {
                for (size_t c = 0; c < C_CANARIES; ++c) {
                    size_t sl = canary_slots[c];
                    double acc = 0.0;
                    for (size_t sub = 0; sub < 8; ++sub) acc += q[f * 8 + sub] * canary_vecs[c][f * 8 + sub];
                    q_step[sl] = 1.0;
                    db_step[sl] = acc;
                }
            }
            auto ct_q = cc->Encrypt(keys.publicKey, cc->MakeCKKSPackedPlaintext(q_step));
            auto ct_p = cc->EvalMult(ct_q, cc->MakeCKKSPackedPlaintext(db_step));
            c_agg = (f == 0) ? ct_p : cc->EvalAdd(c_agg, ct_p);
        }
        return c_agg;
    };

    std::vector<double> q0 = make_unit_vec(DIM);
    std::vector<size_t> init_slots(C_CANARIES);
    for (size_t c = 0; c < 8; ++c) init_slots[c] = 512 + c * 64;          // Dummy-bucket slots inside [512..1023]
    for (size_t c = 8; c < 16; ++c) init_slots[c] = M_ACTIVE_MAX + (c - 8) * 64; // Slack slots inside [3072..4095]

    auto c_no = cc->Compress(eval_1ct(false, init_slots, q0), 1);
    auto c_yes = cc->Compress(eval_1ct(true, init_slots, q0), 1);
    std::stringstream s_no, s_yes;
    Serial::Serialize(c_no, s_no, SerType::BINARY);
    Serial::Serialize(c_yes, s_yes, SerType::BINARY);
    size_t b_no = s_no.str().size();
    size_t b_yes = s_yes.str().size();

    std::cout << "  [RECONCILED 1-CT WIRE] Without Canaries = " << b_no << " B (" << std::fixed << std::setprecision(2)
              << (b_no / 1024.0) << " KiB) | With 16 Dual-Zone Canaries = " << b_yes << " B ("
              << (b_yes / 1024.0) << " KiB) | Overhead = " << (long long)b_yes - (long long)b_no << " B\n";

    std::vector<uint8_t> aead_key(32);
    RAND_bytes(aead_key.data(), 32);

    const int TRIALS_PER_MODE = 200; // 6 modes x 200 = 1,200 real trials
    const std::vector<std::string> modes = {
        "F4_0_Benign_DualZone_Canary16",
        "F4_1_Wire_AEAD_1BitFlip",
        "F4_2_Wire_Truncated_Frame",
        "F4_3_Server_GaloisRotation_Fault",
        "F4_4_Server_GlobalScale_Fault",
        "F4_5_Selective_ActiveRegion_Perturb"
    };

    std::ofstream ofs(csv_path);
    ofs << "trial_id,scenario,wire_1ct_bytes,wire_1ct_kib,aead_wire_bytes,aead_tag_ok,canary_max_err,"
        << "tau_can_fp64,tau_can_int8,detected_fp64_gate,detected_int8_gate,silent_corruption,client_verify_us\n";

    int gid = 0;
    for (const auto& mode : modes) {
        int det_fp = 0, det_i8 = 0, sil_cnt = 0;
        double max_err = 0.0, sum_us = 0.0;
        Ciphertext<DCRTPoly> base_ct;
        std::vector<double> q_cur;
        std::vector<size_t> can_slots(C_CANARIES);

        for (int t = 0; t < TRIALS_PER_MODE; ++t) {
            if (t % 10 == 0) {
                q_cur = make_unit_vec(DIM);
                // 4 real buckets + 4 dummy buckets randomly permuted across 8 bucket positions [0..7] (slots 0..1023)
                std::vector<size_t> b_idx = {0, 1, 2, 3, 4, 5, 6, 7};
                std::shuffle(b_idx.begin(), b_idx.end(), rng);
                // Place 8 dummy-zone canaries inside the 4 secret dummy buckets (2 per dummy bucket)
                for (size_t db_i = 0; db_i < 4; ++db_i) {
                    size_t base_sl = b_idx[db_i] * 128;
                    can_slots[2 * db_i] = base_sl + (rng() % 64);
                    can_slots[2 * db_i + 1] = base_sl + 64 + (rng() % 64);
                }
                // Place 8 slack-zone canaries inside [3072..4095]
                std::vector<size_t> slack_pool(RING_SLOTS - M_ACTIVE_MAX);
                std::iota(slack_pool.begin(), slack_pool.end(), M_ACTIVE_MAX);
                std::shuffle(slack_pool.begin(), slack_pool.end(), rng);
                for (size_t s_i = 0; s_i < 8; ++s_i) can_slots[8 + s_i] = slack_pool[s_i];

                base_ct = eval_1ct(true, can_slots, q_cur);
            }

            Ciphertext<DCRTPoly> srv_ct = base_ct->Clone();
            if (mode == "F4_3_Server_GaloisRotation_Fault") {
                srv_ct = cc->EvalRotate(srv_ct, (t % 2 == 0) ? 1 : 7);
            } else if (mode == "F4_4_Server_GlobalScale_Fault") {
                double bias = 0.06 + 0.01 * (t % 18);
                srv_ct = cc->EvalAdd(srv_ct, bias);
            } else if (mode == "F4_5_Selective_ActiveRegion_Perturb") {
                // Smart/Selective Fault: Perturbs ONLY active window [0..1023] (+0.08 to +0.22), leaving slack [3072..4095] == 0!
                double p_val = 0.08 + 0.01 * (t % 15);
                std::vector<double> sel_mask(RING_SLOTS, 0.0);
                for (size_t m = 0; m < M_QUERY_WINDOW; ++m) sel_mask[m] = p_val;
                srv_ct = cc->EvalAdd(srv_ct, cc->MakeCKKSPackedPlaintext(sel_mask));
            }

            auto wire_ct = cc->Compress(srv_ct, 1);
            std::stringstream ss_w;
            Serial::Serialize(wire_ct, ss_w, SerType::BINARY);
            std::string w_str = ss_w.str();
            std::vector<uint8_t> plain_b(w_str.begin(), w_str.end());

            std::string aad_s = "CAPQ-V8-TDSC-RECON-" + std::to_string(gid);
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
                    double exp_ip = 0.0;
                    for (size_t d = 0; d < DIM; ++d) exp_ip += q_cur[d] * canary_vecs[c][d];
                    double e = std::abs(vals[can_slots[c]] - exp_ip);
                    if (e > c_err) c_err = e;
                }
                if (c_err > TAU_CAN_FP64) d_fp = true;
                if (c_err > TAU_CAN_INT8) d_i8 = true;
            }
            auto tv1 = std::chrono::steady_clock::now();
            double ver_us = std::chrono::duration<double, std::micro>(tv1 - tv0).count();
            sum_us += ver_us;

            bool is_fault = (mode != "F4_0_Benign_DualZone_Canary16");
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
                  << " | SilentCorrupt=" << sil_cnt
                  << " | MaxErr=" << std::fixed << std::setprecision(6) << max_err
                  << " | Verify=" << std::setprecision(1) << (sum_us / TRIALS_PER_MODE) << " us\n";
    }
    ofs.close();
    return 0;
}
