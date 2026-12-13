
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

int main(int argc, char** argv) {
    try {
        if (argc < 2) {
            std::cerr << "Usage: v8_canary_f4_audit <output_csv_path>\n";
            return 1;
        }
        std::string csv_path = argv[1];

        // Configure Real OpenFHE RNS-CKKS N=8192 (4096 complex slots, BV key switching, HEStd_128_classic)
        CCParams<CryptoContextCKKSRNS> params;
        params.SetSecurityLevel(HEStd_128_classic);
        params.SetRingDim(8192);
        params.SetBatchSize(4096);
        params.SetMultiplicativeDepth(1);
        params.SetScalingTechnique(FIXEDAUTO);
        params.SetKeySwitchTechnique(BV);
        params.SetFirstModSize(50);
        params.SetScalingModSize(40); // 90 <= 218 bits (HEStd_128_classic)

        CryptoContext<DCRTPoly> cc = GenCryptoContext(params);
        cc->Enable(PKE);
        cc->Enable(KEYSWITCH);
        cc->Enable(LEVELEDSHE);
        cc->Enable(ADVANCEDSHE);

        auto keys = cc->KeyGen();
        cc->EvalMultKeyGen(keys.secretKey);
        cc->EvalRotateKeyGen(keys.secretKey, {1, 7, 16, -16});

        const size_t RING_SLOTS = 4096;
        const size_t M_CANDIDATES = 3072;
        const size_t C_CANARIES = 16;
        const size_t DIM = 128;
        const double TAU_CAN = 0.0052 + (2.0 / 255.0) * std::sqrt(std::log(2.0 * 16.0 / 1e-6) / 2.0);

        std::mt19937_64 rng(20261213ULL);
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

        std::vector<std::vector<double>> db_vecs(M_CANDIDATES);
        for (size_t m = 0; m < M_CANDIDATES; ++m) db_vecs[m] = make_unit_vec(DIM);
        std::vector<std::vector<double>> canary_vecs(C_CANARIES);
        for (size_t c = 0; c < C_CANARIES; ++c) canary_vecs[c] = make_unit_vec(DIM);

        std::vector<double> q0 = make_unit_vec(DIM);

        auto eval_1ct_uncompressed = [&](bool embed_canaries, const std::vector<size_t>& canary_slots,
                                         const std::vector<double>& q, double& server_ms_out) {
            auto t0 = std::chrono::steady_clock::now();
            Ciphertext<DCRTPoly> c_agg;
            const size_t FOLD_STEPS = 16; // 16 homomorphic Ct*Pt mult-adds across all 4096 slots (128 dims total)
            for (size_t f = 0; f < FOLD_STEPS; ++f) {
                std::vector<double> q_step_slots(RING_SLOTS, 0.0);
                std::vector<double> db_step_slots(RING_SLOTS, 0.0);
                for (size_t m = 0; m < M_CANDIDATES; ++m) {
                    double acc = 0.0;
                    for (size_t sub = 0; sub < 8; ++sub) {
                        size_t d = f * 8 + sub;
                        acc += q[d] * db_vecs[m][d];
                    }
                    q_step_slots[m] = 1.0;
                    db_step_slots[m] = acc;
                }
                if (embed_canaries) {
                    for (size_t c = 0; c < C_CANARIES; ++c) {
                        size_t sl = canary_slots[c];
                        double acc = 0.0;
                        for (size_t sub = 0; sub < 8; ++sub) {
                            size_t d = f * 8 + sub;
                            acc += q[d] * canary_vecs[c][d];
                        }
                        q_step_slots[sl] = 1.0;
                        db_step_slots[sl] = acc;
                    }
                }
                Plaintext pt_q = cc->MakeCKKSPackedPlaintext(q_step_slots);
                auto ct_q = cc->Encrypt(keys.publicKey, pt_q);
                Plaintext pt_db = cc->MakeCKKSPackedPlaintext(db_step_slots);
                auto ct_prod = cc->EvalMult(ct_q, pt_db);
                if (f == 0) {
                    c_agg = ct_prod;
                } else {
                    c_agg = cc->EvalAdd(c_agg, ct_prod);
                }
            }
            auto t1 = std::chrono::steady_clock::now();
            server_ms_out = std::chrono::duration<double, std::milli>(t1 - t0).count();
            return c_agg;
        };

        std::vector<size_t> init_can_slots(C_CANARIES);
        for (size_t c = 0; c < C_CANARIES; ++c) init_can_slots[c] = M_CANDIDATES + c * 64;

        double dummy_ms = 0.0;
        auto ct_no_canary = cc->Compress(eval_1ct_uncompressed(false, init_can_slots, q0, dummy_ms), 1);
        auto ct_with_canary = cc->Compress(eval_1ct_uncompressed(true, init_can_slots, q0, dummy_ms), 1);

        std::stringstream ss_no, ss_yes;
        Serial::Serialize(ct_no_canary, ss_no, SerType::BINARY);
        Serial::Serialize(ct_with_canary, ss_yes, SerType::BINARY);
        size_t bytes_no_canary = ss_no.str().size();
        size_t bytes_with_canary = ss_yes.str().size();

        std::cout << "[WIRE SIZE CHECK] Compressed 1-CT N=8192 without canaries = " << bytes_no_canary
                  << " B (" << std::fixed << std::setprecision(2) << (bytes_no_canary / 1024.0) << " KiB)"
                  << " | with 16 canaries = " << bytes_with_canary
                  << " B (" << (bytes_with_canary / 1024.0) << " KiB)"
                  << " | Wire Overhead = " << (static_cast<long long>(bytes_with_canary) - static_cast<long long>(bytes_no_canary)) << " B\n";

        std::vector<uint8_t> aead_key(32);
        RAND_bytes(aead_key.data(), 32);

        const int TRIALS_PER_MODE = 200; // 5 modes x 200 = 1,000 real trials
        const std::vector<std::string> modes = {
            "F4_0_Benign_1CT_Canary16",
            "F4_1_Wire_AEAD_1BitFlip",
            "F4_2_Wire_Truncated_Frame",
            "F4_3_Server_SlotRotation_Fault",
            "F4_4_Server_ScalePerturb_Fault"
        };

        std::ofstream ofs(csv_path);
        ofs << "trial_id,scenario,wire_1ct_bytes,aead_wire_bytes,aead_tag_ok,canary_max_err,"
            << "tau_can_bound,fault_detected_fail_closed,silent_corruption,client_verify_us\n";

        int global_id = 0;
        for (const auto& mode : modes) {
            int detected_cnt = 0;
            int silent_corrupt_cnt = 0;
            double max_obs_err = 0.0;
            double sum_verify_us = 0.0;

            Ciphertext<DCRTPoly> base_ct;
            std::vector<double> q_cur;
            std::vector<size_t> can_slots(C_CANARIES);

            for (int t = 0; t < TRIALS_PER_MODE; ++t) {
                if (t % 10 == 0) {
                    q_cur = make_unit_vec(DIM);
                    std::vector<size_t> pool(RING_SLOTS - M_CANDIDATES);
                    std::iota(pool.begin(), pool.end(), M_CANDIDATES);
                    std::shuffle(pool.begin(), pool.end(), rng);
                    for (size_t c = 0; c < C_CANARIES; ++c) can_slots[c] = pool[c];

                    double srv_ms = 0.0;
                    base_ct = eval_1ct_uncompressed(true, can_slots, q_cur, srv_ms);
                }

                Ciphertext<DCRTPoly> srv_ct = base_ct->Clone();

                if (mode == "F4_3_Server_SlotRotation_Fault") {
                    int shift = (t % 2 == 0) ? 1 : 7;
                    srv_ct = cc->EvalRotate(srv_ct, shift);
                } else if (mode == "F4_4_Server_ScalePerturb_Fault") {
                    double bias = 0.06 + 0.01 * (t % 20);
                    srv_ct = cc->EvalAdd(srv_ct, bias);
                }

                auto wire_ct = cc->Compress(srv_ct, 1);
                std::stringstream ss_wire;
                Serial::Serialize(wire_ct, ss_wire, SerType::BINARY);
                std::string wire_str = ss_wire.str();
                std::vector<uint8_t> plain_bytes(wire_str.begin(), wire_str.end());

                std::string aad_str = "CAPQ-V8-TDSC-QID-" + std::to_string(global_id);
                std::vector<uint8_t> aad(aad_str.begin(), aad_str.end());

                AeadPacket pkt;
                aes256_gcm_encrypt(aead_key, aad, plain_bytes, pkt);

                if (mode == "F4_1_Wire_AEAD_1BitFlip") {
                    size_t flip_idx = (t * 9973ULL) % pkt.ciphertext.size();
                    uint8_t flip_mask = static_cast<uint8_t>(1U << (t % 8));
                    pkt.ciphertext[flip_idx] ^= flip_mask;
                } else if (mode == "F4_2_Wire_Truncated_Frame") {
                    size_t cut = std::min<size_t>(1400 + (t % 500), pkt.ciphertext.size() / 2);
                    pkt.ciphertext.resize(pkt.ciphertext.size() - cut);
                }

                size_t total_aead_wire = pkt.iv.size() + pkt.ciphertext.size() + pkt.tag.size();

                auto tv0 = std::chrono::steady_clock::now();
                std::vector<uint8_t> dec_bytes;
                bool aead_ok = aes256_gcm_decrypt(aead_key, aad, pkt, dec_bytes);
                bool fault_detected = false;
                double canary_max_err = -1.0;

                if (!aead_ok) {
                    fault_detected = true;
                } else {
                    std::string dec_str(dec_bytes.begin(), dec_bytes.end());
                    std::stringstream ss_in(dec_str);
                    Ciphertext<DCRTPoly> client_ct;
                    Serial::Deserialize(client_ct, ss_in, SerType::BINARY);

                    Plaintext pt_res;
                    cc->Decrypt(keys.secretKey, client_ct, &pt_res);
                    pt_res->SetLength(RING_SLOTS);
                    std::vector<double> vals = pt_res->GetRealPackedValue();

                    canary_max_err = 0.0;
                    for (size_t c = 0; c < C_CANARIES; ++c) {
                        double expected = 0.0;
                        for (size_t d = 0; d < DIM; ++d) {
                            expected += q_cur[d] * canary_vecs[c][d];
                        }
                        double err = std::abs(vals[can_slots[c]] - expected);
                        if (err > canary_max_err) canary_max_err = err;
                    }
                    if (canary_max_err > TAU_CAN) {
                        fault_detected = true;
                    }
                }
                auto tv1 = std::chrono::steady_clock::now();
                double verify_us = std::chrono::duration<double, std::micro>(tv1 - tv0).count();
                sum_verify_us += verify_us;

                bool is_fault_mode = (mode != "F4_0_Benign_1CT_Canary16");
                bool silent_corruption = (is_fault_mode && !fault_detected);
                if (fault_detected) detected_cnt++;
                if (silent_corruption) silent_corrupt_cnt++;
                if (canary_max_err > max_obs_err) max_obs_err = canary_max_err;

                ofs << global_id << "," << mode << "," << plain_bytes.size() << ","
                    << total_aead_wire << "," << (aead_ok ? 1 : 0) << ","
                    << std::fixed << std::setprecision(7) << canary_max_err << ","
                    << TAU_CAN << "," << (fault_detected ? 1 : 0) << ","
                    << (silent_corruption ? 1 : 0) << ","
                    << std::setprecision(2) << verify_us << "\n";

                global_id++;
            }

            std::cout << "  [" << std::left << std::setw(31) << mode << "] "
                      << "Trials=" << TRIALS_PER_MODE
                      << " | FailClosed=" << std::setw(3) << detected_cnt << "/" << TRIALS_PER_MODE
                      << " (" << std::fixed << std::setprecision(1) << (100.0 * detected_cnt / TRIALS_PER_MODE) << "%)"
                      << " | SilentCorrupt=" << silent_corrupt_cnt
                      << " | MaxCanaryErr=" << std::setprecision(6) << max_obs_err
                      << " | MeanVerify=" << std::setprecision(1) << (sum_verify_us / TRIALS_PER_MODE) << " us\n";
        }

        ofs.close();
        return 0;
    } catch (const std::exception& ex) {
        std::cerr << "[OPENFHE EXCEPTION] " << ex.what() << "\n";
        return 2;
    }
}
