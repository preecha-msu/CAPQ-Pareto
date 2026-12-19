from __future__ import annotations
import hashlib
import re
import subprocess
import zipfile
from pathlib import Path

ROOT = Path(r"D:\Research\CAPQ-Pareto-FutureInternet")
MS_DIR = ROOT / "08_manuscript_future_internet"
S3_DIR = ROOT / "09_submission_bundle_future_internet" / "step3_mdpi_main"
S4_DIR = ROOT / "09_submission_bundle_future_internet" / "step4_supp_and_manifest"
FINAL_DIR = ROOT / "09_submission_bundle_future_internet" / "FINAL_FUTURE_INTERNET_SUBMISSION"
PREV_DIR = FINAL_DIR / "png_previews_300dpi"
FINAL_DIR.mkdir(parents=True, exist_ok=True)
PREV_DIR.mkdir(parents=True, exist_ok=True)

# 1. Verify SHA256SUMS_FUTURE_INTERNET.txt (130+ entries)
manifest_p = ROOT / "09_submission_bundle_future_internet" / "SHA256SUMS_FUTURE_INTERNET.txt"
assert manifest_p.is_file(), "Missing SHA256SUMS_FUTURE_INTERNET.txt"
checked = 0
mismatches = []
for line in manifest_p.read_text(encoding="utf-8").splitlines():
    if not line or line.startswith("#"):
        continue
    digest, rel = line.split("  ", 1)
    fp = ROOT / rel
    if not fp.is_file():
        mismatches.append((rel, "MISSING"))
        continue
    actual = hashlib.sha256(fp.read_bytes()).hexdigest()
    if actual != digest.strip():
        mismatches.append((rel, "HASH_MISMATCH"))
    checked += 1
print(f"[GATE 1 SHA-256] verified={checked}, mismatches={len(mismatches)}")
assert not mismatches, f"Manifest mismatches: {mismatches[:5]}"

# 2. Check compile logs for Main & Supplement
for label, lp in [
    ("MAIN", S3_DIR / "main_mdpi_compile.log"),
    ("SUPP", Path("/tmp/fi_step4_supp_build/s3.log")),
]:
    if lp.is_file():
        txt = lp.read_text(encoding="utf-8", errors="replace")
        ovfs = re.findall(r"Overfull \\hbox \([0-9.]+pt too wide\)", txt)
        undefs = len(re.findall(r"(?:Citation|Reference) .* undefined", txt))
        print(f"[GATE 2 {label}] undefs={undefs}, overfull_count={len(ovfs)}")

# 3. Copy final PDFs & Cover Letter / Provenance note into FINAL_FUTURE_INTERNET_SUBMISSION
main_pdf = S3_DIR / "CAPQ-Pareto-Main-FutureInternet-MDPI.pdf"
supp_pdf = S4_DIR / "CAPQ-Pareto-Supplement-FutureInternet-MDPI.pdf"
assert main_pdf.is_file() and supp_pdf.is_file(), "Missing compiled MDPI PDFs"

final_main = FINAL_DIR / "CAPQ-Pareto-Main-FutureInternet-MDPI.pdf"
final_supp = FINAL_DIR / "CAPQ-Pareto-Supplement-FutureInternet-MDPI.pdf"
final_main.write_bytes(main_pdf.read_bytes())
final_supp.write_bytes(supp_pdf.read_bytes())
(FINAL_DIR / "SHA256SUMS_FUTURE_INTERNET.txt").write_text(manifest_p.read_text(encoding="utf-8"), encoding="utf-8", newline="\n")

cover_txt = (
    "Cover Letter — MDPI Future Internet Submission\n"
    "Title: CAPQ-Pareto: Cross-Layer Post-Quantum WAN Transport, Verifiable Single-Ciphertext "
    "Aggregation, and Leakage-Aware Multi-Probe Routing for Edge-Cloud Retrieval\n"
    "Author: Preecha Noiumkar (ORCID: 0009-0000-5964-4896), Mahasarakham University\n"
    "Artifact Provenance: Frozen experimental scripts, raw logs, and SHA-256 manifests are anchored "
    "at release tdsc-submission-v10 (commit b21ec9cb5b); this Future Internet package is compiled "
    "from those verified artifacts without altering underlying experimental measurements.\n"
)
(FINAL_DIR / "Cover_Letter_FutureInternet.txt").write_text(cover_txt, encoding="utf-8", newline="\n")

# 4. Package LaTeX source ZIP for MDPI Susy upload
zip_path = FINAL_DIR / "CAPQ-Pareto-Source-FutureInternet-MDPI.zip"
with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
    for fn in ("main_mdpi.tex", "supplement_mdpi.tex", "references.bib"):
        p = MS_DIR / fn
        if p.is_file():
            zf.write(p, arcname=fn)
    defs_dir = MS_DIR / "Definitions"
    if defs_dir.is_dir():
        for p in sorted(defs_dir.rglob("*")):
            if p.is_file():
                zf.write(p, arcname=p.relative_to(MS_DIR).as_posix())
    for sub in ("figures", "tables_mdpi"):
        sd = MS_DIR / sub
        if sd.is_dir():
            for p in sorted(sd.rglob("*")):
                if p.is_file() and p.suffix.lower() in (".pdf", ".png", ".jpg", ".tex"):
                    zf.write(p, arcname=p.relative_to(MS_DIR).as_posix())
print(f"[GATE 3 ZIP] {zip_path.name} ({zip_path.stat().st_size:,d} bytes)")

# 5. Render 300-DPI PNG previews via WSL pdftoppm for visual inspection
sh_prev = FINAL_DIR / "render_previews.sh"
sh_prev.write_text(
    "#!/usr/bin/env bash\nset -e\n"
    "IN=/mnt/d/Research/CAPQ-Pareto-FutureInternet/09_submission_bundle_future_internet/FINAL_FUTURE_INTERNET_SUBMISSION\n"
    "OUT=$IN/png_previews_300dpi\nrm -rf \"$OUT\" && mkdir -p \"$OUT\"\n"
    "if command -v pdftoppm >/dev/null 2>&1; then\n"
    "  pdftoppm -png -r 300 -f 1 -l 2 \"$IN/CAPQ-Pareto-Main-FutureInternet-MDPI.pdf\" \"$OUT/main_p\"\n"
    "  pdftoppm -png -r 300 -f 1 -l 1 \"$IN/CAPQ-Pareto-Supplement-FutureInternet-MDPI.pdf\" \"$OUT/supp_p\"\n"
    "  echo \"PNG_OK count=$(ls -1 \"$OUT\"/*.png | wc -l)\"\n"
    "else\n"
    "  echo \"PNG_SKIP pdftoppm not installed\"\n"
    "fi\n",
    encoding="utf-8",
    newline="\n",
)
wsl_sh = subprocess.check_output(["wsl", "-u", "root", "-e", "wslpath", "-u", str(sh_prev)], text=True).strip()
print(subprocess.check_output(["wsl", "-u", "root", "-e", "bash", wsl_sh], text=True).strip())
print("[STEP 5 & 6 COMPLETE] Ready in:", FINAL_DIR)