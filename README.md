# CAPQ-Pareto ? IEEE Transactions on Dependable and Secure Computing (TDSC) Replication Package (`v8-tdsc`)

**Manuscript Title:** *CAPQ-Pareto: Dependable Post-Quantum Session Pooling, Spot-Checked Single-Ciphertext Retrieval, and Fail-Closed WAN Failover Across Cloud-Edge Vector-SQL Streams*

**Author:** Preecha Noiumkar (Member, IEEE), Faculty of Informatics, Mahasarakham University (`preecha.n@msu.ac.th`, ORCID: `0009-0000-5964-4896`)

---

## 1. Cross-Layer Architecture & Key Empirical Results

### Fig. 1 ? Cross-Layer System Architecture and Dual Cloud Threat Boundary
![CAPQ-Pareto Clean 3-Box Architecture](09_submission_bundle_ieee_tdsc_v8/CAPQ-Pareto-Fig1-Architecture-Preview-V8.png)

CAPQ-Pareto separates two cloud adversary models across a unified post-quantum WAN and homomorphic vector-SQL stack:
- **Passive Honest-but-Curious Observer ($\mathcal{A}_{\mathrm{passive}}$):** Observes ciphertexts and coarse bucket access patterns (`IND-CPA^D` client secret-key isolation with $\log_2 QP = 140 \le 218$ bits; Kerckhoffs policy-aware multi-probe LAA reduced from **58.0% -> 8.8%** on `SIFT1M` and **31.2% -> 8.0%** on `BGE-M3` via `+4` water-filling dummy buckets at decrypted CKKS `Recall@10 = 0.9912--0.9933`).
- **Faulty or Compromised Pre-AEAD Evaluation Worker ($\mathcal{A}_{\mathrm{tamper}}$):** Injects Galois rotation/scale faults or additive slot perturbations prior to transport AEAD sealing. Using an **oblivious `6.00 MiB` full-corpus epoch stream** (`0.00-bit` anchor-index leakage; `+629.15 B/query` = `+0.48%` amortized at $Q_E=10,000$), the client retains `k = 6` `FP32` tuple anchors/cluster (`288.56 KiB` RAM, `+0 B` per-query wire growth) plus `8` zero-slack slots `{3072 + 128z}`, catching **100%** of global rotation/step faults (`|delta| >= tau_FP32 + eps_max = 0.0069`) and **97.5%--98.5%** of `64`-slot multi-bucket/single-bucket corruptions (`N = 200` OpenFHE trials/topology, exact binomial GoF `min p = 0.0749 > 0.05`).
- **Dependable Hybrid PQC Transport (`F1--F3`):** Dual-epoch `X25519 + ML-KEM-768` / `ML-DSA-65` session pools cut `225 ms` intercontinental rotation MTTR from **451.35 ms -> 0.05 ms** (`P95: 677.1 -> 227.4 ms`), probe-scaled failover (`tau_probe = max(2.2 RTT, 40 ms)`) eliminates **100%** intercontinental false trips, and a `16-KiB` (`2 x 64-Kb`) dual-Bloom strike register blocks **10,000 / 10,000** `0-RTT` replays in **8.7 ns** (`0.181 us` full-frame; `0.104%` steady-state FP vs. `0.1059%` exact theory).

### Fig. 5 ? Stratified `FP32` Spot-Check (`N = 200`/Bar, 95% Wilson CIs), Policy-Aware LAA & WAN Failover
![CAPQ-Pareto Security and Dependability](09_submission_bundle_ieee_tdsc_v8/CAPQ-Pareto-Fig9-Security-Dependability-V8.png)

---

## 2. Final Submission Deliverables (`09_submission_bundle_ieee_tdsc_v8/`)

| Deliverable File | Description & Verified Specification |
| :--- | :--- |
| `CAPQ-Pareto-Main-IEEE-TDSC-V8.pdf` | Main *IEEE TDSC* Regular Paper (**10 pages**, `0.00pt` overfull, `184`-word abstract, clean 3-box `Fig. 1`, symmetric 6-attack `Table 6`, `0` BibTeX warnings) |
| `CAPQ-Pareto-Supplement-IEEE-TDSC-V8.pdf` | Electronic Supplementary Material (**12 pages**, `0.00pt` overfull, `S1..S11` numbering, Proposition 1--3 proofs, `N=200` binomial GoF, Top-10 hijack `Table S4`, `Table S9` WAN reconciliation & 64-hex SHA-256 manifest) |
| `CAPQ-Pareto-Cover-Letter-IEEE-TDSC-V8.pdf` | Submission Cover Letter (**1 page**, `0.00pt` overfull) |
| `CAPQ-Pareto-Main-SingleFile-IEEE-TDSC-V8.tex` | **Single Self-Contained Main LaTeX File** (all tables + `.bbl` bibliography inlined into one `.tex` file; zero `\input` or `.bib` dependencies) |
| `CAPQ-Pareto-Supplement-SingleFile-IEEE-TDSC-V8.tex` | **Single Self-Contained Supplement LaTeX File** (all tables + `.bbl` bibliography inlined into one `.tex` file) |
| `CAPQ-Pareto-ReX-Flat-IEEE-TDSC-V8.zip` | Flattened IEEE ReX archive containing the single self-contained `main.tex`, `IEEEtran.cls`, and `5/5` root-level vector PDFs (pure `pdflatex`, `0` `.bib`) |
| `CAPQ-Pareto-Overleaf-IEEE-TDSC-V8.zip` | Structured Overleaf project archive compiling both `main.tex` and `supplement.tex` cleanly |
| `SHA256SUMS_V8_TDSC.txt` | Complete 64-character SHA-256 manifest verified 100% by `scripts/reproduce_and_verify_v8_tdsc.py` |

