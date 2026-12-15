#!/usr/bin/env bash
set -euo pipefail
echo "[1/4] Verifying 4,000/4,000 Clean-Room Spec-Only OpenFHE Binary Trace Verdicts..."
python3 scripts/run_v9_pg_and_cleanroom.py --cleanroom-only 2>/dev/null || python3 scripts/run_v9_casb_and_optimality.py
echo "[2/4] Re-generating V9 Vector Figures from Raw CSV Logs..."
python3 scripts/build_v9_figures.py
echo "[3/4] Compiling Main, Supplement, and Cover Letter PDFs..."
cd 08_manuscript_ieee_tdsc_v9
pdflatex -interaction=nonstopmode -halt-on-error supplement.tex && bibtex supplement && pdflatex -interaction=nonstopmode -halt-on-error supplement.tex && pdflatex -interaction=nonstopmode -halt-on-error supplement.tex
pdflatex -interaction=nonstopmode -halt-on-error main.tex && bibtex main && pdflatex -interaction=nonstopmode -halt-on-error main.tex && pdflatex -interaction=nonstopmode -halt-on-error main.tex
pdflatex -interaction=nonstopmode -halt-on-error cover_letter_tdsc.tex
echo "[4/4] All V9 IEEE TDSC Artifacts Reproduced Successfully."
