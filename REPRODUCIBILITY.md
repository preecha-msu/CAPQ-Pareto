# CAPQ-Pareto V10 (`tdsc-submission-v10`) ? Final Scientific Validation & Clean-Room Reproducibility Guide

- **Release Tag:** `tdsc-submission-v10`
- **Frozen Artifact Commit (Stamped in Main, Supplement & Cover Letter):** `b21ec9cb5b`
- **Lineage & Historical Baseline Map:** `VERSION_MANIFEST.md`
- **SHA-256 File Manifest:** `experiment_manifest.csv` (`173` verified files)

## 1. Zero-Precomputed Clean-Room Reproduction Across All 3 Contributions
1. **Contribution 1 (Disjoint 2,000-CT OpenFHE Hold-Out, 2x2 Confusion Matrix, Non-Gaussian Copulas & Delayed Multi-Epoch):**
   `g++ -O3 -std=c++17 -fopenmp scripts/run_v10_disjoint_holdout_2000ct_openfhe.cpp -I/usr/local/include/openfhe -I/usr/local/include/openfhe/pke -I/usr/local/include/openfhe/core -I/usr/local/include/openfhe/binfhe -I/usr/local/include/openfhe/cereal -L/usr/local/lib -Wl,-rpath,/usr/local/lib -lOPENFHEpke -lOPENFHEcore -lOPENFHEbinfhe -o /tmp/run_v10_holdout_2000ct && /tmp/run_v10_holdout_2000ct`
   `python3 scripts/run_v10_e10a_security_proofs_and_collusion.py`
   `python3 scripts/run_v10_nongaussian_copula_and_delayed_multiepoch.py`
2. **Contribution 2 & Operational Capacity--SLA Envelope (500q C++ OpenFHE CKKS SLA, 100K Leakage & 20K Timing Audit):**
   `python3 scripts/run_v10_500q_openfhe_recall_sla_audit.py`
   `python3 scripts/run_v10_12k_kc192_500q.py`
   `python3 scripts/run_v10_e10c_long_horizon_leakage_and_pir_pareto.py`
   `python3 scripts/run_v10_multiepoch_adaptive_and_timing_audit.py`
3. **Contribution 3 (5-Stack Native-C Transport, Dual-Namespace `veth` 8-Flow Competing Fairness & Chaos Dependability):**
   `gcc -O3 -std=c17 -pthread scripts/run_v10_multiflow_fairness_and_pacing_ablation.c -lcrypto -lm -o /tmp/run_v10_fair8`
   `python3 scripts/build_v10_dependability_ci_table.py`
4. **Full 8-Gate Automated Cross-Table Numerical & SHA-256 Verifier:**
   `python3 scripts/independent_numerical_and_unit_audit.py b21ec9cb5b`
