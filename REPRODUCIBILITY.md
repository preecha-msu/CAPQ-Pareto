# CAPQ-Pareto V10 (`tdsc-submission-v10`) ? End-to-End Reproducibility Guide

- **Unified Release Tag:** `tdsc-submission-v10`
- **Canonical Repository URL:** `https://github.com/preecha-msu/CAPQ-Pareto/tree/tdsc-submission-v10`
- **Complete Artifact-to-Table Manifest:** `experiment_manifest.csv` (`140` SHA-256 verified files)

## 1. System Dependencies
- Ubuntu/WSL2 Linux with `gcc` (C17), `g++`, `OpenSSL 3.5.5`, `OpenFHE v1.2.3`, `iproute2` (`tc netem`, `tc tbf`), `util-linux` (`unshare`), `texlive-latex-extra`, `bibtex`, and Python 3.10+ (`numpy`, `matplotlib`, `python-docx`).

## 2. Reproducing All V10 Raw Logs, Tables, Figures & PDFs
1. `python3 scripts/run_v10_e10a_security_proofs_and_collusion.py` ? Theorem 1 coupled-noise audit, B4 ablations, and C=16 collusion.
2. `python3 scripts/run_v10_multiepoch_adaptive_and_timing_audit.py` ? 4-model multi-epoch persistence/collusion & 20K timing-correlation MI audit.
3. `bash scripts/run_v10_e10b_suite.sh` ? Controlled 5-stack C OpenSSL 3.5.5 benchmark, 60K UDP flood DoS, and 50 Mbps TCP Cubic fairness.
4. `gcc -O3 -std=c17 -pthread scripts/run_v10_reordering_and_exhaustion.c -lcrypto -lm -o /tmp/run_reord` ? 25% kernel packet reordering & 64K half-open state exhaustion.
5. `python3 scripts/run_v10_e10c_long_horizon_leakage_and_pir_pareto.py` ? 1K/10K/100K multi-epoch leakage & 96-bucket FHE-PIR Pareto frontier.
6. `python3 scripts/build_v10_dependability_ci_table.py` ? Phased 12,480q + 25,008q Markov chaos exact Clopper-Pearson CIs & blinded Red-Team verification.
7. Compile PDFs in `08_manuscript_ieee_tdsc_v10/` via `pdflatex` + `bibtex` on `main.tex`, `supplement.tex`, and `cover_letter_tdsc.tex`.
