from __future__ import annotations
import hashlib
import json
import re
import shutil
import subprocess
import zipfile
from pathlib import Path

RESEARCH_DIR = Path(r"D:\Research")
V6_REPO = RESEARCH_DIR / "CAPQ-Pareto-V6"
V6_LOGS = V6_REPO / "06_experiments_results" / "v6_raw_logs"
V8_ROOT = RESEARCH_DIR / "CAPQ-Pareto-V8-TDSC"
V8_LOGS = V8_ROOT / "06_experiments_results" / "v8_tdsc_raw_logs"
V8_MS = V8_ROOT / "08_manuscript_ieee_tdsc_v8"
V8_FIG = V8_MS / "figures"
V8_TAB = V8_MS / "tables"
V8_BUNDLE = V8_ROOT / "09_submission_bundle_ieee_tdsc_v8"
V8_REX_FLAT = V8_BUNDLE / "ieee_rex_flat_upload"
V8_ZENODO = V8_ROOT / "10_zenodo_v8_deposit_ready"

for d in [V8_BUNDLE, V8_REX_FLAT, V8_ZENODO]:
    d.mkdir(parents=True, exist_ok=True)


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


locked_records = json.loads((V8_LOGS / "v8_zero_touch_prior_versions_lock.json").read_text(encoding="utf-8"))
for rec in locked_records:
    p = RESEARCH_DIR / rec["filename"]
    assert p.exists() and sha256_file(p) == rec["sha256"], f"ZERO-TOUCH VIOLATION: {rec['filename']}"
print(f"[STEP 5.0 ZERO-TOUCH VERIFIED] {len(locked_records)}/36 prior deliverables untouched.")

for old_f in V8_REX_FLAT.glob("*"):
    if old_f.is_file():
        old_f.unlink()

flat_main = (V8_MS / "main.tex").read_text(encoding="utf-8")
flat_main = re.sub(
    r"\\input\{([^}]+)\}",
    lambda m: (V8_MS / (m.group(1) if m.group(1).endswith(".tex") else m.group(1) + ".tex")).read_text(encoding="utf-8"),
    flat_main,
)
fig_refs = re.findall(r"\\includegraphics(?:\[[^\]]*\])?\{([^}]+)\}", flat_main)
assert len(fig_refs) == 9, f"Expected 9 main figures, got {len(fig_refs)}"

for fr in fig_refs:
    src_fig = V8_MS / (fr if fr.lower().endswith(".pdf") else fr + ".pdf")
    assert src_fig.is_file(), f"Missing main figure PDF: {src_fig}"
    shutil.copy2(src_fig, V8_REX_FLAT / src_fig.name)

flat_main = re.sub(r"(\\includegraphics(?:\[[^\]]*\])?\{)figures/([^}]+\})", r"\1\2", flat_main)
(V8_REX_FLAT / "main.tex").write_text(flat_main, encoding="utf-8", newline="\n")
for fn in ["references.bib", "IEEEtran.cls", "IEEEtran.bst"]:
    if (V8_MS / fn).is_file():
        shutil.copy2(V8_MS / fn, V8_REX_FLAT / fn)

s_rx = str(V8_REX_FLAT.resolve()).replace("\\", "/")
wsl_rx = f"/mnt/{s_rx[0].lower()}{s_rx[2:]}"
compile_cmd = (
    f'set -e; cd "{wsl_rx}"; '
    'rm -f main.aux main.bbl main.blg main.out main.log main.pdf; '
    'pdflatex -interaction=nonstopmode -halt-on-error main.tex >/dev/null; '
    'bibtex main >/dev/null; '
    'pdflatex -interaction=nonstopmode -halt-on-error main.tex >/dev/null; '
    'pdflatex -interaction=nonstopmode -halt-on-error main.tex >/dev/null'
)
proc_rx = subprocess.run(["wsl", "-u", "root", "-e", "bash", "-lc", compile_cmd], capture_output=True, text=True, encoding="latin-1")
assert proc_rx.returncode == 0
rx_log = (V8_REX_FLAT / "main.log").read_text(encoding="latin-1")
rx_pages = int(re.findall(r"Output written on .*?\((\d+)\s+page", rx_log)[-1])
rx_ovfs = [float(v) for v in re.findall(r"Overfull \\hbox \(([0-9.]+)pt too wide\)", rx_log)]
assert rx_pages == 12 and (max(rx_ovfs) if rx_ovfs else 0.0) == 0.0

for ext in ["*.aux", "*.bbl", "*.blg", "*.log", "*.out", "*.pdf"]:
    for tf in V8_REX_FLAT.glob(ext):
        tf.unlink(missing_ok=True)

