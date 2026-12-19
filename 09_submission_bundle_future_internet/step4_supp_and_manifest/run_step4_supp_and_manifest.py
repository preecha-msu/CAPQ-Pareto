from __future__ import annotations
import hashlib
import re
import subprocess
from pathlib import Path

ROOT = Path(r"D:\Research\CAPQ-Pareto-FutureInternet")
MS_DIR = ROOT / "08_manuscript_future_internet"
DEF_DIR = MS_DIR / "Definitions"
OUT_DIR = ROOT / "09_submission_bundle_future_internet" / "step4_supp_and_manifest"
OUT_DIR.mkdir(parents=True, exist_ok=True)

assert (DEF_DIR / "mdpi_fi.cls").is_file(), "Missing Definitions/mdpi_fi.cls from Step 3"

supp_src = MS_DIR / "supplement.tex"
assert supp_src.is_file(), "Missing 08_manuscript_future_internet/supplement.tex"
raw_supp = supp_src.read_text(encoding="utf-8")

if r"\begin{document}" in raw_supp:
    pre_s, doc_s = raw_supp.split(r"\begin{document}", 1)
    body_s = doc_s.rsplit(r"\end{document}", 1)[0]
else:
    pre_s, body_s = "", raw_supp

# Strip legacy IEEE front-matter / bibliography commands and adapt floats to MDPI single-column
body_s = re.sub(r"\\maketitle", "", body_s)
body_s = re.sub(r"\\begin\{IEEEcompsoctitleabstractindextext\}.*?\\end\{IEEEcompsoctitleabstractindextext\}", "", body_s, flags=re.S)
body_s = re.sub(r"\\bibliographystyle\{[^}]+\}", "", body_s)
body_s = re.sub(r"\\bibliography\{[^}]+\}", "", body_s)
body_s = re.sub(r"\\begin\{table\*\}(?:\[[^\]]*\])?", r"\\begin{table}[!htbp]", body_s)
body_s = body_s.replace(r"\end{table*}", r"\end{table}")
body_s = re.sub(r"\\begin\{figure\*\}(?:\[[^\]]*\])?", r"\\begin{figure}[!htbp]", body_s)
body_s = body_s.replace(r"\end{figure*}", r"\end{figure}")
body_s = re.sub(r"width=(?:1\.0|0\.9[0-9]*)?\\columnwidth", r"width=0.84\\textwidth", body_s)
body_s = body_s.replace(r"\columnwidth", r"\textwidth")

kept_macros = []
for ln in pre_s.splitlines():
    s = ln.strip()
    if any(s.startswith(cmd) for cmd in (r"\newtheorem", r"\DeclareMathOperator", r"\newcommand", r"\providecommand")):
        if "IEEE" not in s and "markboth" not in s:
            kept_macros.append(ln)

supp_mdpi = (
    "% [Future Internet MDPI Supplementary Material] Auto-built from reconciled V10 supplement.\n"
    r"\documentclass{Definitions/mdpi_fi}" + "\n"
    r"\usepackage{amsmath,amssymb,amsfonts,amsthm}" + "\n"
    r"\usepackage{mathtools}" + "\n"
    r"\usepackage{graphicx}" + "\n"
    r"\usepackage{booktabs}" + "\n"
    r"\usepackage{multirow}" + "\n"
    r"\usepackage{array}" + "\n"
    r"\usepackage{adjustbox}" + "\n"
    r"\usepackage{xcolor}" + "\n"
    r"\usepackage[hidelinks]{hyperref}" + "\n"
    r"\emergencystretch=1.5em" + "\n"
    + ("\n".join(kept_macros) + "\n" if kept_macros else "")
    + "\n"
    + r"\fiTitle{Supplementary Material: CAPQ-Pareto Cross-Layer Post-Quantum WAN Transport, Verifiable Single-Ciphertext Aggregation, and Leakage-Aware Multi-Probe Routing}" + "\n"
    + r"\fiAuthor{Preecha Noiumkar\textsuperscript{1,*}}" + "\n"
    + r"\fiAffil{\textsuperscript{1}Department of Information Technology, Faculty of Informatics, Mahasarakham University, Maha Sarakham 44150, Thailand}" + "\n"
    + r"\fiCorresp{\textsuperscript{*}Correspondence: \href{mailto:preecha.n@msu.ac.th}{preecha.n@msu.ac.th}}" + "\n"
    + r"\fiAbstract{Supporting proofs, bandwidth crossover tables, fault-injection audits, energy metrology, and SHA-256 provenance records anchored to frozen artifact \texttt{tdsc-submission-v10} (commit \texttt{b21ec9cb5b}).}" + "\n"
    + r"\fiKeywords{supplementary material; SHA-256 provenance; RNS-CKKS; RFC 9308; edge--cloud WAN}" + "\n\n"
    + r"\begin{document}" + "\n"
    + r"\makefipaperheader" + "\n\n"
    + body_s.strip() + "\n"
    + r"\end{document}" + "\n"
)

supp_out_tex = MS_DIR / "supplement_mdpi.tex"
supp_out_tex.write_text(supp_mdpi, encoding="utf-8", newline="\n")

sh_path = OUT_DIR / "compile_supp_mdpi.sh"
sh_code = """#!/usr/bin/env bash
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
"""
sh_path.write_text(sh_code, encoding="utf-8", newline="\n")
wsl_sh = subprocess.check_output(["wsl", "-u", "root", "-e", "wslpath", "-u", str(sh_path)], text=True).strip()
res = subprocess.run(["wsl", "-u", "root", "-e", "bash", wsl_sh], capture_output=True, text=True)
print(res.stdout.strip())
if res.returncode != 0:
    print(res.stderr)
    raise SystemExit(res.returncode)

# Build 64-hex SHA-256 provenance manifest covering key FI deliverables + raw logs
targets = [
    ROOT / "09_submission_bundle_future_internet" / "step3_mdpi_main" / "CAPQ-Pareto-Main-FutureInternet-MDPI.pdf",
    OUT_DIR / "CAPQ-Pareto-Supplement-FutureInternet-MDPI.pdf",
    MS_DIR / "main_mdpi.tex",
    MS_DIR / "supplement_mdpi.tex",
    MS_DIR / "figures" / "fig_s7_v8_dummy_1ct_and_skew_kl.pdf",
]
exp_dir = ROOT / "06_experiments_results"
if exp_dir.exists():
    targets.extend(sorted(p for p in exp_dir.rglob("*.csv") if p.is_file()))

lines = [
    "# CAPQ-Pareto Future Internet (MDPI) — SHA-256 Provenance Manifest",
    "# Source Anchor: tdsc-submission-v10 (commit b21ec9cb5b, zero-touch untouched)",
]
count = 0
for p in targets:
    if p.is_file():
        digest = hashlib.sha256(p.read_bytes()).hexdigest()
        rel = p.relative_to(ROOT).as_posix()
        lines.append(f"{digest}  {rel}")
        count += 1

manifest_path = ROOT / "09_submission_bundle_future_internet" / "SHA256SUMS_FUTURE_INTERNET.txt"
manifest_path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
print(f"[MANIFEST OK] {manifest_path.name} ({count} files hashed)")