# CAPQ-Pareto Version & Artifact Lineage Manifest (`tdsc-submission-v10`)

This document clarifies the exact provenance and lineage connecting locked historical baseline logs (`v5_*`, `v6_*`, `v8_*`, `v9_*`) to the unified **V10 (`tdsc-submission-v10`)** submission package. Every referenced raw log is bundled inside this repository with byte-verified 64-character SHA-256 digests in `experiment_manifest.csv`.

## 1. Lineage Tiers Inside `06_experiments_results/`

| Lineage Tier | Directory in `tdsc-submission-v10` | File Prefix | Role in Manuscript & Supplement |
| :--- | :--- | :--- | :--- |
| **Tier 1: Foundation Subsystem Baselines (Locked)** | `06_experiments_results/foundation_raw_logs/` (`40` files) | `v5_*`, `v6_*` | Public-tier 1M HNSW (`Table 3`, `Supp. Table S10`), OpenFHE 5K-100K CKKS scaling & provisioning curves (`Table 4`), Intel RAPL energy (`Supp. Table S6`), 5D Bandit/WAN baselines (`Supp. Tables S2, S5, S8`). Kept immutable for strict longitudinal comparability. |
| **Tier 2: Security & Dependability Baselines (Locked)** | `06_experiments_results/v10_tdsc_raw_logs/` (32 locked files) | `v8_*`, `v9_*` | 1-CT dummy-slot FHE timing (`v8_tdsc_openfhe_1ct_dummy_slot_overhead.csv`), 1,000-trial `CASB-1..3` OpenFHE decrypted binary traces (`v9_openfhe_1000x384_real_traces.bin`), phased `12,480`-query compound-fault soak & live `PostgreSQL 18` active failover (`Supp. Table S13`). |
| **Tier 3: V10 TDSC Focused-Revision Suites (Current)** | `06_experiments_results/v10_tdsc_raw_logs/` (`v10_*` files) | `v10_*` | Coupled-noise & Gaussian-copula `B4` ablations (`Table 6a`), `C=16` Byzantine collusion (`Table 6b`), OS-isolated Red-Team (`Table 6c`), 4-model multi-epoch & 20K timing-correlation audit (`Supp. Table S12`), 100K long-horizon leakage & FHE-PIR Pareto (`Table 7`), 5-stack C `OpenSSL 3.5.5` transport, UDP DoS, TCP Cubic fairness, 25% reordering, 64K state exhaustion & 25,008-query Markov chaos (`Table 8`, `Supp. Table S14`). |

## 2. Verification Policy
- **Zero-Touch Historical Integrity:** Files prefixed `v5_`, `v6_`, `v8_`, and `v9_` are archived unmodified from their original hardware testbeds; their SHA-256 hashes match prior audit manifests (`V9_MASTER_SHA256_MANIFEST.json`).
- **100% Script-Mapped V10 Artifacts:** Every `v10_*` file is regenerated directly by the C/Python scripts in `scripts/` (documented in `REPRODUCIBILITY.md` and `10_reproducibility_container/reproduce_all_v10.sh`).
