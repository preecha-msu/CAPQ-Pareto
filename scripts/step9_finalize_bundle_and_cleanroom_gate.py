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

for d in [V8_FOUND, V8_BUNDLE, V8_REX_FLAT]:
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
    if clean_name.startswith("v8_"):
        v8_f = V8_LOGS / clean_name
        assert v8_f.is_file() and sha256_file(v8_f) == expected_sha, f"V8 log mismatch: {clean_name}"
        continue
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
assert len(zipped_pdfs) == len(unique_fig_pdfs) and rex_zip.stat().st_size > 200000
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

# 4. [C2/C3] Write Comprehensive, Up-to-Date IEEE TDSC V8 `README.md` With Embedded Clean 3-Box Fig. 1 & 14-Artifact Manifest
v8_raw_dir = V8_ROOT / "06_experiments_results" / "v8_tdsc_raw_logs"
v8_artifact_specs = [
    ("v8_tdsc_canary_threshold_adaptive_curve.csv", "N=200/Topology Stratified Spot-Check + N=80/pt FP32 vs. INT8 Step + 50/50 Galois Spill"),
    ("v8_tdsc_stratified_binomial_ci_gof.csv", "95% Wilson CIs & Exact Two-Sided Binomial Goodness-of-Fit p-Values (min p = 0.0749 > 0.05)"),
    ("v8_tdsc_symmetric_6attack_baselines.csv", "Symmetric 6-Attack Suite Across B0 (CAPQ k=6), B1 (Top-32 Fetch) & B2 (2x Slot Duplication)"),
    ("v8_tdsc_top10_hijack_vs_stealth.csv", "Empirical Top-10 Ranking Hijack vs. Stealth Audit in C++ OpenFHE (N=100 Encrypted Queries/Row)"),
    ("v8_tdsc_oblivious_6mib_epoch_refresh.csv", "Oblivious 6.00 MiB Full-Corpus Bootstrap/Refresh Stream (0.00-bit Anchor Leakage, +0.48% @ Q_E=10k)"),
    ("v8_tdsc_spotcheck_baselines_and_multiquery.csv", "Baseline Compute/Bandwidth Overhead & Client Spot-Check Verification Timing"),
    ("v8_tdsc_multiquery_and_oracle_audit.csv", "OpenFHE Multi-Query Random-Q, Fixed-Victim Multi-Epoch Refresh (E=1..10) & 128-Probe Oracle Sweep"),
    ("v8_tdsc_client_fp32_anchor_cache_288kib.bin", "295,488-Byte (288.56 KiB) Persistent Client FP32 Tuple Anchor Bootstrap Cache (96 x 6 x 513 B)"),
    ("v8_tdsc_blind_client_spec_traces.bin", "370 Decrypted OpenFHE + 8 Zero-Slack Blind-Client Verifier Traces (370/370 = 100.00% Spec Parity)"),
    ("v8_tdsc_canary_integrity_audit.csv", "1,400 Global Galois-Rotation, Scale-Mismatch & Wire-Tamper Fault Trials (132,103 B 1-CT)"),
    ("v8_tdsc_laa_leakage_tradeoff.csv", "30-Cell Kerckhoffs Policy-Aware Multi-Probe LAA Sweep (450 Direct C++ OpenFHE 1-CT Evaluations)"),
    ("v8_tdsc_openfhe_1ct_dummy_slot_overhead.csv", "Direct Ring-8192 RNS-CKKS 1-CT Slot-Packing Scaling Across M in [128, 3072] (129.01 KiB Invariant)"),
    ("v8_tdsc_unified_dependability_f1_f4.csv", "Native-C Multi-Region Socket Fault-Recovery Matrix (F1 Dual-Epoch PQC, F2 Probe-Scaled, F3--F4)"),
    ("v8_tdsc_f3_dual_bloom_steadystate_audit.csv", "16-KiB (2 x 64-Kb) Steady-State Dual-Bloom 0-RTT Replay Guard (10,000 Replays, 8.7 ns Core)"),
]

artifact_md_rows = [
    f"| `{fn}` | {desc} | `{sha256_file(v8_raw_dir / fn)}` |"
    for fn, desc in v8_artifact_specs
]

