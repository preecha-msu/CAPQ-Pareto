from __future__ import annotations
import csv
import hashlib
import json
import math
import os
import subprocess
import time
from pathlib import Path

os.environ["OMP_WAIT_POLICY"] = "PASSIVE"
os.environ["OMP_NUM_THREADS"] = "8"

RESEARCH_DIR = Path("/mnt/d/Research")
V8_ROOT = RESEARCH_DIR / "CAPQ-Pareto-V8-TDSC"
V8_LOGS = V8_ROOT / "06_experiments_results" / "v8_tdsc_raw_logs"
V8_CANARY_DIR = V8_ROOT / "03_crypto_pipelines" / "v8_tdsc_canary_ckks"


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


# Verify Zero-Touch Lock on all 36 V1--V7 prior deliverables
locked_records = json.loads((V8_LOGS / "v8_zero_touch_prior_versions_lock.json").read_text(encoding="utf-8"))
for rec in locked_records:
    p = RESEARCH_DIR / rec["filename"]
    assert p.exists() and sha256_file(p) == rec["sha256"], f"ZERO-TOUCH VIOLATION: {rec['filename']}"
print("[STEP 6.0 ZERO-TOUCH VERIFIED] 36/36 prior deliverables untouched.", flush=True)

cpp_adaptive_curve = r'''
#include "openfhe.h"
#include "ciphertext-ser.h"
#include "scheme/ckksrns/ckksrns-ser.h"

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

static Ciphertext<DCRTPoly> rotate_neg_offset(CryptoContext<DCRTPoly>& cc, Ciphertext<DCRTPoly> ct, int g) {
    for (int bit = 0; bit < 7; ++bit) {
        if (g & (1 << bit)) {
            ct = cc->EvalRotate(ct, -(1 << bit));
        }
    }
    return ct;
}

static double hypergeom_detect_prob(int M, int K_anc, int s_corrupt) {
    if (s_corrupt <= 0 || K_anc <= 0) return 0.0;
    if (s_corrupt > M - K_anc) return 1.0;
    double p_evade = 1.0;
    for (int i = 0; i < s_corrupt; ++i) {
        p_evade *= static_cast<double>(M - K_anc - i) / static_cast<double>(M - i);
    }
    return 1.0 - p_evade;
}

int main(int argc, char** argv) {
    if (argc < 2) return 1;
    std::string out_csv = argv[1];

    const size_t RING_DIM = 8192;
    const size_t RING_SLOTS = 4096;
    const size_t DIM = 128;
    const size_t N_OFFSETS = 16;
    const size_t ACTIVE_LANES = 24;               // 24 lanes x 16 offsets = 384 real database candidate slots
    const size_t M_CANDIDATES = ACTIVE_LANES * N_OFFSETS; // 384 candidate slots in [0..3071]
    const size_t C_ACT_ANCHORS = 16;              // Client caches 16 existing database vectors out of 384 (zero synthetic vectors!)

    // Exact depth-2 RNS-CKKS context matching libcapq_openfhe_v6.so (132,103 B = 129.01 KiB)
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
    std::vector<int32_t> rot_indices = {1, 2, 4, 8, 16, 32, 64, -1, -2, -4, -8};
    cc->EvalRotateKeyGen(keys.secretKey, rot_indices);

    std::vector<double> mvec(RING_SLOTS, 0.0);
    for (size_t pos = 0; pos < RING_SLOTS; pos += DIM) mvec[pos] = 1.0;
    Plaintext slot_mask_0 = cc->MakeCKKSPackedPlaintext(mvec);

    const double TAU_FP64 = 0.006000;
    const double TAU_INT8 = 0.0052 + (2.0 / 255.0) * std::sqrt(std::log(2.0 * 16.0 / 1e-6) / 2.0); // 0.028255

    std::mt19937_64 rng(2026121401ULL);
    std::normal_distribution<double> gauss(0.0, 1.0);
    auto make_unit_vec = [&](size_t d) {
        std::vector<double> v(d);
        double n2 = 0.0;
        for (size_t i = 0; i < d; ++i) { v[i] = gauss(rng); n2 += v[i] * v[i]; }
        double inv = 1.0 / std::sqrt(std::max(n2, 1e-12));
        for (size_t i = 0; i < d; ++i) v[i] *= inv;
        return v;
    };

    // Plaintext database bucket contents held by server (384 real unit vectors; NO synthetic canary vectors!)
    std::vector<std::vector<double>> db_384(M_CANDIDATES);
    std::vector<size_t> cand_to_ring_slot(M_CANDIDATES);
    std::vector<Plaintext> db_pts(N_OFFSETS);

    for (size_t o = 0; o < N_OFFSETS; ++o) {
        std::vector<double> batch_flat(RING_SLOTS, 0.0);
        for (size_t v = 0; v < ACTIVE_LANES; ++v) {
            size_t cid = v * N_OFFSETS + o;
            db_384[cid] = make_unit_vec(DIM);
            cand_to_ring_slot[cid] = v * DIM + o; // strictly inside [0..3071]; slack [3072..4095] is untouched!
            for (size_t d = 0; d < DIM; ++d) batch_flat[v * DIM + d] = db_384[cid][d];
        }
        db_pts[o] = cc->MakeCKKSPackedPlaintext(batch_flat);
    }

    auto eval_1ct_real_db = [&](const std::vector<double>& q128) {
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
            shifted[g] = (g > 0) ? rotate_neg_offset(cc, masked, g) : masked;
        }
        Ciphertext<DCRTPoly> agg_ct = shifted[0];
        for (size_t g = 1; g < N_OFFSETS; ++g) agg_ct = cc->EvalAdd(agg_ct, shifted[g]);
        return agg_ct;
    };

    std::ofstream ofs(out_csv);
    ofs << "experiment_group,corrupted_candidates_s,total_candidates_M,client_cached_anchors_C,perturbation_delta,"
        << "trial_id,wire_1ct_bytes,max_anchor_err,tau_fp64,tau_int8,detected_fp64,detected_int8,hypergeom_theory_pct\n";

    const int TRIALS = 100;
    std::vector<size_t> all_cids(M_CANDIDATES);
    std::iota(all_cids.begin(), all_cids.end(), 0);

    // PART A: Near-Threshold Perturbation Curve (delta in {0.000, 0.002, 0.004, 0.006, 0.008, 0.012, 0.020, 0.035} across active candidates, Slack=0)
    const std::vector<double> delta_grid = {0.000, 0.002, 0.004, 0.006, 0.008, 0.012, 0.020, 0.035};
    std::cout << "=== [PART A] NEAR-THRESHOLD PERTURBATION DETECTION CURVE (s=384 Active Candidates, Slack Untouched) ===\n";
    for (double delta : delta_grid) {
        int det_fp = 0, det_i8 = 0;
        double mean_max_err = 0.0;
        size_t last_wire = 0;

        for (int t = 0; t < TRIALS; ++t) {
            std::vector<double> q = make_unit_vec(DIM);
            // Client secretly caches 16 real tuple vectors out of 384 (server holds all 384 in plaintext so cannot distinguish which 16 client cached!)
            std::shuffle(all_cids.begin(), all_cids.end(), rng);
            std::vector<size_t> client_anchors(all_cids.begin(), all_cids.begin() + C_ACT_ANCHORS);

            auto srv_ct = eval_1ct_real_db(q);
            if (delta > 0.0) {
                std::vector<double> pmask(RING_SLOTS, 0.0);
                for (size_t cid = 0; cid < M_CANDIDATES; ++cid) {
                    double sign = ((cid + t) % 2 == 0) ? 1.0 : -1.0;
                    pmask[cand_to_ring_slot[cid]] = sign * delta;
                }
                srv_ct = cc->EvalAdd(srv_ct, cc->MakeCKKSPackedPlaintext(pmask));
            }
            auto comp = cc->Compress(srv_ct, 1);
            std::stringstream ss;
            Serial::Serialize(comp, ss, SerType::BINARY);
            last_wire = ss.str().size();

            Plaintext pt_dec;
            cc->Decrypt(keys.secretKey, comp, &pt_dec);
            pt_dec->SetLength(RING_SLOTS);
            auto vals = pt_dec->GetRealPackedValue();

            // Client checks ONLY its 16 cached real database anchors!
            double max_a_err = 0.0;
            for (size_t aid : client_anchors) {
                size_t sl = cand_to_ring_slot[aid];
                double exact_ip = std::inner_product(q.begin(), q.end(), db_384[aid].begin(), 0.0);
                max_a_err = std::max(max_a_err, std::abs(vals[sl] - exact_ip));
            }
            bool d_fp = (max_a_err > TAU_FP64);
            bool d_i8 = (max_a_err > TAU_INT8);
            if (d_fp) det_fp++;
            if (d_i8) det_i8++;
            mean_max_err += max_a_err;

            ofs << "NearThreshold_Curve," << M_CANDIDATES << "," << M_CANDIDATES << "," << C_ACT_ANCHORS << ","
                << std::fixed << std::setprecision(4) << delta << "," << t << "," << last_wire << ","
                << std::setprecision(6) << max_a_err << "," << TAU_FP64 << "," << TAU_INT8 << ","
                << (d_fp ? 1 : 0) << "," << (d_i8 ? 1 : 0) << ",100.00\n";
        }
        std::cout << "  delta=" << std::fixed << std::setprecision(4) << delta
                  << " | Wire=" << last_wire << " B | MeanMaxAnchorErr=" << std::setprecision(6) << (mean_max_err / TRIALS)
                  << " | Det(tau_FP=0.006)=" << std::setw(5) << std::setprecision(1) << (100.0 * det_fp / TRIALS) << "%"
                  << " | Det(tau_INT8=0.0283)=" << std::setw(5) << (100.0 * det_i8 / TRIALS) << "%\n" << std::flush;
    }

    // PART B: Adaptive Slack-Avoiding Sparse Candidate Perturbation (s in {1, 16, 64, 128, 384} candidates out of M=384, delta=0.020)
    const std::vector<int> s_grid = {1, 16, 64, 128, 384};
    const double SPARSE_DELTA = 0.0200;
    std::cout << "=== [PART B] ADAPTIVE SLACK-AVOIDING SPARSE CANDIDATE TAMPERING (delta=0.020, M=384, C_anc=16) ===\n";
    for (int s_cor : s_grid) {
        int det_fp = 0;
        double theo_pct = 100.0 * hypergeom_detect_prob(static_cast<int>(M_CANDIDATES), static_cast<int>(C_ACT_ANCHORS), s_cor);
        size_t last_wire = 0;

        for (int t = 0; t < TRIALS; ++t) {
            std::vector<double> q = make_unit_vec(DIM);
            // Client's secret 16 cached anchors
            std::vector<size_t> c_perm = all_cids;
            std::shuffle(c_perm.begin(), c_perm.end(), rng);
            std::vector<size_t> client_anchors(c_perm.begin(), c_perm.begin() + C_ACT_ANCHORS);

            // Adaptive adversary avoids slack [3072..4095] completely and corrupts s_cor real candidate slots
            std::vector<size_t> a_perm = all_cids;
            std::shuffle(a_perm.begin(), a_perm.end(), rng);

            auto srv_ct = eval_1ct_real_db(q);
            std::vector<double> pmask(RING_SLOTS, 0.0);
            for (int j = 0; j < s_cor; ++j) {
                pmask[cand_to_ring_slot[a_perm[j]]] = SPARSE_DELTA;
            }
            srv_ct = cc->EvalAdd(srv_ct, cc->MakeCKKSPackedPlaintext(pmask));
            auto comp = cc->Compress(srv_ct, 1);
            std::stringstream ss;
            Serial::Serialize(comp, ss, SerType::BINARY);
            last_wire = ss.str().size();

            Plaintext pt_dec;
            cc->Decrypt(keys.secretKey, comp, &pt_dec);
            pt_dec->SetLength(RING_SLOTS);
            auto vals = pt_dec->GetRealPackedValue();

            double max_a_err = 0.0;
            for (size_t aid : client_anchors) {
                size_t sl = cand_to_ring_slot[aid];
                double exact_ip = std::inner_product(q.begin(), q.end(), db_384[aid].begin(), 0.0);
                max_a_err = std::max(max_a_err, std::abs(vals[sl] - exact_ip));
            }
            bool d_fp = (max_a_err > TAU_FP64);
            if (d_fp) det_fp++;

            ofs << "Adaptive_Sparse_s," << s_cor << "," << M_CANDIDATES << "," << C_ACT_ANCHORS << ","
                << std::fixed << std::setprecision(4) << SPARSE_DELTA << "," << t << "," << last_wire << ","
                << std::setprecision(6) << max_a_err << "," << TAU_FP64 << "," << TAU_INT8 << ","
                << (d_fp ? 1 : 0) << ",0," << std::setprecision(2) << theo_pct << "\n";
        }
        std::cout << "  s=" << std::setw(3) << s_cor << "/384 candidates tampered"
                  << " | Empirical Det=" << std::setw(5) << std::fixed << std::setprecision(1) << (100.0 * det_fp / TRIALS) << "%"
                  << " | Hypergeometric Theory=" << std::setw(5) << std::setprecision(2) << theo_pct << "%\n" << std::flush;
    }
    ofs.close();
    return 0;
}
'''

