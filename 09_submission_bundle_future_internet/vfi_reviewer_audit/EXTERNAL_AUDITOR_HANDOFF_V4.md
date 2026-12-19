# External Auditor Handoff Protocol (`CAPQ-Pareto-FutureInternet-V4`)

**Disclosure:** All verification artifacts inside this repository up to commit `CAPQ-Pareto-FutureInternet-V4` were executed by the author (*Author-Conducted Verification*) on the locked baseline dataset (`b21ec9cb5b`). No external third-party sign-off is claimed prior to independent execution of the checklist below.

## Step-by-Step Protocol for an Independent Statistician / Cryptographer
1. **Verify Raw-Log Integrity (64-Hex SHA-256):**
   Run `python 09_submission_bundle_future_internet/vfi_reviewer_audit/run_v4_full_verification_suite.py`.
2. **Independent Statistical Audit of `P10` (`Table S22`):**
   Inspect `06_experiments_results/v11_cleanroom_repro/v14_p10_isolated_16campaigns_raw.csv` (`sha256=5a5df7546a89d7553c1ee493f25011fa2ef435a3d5b5a02163fb2ed8ad086514`) and run `python 09_submission_bundle_future_internet/vfi_reviewer_audit/independent_p10_statistical_audit_v4.py` to verify:
   - `1,420/1,426` (`99.58%`) detection across 16 campaigns (`10/16` zero-escape, `6/16` singleton-escape, `0` burst campaigns), `21,417/21,417` legit completions (`16/16` full-availability campaigns, exact 95% CI `[79.41%, 100.00%]`).
   - Strict separation between empirical moment dispersion (`Cochran DEFF = 0.661`, `Pearson phi = 0.659`, `ANOVA ICC = -0.0039`, exact hypergeometric no-burst probability `34.62%` under i.i.d. binomial) and the boundary Beta-Binomial overdispersion test (`rho_BB_MLE = 0.000`, `LRT = 0.0000` => model-based `DEFF_BB = 1.000`).
   - Conservative primary `DEFF >= 1` exact Clopper-Pearson 95% CI `[99.09%, 99.85%]` vs. separate LOCO `[99.548%, 99.627%]`, Delete-1 Jackknife-`t_15` `[99.28%, 99.88%]`, and 10k Cluster Bootstrap `[99.30%, 99.86%]`.
3. **Cryptographic Proof-to-Code Review (`Theorem 1`, `Eq. (6)`, `Table S24`):**
   Inspect RLWE IND-CPA hybrid game, HMAC-SHA256 domain separation, OS/OpenSSL CSPRNG draws, and zero-oracle silent drop (`Leak_fb(Q) = 0`).
4. **OCI Container Reproduction (`Table S25`):**
   Execute `10_reproducibility_container/` to reproduce `B4` zero-reuse verification (`0x7be1c0e6734ab91e`) and `tc netem` WAN framing trials.
