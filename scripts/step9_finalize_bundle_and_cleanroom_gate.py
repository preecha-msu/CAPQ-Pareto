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
V8_ROOT = RESEARCH_DIR / "CAPQ-Pareto-V8-TDSC"
V8_LOGS = V8_ROOT / "06_experiments_results" / "v8_tdsc_raw_logs"
V8_FOUND = V8_ROOT / "06_experiments_results" / "foundation_raw_logs"
V8_MS = V8_ROOT / "08_manuscript_ieee_tdsc_v8"
V8_BUNDLE = V8_ROOT / "09_submission_bundle_ieee_tdsc_v8"
V8_REX_FLAT = V8_BUNDLE / "ieee_rex_flat_upload"
V8_ZENODO = V8_ROOT / "10_zenodo_v8_deposit_ready"

for d in [V8_FOUND, V8_BUNDLE, V8_REX_FLAT, V8_ZENODO]:
    d.mkdir(parents=True, exist_ok=True)


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


# 0. Verify Zero-Touch Lock on all 36 V1--V7 prior deliverables
locked_records = json.loads((V8_LOGS / "v8_zero_touch_prior_versions_lock.json").read_text(encoding="utf-8"))
for rec in locked_records:
    p = RESEARCH_DIR / rec["filename"]
    assert p.exists() and sha256_file(p) == rec["sha256"], f"ZERO-TOUCH VIOLATION: {rec['filename']}"
print(f"[STEP 9.0 ZERO-TOUCH VERIFIED] {len(locked_records)}/36 prior deliverables untouched.")

# 1. [C2] Copy ALL Foundation Raw CSV/JSON Logs Referenced in `supplement.tex` Into Repo & Verify Exact 64-Hex SHA-256
supp_tex_txt = (V8_MS / "supplement.tex").read_text(encoding="utf-8")
prov_pairs = re.findall(
    r"\\texttt\{([A-Za-z0-9_\\.\-]+\.(?:csv|json))\}[^&\n]*&[^&\n]*&\s*\\texttt\{([0-9a-f]{64})\}",
    supp_tex_txt,
)
assert len(prov_pairs) >= 38, f"Expected >=38 foundation provenance entries in supplement.tex, found {len(prov_pairs)}"

v6_candidates = [p for p in (V6_REPO / "06_experiments_results").rglob("*") if p.is_file()]
copied_foundation = 0
for raw_name, expected_sha in prov_pairs:
    clean_name = raw_name.replace(r"\_", "_")
    matches = [p for p in v6_candidates if p.name == clean_name and sha256_file(p) == expected_sha]
    assert matches, f"Could not locate foundation artifact {clean_name} with SHA-256 {expected_sha}"
    dst_f = V8_FOUND / clean_name
    shutil.copy2(matches[0], dst_f)
    assert sha256_file(dst_f) == expected_sha
    copied_foundation += 1
print(f"[STEP 9.1 IN-REPO PROVENANCE COMPLETE] {copied_foundation}/{len(prov_pairs)} foundation V2/V5/V6 raw logs copied & SHA-256 matched 100%!")

# 2. [A3] Build Bug-Free `CAPQ-Pareto-ReX-Flat-IEEE-TDSC-V8.zip` (Preserving ALL Vector Figure PDFs!)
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
unique_fig_pdfs = []
for fr in fig_refs:
    src_fig = V8_MS / (fr if fr.lower().endswith(".pdf") else fr + ".pdf")
    assert src_fig.is_file(), f"Missing main figure PDF: {src_fig}"
    shutil.copy2(src_fig, V8_REX_FLAT / src_fig.name)
    if src_fig.name not in unique_fig_pdfs:
        unique_fig_pdfs.append(src_fig.name)

flat_main = re.sub(r"(\\includegraphics(?:\[[^\]]*\])?\{)figures/([^}]+\})", r"\1\2", flat_main)
(V8_REX_FLAT / "main.tex").write_text(flat_main, encoding="utf-8", newline="\n")
for fn in ["references.bib", "IEEEtran.cls", "IEEEtran.bst"]:
    assert (V8_MS / fn).is_file(), f"Missing {fn}"
    shutil.copy2(V8_MS / fn, V8_REX_FLAT / fn)