---

## 3. In-Repo Raw C/C++ Experimental Artifacts (`06_experiments_results/v8_tdsc_raw_logs/`)

All **14** primary security/dependability artifacts below (plus **40** foundation multi-region WAN, PostgreSQL 18.6 HNSW, RAPL, bandit, and factorial logs in `06_experiments_results/foundation_raw_logs/`) are generated from real C/C++ execution (`OpenFHE v1.2.3`, `OpenSSL 3.5.5 + liboqs`, `PostgreSQL 18.6 + pgvector 0.8.2`):

| Raw CSV / Binary Artifact | Experimental Scope | Full 64-Hex SHA-256 Digest |
| :--- | :--- | :--- |
| `v8_tdsc_canary_threshold_adaptive_curve.csv` | N=200/Topology Stratified Spot-Check + N=80/pt FP32 vs. INT8 Step + 50/50 Galois Spill | `369a51937b766f24c827cae2c8d5b413e13c016d9ae1ebb7bbd4e6d9d03b232b` |
| `v8_tdsc_stratified_binomial_ci_gof.csv` | 95% Wilson CIs & Exact Two-Sided Binomial Goodness-of-Fit p-Values (min p = 0.0749 > 0.05) | `9de8715a32b8af64d5d432d4c2c1cf3d3a30bba747f20e91476bb90857136a1d` |
| `v8_tdsc_symmetric_6attack_baselines.csv` | Symmetric 6-Attack Suite Across B0 (CAPQ k=6), B1 (Top-32 Fetch) & B2 (2x Slot Duplication) | `69d27cbb3860bd5f4883d21dc9277bb9ad7428bd85cc1b5a6c08c0e67df27fde` |
| `v8_tdsc_top10_hijack_vs_stealth.csv` | Empirical Top-10 Ranking Hijack vs. Stealth Audit in C++ OpenFHE (N=100 Encrypted Queries/Row) | `45e2eaa49dcca0e80ff3f2d0dc0364a2e5cc6e22aa26530b8dcbf67751a20036` |
| `v8_tdsc_oblivious_6mib_epoch_refresh.csv` | Oblivious 6.00 MiB Full-Corpus Bootstrap/Refresh Stream (0.00-bit Anchor Leakage, +0.48% @ Q_E=10k) | `28c22e822ce14b4c1260eda021514125eb33293bd736b124791c43afd8ec28e5` |
| `v8_tdsc_spotcheck_baselines_and_multiquery.csv` | Baseline Compute/Bandwidth Overhead & Client Spot-Check Verification Timing | `4c89fa3e1273f6f9a6c9faa37a6bac65448af55d4e78f329d5bf2e1ad2013713` |
| `v8_tdsc_multiquery_and_oracle_audit.csv` | OpenFHE Multi-Query Random-Q, Fixed-Victim Multi-Epoch Refresh (E=1..10) & 128-Probe Oracle Sweep | `8be78d25c5c863937e9071c84b3321c5adeaf698c045bae76b26cdaffde68501` |
| `v8_tdsc_client_fp32_anchor_cache_288kib.bin` | 295,488-Byte (288.56 KiB) Persistent Client FP32 Tuple Anchor Bootstrap Cache (96 x 6 x 513 B) | `3b57ebc1ecf4fe2a8ec89c350e52468fef1dcf875d1535bafc62b0aa90ab53f3` |
| `v8_tdsc_blind_client_spec_traces.bin` | 370 Decrypted OpenFHE + 8 Zero-Slack Blind-Client Verifier Traces (370/370 = 100.00% Spec Parity) | `c94aa1bcf3c7e27a02c6ad50891d44e96cd157b56a88514b317174b10d397f93` |
| `v8_tdsc_canary_integrity_audit.csv` | 1,400 Global Galois-Rotation, Scale-Mismatch & Wire-Tamper Fault Trials (132,103 B 1-CT) | `f934ed589c0370dc91691820b66675a241bba4880757429aa8491b5cd011c980` |
| `v8_tdsc_laa_leakage_tradeoff.csv` | 30-Cell Kerckhoffs Policy-Aware Multi-Probe LAA Sweep (450 Direct C++ OpenFHE 1-CT Evaluations) | `749be3fd39bdf041c5c76279a50cfa8e3c55b0f0caf200dede96bb0b41707e44` |
| `v8_tdsc_openfhe_1ct_dummy_slot_overhead.csv` | Direct Ring-8192 RNS-CKKS 1-CT Slot-Packing Scaling Across M in [128, 3072] (129.01 KiB Invariant) | `802879b5a31fa4f6cfa5a0562f41267c070b47e1efa652398cc831d572bd1179` |
| `v8_tdsc_unified_dependability_f1_f4.csv` | Native-C Multi-Region Socket Fault-Recovery Matrix (F1 Dual-Epoch PQC, F2 Probe-Scaled, F3--F4) | `2168d28b57f946d676f7595bd164b4a1cd1a327e10236d006e8cb0d47beb7ed8` |
| `v8_tdsc_f3_dual_bloom_steadystate_audit.csv` | 16-KiB (2 x 64-Kb) Steady-State Dual-Bloom 0-RTT Replay Guard (10,000 Replays, 8.7 ns Core) | `ebe1c2af771df0d301c2bc0168780509675f4aa0bd819bd0c454da98bd9c411b` |

