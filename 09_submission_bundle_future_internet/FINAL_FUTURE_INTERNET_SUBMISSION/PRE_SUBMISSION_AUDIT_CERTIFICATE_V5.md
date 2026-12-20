# Pre-Submission Zero-Bias Audit Certificate (`CAPQ-Pareto-FutureInternet-V5` — MDPI ACS LaTeX Format)

- **Main Manuscript PDF (29 pages):** `CAPQ-Pareto-Main-FutureInternet-MDPI.pdf` (`sha256 = 6a4537d0219f6a486a8c2346cc46d7b0932640d0d112db82af06abc384c7b456`)
- **Supplementary Material PDF (27 pages):** `CAPQ-Pareto-Supplement-FutureInternet-MDPI.pdf` (`sha256 = 9757e4e63280e66397589d34d48be01d94fbe30130e350acd84323b7091a5996`)
- **LaTeX Source Archive (58 entries, includes `template.tex` & `Definitions/mdpi.cls`):** `sha256 = cfe65924a07b2c3d8e0086cfab6269602cb76137188d71bb6670759d9cdbdc55`
- **Cover Letter:** `sha256 = 26ba36bec2886313377b7d30f48df39cbbea50df576d3e0cad1222c8672dfff1` | **Reviewer Response:** `sha256 = 10ebca01e2fdc2b065620c71b754859d26abc07576df936aa3deeca5fe613513`
- **Table Cont. Ordering & Vertical Spacing Gates:** Table 8(c) ordered canonically `RT0..RT4`; Table 9 split cleanly by corpus (`SIFT1M` / `BGE-M3`); Table 10 grouped by intact experimental regimes (`Loopback+Metro`, `Regional`, `DoS/Fairness`, `Phased P1-P8`, `Chaos P9-P10`); `\FloatBarrier` prevents figure interleaving across Tables 1..10 & Tables S1..S25; top-aligned MDPI float glue (`@fptop=0pt`, `@fpsep=14pt`) eliminates mid-page/top float gaps.
