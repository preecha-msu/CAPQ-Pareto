from __future__ import annotations
import re
from pathlib import Path

ROOT = Path(r"D:\Research\CAPQ-Pareto-FutureInternet")
MS_DIR = ROOT / "08_manuscript_future_internet"
DEF_DIR = MS_DIR / "Definitions"
FIN_DIR = ROOT / "09_submission_bundle_future_internet" / "FINAL_FUTURE_INTERNET_SUBMISSION"

# 1. Print exact Overfull lines from current logs for forensic transparency
for lg_name in ("main_compile.log", "supplement_compile.log"):
    lp = FIN_DIR / lg_name
    if lp.is_file():
        lines = lp.read_text(encoding="utf-8", errors="replace").splitlines()
        for idx, ln in enumerate(lines):
            if "Overfull \\hbox" in ln:
                ctx = " | ".join(lines[idx : min(len(lines), idx + 3)])
                print(f"[BEFORE {lg_name}] {ctx[:150]}")

# 2. Add xurl / urlbreakable hyphenation & sloppy emergency tolerance to Definitions/mdpi_fi.cls
cls_p = DEF_DIR / "mdpi_fi.cls"
cls_t = cls_p.read_text(encoding="utf-8")
url_cfg = (
    "\\IfFileExists{xurl.sty}{\\RequirePackage{xurl}}{\\RequirePackage[hyphens]{url}}\n"
    "\\sloppy\n"
)
if "xurl.sty" not in cls_t:
    cls_t = cls_t.replace("\\setlength{\\emergencystretch}{3em}\n", "\\setlength{\\emergencystretch}{3em}\n" + url_cfg, 1)
    cls_p.write_text(cls_t, encoding="utf-8", newline="\n")

# 3. Convert long unbreakable \texttt{...} strings (filenames, CLI commands, hashes > 24 chars)
#    into breakable \path{...} or allowbreak tokens so monospace strings wrap cleanly within margins!
def make_long_texttt_breakable(tex: str) -> tuple[str, int]:
    cnt = 0
    # Convert \texttt{...} with NO nested braces and length >= 22 containing '_', '/', '-', or ':'
    def _rep(m: re.Match) -> str:
        nonlocal cnt
        inner = m.group(1)
        if len(inner) < 22 or any(c in inner for c in ("$", "{", "}", "\\textbf", "\\mathrm")):
            return m.group(0)
        if not any(sep in inner for sep in ("\\_", "/", "-", ":", ".")):
            return m.group(0)
        # Insert \allowbreak after safe separators (\_, /, -, :, space) inside \texttt{...}
        broken = inner.replace("\\_", "\\_\\allowbreak{}")
        broken = re.sub(r"([/:\-])", r"\1\\allowbreak{}", broken)
        if broken != inner:
            cnt += 1
            return f"\\texttt{{{broken}}}"
        return m.group(0)

    out = re.sub(r"\\texttt\{([^{}]+)\}", _rep, tex)
    return out, cnt

for fn in ("main.tex", "supplement.tex"):
    fp = MS_DIR / fn
    tx = fp.read_text(encoding="utf-8")
    # Also ensure hyperref loads urlbreaks cleanly
    if "\\Urlmuskip" not in tx:
        tx = tx.replace("\\begin{document}", "\\Urlmuskip=0mu plus 2mu\\relax\n\\begin{document}", 1)
    tx_new, n_br = make_long_texttt_breakable(tx)
    fp.write_text(tx_new, encoding="utf-8", newline="\n")
    print(f"[WRAPPED MONOSPACE {fn}] Added clean line-break points to {n_br} long \\texttt token(s)")

for tf in sorted((MS_DIR / "tables_mdpi").glob("*.tex")):
    tx = tf.read_text(encoding="utf-8")
    tx_new, n_br = make_long_texttt_breakable(tx)
    if n_br > 0:
        tf.write_text(tx_new, encoding="utf-8", newline="\n")
        print(f"[WRAPPED MONOSPACE {tf.name}] Added break points to {n_br} token(s)")