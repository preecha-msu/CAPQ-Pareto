# VERSION & ARTIFACT LINEAGE MANIFEST — `CAPQ-Pareto-FutureInternet-V3`

| Field | Canonical Value |
| :--- | :--- |
| **Target Journal** | *Future Internet* (MDPI) |
| **Main Manuscript Revision** | `V3` (`CAPQ-Pareto-Main-FutureInternet-MDPI.pdf`) |
| **Supplementary Material Revision** | `V3` (`CAPQ-Pareto-Supplement-FutureInternet-MDPI.pdf`: Sections S1–S8, Figures S1–S13, Tables S1–S25) |
| **Unified Release Identifier / Tag** | `CAPQ-Pareto-FutureInternet-V3` (Git branch: `future-internet`) |
| **Frozen Raw Measurement Commit** | `b21ec9cb5b` (100% bit-identical raw CSV/JSON logs; zero post-freeze measurement edits) |
| **Historical Archive Baseline Tag** | `tdsc-submission-v10` (immutable provenance anchor for raw `v8/v10` logs) |
| **Hardware Policy** | Locked hardware baseline (zero additional hardware; controlled differential evaluation) |
| **SHA-256 Verification Manifest** | `09_submission_bundle_future_internet/SHA256SUMS_FUTURE_INTERNET.txt` |
| **One-Command Independent Audit** | `python 09_submission_bundle_future_internet/vfi_reviewer_audit/run_v3_full_verification_suite.py` |

## Four-Stage Immutable Artifact Lineage
1. **Stage 1 (`V8/V9` & `V10` Freeze `b21ec9cb5b`):** All C17/C++20 transport, `OpenFHE v1.2.3`, `PostgreSQL`, and WAN `tc netem` raw experimental logs captured and cryptographically frozen.
2. **Stage 2 (`V11–V13` Reanalysis & Container Checks):** Automated raw-log statistical reanalysis, author-conducted formal proof-to-code verification, and OCI clean-room table recomputation (`99bc99b`).
3. **Stage 3 (`FutureInternet-v1/v2`):** Migration to MDPI *Future Internet* format, Table S13 exact `7/500 (1.40%)` reconciliation, `P10` cluster-bootstrap vs. exact Clopper–Pearson CI specification, and Abstract `rho in [0, 0.90]` alignment.
4. **Stage 4 (`CAPQ-Pareto-FutureInternet-V3` — Current Release):** Unified `V3` package identity across Main/Supplement/Repository, exact `Sections S1–S8 / Figures S1–S13 / Tables S1–S25` inventory alignment, full 16-campaign `P10` LOCO + Student-`t_15` jackknife + hierarchical Beta-Binomial audit (Table S25), and 8-point independent verification harness.
