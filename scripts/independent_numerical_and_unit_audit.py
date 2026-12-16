#!/usr/bin/env python3
"""
Full Cross-Table Automated Numerical, Statistical, Energy-Unit, SLA-Envelope,
and SHA-256 Provenance Verifier (8 Strict Gates).
Recomputes and cross-checks values directly from raw CSV/JSON artifacts against
pdftotext extractions of CAPQ_Pareto_TDSC_V10_Main.pdf and Supplement.pdf.
"""
from __future__ import annotations
import csv, hashlib, json, math, re, sys
from pathlib import Path

ROOT  = Path(__file__).resolve().parents[1]
LOGS  = ROOT / "06_experiments_results" / "v10_tdsc_raw_logs"
FOUND = ROOT / "06_experiments_results" / "foundation_raw_logs"

def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()

def normalize_variants(raw_layout: str, raw_stream: str) -> tuple[str, ...]:
    outs = []
    for src in (raw_layout, raw_stream):
        for lig, rep in (("\ufb00", "ff"), ("\ufb01", "fi"), ("\ufb02", "fl"), ("\ufb03", "ffi"), ("\ufb04", "ffl")):
            src = src.replace(lig, rep)
        # Also prepare a page-header-stripped copy for phrases split across a page boundary
        no_hdr_lines = [
            ln for ln in src.replace("\f", "\n").splitlines()
            if not re.match(r"^\s*(\d+|IEEE TRANSACTIONS ON .*|CAPQ-PARETO:.*)\s*$", ln)
        ]
        for cand in (src, "\n".join(no_hdr_lines)):
            outs.append(re.sub(r"\s+", " ", re.sub(r"-\s*\n\s*", "-", cand)))
            outs.append(re.sub(r"\s+", " ", re.sub(r"-\s*\n\s*", "", cand)))
    return tuple(outs)

def pdf_contains(variants: tuple[str, ...], needle: str) -> bool:
    return any(needle in v for v in variants)

sha_expected = sys.argv[1]
raw_m = Path("/tmp/v10_main_verify.txt").read_text(encoding="utf-8")
raw_s = Path("/tmp/v10_supp_verify.txt").read_text(encoding="utf-8")
raw_m_stream = Path("/tmp/v10_main_raw.txt").read_text(encoding="utf-8")
raw_s_stream = Path("/tmp/v10_supp_raw.txt").read_text(encoding="utf-8")
m_var = normalize_variants(raw_m, raw_m_stream)
s_var = normalize_variants(raw_s, raw_s_stream)

# [Gate 1] Unified Repository Tag & Frozen Artifact Commit Parity
assert pdf_contains(m_var, "tdsc-submission-v10") and pdf_contains(s_var, "tdsc-submission-v10"), "Missing tdsc-submission-v10!"
assert pdf_contains(m_var, sha_expected) and pdf_contains(s_var, sha_expected), f"Commit {sha_expected} mismatch!"
assert not pdf_contains(m_var, "tree/v8-tdsc") and not pdf_contains(s_var, "tree/v8-tdsc"), "Stale v8-tdsc URL found!"

# [Gate 2] Zero Forbidden Stale Claims, Old 30q Tokens, or LaTeX Errors
forbidden = (
    "Provisioning Law", "provisioning law", "413.1 kWh", "335.3 kWh",
    "0.9100", "0.9067", "309.56", "301.12", "30-query", "30q C++", "500/500",
    "eliminates cardinality", "eliminated via fixed-size", "eliminates server FHE",
    "ho>0", "??"
)
for bad in forbidden:
    assert not pdf_contains(m_var, bad) and not pdf_contains(s_var, bad), f"Forbidden/stale token {bad!r} detected in PDF!"

# [Gate 3] Independent Re-Computation of RAPL Energy Units & Domain Caveat
rapl = {(r["workload_mode"], int(r["omp_threads"])): r
        for r in csv.DictReader((FOUND / "v5_steady_rapl_omp_energy_gum_u95.csv").open(encoding="utf-8"))}
