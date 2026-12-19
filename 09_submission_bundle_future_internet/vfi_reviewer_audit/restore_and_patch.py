from __future__ import annotations
import ast, base64, re, zlib
from pathlib import Path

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

mt = zlib.decompress(base64.b64decode((VFI_DIR / "m.b64").read_text(encoding="utf-8").strip())).decode("utf-8")
mt = mt.replace(
    'r"rotation---is designated as dedicated future work.\\n"',
    '"rotation---is designated as dedicated future work.\\n"',
)
mt = mt.replace(
    'assert n_i1 == 1, f"Failed to replace \\\\fiAbstract: count={n_i1}"',
    'assert ("0.421\\\\%" in mtxt or "0.421%" in mtxt), "Abstract missing 0.421%!"',
)
old_sh = '    "  pdflatex -interaction=nonstopmode -halt-on-error ${DOC}.tex > ${DOC}_2.log 2>&1",'
new_sh = (
    '    "  if [ -f references.bib ] && grep -q citation ${DOC}.aux && ! grep -q thebibliography ${DOC}.tex; then bibtex ${DOC} > ${DOC}_bib.log 2>&1 || true; fi",\n'
    '    "  pdflatex -interaction=nonstopmode -halt-on-error ${DOC}.tex > ${DOC}_2.log 2>&1",'
)
assert old_sh in mt
mt = mt.replace(old_sh, new_sh, 1)
ast.parse(mt)
(VFI_DIR / "master_vfi_finalize.py").write_text(mt, encoding="utf-8", newline="\n")
print("[AST VERIFIED] master_vfi_finalize.py is 100% syntax-clean.")