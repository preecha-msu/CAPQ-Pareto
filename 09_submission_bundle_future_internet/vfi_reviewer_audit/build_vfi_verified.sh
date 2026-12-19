#!/usr/bin/env bash
set -e
export PATH="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin:$PATH"
BDIR="/tmp/vfi_clean_mdpi_build"
SRC="/mnt/d/Research/CAPQ-Pareto-FutureInternet/08_manuscript_future_internet"
FIN="/mnt/d/Research/CAPQ-Pareto-FutureInternet/09_submission_bundle_future_internet/FINAL_FUTURE_INTERNET_SUBMISSION"
PNG="$FIN/png_all_pages_300dpi"
rm -rf "$BDIR" "$PNG" && mkdir -p "$BDIR" "$FIN" "$PNG"
cp -a "$SRC/." "$BDIR/"
cd "$BDIR"
for DOC in main supplement; do
  pdflatex -interaction=nonstopmode -halt-on-error ${DOC}.tex > ${DOC}_1.log 2>&1 || { tail -n 30 ${DOC}_1.log; exit 1; }
  if [ -f references.bib ] && grep -q citation ${DOC}.aux && ! grep -q thebibliography ${DOC}.tex; then bibtex ${DOC} > ${DOC}_bib.log 2>&1 || true; fi
  pdflatex -interaction=nonstopmode -halt-on-error ${DOC}.tex > ${DOC}_2.log 2>&1
  pdflatex -interaction=nonstopmode -halt-on-error ${DOC}.tex > ${DOC}_3.log 2>&1
done
cp -f main.pdf "$FIN/CAPQ-Pareto-Main-FutureInternet-MDPI.pdf"
cp -f supplement.pdf "$FIN/CAPQ-Pareto-Supplement-FutureInternet-MDPI.pdf"
cp -f main.pdf "$SRC/main.pdf"
cp -f supplement.pdf "$SRC/supplement.pdf"
cp -f main_3.log "$FIN/main_compile.log"
cp -f supplement_3.log "$FIN/supplement_compile.log"
if command -v pdftoppm >/dev/null 2>&1; then
  pdftoppm -png -r 300 main.pdf "$PNG/main_page"
  pdftoppm -png -r 300 supplement.pdf "$PNG/supp_page"
fi
MP=$(pdfinfo main.pdf | awk '/^Pages:/ {print $2}')
SP=$(pdfinfo supplement.pdf | awk '/^Pages:/ {print $2}')
PC=$(ls -1 "$PNG"/*.png 2>/dev/null | wc -l || echo 0)
echo "WSL_BUILD_SUCCESS main_pages=${MP} supp_pages=${SP} png_300dpi=${PC}"