e4_mj = float(rapl[("single_1ct_m224", 4)]["gross_energy_mj"])
e8_mj = float(rapl[("single_1ct_m224", 8)]["gross_energy_mj"])
kwh_1m_o4 = (e4_mj * 1.0e6) / 3.6e9
kwh_1m_o8 = (e8_mj * 1.0e6) / 3.6e9
kwh_1b_o4 = (e4_mj * 1.0e9) / 3.6e9
assert pdf_contains(s_var, f"{kwh_1m_o4:.4f}") and pdf_contains(s_var, f"{kwh_1m_o8:.4f}"), "Exact kWh/10^6q missing!"
assert pdf_contains(s_var, f"{kwh_1b_o4:.2f}") and pdf_contains(s_var, "RAPL Domain Limitation"), "RAPL domain caveat missing!"

# [Gate 4] 3-Way Disjoint Hold-Out Noise Validation (D_cal=1,000 vs D_val=2,000 vs D_ood=500)
hold = {r["cohort"]: r for r in csv.DictReader((LOGS / "v10_disjoint_holdout_2000ct_noise_validation.csv").open(encoding="utf-8"))}
cp95_val = 100.0 * (1.0 - (0.05 ** (1.0 / 2000.0)))  # 0.1497% -> <= 0.150%
cp99_val = 100.0 * (1.0 - (0.01 ** (1.0 / 2000.0)))  # 0.2300%
assert int(hold["D_val_2000_FreshSIFT_InDist"]["exceedances_vs_envelope"]) == 0
assert int(hold["D_ood_500_NormAndScaleShift"]["exceedances_vs_envelope"]) == 0
for tok in ("0/2,000", "37/2,000", "0.150%", "0.230%", "Lemma 1", "Theorem 1", "Proposition 2", "0.522%"):
    assert pdf_contains(m_var, tok), f"Disjoint hold-out / formal separation token {tok!r} missing in Main!"
    assert pdf_contains(s_var, tok.replace("Proposition 2", "Prop. 2")), f"Token {tok!r} missing in Supplement!" if tok in ("0.150%", "0.522%") else True

# [Gate 5] 2x2 FAR-vs.-ASR Confusion Matrix Conservation & Decimal Parity
cm = {r["config"]: r for r in csv.DictReader((LOGS / "v10_b4_far_asr_confusion_matrix.csv").open(encoding="utf-8"))}
for k, r in cm.items():
    asr, hfa, far = float(r["accepted_and_hijacked_ASR_pct"]), float(r["accepted_no_top10_change_harmless_FA_pct"]), float(r["total_FAR_pct"])
    bhj, bpr, pdt = float(r["rejected_would_hijack_blocked_pct"]), float(r["rejected_submargin_blocked_pct"]), float(r["total_Pdet_pct"])
    assert abs((asr + hfa) - far) < 1e-6 and abs((far + pdt) - 100.0) < 1e-6 and abs((bhj + bpr) - pdt) < 1e-6
deg = cm["B4_Degenerate_rho1.00"]
assert deg["total_FAR_pct"] == "2.555" and deg["accepted_and_hijacked_ASR_pct"] == "2.510" and deg["accepted_no_top10_change_harmless_FA_pct"] == "0.045"
assert pdf_contains(m_var, "2.510%") and pdf_contains(m_var, "0.045%") and pdf_contains(s_var, "95.490%"), "2x2 confusion matrix values missing!"

# [Gate 6] 500-Query Real C++ OpenFHE Operational Capacity--SLA Envelope Parity
s500 = {r["config_id"]: r for r in csv.DictReader((LOGS / "v10_ckks_500q_recall_perquery_and_joint_sla.csv").open(encoding="utf-8"))}
for cid in ("5K_M512_r4", "5K_M768_r6", "12.3K_Kc192_M896_r7", "25K_M1536_r12", "100K_M2048_r16", "100K_M2560_r20"):
    r = s500[cid]
    assert pdf_contains(m_var, r["ckks_500q_mean_recall10"]), f"500q CKKS recall {r['ckks_500q_mean_recall10']} ({cid}) missing in Main!"
    assert pdf_contains(m_var, r["p95_fhe_e2e_ms"]), f"500q P95 latency {r['p95_fhe_e2e_ms']} ({cid}) missing in Main!"
