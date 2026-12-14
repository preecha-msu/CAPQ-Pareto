from __future__ import annotations
import csv
import hashlib
import re
import subprocess
import sys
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
    rdm_t = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "CAPQ-Pareto-Fig1-Architecture-Preview-V8.png" in rdm_t and "v8_tdsc_symmetric_6attack_baselines.csv" in rdm_t, "Stale README.md!"
    assert not (ROOT / "10_zenodo_v8_deposit_ready").exists(), "Obsolete 10_zenodo directory still exists!"
    # 0. Run Independent Blind-Client Spec Verifier (18 FP32 anchors + 8 zero-slack slots = 26 checks)
    subprocess.run([sys.executable, str(ROOT / "scripts" / "independent_blind_client_spec_test.py")], check=True)

    # 1. Verify 100% of SHA256SUMS_V8_TDSC.txt entries (0 mismatches allowed)
    manifest = BUNDLE / "SHA256SUMS_V8_TDSC.txt"
    lines = [ln.strip() for ln in manifest.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(lines) >= 70, f"Expected >=70 manifest entries, found {len(lines)}"
    recorded_paths = set()
    for ln in lines:
        expected_hash, rel_path = ln.split("  ", 1)
        target = ROOT / rel_path
        assert target.is_file(), f"MISSING FILE: {rel_path}"
        actual_hash = sha256_file(target)
        assert actual_hash == expected_hash, f"SHA-256 MISMATCH on {rel_path}: {actual_hash} != {expected_hash}"
        recorded_paths.add(rel_path)

    for bf in BUNDLE.glob("*"):
        if bf.is_file() and bf.name != "SHA256SUMS_V8_TDSC.txt":
            assert bf.relative_to(ROOT).as_posix() in recorded_paths, f"Unlisted bundle file: {bf.name}"

    # Ensure all 14 V8 raw CSV/BIN logs are tracked in SHA256SUMS_V8_TDSC.txt
    for req_log in [
        "v8_tdsc_canary_threshold_adaptive_curve.csv",
        "v8_tdsc_stratified_binomial_ci_gof.csv",
        "v8_tdsc_symmetric_6attack_baselines.csv",
        "v8_tdsc_top10_hijack_vs_stealth.csv",
        "v8_tdsc_oblivious_6mib_epoch_refresh.csv",
        "v8_tdsc_spotcheck_baselines_and_multiquery.csv",
        "v8_tdsc_multiquery_and_oracle_audit.csv",
        "v8_tdsc_client_fp32_anchor_cache_288kib.bin",
        "v8_tdsc_blind_client_spec_traces.bin",
        "v8_tdsc_canary_integrity_audit.csv",
        "v8_tdsc_laa_leakage_tradeoff.csv",
        "v8_tdsc_openfhe_1ct_dummy_slot_overhead.csv",
        "v8_tdsc_unified_dependability_f1_f4.csv",
        "v8_tdsc_f3_dual_bloom_steadystate_audit.csv",
        "v8_tdsc_owner_signed_anchor_manifest.csv",
        "v8_tdsc_b3_hybrid_6attack_and_cost.csv",
        "v8_tdsc_delegated_crossover_benchmark.csv",
    ]:
        rel_l = f"06_experiments_results/v8_tdsc_raw_logs/{req_log}"
        assert rel_l in recorded_paths, f"Manifest missing V8 raw artifact: {rel_l}"

    # 2. Byte-for-byte parity between compiled 08_manuscript PDFs and uploaded 09_submission_bundle PDFs
    assert sha256_file(BUNDLE / "CAPQ-Pareto-Fig1-Architecture-Preview-V8.png") == sha256_file(MS / "figures" / "fig1_architecture.png"), "Fig1 PNG mismatch!"
    assert sha256_file(MS / "figures" / "fig1_architecture.pdf") == sha256_file(BUNDLE / "ieee_rex_flat_upload" / "fig1_architecture.pdf"), "Fig1 PDF mismatch!"
    assert sha256_file(BUNDLE / "CAPQ-Pareto-Main-IEEE-TDSC-V8.pdf") == sha256_file(MS / "main.pdf")
    assert sha256_file(BUNDLE / "CAPQ-Pareto-Supplement-IEEE-TDSC-V8.pdf") == sha256_file(MS / "supplement.pdf")
    assert sha256_file(BUNDLE / "CAPQ-Pareto-Cover-Letter-IEEE-TDSC-V8.pdf") == sha256_file(MS / "cover_letter_tdsc.pdf")

    # 3. Dynamic 100% Figure & Table Reference Verification Inside Both Upload ZIPs
    inc_fig_re = re.compile(r"\\includegraphics(?:\[[^\]]*\])?\{([^}]+)\}")
    inc_tab_re = re.compile(r"\\input\{([^}]+)\}")

    rex_zip = BUNDLE / "CAPQ-Pareto-ReX-Flat-IEEE-TDSC-V8.zip"
    with zipfile.ZipFile(rex_zip, "r") as zf:
        names = set(zf.namelist())
        rex_tex_bytes = zf.read("main.tex")
        assert b"\r" not in rex_tex_bytes, "Lone CR byte found inside ReX-Flat main.tex!"
        rex_tex = rex_tex_bytes.decode("utf-8")
        assert [n for n in names if n.endswith(".tex")] == ["main.tex"], "ReX ZIP must have exactly ONE .tex file!"
        assert not [n for n in names if n.endswith(".bib") or n.endswith(".bst")], "ReX single-file ZIP must NOT depend on .bib/.bst!"
        assert "\\input{" not in rex_tex and "\\bibliography{" not in rex_tex and "\\begin{thebibliography}" in rex_tex, "main.tex is not self-contained!"
        single_bundle_tex = (BUNDLE / "CAPQ-Pareto-Main-SingleFile-IEEE-TDSC-V8.tex").read_bytes()
        assert single_bundle_tex == rex_tex_bytes, "Standalone SingleFile .tex must match ReX main.tex byte-for-byte!"
        req_figs = {f if f.lower().endswith(".pdf") else f + ".pdf" for f in inc_fig_re.findall(rex_tex)}
        assert not (req_figs - names), f"ReX-Flat ZIP missing figures: {sorted(req_figs - names)}"
        pdfs = sorted(n for n in names if n.lower().endswith(".pdf"))
    assert len(pdfs) == len(req_figs) and rex_zip.stat().st_size > 90000

    ov_zip = BUNDLE / "CAPQ-Pareto-Overleaf-IEEE-TDSC-V8.zip"
    with zipfile.ZipFile(ov_zip, "r") as zf:
        ov_names = set(zf.namelist())
        for t_fn in ("main.tex", "supplement.tex"):
            tx = zf.read(t_fn).decode("utf-8")
            for f in inc_fig_re.findall(tx):
                fn = f if f.lower().endswith(".pdf") else f + ".pdf"
                assert fn in ov_names, f"Overleaf ZIP missing figure {fn} from {t_fn}"
            for tb in inc_tab_re.findall(tx):
                tbn = tb if tb.endswith(".tex") else tb + ".tex"
                assert tbn in ov_names, f"Overleaf ZIP missing table {tbn} from {t_fn}"

    # 4. Cross-check uploaded Bundle PDFs directly against CSV ground truth & All Reviewer Rules
    laa = list(csv.DictReader((LOGS / "v8_tdsc_laa_leakage_tradeoff.csv").open(encoding="utf-8")))
    s_m0 = next(r for r in laa if r["corpus"] == "SIFT1M_128d" and float(r["zipf_skew_s"]) == 1.15 and "M0" in r["mitigation_mode"])
    s_m4 = next(r for r in laa if r["corpus"] == "SIFT1M_128d" and float(r["zipf_skew_s"]) == 1.15 and "M4" in r["mitigation_mode"])
    st_map = {r["attack_topology"]: r for r in csv.DictReader((LOGS / "v8_tdsc_stratified_binomial_ci_gof.csv").open(encoding="utf-8"))}

    def read_pdf(p: Path) -> tuple[str, str]:
        s_p = p.resolve().as_posix()
        w_p = f"/mnt/{s_p[0].lower()}{s_p[2:]}"
        raw = subprocess.run(
            ["wsl", "-e", "pdftotext", w_p, "-"],
            capture_output=True, text=True, encoding="utf-8", errors="replace", check=True,
        ).stdout
        t = re.sub(r"(\d)-\n", r"\1-", raw)
        t = re.sub(r"([a-zA-Z])-\n([a-z])", r"\1\2", t)
        t = t.replace("-\n", "-")
        t = re.sub(r"(\d),\s+(\d{3})", r"\1,\2", t)
        t = re.sub(r"(\d)\s+%", r"\1%", t)
        return raw, re.sub(r"\s+", " ", t)

    raw_m, b_main = read_pdf(BUNDLE / "CAPQ-Pareto-Main-IEEE-TDSC-V8.pdf")
    raw_s, b_supp = read_pdf(BUNDLE / "CAPQ-Pareto-Supplement-IEEE-TDSC-V8.pdf")
    raw_c, b_cov = read_pdf(BUNDLE / "CAPQ-Pareto-Cover-Letter-IEEE-TDSC-V8.pdf")
    b_all_alnum = "".join(ch for ch in (b_main + b_supp + b_cov).lower() if ch.isalnum())

    assert re.search(r"\(\s*\)", raw_m + raw_s + raw_c) is None, "Found empty parentheses () in uploaded PDFs!"
    assert re.search(r"\bMaterial[a-z]\b", b_main + " " + b_supp + " " + b_cov) is None, "Found glued Material[a-z] typo!"
    assert re.search(r"(?:^|[\.\!\?]\s+)the Electronic", b_main + " " + b_supp) is None, "Found lowercase sentence start 'the Electronic'!"

    for must_have in [
        "Spot-Checked Single-Ciphertext Retrieval",
        "CAPQ-Pareto Cross-Layer Architecture and Dual Cloud Threat Boundary",
        "Supplementary Table S9",
        "6.00 MiB",
        "629.15",
        "288.56 KiB",
        "293.50 KiB",
        "CAPQ-Hybrid",
        "3.81 GiB",
        "1.97",
        "7-attack",
        "93.0%",
        f"{float(st_map['SingleBucket_64_0_0']['empirical_pct']):.1f}%",
        f"{float(st_map['Spread_22_21_21']['empirical_pct']):.1f}%",
        "370/370",
        "50/50",
        "132,103",
        f"{float(s_m0['a2_freq_top10_hotspot_acc_pct']):.1f}%",
        f"{float(s_m4['a2_freq_top10_hotspot_acc_pct']):.1f}%",
        f"{float(s_m4['ckks_decrypted_recall_at_10']):.4f}",
        "8.7 ns",
        "0.2754",
    ]:
        assert (must_have in b_main or must_have.lower() in b_main.lower()), f"Uploaded Bundle Main PDF missing verified token '{must_have}'!"

    for must_ban_alnum in [
        "eftab",
        "efsec",
        "effig",
        "zenodo",
        "zeroestimation",
        "verifiablesingleciphertext",
        "3analyticallaws",
        "0012ms",
        "supplementsupplement",
        "132106",
        "02324",
        "24575614",
        "v5compared",
        "earlierversionsbilled",
        "exploratoryv4",
    ]:
        assert must_ban_alnum not in b_all_alnum, f"Uploaded Bundle PDFs contain banned token '{must_ban_alnum}'!"

    print(
        f"[ALL UPLOAD-BUNDLE & FINAL REVIEWER GATES PASS] "
        f"{len(lines)}/{len(lines)} SHA-256 files verified (100.0%), "
        f"Bundle==Manuscript byte-for-byte, Clean 3-Box Fig1, Supplementary Table S9, Zero Zenodo/Zero-Estimation, "
        f"Blind-Client=370/370, ReX-Flat={len(pdfs)}/{len(req_figs)} PDFs ({rex_zip.stat().st_size:,d} B), Overleaf={ov_zip.stat().st_size:,d} B!"
    )


if __name__ == "__main__":
    main()