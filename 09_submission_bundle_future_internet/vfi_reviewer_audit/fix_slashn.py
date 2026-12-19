from pathlib import Path
import re

ROOT = Path(r"D:\Research\CAPQ-Pareto-FutureInternet")
MS_DIR = ROOT / "08_manuscript_future_internet"
VFI_DIR = ROOT / "09_submission_bundle_future_internet" / "vfi_reviewer_audit"

for fn in ("main.tex", "supplement.tex"):
    p = MS_DIR / fn
    if p.is_file():
        t = p.read_text(encoding="utf-8")
        t_new, cnt = re.subn(r"\\n(?![a-zA-Z])", "\n", t)
        if cnt > 0:
            p.write_text(t_new, encoding="utf-8", newline="\n")
        print(f"[CLEANED {fn}] Removed {cnt} literal \\n token(s)")

mf = VFI_DIR / "master_vfi_finalize.py"
mt = mf.read_text(encoding="utf-8")
mt = mt.replace('r"rotation---is designated as dedicated future work.\\n"', '"rotation---is designated as dedicated future work.\\n"')
mt = mt.replace(
    '  pdflatex -interaction=nonstopmode -halt-on-error ${DOC}.tex > ${DOC}_2.log 2>&1',
    '  if grep -q "\\\\citation" ${DOC}.aux && [ -f references.bib ] && ! grep -q "\\\\begin{thebibliography}" ${DOC}.tex; then bibtex ${DOC} > ${DOC}_bib.log 2>&1 || true; fi\n  pdflatex -interaction=nonstopmode -halt-on-error ${DOC}.tex > ${DOC}_2.log 2>&1'
)
mf.write_text(mt, encoding="utf-8", newline="\n")
print("[PATCHED master_vfi_finalize.py] Fixed literal \\n and ensured BibTeX pass if needed.")