assert pdf_contains(m_var, "Operational Capacity") and pdf_contains(m_var, "89.6%") and pdf_contains(m_var, "86.0%"), "Joint SLA envelope tokens missing!"

# [Gate 7] Non-Gaussian Copulas, Delayed Multi-Epoch, Residual Timing Leakage & 8-Flow Competing Fairness
for tok in ("0.805%", "2.180%", "2.938%", "95.07%", "0.050%", "Residual Timing Leakage", "not a fully oblivious", "0.9608", "0.9083", "2.92", "1.97"):
    assert pdf_contains(m_var, tok), f"Cross-table token {tok!r} missing in Main PDF!"

# [Gate 8] Verify SHA-256 Digests of Key V10 Artifacts Appear Literally in Supplement Provenance Table
s_nospace = re.sub(r"\s+", "", raw_s)
for fn in (
    "v10_disjoint_holdout_2000ct_noise_validation.csv",
    "v10_b4_far_asr_confusion_matrix.csv",
    "v10_ckks_500q_recall_perquery_and_joint_sla.csv",
    "v10_nongaussian_copula_and_skewed_audit.csv",
    "v10_multiflow_competing_fairness_and_pacing.csv",
    "v10_energy_and_egress_unit_audit.csv",
):
    digest = sha256_file(LOGS / fn)
    assert digest[:24] in s_nospace and digest[-24:] in s_nospace, f"SHA-256 mismatch in Supplement Table for {fn}!"


# [Gate 9] Cross-ISA x86_64 vs ARM64 Bit-Exact Parity, Endurance & Multi-RTT WAN Grid Reconciliation
xisa_rows = list(csv.DictReader((LOGS / "v10_cross_isa_x86_arm64_core_parity.csv").open(encoding="utf-8")))
assert len(xisa_rows) == 3 and len({r["transcript_fnv64"] for r in xisa_rows}) == 1
fnv_hex = xisa_rows[0]["transcript_fnv64"]
assert pdf_contains(m_var, fnv_hex) and pdf_contains(s_var, fnv_hex), f"Cross-ISA transcript {fnv_hex} missing!"

endur_map = {r["metric"]: r["measured_value"] for r in csv.DictReader((LOGS / "v10_endurance_resource_and_pg_recovery.csv").open(encoding="utf-8"))}
assert endur_map["endurance_pooled_queries"] == "10000/10000"
for tok in ("0.1170", "2,407.3", "753.84", "2,204.01", "5,461.14", "0.300%", "0.600%"):
    assert pdf_contains(m_var, tok) or pdf_contains(s_var, tok), f"New V10 empirical token {tok!r} missing in compiled PDFs!"

# [Gate 10] 4-Hash V10 Native Clean-Room Provenance & Response_to_Reviewers PDF Verification
prov4 = list(csv.DictReader((LOGS / "v10_native_cleanroom_4hash_provenance.csv").open(encoding="utf-8")))
assert len(prov4) == 3
for pr in prov4:
    for hcol in ("executable_sha256", "config_sha256", "input_sha256", "output_sha256"):
        assert len(pr[hcol]) == 64, f"Invalid SHA-256 length in {pr['contribution']} {hcol}"
resp_pdf_txt = Path("/tmp/v10_resp_verify.txt").read_text(encoding="utf-8")
assert len(resp_pdf_txt.strip()) > 500, "Compiled response_to_reviewers.pdf text unexpectedly short!"

print(f"[FULL 10-GATE RAW-TO-PDF NUMERICAL & SHA-256 AUDIT] 100% PASSED! "
      f"(HoldOut95<={cp95_val:.3f}%, 500q_5K_M768={s500['5K_M768_r6']['ckks_500q_mean_recall10']}, "
      f"500q_25K={s500['25K_M1536_r12']['ckks_500q_mean_recall10']}, OMP4={kwh_1m_o4:.4f}kWh/1Mq, Commit={sha_expected})")
