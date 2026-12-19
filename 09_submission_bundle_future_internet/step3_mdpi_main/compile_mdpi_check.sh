#!/usr/bin/env bash
set -e
export PATH="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin:$PATH"

BDIR="/tmp/fi_step3_mdpi_build"
SRC="/mnt/d/Research/CAPQ-Pareto-FutureInternet/08_manuscript_future_internet"
OUT="/mnt/d/Research/CAPQ-Pareto-FutureInternet/09_submission_bundle_future_internet/step3_mdpi_main"

rm -rf "$BDIR"
mkdir -p "$BDIR" "$OUT"
cp -a "$SRC/." "$BDIR/"
cd "$BDIR"

which pdflatex
pdflatex -interaction=nonstopmode main_mdpi.tex > pass1.log 2>&1 || true
grep -nE "LaTeX Error|Undefined control sequence|Missing " pass1.log | head -n 20 || true

if [ -f main_mdpi.pdf ]; then
  pdflatex -interaction=nonstopmode main_mdpi.tex > pass2.log 2>&1 || true
  pdflatex -interaction=nonstopmode main_mdpi.tex > pass3.log 2>&1 || true
  cp -f main_mdpi.pdf "$OUT/CAPQ-Pareto-Main-FutureInternet-MDPI.pdf"
  cp -f pass3.log "$OUT/main_mdpi_compile.log"
  PAGES=$(pdfinfo main_mdpi.pdf 2>/dev/null | awk '/^Pages:/ {print $2}')
  UNDEFS=$(grep -cE "Reference .* undefined|Citation .* undefined" pass3.log || true)
  echo "PDF_OK pages=${PAGES:-?} size=$(stat -c%s main_mdpi.pdf) undefs=${UNDEFS}"
  grep -oE "Overfull \\hbox \([0-9.]+pt too wide\)" pass3.log | sort -u | head -n 10 || true
else
  echo "PDF_MISSING"
  tail -n 25 pass1.log
fi