#!/usr/bin/env bash
set -e
export PATH="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin:$PATH"
BDIR="/tmp/fi_step4_supp_build"
SRC="/mnt/d/Research/CAPQ-Pareto-FutureInternet/08_manuscript_future_internet"
OUT="/mnt/d/Research/CAPQ-Pareto-FutureInternet/09_submission_bundle_future_internet/step4_supp_and_manifest"
rm -rf "$BDIR" && mkdir -p "$BDIR" "$OUT"
cp -a "$SRC/." "$BDIR/"
cd "$BDIR"
pdflatex -interaction=nonstopmode supplement_mdpi.tex > s1.log 2>&1 || true
if [ -f supplement_mdpi.pdf ]; then
  pdflatex -interaction=nonstopmode supplement_mdpi.tex > s2.log 2>&1 || true
  pdflatex -interaction=nonstopmode supplement_mdpi.tex > s3.log 2>&1 || true
  cp -f supplement_mdpi.pdf "$OUT/CAPQ-Pareto-Supplement-FutureInternet-MDPI.pdf"
  cp -f supplement_mdpi.pdf "$SRC/supplement_mdpi.pdf"
  PAGES=$(pdfinfo supplement_mdpi.pdf 2>/dev/null | awk '/^Pages:/ {print $2}')
  UNDEFS=$(grep -cE "Reference .* undefined|Citation .* undefined" s3.log || true)
  echo "SUPP_OK pages=${PAGES:-?} size=$(stat -c%s supplement_mdpi.pdf) undefs=${UNDEFS}"
else
  echo "SUPP_FAIL"
  tail -n 20 s1.log
  exit 1
fi