# Delete ONLY main.<ext> build files (NEVER delete figure *.pdf files!)
for ext in ["aux", "bbl", "blg", "log", "out", "pdf"]:
    (V8_REX_FLAT / f"main.{ext}").unlink(missing_ok=True)

rex_zip = V8_BUNDLE / "CAPQ-Pareto-ReX-Flat-IEEE-TDSC-V8.zip"
with zipfile.ZipFile(rex_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
    for fp in sorted(V8_REX_FLAT.glob("*")):
        if fp.is_file():
            zf.write(fp, arcname=fp.name)

# Clean-room test: unpack `CAPQ-Pareto-ReX-Flat-IEEE-TDSC-V8.zip` in `/tmp/v8_rex_cleanroom` and compile from scratch
s_zip = str(rex_zip.resolve()).replace("\\", "/")
w_zip = f"/mnt/{s_zip[0].lower()}{s_zip[2:]}"
cleanroom_cmd = (
    'set -e; rm -rf /tmp/v8_rex_cleanroom && mkdir -p /tmp/v8_rex_cleanroom; '
    f'python3 -c "import zipfile; zipfile.ZipFile(\'{w_zip}\').extractall(\'/tmp/v8_rex_cleanroom\')"; '
    'cd /tmp/v8_rex_cleanroom; '
    'pdflatex -interaction=nonstopmode -halt-on-error main.tex >/dev/null; '
    'bibtex main >/dev/null; '
    'pdflatex -interaction=nonstopmode -halt-on-error main.tex >/dev/null; '
    'pdflatex -interaction=nonstopmode -halt-on-error main.tex >/dev/null; '
    'grep "Output written on main.pdf" main.log'
)
cr_proc = subprocess.run(
    ["wsl", "-u", "root", "-e", "bash", "-lc", cleanroom_cmd],
    capture_output=True, text=True, encoding="latin-1", check=True,
)
with zipfile.ZipFile(rex_zip, "r") as zf:
    zipped_pdfs = sorted([n for n in zf.namelist() if n.lower().endswith(".pdf")])
assert len(zipped_pdfs) == len(unique_fig_pdfs) and rex_zip.stat().st_size > 250000
print(f"[STEP 9.2 CLEAN-ROOM REX-FLAT VERIFIED] {rex_zip.name} = {rex_zip.stat().st_size:,d} B ({len(zipped_pdfs)}/{len(unique_fig_pdfs)} vector PDFs) -> {cr_proc.stdout.strip()}")

# 3. [A3] Overwrite ALL Final Upload PDFs & Modular Overleaf ZIP in `09_submission_bundle_ieee_tdsc_v8`
bundle_main = V8_BUNDLE / "CAPQ-Pareto-Main-IEEE-TDSC-V8.pdf"
bundle_supp = V8_BUNDLE / "CAPQ-Pareto-Supplement-IEEE-TDSC-V8.pdf"
bundle_cover = V8_BUNDLE / "CAPQ-Pareto-Cover-Letter-IEEE-TDSC-V8.pdf"
bundle_fig1 = V8_BUNDLE / "CAPQ-Pareto-Fig1-Architecture-Preview-V8.png"
bundle_fig9 = V8_BUNDLE / "CAPQ-Pareto-Fig9-Security-Dependability-V8.png"
bundle_zip = V8_BUNDLE / "CAPQ-Pareto-Overleaf-IEEE-TDSC-V8.zip"

shutil.copy2(V8_MS / "main.pdf", bundle_main)
shutil.copy2(V8_MS / "supplement.pdf", bundle_supp)
shutil.copy2(V8_MS / "cover_letter_tdsc.pdf", bundle_cover)

assert sha256_file(bundle_main) == sha256_file(V8_MS / "main.pdf")
assert sha256_file(bundle_supp) == sha256_file(V8_MS / "supplement.pdf")
assert sha256_file(bundle_cover) == sha256_file(V8_MS / "cover_letter_tdsc.pdf")

inc_main_figs = re.findall(r"\\includegraphics(?:\[[^\]]*\])?\{([^}]+)\}", (V8_MS / "main.tex").read_text(encoding="utf-8"))
inc_main_tabs = re.findall(r"\\input\{([^}]+)\}", (V8_MS / "main.tex").read_text(encoding="utf-8"))
inc_supp_figs = re.findall(r"\\includegraphics(?:\[[^\]]*\])?\{([^}]+)\}", (V8_MS / "supplement.tex").read_text(encoding="utf-8"))
inc_supp_tabs = re.findall(r"\\input\{([^}]+)\}", (V8_MS / "supplement.tex").read_text(encoding="utf-8"))

with zipfile.ZipFile(bundle_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
    for fn in ["main.tex", "supplement.tex", "cover_letter_tdsc.tex", "references.bib", "IEEEtran.cls", "IEEEtran.bst"]:
        zf.write(V8_MS / fn, arcname=fn)
    for tr in sorted(set(inc_main_tabs + inc_supp_tabs)):
        t_rel = tr if tr.endswith(".tex") else tr + ".tex"
        zf.write(V8_MS / t_rel, arcname=t_rel)
    for fr in sorted(set(inc_main_figs + inc_supp_figs)):
        f_rel = fr if fr.lower().endswith(".pdf") else fr + ".pdf"
        zf.write(V8_MS / f_rel, arcname=f_rel)

s_oz = str(bundle_zip.resolve()).replace("\\", "/")
w_oz = f"/mnt/{s_oz[0].lower()}{s_oz[2:]}"
ov_cmd = (
    'set -e; rm -rf /tmp/v8_overleaf_cleanroom && mkdir -p /tmp/v8_overleaf_cleanroom; '
    f'python3 -c "import zipfile; zipfile.ZipFile(\'{w_oz}\').extractall(\'/tmp/v8_overleaf_cleanroom\')"; '
    'cd /tmp/v8_overleaf_cleanroom; '
    'pdflatex -interaction=nonstopmode -halt-on-error main.tex >/dev/null && bibtex main >/dev/null && pdflatex -interaction=nonstopmode -halt-on-error main.tex >/dev/null; '
    'pdflatex -interaction=nonstopmode -halt-on-error supplement.tex >/dev/null && bibtex supplement >/dev/null && pdflatex -interaction=nonstopmode -halt-on-error supplement.tex >/dev/null'
)
subprocess.run(["wsl", "-u", "root", "-e", "bash", "-lc", ov_cmd], check=True)
print(f"[STEP 9.3 CLEAN-ROOM OVERLEAF ZIP VERIFIED] {bundle_zip.name} = {bundle_zip.stat().st_size:,d} B (Main & Supplement compiled cleanly!)")

# 4. [C2/C3] Write Clean `README.md` (Zero Unpublished DOI, Explicit Library Versions & Single-Command Rebuild)
readme_lines = [
    "# CAPQ-Pareto (IEEE TDSC Submission Branch v8-tdsc)",
    "",
    "**Title:** *CAPQ-Pareto: Dependable Post-Quantum Session Pooling, Verifiable Single-Ciphertext Retrieval, and Fail-Closed WAN Failover Across Cloud-Edge Vector-SQL Streams*",
    "",
    "## 1. Exact Software and Hardware Environment",
    "- **Host / WSL2 CPU:** Intel Core Ultra 9 185H (x86_64 AVX2/AES-NI) and Cloud ARM64 (t2a-standard-4, Ampere Altra)",
    "- **Homomorphic Encryption:** C++17 OpenFHE v1.2.3 (RNS-CKKS, N = 8192, FIXEDAUTO (56, 42), log2(QP) = 140.0, exact 1-CT response 132,103 B = 129.01 KiB)",
    "- **Post-Quantum and AEAD Cryptography:** OpenSSL 3.5.5 + liboqs (X25519+ML-KEM-768, ML-DSA-65, native-C EVP_aes_256_gcm)",
    "- **Database Engine:** PostgreSQL 18.6 + pgvector 0.8.2 (HNSW)",
    "- **Compiler and Typesetting:** GCC/G++ 13.3 (-O3 -march=native -fopenmp), Python 3.11+ (numpy, matplotlib), TeX Live pdflatex + bibtex",
    "",
    "## 2. Complete In-Repo Raw Experimental Telemetry",
    "- `06_experiments_results/v8_tdsc_raw_logs/`: All 7 IEEE TDSC C/C++ raw CSV logs (2,700 OpenFHE canary, near-threshold, and adaptive sparse-slot trials; 30-cell Kerckhoffs policy-aware LAA with 450 direct OpenFHE evaluations; 1-CT slot-scaling curve; steady-state 16-KiB dual-Bloom audit; and F1--F4 dependability matrix).",
    "- `06_experiments_results/foundation_raw_logs/`: All 40 foundation multi-region WAN, PG18.6 HNSW, RAPL, bandit, and factorial raw CSV/JSON artifacts matching the 64-hex SHA-256 provenance manifest in the Electronic Supplementary Material.",
    "",
    "## 3. Single-Source Build and Upload-Bundle Verification",
    "    python scripts/step8_single_source_focused_tdsc_build.py",
    "    python scripts/step9_finalize_bundle_and_cleanroom_gate.py",
    "    python scripts/reproduce_and_verify_v8_tdsc.py",
    "",
]
(V8_ROOT / "README.md").write_text("\n".join(readme_lines), encoding="utf-8", newline="\n")

old_dup_dir = V8_ROOT / "06_experiments_results" / "v6_foundation_logs"
if old_dup_dir.is_dir():
    shutil.rmtree(old_dup_dir)

# 5. Compute `SHA256SUMS_V8_TDSC.txt` STRICTLY LAST After Every Deliverable Is Written
manifest_targets = (
    [bundle_main, bundle_supp, bundle_cover, bundle_fig1, bundle_fig9, bundle_zip, rex_zip]
    + sorted(V8_LOGS.glob("*.csv"))
    + sorted((V8_ROOT / "03_crypto_pipelines" / "v8_tdsc_canary_ckks").glob("*.cpp"))
    + sorted((V8_ROOT / "04_testbed_infra" / "v8_tdsc_dependability_c").glob("*.c"))
    + sorted(V8_FOUND.glob("*"))
)
sha_lines = []
seen = set()
for p in manifest_targets:
    if p.is_file():
        rel = p.relative_to(V8_ROOT).as_posix()
        if rel not in seen:
            seen.add(rel)
            sha_lines.append(f"{sha256_file(p)}  {rel}")

sha_manifest = V8_BUNDLE / "SHA256SUMS_V8_TDSC.txt"
sha_manifest.write_text("\n".join(sha_lines) + "\n", encoding="utf-8", newline="\n")

for z_src in [bundle_main, bundle_supp, bundle_zip, rex_zip, sha_manifest, V8_ROOT / "README.md"]:
    if z_src.is_file():
        shutil.copy2(z_src, V8_ZENODO / z_src.name)

# 6. Write & Run Standalone Upload-Bundle Verifier `scripts/reproduce_and_verify_v8_tdsc.py`
verifier_py = '''from __future__ import annotations
import csv
import hashlib
import subprocess
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MS = ROOT / "08_manuscript_ieee_tdsc_v8"
BUNDLE = ROOT / "09_submission_bundle_ieee_tdsc_v8"
LOGS = ROOT / "06_experiments_results" / "v8_tdsc_raw_logs"


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    manifest = BUNDLE / "SHA256SUMS_V8_TDSC.txt"
    lines = [ln.strip() for ln in manifest.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(lines) >= 55, f"Expected >=55 manifest entries, found {len(lines)}"
    for ln in lines:
        expected_hash, rel_path = ln.split("  ", 1)
        target = ROOT / rel_path
        assert target.is_file(), f"MISSING FILE: {rel_path}"
        actual_hash = sha256_file(target)
        assert actual_hash == expected_hash, f"SHA-256 MISMATCH on {rel_path}: {actual_hash} != {expected_hash}"

    assert sha256_file(BUNDLE / "CAPQ-Pareto-Main-IEEE-TDSC-V8.pdf") == sha256_file(MS / "main.pdf")
    assert sha256_file(BUNDLE / "CAPQ-Pareto-Supplement-IEEE-TDSC-V8.pdf") == sha256_file(MS / "supplement.pdf")
    assert sha256_file(BUNDLE / "CAPQ-Pareto-Cover-Letter-IEEE-TDSC-V8.pdf") == sha256_file(MS / "cover_letter_tdsc.pdf")

    rex_zip = BUNDLE / "CAPQ-Pareto-ReX-Flat-IEEE-TDSC-V8.zip"
    with zipfile.ZipFile(rex_zip, "r") as zf:
        pdfs = [n for n in zf.namelist() if n.lower().endswith(".pdf")]
    assert len(pdfs) >= 7 and rex_zip.stat().st_size > 250000, f"ReX-Flat incomplete: {len(pdfs)} PDFs, {rex_zip.stat().st_size} B"

    laa = list(csv.DictReader((LOGS / "v8_tdsc_laa_leakage_tradeoff.csv").open(encoding="utf-8")))
    s_m0 = next(r for r in laa if r["corpus"] == "SIFT1M_128d" and float(r["zipf_skew_s"]) == 1.15 and "M0" in r["mitigation_mode"])
    s_m4 = next(r for r in laa if r["corpus"] == "SIFT1M_128d" and float(r["zipf_skew_s"]) == 1.15 and "M4" in r["mitigation_mode"])

    s_bpdf = str((BUNDLE / "CAPQ-Pareto-Main-IEEE-TDSC-V8.pdf").resolve()).replace("\\\\", "/")
    w_bpdf = f"/mnt/{s_bpdf[0].lower()}{s_bpdf[2:]}"
    b_txt = subprocess.run(
        ["wsl", "-e", "pdftotext", w_bpdf, "-"],
        capture_output=True, text=True, encoding="utf-8", errors="replace", check=True,
    ).stdout
    b_norm = " ".join(b_txt.replace("-\\n", "").split())

    for must_have in [
        "132,103",
        f"{float(s_m0['a2_freq_top10_hotspot_acc_pct']):.1f}%",
        f"{float(s_m4['a2_freq_top10_hotspot_acc_pct']):.1f}%",
        f"{float(s_m4['ckks_decrypted_recall_at_10']):.4f}",
        f"{float(s_m4['openfhe_1ct_e2e_ms']):.2f}",
        "0.2754",
    ]:
        assert must_have in b_norm, f"Uploaded Bundle Main PDF missing CSV truth '{must_have}'!"

    for must_ban in ["132,106", "0.2324", "24575614", "V5 compared", "Earlier versions billed", "exploratory V4"]:
        assert must_ban.lower() not in b_norm.lower(), f"Uploaded Bundle Main PDF contains banned token '{must_ban}'!"

    print(
        f"[ALL UPLOAD-BUNDLE & REPRODUCIBILITY GATES PASS] "
        f"{len(lines)}/{len(lines)} SHA-256 files verified (100.0%), "
        f"Bundle==Manuscript byte-for-byte, ReX-Flat={len(pdfs)} PDFs ({rex_zip.stat().st_size:,d} B)!"
    )


if __name__ == "__main__":
    main()
'''
(V8_ROOT / "scripts" / "reproduce_and_verify_v8_tdsc.py").write_text(verifier_py, encoding="utf-8", newline="\n")

ver_res = subprocess.run(["python", str(V8_ROOT / "scripts" / "reproduce_and_verify_v8_tdsc.py")], capture_output=True, text=True, check=True)
print("[STEP 9.4 UPLOAD-BUNDLE GATE] " + ver_res.stdout.strip())

for rec in locked_records:
    p = RESEARCH_DIR / rec["filename"]
    assert p.exists() and sha256_file(p) == rec["sha256"], f"ZERO-TOUCH VIOLATION: {rec['filename']}"

print("-" * 96)
print("[STEP 9 (A3, C2, C3) COMPLETE] 100% Upload Bundle Synced, Verified & Ready for Git Push!")
print("-" * 96)