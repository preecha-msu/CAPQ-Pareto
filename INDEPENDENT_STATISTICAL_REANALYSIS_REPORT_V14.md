# Independent Raw-Log Statistical Reanalysis Report (`V14`)

All estimators and confidence intervals below were recomputed directly from raw CSV logs without relying on pre-aggregated manuscript summaries.

## Experimental Unit & Estimand Mapping
- **Independent Fresh Ciphertexts (`N = 2,000`):** Exact binomial unit for Zero-Reuse `B4` detection (`2,000/2,000 = 100.00%`, Exact Clopper–Pearson 95% CI `[99.82%, 100.00%]`).
- **Independent Unseen-Seed Campaigns (`R = 16`):** Campaign-level binomial unit for full legitimate availability (`16/16`, Exact CP95 `[79.41%, 100.00%]`), uncompensated primary hijack zero-escape (`16/16`, Exact CP95 `[79.41%, 100.00%]`), and 3-slice minimax zero-escape (`10/16 = 62.50%`, Exact CP95 `[35.43%, 84.80%]`).
- **Clustered Query / Attack Attempts (`R = 16` campaigns, `24,000` total queries):** 10,000-resample campaign-cluster bootstrap applied to 3-slice minimax attempt detection yields `99.58%` (`1,420/1,426`, 95% CI `[99.30%, 99.86%]`, `ICC = 0.403003`, `DEFF = 36.5147`). Single-stream non-i.i.d. `P9` (`24,241` legitimate queries in Markov chaos) is reported as an empirical non-i.i.d. stream rate rather than an i.i.d. binomial CI.

## Raw Log SHA-256 Verification
- `v14_p10_isolated_16campaigns_raw.csv`: `5a5df7546a89d7553c1ee493f25011fa2ef435a3d5b5a02163fb2ed8ad086514`
- `v10_rank11_b0_b3_b4_reconciliation_2000ind.csv`: `e54a238192e5c396c148a91f23d9410228b66c7270b0ee3b4d4b7a4cecfeb0df`

## V14 Isolated 16-Campaign Unseen-Seed (`P10_16Camp`) Exact Reconciliation
- **Raw Source (`-O2` / `-O0` Bit-Identical):** `06_experiments_results/v11_cleanroom_repro/v14_p10_isolated_16campaigns_raw.csv` (`SHA-256: 5a5df7546a89d7553c1ee493f25011fa2ef435a3d5b5a02163fb2ed8ad086514`)
- **Total Queries:** `24,000` across `R = 16` independent campaigns (`748` fault episodes, `830` recovery transitions)
- **Eligible Legitimate Completion:** `21,417 / 21,417` (`100.00%`, `0` drops, `0` false rejects; `21,417 / 24,000 = 89.24%` of total chaos slots); `16 / 16` campaigns passing (exact Clopper-Pearson 95% CI `[79.41, 100.00]%`)
- **Server-Reaching Replay Blocking:** `1,446 / 1,446` (`100.00%`)
- **Unconstrained Supra-Threshold Tamper Detection:** `1,157 / 1,157` (`100.00%`, `0` escapes; `16 / 16` zero-escape campaigns, exact 95% CI `[79.41, 100.00]%`)
- **Near-Margin Adaptive Minimax-3 Co-Tamper Detection:** `1,420 / 1,426` (`99.58%`, `6` near-margin escapes, 10k cluster-bootstrap 95% CI `[99.30, 99.86]%`; `10 / 16 = 62.50%` zero-escape campaigns, exact 95% CI `[35.43, 84.80]%`, consistent with theoretical `CER(89.125) = 31.33%`)