cpp_path = V8_CANARY_DIR / "v8_canary_adaptive_threshold_curve.cpp"
cpp_path.write_text(cpp_adaptive_curve, encoding="utf-8", newline="\n")
bin_path = Path("/tmp/v8_canary_adaptive_threshold_curve")
out_csv = V8_LOGS / "v8_tdsc_canary_threshold_adaptive_curve.csv"

inc_flags = [f"-I{d}" for d in [
    "/usr/local/include/openfhe", "/usr/local/include/openfhe/core",
    "/usr/local/include/openfhe/pke", "/usr/local/include/openfhe/binfhe",
    "/usr/local/include/openfhe/cereal", "/usr/local/include"
] if Path(d).is_dir()]

subprocess.run([
    "g++", "-std=c++17", "-O3", "-march=native", "-fopenmp", "-include", "cstdint", "-Wno-error",
    str(cpp_path), *inc_flags, "-L/usr/local/lib", "-Wl,-rpath,/usr/local/lib",
    "-lOPENFHEpke", "-lOPENFHEcore", "-o", str(bin_path)
], check=True)

t0 = time.time()
subprocess.run([str(bin_path), str(out_csv)], check=True)

with out_csv.open("r", encoding="utf-8") as f:
    rows = list(csv.DictReader(f))
assert len(rows) == 1300
assert all(int(r["wire_1ct_bytes"]) == 132103 for r in rows)

for rec in locked_records:
    p = RESEARCH_DIR / rec["filename"]
    assert p.exists() and sha256_file(p) == rec["sha256"], f"ZERO-TOUCH VIOLATION: {rec['filename']}"

print("-" * 96, flush=True)
print(f"[STEP 6 (B2) COMPLETE in {time.time() - t0:.1f}s] 1,300 Fresh C++ OpenFHE Adaptive & Near-Threshold Trials Verified!", flush=True)
print(f"  - Wire Size Invariant : 132,103 B (129.01 KiB) across all 1,300 trials (ZERO synthetic canary vectors!)", flush=True)
print(f"  - CSV Artifact        : {out_csv.name}", flush=True)
print(f"  - SHA-256             : {sha256_file(out_csv)}", flush=True)
print("-" * 96, flush=True)