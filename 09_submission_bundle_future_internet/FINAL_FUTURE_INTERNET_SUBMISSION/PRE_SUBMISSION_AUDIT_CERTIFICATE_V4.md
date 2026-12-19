# Pre-Submission Zero-Bias Audit Certificate & Point-by-Point Summary (`CAPQ-Pareto-FutureInternet-V4`)

## 1. Submission-Ready Deliverables (`09_submission_bundle_future_internet/FINAL_FUTURE_INTERNET_SUBMISSION/`)
- **Main Manuscript PDF:** `CAPQ-Pareto-Main-FutureInternet-MDPI.pdf` (`sha256=b3b72f8cefbb908ad3b0a6b696a81424e33966d7bba9e30e2e5468ae6078a152`)
- **Supplementary Material PDF:** `CAPQ-Pareto-Supplement-FutureInternet-MDPI.pdf` (`sha256=fa55e665521f0fa89fff8f31f874a29ef63f19bcb953089b7f2fcd18043062ce`)
- **LaTeX Source Archive (Susy / Overleaf):** `CAPQ-Pareto-Source-FutureInternet-MDPI.zip` / `D:\Research\CAPQ-Pareto-Overleaf-IEEE-TCC.zip` (`sha256=575430941b9b924c5bf63c58383b554625e0852f94bfb014d27b5dda2e27f0b5`)
- **Cover Letter:** `Cover_Letter_FutureInternet.txt`
- **Cryptographic Provenance Manifest:** `PROVENANCE_MANIFEST_CAPQ-Pareto-FutureInternet-V4.json` & `SHA256SUMS_FUTURE_INTERNET.txt`

## 2. Resolution of All Reviewer & Zero-Bias Audit Findings
1. **Exact `Table S22–S25` Alignment (Main vs. Supplement):** Verified via compiled `supplement.aux` (`Table S22` = P10 16-Campaign LOCO & Dispersion Audit; `Table S23` = Unit-Aligned Raw-Log Statistical Reanalysis; `Table S24` = Formal Proof-to-Code Matrix; `Table S25` = Clean-Room Table Recomputation).
2. **Rigorous Separation of Empirical Dispersion vs. Beta-Binomial Boundary MLE (`Table S22`):** Separated unequal-cluster Cochran moment dispersion (`DEFF_Cochran = 0.661`, `Pearson phi = 0.659`, `ANOVA ICC = -0.0039`, exact hypergeometric no-burst probability `34.62%` under homogeneous i.i.d. binomial) from the parametric Beta-Binomial boundary MLE (`rho_BB = 0.000`, `LRT = 0.0000` => model-based `DEFF_BB = 1.000`).
3. **Harmonized Conservative CI Policy Across Abstract, Table 10(c), Section 5 & Supplement:** Eliminated legacy labels calling cluster-bootstrap the sole 'primary' CI; established conservative `DEFF >= 1` Exact Clopper–Pearson `[99.09%, 99.85%]` alongside separate `R=16` cluster sensitivity intervals (LOCO `[99.548%, 99.627%]`, Delete-1 Jackknife-`t_15` `[99.28%, 99.88%]`, 10k Cluster Bootstrap `[99.30%, 99.86%]`).
4. **Abstract Campaign-Level Availability CI Clarification:** Explicitly bound `[79.41%, 100.00%]` (`0.025^(1/16)`) to `all 16/16 campaigns achieving full availability` rather than `21,417` individual queries.
5. **MDPI Back-Matter & Scope Hygiene:** Relocated technical audit paragraphs out of the MDPI Back-Matter zone into Section 6 (`Conclusions`), centered the Cross-Layer narrative around `CAPQ-DualScalar` (`B4`), and disclosed all repository verification tables as *Author-Conducted Verification* packaged with `independent_p10_statistical_audit_v4.py` for external third-party audit on the locked `b21ec9cb5b` dataset.
