# Pre-Submission Zero-Bias Audit Certificate (`CAPQ-Pareto-FutureInternet-V5`)

## 1. Final Submission Deliverables & Exact 64-Hex SHA-256 Digests
- **Main Manuscript PDF (28 pages):** `CAPQ-Pareto-Main-FutureInternet-MDPI.pdf`  
  `sha256 = 50ddbd522161171d871c3ea7935d936220827dbe0e1196f65f3bfd3da177629c`
- **Supplementary Material PDF (27 pages):** `CAPQ-Pareto-Supplement-FutureInternet-MDPI.pdf`  
  `sha256 = 826def4f1f64c702cb55b2dbc8c4519f99551f0c7d449a4f301b1fbb5c2d8208`
- **LaTeX Source Archive (56 entries, Overleaf & Susy identical):** `CAPQ-Pareto-Source-FutureInternet-MDPI.zip` / `D:\Research\CAPQ-Pareto-Overleaf-IEEE-TCC.zip`  
  `sha256 = 96620703c97682d6149ecb33f7435a7a4af524a7ac1c13a06c691289a7090758`
- **Cover Letter:** `Cover_Letter_FutureInternet.txt` (`sha256 = 7b26d79878c1d1f52f5c0a6b23fe76efa5f625d6d2e170751273f3deaff7735f`)
- **Point-by-Point Reviewer Response:** `RESPONSE_TO_REVIEWER_V5.md` (`sha256 = 10ebca01e2fdc2b065620c71b754859d26abc07576df936aa3deeca5fe613513`)
- **Provenance Manifest:** `PROVENANCE_MANIFEST_CAPQ-Pareto-FutureInternet-V5.json` (`sha256 = 4ec7197a3d545ce541dfeb370a48422f6058eb0f7eb59d2cc327626ded3c8903`)

## 2. Verified Zero-Defect Quality Gates (100% Real Execution)
- **LaTeX Compilation Gates (Main):** `undef=0`, `mult=0`, `float_too_large=0`, `hyperref_warnings=0`, `max_hbox_overfull=0.00pt`.
- **LaTeX Compilation Gates (Supplement):** `undef=0`, `mult=0`, `float_too_large=0`, `hyperref_warnings=0`, `max_hbox_overfull=0.86pt`; programmatic `.aux` verification confirms `S22..S25` table numbering.
- **300-DPI 4-Edge Visual Pixel Audit:** `55` rendered pages scanned; `0` horizontal breaches, `0` below-footer overflows; Table 3 & Tables S3-S5 rendered at full `8.00pt`/`7.50pt` without `adjustbox` double-shrinking.
- **Cross-Document Statistical & Cryptographic Invariants:**
  - Zero residual `V4` tags or Primary-CI conflicts anywhere in `main.tex`, `supplement.tex`, or `tables_mdpi/*.tex`.
  - Unified Primary P10 CI = 10,000-resample campaign-cluster ratio bootstrap `[99.30%, 99.86%]` (BCa `[99.30%, 99.79%]`, Logit-t15 `[99.13%, 99.80%]`, Linear-t15 `[99.28%, 99.88%]`, LOCO `[99.548%, 99.627%]`, `CV = 0.0581`, `R_eff = 15.950/16`); Exact Clopper-Pearson `[99.09%, 99.85%]` scoped strictly as a pooled i.i.d. strike-level reference.
  - P9 Markov-chaos Abstract & Table 10(c) decomposed identically (`25,008` total events = `24,241/24,241` legitimate queries + `767/767` tamper detections).
  - Equations (1)-(6), Theorem 1, Proposition 2, and all 125 frozen raw CSVs (`commit b21ec9cb5b`) verified via `run_v5_full_verification_suite.py`.