readme_lines = [
    "# CAPQ-Pareto ? IEEE Transactions on Dependable and Secure Computing (TDSC) Replication Package (`v8-tdsc`)",
    "",
    "**Manuscript Title:** *CAPQ-Pareto: Dependable Post-Quantum Session Pooling, Spot-Checked Single-Ciphertext Retrieval, and Fail-Closed WAN Failover Across Cloud-Edge Vector-SQL Streams*",
    "",
    "**Author:** Preecha Noiumkar (Member, IEEE), Faculty of Informatics, Mahasarakham University (`preecha.n@msu.ac.th`, ORCID: `0009-0000-5964-4896`)",
    "",
    "---",
    "",
    "## 1. Cross-Layer Architecture & Key Empirical Results",
    "",
    "### Fig. 1 ? Cross-Layer System Architecture and Dual Cloud Threat Boundary",
    "![CAPQ-Pareto Clean 3-Box Architecture](09_submission_bundle_ieee_tdsc_v8/CAPQ-Pareto-Fig1-Architecture-Preview-V8.png)",
    "",
    "CAPQ-Pareto separates two cloud adversary models across a unified post-quantum WAN and homomorphic vector-SQL stack:",
    "- **Passive Honest-but-Curious Observer ($\\mathcal{A}_{\\mathrm{passive}}$):** Observes ciphertexts and coarse bucket access patterns (`IND-CPA^D` client secret-key isolation with $\\log_2 QP = 140 \\le 218$ bits; Kerckhoffs policy-aware multi-probe LAA reduced from **58.0% -> 8.8%** on `SIFT1M` and **31.2% -> 8.0%** on `BGE-M3` via `+4` water-filling dummy buckets at decrypted CKKS `Recall@10 = 0.9912--0.9933`).",
    "- **Faulty or Compromised Pre-AEAD Evaluation Worker ($\\mathcal{A}_{\\mathrm{tamper}}$):** Injects Galois rotation/scale faults or additive slot perturbations prior to transport AEAD sealing. Using an **oblivious `6.00 MiB` full-corpus epoch stream** (`0.00-bit` anchor-index leakage; `+629.15 B/query` = `+0.48%` amortized at $Q_E=10,000$), the client retains `k = 6` `FP32` tuple anchors/cluster (`288.56 KiB` RAM, `+0 B` per-query wire growth) plus `8` zero-slack slots `{3072 + 128z}`, catching **100%** of global rotation/step faults (`|delta| >= tau_FP32 + eps_max = 0.0069`) and **97.5%--98.5%** of `64`-slot multi-bucket/single-bucket corruptions (`N = 200` OpenFHE trials/topology, exact binomial GoF `min p = 0.0749 > 0.05`).",
    "- **Dependable Hybrid PQC Transport (`F1--F3`):** Dual-epoch `X25519 + ML-KEM-768` / `ML-DSA-65` session pools cut `225 ms` intercontinental rotation MTTR from **451.35 ms -> 0.05 ms** (`P95: 677.1 -> 227.4 ms`), probe-scaled failover (`tau_probe = max(2.2 RTT, 40 ms)`) eliminates **100%** intercontinental false trips, and a `16-KiB` (`2 x 64-Kb`) dual-Bloom strike register blocks **10,000 / 10,000** `0-RTT` replays in **8.7 ns** (`0.181 us` full-frame; `0.104%` steady-state FP vs. `0.1059%` exact theory).",
    "",
    "### Fig. 5 ? Stratified `FP32` Spot-Check (`N = 200`/Bar, 95% Wilson CIs), Policy-Aware LAA & WAN Failover",
    "![CAPQ-Pareto Security and Dependability](09_submission_bundle_ieee_tdsc_v8/CAPQ-Pareto-Fig9-Security-Dependability-V8.png)",
    "",
    "---",
    "",
    "## 2. Final Submission Deliverables (`09_submission_bundle_ieee_tdsc_v8/`)",
    "",
    "| Deliverable File | Description & Verified Specification |",
    "| :--- | :--- |",
    "| `CAPQ-Pareto-Main-IEEE-TDSC-V8.pdf` | Main *IEEE TDSC* Regular Paper (**10 pages**, `0.00pt` overfull, `184`-word abstract, clean 3-box `Fig. 1`, symmetric 6-attack `Table 6`, `0` BibTeX warnings) |",
    "| `CAPQ-Pareto-Supplement-IEEE-TDSC-V8.pdf` | Electronic Supplementary Material (**12 pages**, `0.00pt` overfull, `S1..S11` numbering, Proposition 1--3 proofs, `N=200` binomial GoF, Top-10 hijack `Table S4`, `Table S9` WAN reconciliation & 64-hex SHA-256 manifest) |",
    "| `CAPQ-Pareto-Cover-Letter-IEEE-TDSC-V8.pdf` | Submission Cover Letter (**1 page**, `0.00pt` overfull) |",
    "| `CAPQ-Pareto-ReX-Flat-IEEE-TDSC-V8.zip` | Flattened root-level LaTeX archive (`5/5` vector PDFs) verified in clean-room `pdflatex + bibtex` for IEEE ReX portal upload |",
    "| `CAPQ-Pareto-Overleaf-IEEE-TDSC-V8.zip` | Structured Overleaf project archive compiling both `main.tex` and `supplement.tex` cleanly |",
    "| `SHA256SUMS_V8_TDSC.txt` | Complete 64-character SHA-256 manifest verified 100% by `scripts/reproduce_and_verify_v8_tdsc.py` |",
    "",
    "---",
    "",
    "## 3. In-Repo Raw C/C++ Experimental Artifacts (`06_experiments_results/v8_tdsc_raw_logs/`)",
    "",
    "All **14** primary security/dependability artifacts below (plus **40** foundation multi-region WAN, PostgreSQL 18.6 HNSW, RAPL, bandit, and factorial logs in `06_experiments_results/foundation_raw_logs/`) are generated from real C/C++ execution (`OpenFHE v1.2.3`, `OpenSSL 3.5.5 + liboqs`, `PostgreSQL 18.6 + pgvector 0.8.2`):",
    "",
    "| Raw CSV / Binary Artifact | Experimental Scope | Full 64-Hex SHA-256 Digest |",
    "| :--- | :--- | :--- |",
    *artifact_md_rows,
    "",
    "---",
    "",
    "## 4. Software/Hardware Environment & Single-Command Verification",
    "",
    "- **CPU & OS:** Intel Core Ultra 9 185H (`x86_64` AVX2/AES-NI, WSL2 Ubuntu) & GCP Multi-Region (`n4-standard-4` / `t2a-standard-4` ARM64 in `asia-southeast3-a`, `asia-southeast1-b`, `us-central1-a`)",
    "- **Crypto & DB Stack:** C++17 `OpenFHE v1.2.3` (`RNS-CKKS`, `N = 8192`, `FIXEDAUTO (56, 42)`, `132,103 B = 129.01 KiB` 1-CT), `OpenSSL 3.5.5 + liboqs`, `PostgreSQL 18.6 + pgvector 0.8.2`",
    "- **Toolchain:** `GCC/G++ 13.3` (`-O3 -march=native -fopenmp`), `Python 3.11+` (`numpy`, `matplotlib`), TeX Live (`pdflatex`, `bibtex`)",
    "",
    "```bash",
    "# 1. Run standalone spec-only blind-client verifier (370/370 = 100.00% parity) + 100% SHA-256 & PDF/ZIP audit:",
    "python scripts/reproduce_and_verify_v8_tdsc.py",
    "",
    "# 2. Rebuild manuscript PDFs from raw CSVs and repackage clean-room IEEE ReX / Overleaf bundles:",
    "python scripts/step8_single_source_focused_tdsc_build.py",
    "python scripts/step9_finalize_bundle_and_cleanroom_gate.py",
    "```",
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
    + sorted(V8_LOGS.glob("*.bin"))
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


# 6. Write & Run Standalone Upload-Bundle Verifier `scripts/reproduce_and_verify_v8_tdsc.py`
ver_res = subprocess.run(["python", str(V8_ROOT / "scripts" / "reproduce_and_verify_v8_tdsc.py")], capture_output=True, text=True)
if ver_res.returncode != 0:
    print("[VERIFIER STDERR]\n" + ver_res.stderr)
    raise RuntimeError("reproduce_and_verify_v8_tdsc.py failed")
print("[STEP 9.4 UPLOAD-BUNDLE GATE] " + ver_res.stdout.strip())

for rec in locked_records:
    p = RESEARCH_DIR / rec["filename"]
    assert p.exists() and sha256_file(p) == rec["sha256"], f"ZERO-TOUCH VIOLATION: {rec['filename']}"

print("-" * 96)
print("[STEP 9 (A3, C2, C3) COMPLETE] 100% Upload Bundle Synced, Verified & Ready for Git Push!")
print("-" * 96)
