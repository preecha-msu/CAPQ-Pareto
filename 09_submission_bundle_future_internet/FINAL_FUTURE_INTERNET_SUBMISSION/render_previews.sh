#!/usr/bin/env bash
set -e
IN=/mnt/d/Research/CAPQ-Pareto-FutureInternet/09_submission_bundle_future_internet/FINAL_FUTURE_INTERNET_SUBMISSION
OUT=$IN/png_previews_300dpi
rm -rf "$OUT" && mkdir -p "$OUT"
if command -v pdftoppm >/dev/null 2>&1; then
  pdftoppm -png -r 300 -f 1 -l 2 "$IN/CAPQ-Pareto-Main-FutureInternet-MDPI.pdf" "$OUT/main_p"
  pdftoppm -png -r 300 -f 1 -l 1 "$IN/CAPQ-Pareto-Supplement-FutureInternet-MDPI.pdf" "$OUT/supp_p"
  echo "PNG_OK count=$(ls -1 "$OUT"/*.png | wc -l)"
else
  echo "PNG_SKIP pdftoppm not installed"
fi