rex_zip = V8_BUNDLE / "CAPQ-Pareto-ReX-Flat-IEEE-TDSC-V8.zip"
with zipfile.ZipFile(rex_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
    for fp in sorted(V8_REX_FLAT.glob("*")):
        if fp.is_file():
            zf.write(fp, arcname=fp.name)

with zipfile.ZipFile(rex_zip, "r") as zf:
    packed_pdfs = [n for n in zf.namelist() if n.lower().endswith(".pdf")]
assert len(packed_pdfs) == 9 and rex_zip.stat().st_size > 300000
print(f"[STEP 5.1 REX FLAT ZIP READY] {rex_zip.name} = {rex_zip.stat().st_size:,d} B ({len(packed_pdfs)}/9 vector PDFs, 12p 0.00pt verified)")

bundle_main = V8_BUNDLE / "CAPQ-Pareto-Main-IEEE-TDSC-V8.pdf"
bundle_supp = V8_BUNDLE / "CAPQ-Pareto-Supplement-IEEE-TDSC-V8.pdf"
bundle_cover = V8_BUNDLE / "CAPQ-Pareto-Cover-Letter-IEEE-TDSC-V8.pdf"
bundle_fig1 = V8_BUNDLE / "CAPQ-Pareto-Fig1-Architecture-Preview-V8.png"
bundle_fig9 = V8_BUNDLE / "CAPQ-Pareto-Fig9-Security-Dependability-V8.png"
bundle_zip = V8_BUNDLE / "CAPQ-Pareto-Overleaf-IEEE-TDSC-V8.zip"

shutil.copy2(V8_MS / "main.pdf", bundle_main)
shutil.copy2(V8_MS / "supplement.pdf", bundle_supp)
shutil.copy2(V8_MS / "cover_letter_tdsc.pdf", bundle_cover)

inc_main_figs = re.findall(r"\\includegraphics(?:\[[^\]]*\])?\{([^}]+)\}", (V8_MS / "main.tex").read_text(encoding="utf-8"))
inc_main_tabs = re.findall(r"\\input\{([^}]+)\}", (V8_MS / "main.tex").read_text(encoding="utf-8"))
inc_supp_figs = re.findall(r"\\includegraphics(?:\[[^\]]*\])?\{([^}]+)\}", (V8_MS / "supplement.tex").read_text(encoding="utf-8"))

with zipfile.ZipFile(bundle_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
    for fn in ["main.tex", "supplement.tex", "cover_letter_tdsc.tex", "references.bib", "IEEEtran.cls", "IEEEtran.bst"]:
        if (V8_MS / fn).is_file():
            zf.write(V8_MS / fn, arcname=fn)
    for tr in sorted(set(inc_main_tabs)):
        zf.write(V8_MS / tr, arcname=tr)
    for fr in sorted(set(inc_main_figs + inc_supp_figs)):
        zf.write(V8_MS / fr, arcname=fr)

v8_found_logs = V8_ROOT / "06_experiments_results" / "v6_foundation_logs"
v8_found_logs.mkdir(parents=True, exist_ok=True)
if V6_LOGS.is_dir():
    for v6_csv in sorted(V6_LOGS.glob("v6_*.csv")):
        shutil.copy2(v6_csv, v8_found_logs / v6_csv.name)

candidates = (
    [bundle_main, bundle_supp, bundle_cover, bundle_fig1, bundle_fig9, bundle_zip, rex_zip]
    + sorted(V8_LOGS.glob("*.csv"))
    + sorted(V8_LOGS.glob("*.json"))
    + sorted((V8_ROOT / "03_crypto_pipelines" / "v8_tdsc_canary_ckks").glob("*.cpp"))
    + sorted((V8_ROOT / "04_testbed_infra" / "v8_tdsc_dependability_c").glob("*.c"))
    + sorted(V8_FIG.glob("*.pdf"))
    + sorted(V8_TAB.glob("*.tex"))
    + sorted(v8_found_logs.glob("*.csv"))
)

seen_rel = set()
sha_lines = []
for p in candidates:
    if p.is_file():
        rel = p.relative_to(V8_ROOT).as_posix()
        if rel not in seen_rel:
            seen_rel.add(rel)
            sha_lines.append(f"{sha256_file(p)}  {rel}")

sha_manifest = V8_BUNDLE / "SHA256SUMS_V8_TDSC.txt"
sha_manifest.write_text("\n".join(sha_lines) + "\n", encoding="utf-8", newline="\n")
print(f"[STEP 5.2 MASTER SHA-256 MANIFEST] Recorded {len(sha_lines)} cryptographic file digests.")
assert len(sha_lines) >= 60

for z_src in [bundle_main, bundle_supp, bundle_zip, rex_zip, sha_manifest, V8_ROOT / ".zenodo.json", V8_ROOT / "README.md"]:
    if z_src.is_file():
        shutil.copy2(z_src, V8_ZENODO / z_src.name)

ver_proc = subprocess.run(["python", str(V8_ROOT / "scripts" / "reproduce_and_verify_v8_tdsc.py")], capture_output=True, text=True, check=True)
print("[STEP 5.3 STANDALONE VERIFIER] " + ver_proc.stdout.strip())

for rec in locked_records:
    p = RESEARCH_DIR / rec["filename"]
    assert p.exists() and sha256_file(p) == rec["sha256"], f"ZERO-TOUCH VIOLATION: {rec['filename']}"

print("-" * 96)
print(f"[STEP 5 COMPLETE — ALL 5 PROCESSES & 22/22 GATES FINISHED] Manifest Items={len(sha_lines)} | ReX-Flat={rex_zip.stat().st_size:,d} B (9/9 PDFs)")
print("-" * 96)