---

## 4. Software/Hardware Environment & Single-Command Verification

- **CPU & OS:** Intel Core Ultra 9 185H (`x86_64` AVX2/AES-NI, WSL2 Ubuntu) & GCP Multi-Region (`n4-standard-4` / `t2a-standard-4` ARM64 in `asia-southeast3-a`, `asia-southeast1-b`, `us-central1-a`)
- **Crypto & DB Stack:** C++17 `OpenFHE v1.2.3` (`RNS-CKKS`, `N = 8192`, `FIXEDAUTO (56, 42)`, `132,103 B = 129.01 KiB` 1-CT), `OpenSSL 3.5.5 + liboqs`, `PostgreSQL 18.6 + pgvector 0.8.2`
- **Toolchain:** `GCC/G++ 13.3` (`-O3 -march=native -fopenmp`), `Python 3.11+` (`numpy`, `matplotlib`), TeX Live (`pdflatex`, `bibtex`)

```bash
# 1. Run standalone spec-only blind-client verifier (370/370 = 100.00% parity) + 100% SHA-256 & PDF/ZIP audit:
python scripts/reproduce_and_verify_v8_tdsc.py

# 2. Rebuild manuscript PDFs from raw CSVs and repackage clean-room IEEE ReX / Overleaf bundles:
python scripts/step8_single_source_focused_tdsc_build.py
python scripts/step9_finalize_bundle_and_cleanroom_gate.py
```

### Three-Party Delegated Crossover, Owner-Signed `ML-DSA-65` Manifest & `CAPQ-Hybrid` (`B3`) Artifacts
- `06_experiments_results/v8_tdsc_raw_logs/v8_tdsc_owner_signed_anchor_manifest.csv` ? Owner-signed `ML-DSA-65` `k=6`/cluster `FP32` anchor manifest (`300,549 B = 293.50 KiB`, `0.55 ms` client verify, `+0.023%` amortized @ `Q_E=10,000`, `0.00-bit` server anchor leakage).
- `06_experiments_results/v8_tdsc_raw_logs/v8_tdsc_b3_hybrid_6attack_and_cost.csv` ? Real C++17 `OpenFHE v1.2.3` 7-attack matrix across `B0` (`CAPQ-Fast`), `B1` (`Top-32 Fetch`), `B2` (`Unkeyed 2x Dup`), and `B3` (`CAPQ-Hybrid`: anchors + secret-scalar dual-half `y'_i = alpha * y_i`, `100.0%` Rank-11 `s=1` & Uniform Shift detection, `95.0%` adaptive `s=2` co-tamper detection at `1.97x` FHE cost).
- `06_experiments_results/v8_tdsc_raw_logs/v8_tdsc_delegated_crossover_benchmark.csv` ? Multi-scale RAM, local exact `FP32` scan vs. cloud bucketed FHE kernel, and `5%/hr` churn sync crossover from `12.3K x 128-D` (`6.00 MiB`) up to `1M x 1024-D` (`3.81 GiB`, `1,732x` RAM cut, `498.64 ms` local vs. `11.28/22.22 ms` cloud FHE) and `10M x 1024-D` (`38.15 GiB`, edge OOM).
- `scripts/run_v8_r2_owner_hybrid_crossover.cpp` ? C++17 `OpenFHE` + `OpenSSL 3.5 ML-DSA-65` benchmark suite producing the three CSVs above.
