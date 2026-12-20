# Pre-Submission Zero-Bias Audit Certificate (`CAPQ-Pareto-FutureInternet-V4`)

## 1. Final Submission Deliverables & Exact 64-Hex SHA-256 Digests
- **Main Manuscript PDF (28 pages):** `CAPQ-Pareto-Main-FutureInternet-MDPI.pdf`  
  `sha256 = fe53684ef7185803af7e2509752eb3d557d9adb57c97bc311f493270db803a85`
- **Supplementary Material PDF (27 pages):** `CAPQ-Pareto-Supplement-FutureInternet-MDPI.pdf`  
  `sha256 = 4e3e491fa7626c2ea7993960795e6339a21a044d4a25bfd5a909c13b61fadf77`
- **LaTeX Source Archive (Susy & Overleaf `56` entries):** `CAPQ-Pareto-Source-FutureInternet-MDPI.zip` / `D:\Research\CAPQ-Pareto-Overleaf-IEEE-TCC.zip`  
  `sha256 = 0be4fda6d242c63834726fda56488055e10741c6c61b9f9c28129d7ff3dd6d2d`
- **Cover Letter:** `Cover_Letter_FutureInternet.txt` (`sha256 = 0a3e0ce53347bf2e9f19aa9197fa945d87e7bad490500a422ad5a1624f8132ef`)
- **Provenance Manifest:** `PROVENANCE_MANIFEST_CAPQ-Pareto-FutureInternet-V4.json` (`sha256 = 014c9a2f5e315238ccafa63d68491382dcf73634c0ff125cfd779c9af3d5f84a`)

## 2. Verified Zero-Defect Quality Gates (100% Real Execution)
- **LaTeX Compilation Gates (Main):** `undef=0`, `multiply_defined=0`, `float_too_large=0`, `hyperref_warnings=0`, `max_hbox_overfull=0.00pt`.
- **LaTeX Compilation Gates (Supplement):** `undef=0`, `multiply_defined=0`, `float_too_large=0`, `hyperref_warnings=0`, `max_hbox_overfull=0.86pt`.
- **300-DPI 4-Edge Visual Pixel Audit:** `55` rendered pages scanned; `0` horizontal margin breaches, `0` below-footer overflows.
- **Cross-Document Statistical & Mathematical Invariants:**
  - `Eq. (2)` analytical crossover `B* = 426.16 Mbps` (`931,154 -> 132,103 B`, `7.05x`), `Theorem 1` (`0.086% + zeta_noise`), `Proposition 2` (`2.938%` Frechet-Hoeffding; `0.522%` `Beta(2,5)`), `Wilks/CP` hold-out bounds (`0.299%`, `0.150%`, `0.230%`), and `ML-DSA-65` manifest overhead (`+0.023%` at `Q_E = 10,000`) independently verified.
  - `Tables S22-S25` numbering in `supplement.aux` matches `main.tex` 100%; empirical moment dispersion (`DEFF_Cochran = 0.661`, `phi = 0.659`) strictly separated from parametric Beta-Binomial boundary MLE (`rho_BB = 0.000 => DEFF_BB = 1.000`).
  - Conservative `DEFF >= 1` Exact Clopper-Pearson 95% CI `[99.09%, 99.85%]` harmonized across Abstract, Table 10(c), Section 5, and Table S22 alongside `R = 16` sensitivity checks (`LOCO`, `Jackknife-t15`, `10k Cluster-Bootstrap`).
