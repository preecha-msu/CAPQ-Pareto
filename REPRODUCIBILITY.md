# CAPQ-Pareto V10 (`tdsc-submission-v10`) ? Zero-Precomputed Clean-Room Reproducibility Guide

- **Release Tag:** `tdsc-submission-v10`
- **Frozen Artifact Commit (Stamped in Main & Supplement):** `d4070e20dd`
- **Lineage & Historical Baseline Map:** `VERSION_MANIFEST.md`
- **SHA-256 File Manifest:** `experiment_manifest.csv` (`164` verified files)

## 1. Zero-Precomputed Clean-Room Reproduction (One-Command per Contribution)
1. **Contribution 1 (Coupled-Noise B4, Non-Gaussian Copulas & Delayed/Sparse Multi-Epoch):**
   `python3 scripts/run_v10_e10a_security_proofs_and_collusion.py`
   `python3 scripts/run_v10_nongaussian_copula_and_delayed_multiepoch.py`
2. **Contribution 2 (100K Long-Horizon Leakage, FHE-PIR Pareto & 20K Timing-Correlation Audit):**
   `python3 scripts/run_v10_e10c_long_horizon_leakage_and_pir_pareto.py`
   `python3 scripts/run_v10_multiepoch_adaptive_and_timing_audit.py`
3. **Contribution 3 (5-Stack C Transport, Dual-Namespace `veth` 8-Flow Competing Fairness, Reordering & Chaos CIs):**
   `gcc -O3 -std=c17 -pthread scripts/run_v10_multiflow_fairness_and_pacing_ablation.c -lcrypto -lm -o /tmp/run_v10_fair8`
   `gcc -O3 -std=c17 -pthread scripts/run_v10_reordering_and_exhaustion.c -lcrypto -lm -o /tmp/run_v10_reord`
   `python3 scripts/build_v10_dependability_ci_table.py`
4. **Independent Numerical & Energy-Unit Audit Against Rendered PDFs:**
   `python3 scripts/independent_numerical_and_unit_audit.py d4070e20dd`
