# Zero-Trust P10 Statistical Audit Report (`CAPQ-Pareto-FutureInternet-V5`)

- **Raw Frozen Source:** `06_experiments_results/v11_cleanroom_repro/v14_p10_isolated_16campaigns_raw.csv` (`sha256 = 5a5df7546a89d7553c1ee493f25011fa2ef435a3d5b5a02163fb2ed8ad086514`)
- **Design:** `R = 16` isolated unseen-seed campaigns (`24,000` total slots:
  `21,417/21,417` legit OK, `1,157/1,157` unconstrained attacks detected,
  `1,420/1,426 = 99.5792%` near-margin 3-slice minimax strikes detected,
  `6` singleton escapes, `10/16` zero-escape campaigns).

## 1. Unified Confidence-Interval Hierarchy
1. **Primary CI (10,000-Resample Campaign-Cluster Ratio Bootstrap):**
   **`[99.30%, 99.86%]`** (escape **`[0.14%, 0.70%]`**). Resamples `R = 16` whole
   campaigns `(d*_b, m*_b)` with replacement and evaluates `sum(d*_b)/sum(m*_b)`.
2. **Small-Cluster & Range-Preserving Sensitivity Analyses (`R = 16`):**
   - **10k BCa Cluster Bootstrap 95% CI:** `[99.3, 99.79]%`
   - **Delete-1 Logit Jackknife `t_15` 95% CI:** `[99.13, 99.8]%`
   - **Delete-1 Linear Jackknife `t_15` 95% CI:** `[99.28, 99.88]%`
   - **All-16 LOCO Range:** `[99.548, 99.627]%`
   - **Campaign Zero-Escape Exact CP95 (`10/16`):** `[35.43, 84.8]%`
3. **Pooled Strike-Level Reference Interval (Hypothetical i.i.d. Bernoulli):**
   - **Exact Clopper-Pearson (`1,420/1,426`):** `[99.09, 99.85]%`
   (never claimed as a cluster-adjusted interval).

## 2. Unequal Cluster Sizes & Campaign-Count (`R'`) Sensitivity
- **Cluster Sizes `m_c`:** `[80, 100]`, mean `89.12`,
  SD `5.18`, `CV = 0.0581`, `R_eff = 15.950 / 16` (`99.69%` efficiency).
- **Ratio-of-sums vs. Unweighted Mean:** `99.5792%` vs. `99.5832%` (`-0.0040%`).
- **`R' = 8` (`12870` exact subsets):** prefix `99.59%`, median `99.58%`, IQR `[99.447, 99.716]%`, min-max `[99.147, 100.0]%`.
- **`R' = 10` (`8008` exact subsets):** prefix `99.67%`, median `99.56%`, IQR `[99.544, 99.663]%`, min-max `[99.315, 100.0]%`.
- **`R' = 12` (`1820` exact subsets):** prefix `99.54%`, median `99.54%`, IQR `[99.531, 99.627]%`, min-max `[99.43, 99.814]%`.
- **`R' = 14` (`120` exact subsets):** prefix `99.52%`, median `99.60%`, IQR `[99.521, 99.601]%`, min-max `[99.513, 99.681]%`.
- **`R' = 16` (`1` exact subsets):** prefix `99.58%`, median `99.58%`, IQR `[99.579, 99.579]%`, min-max `[99.579, 99.579]%`.
