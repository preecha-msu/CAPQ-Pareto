from __future__ import annotations
import csv
import hashlib
import json
import math
from pathlib import Path

ROOT = Path(r"D:\Research\CAPQ-Pareto-FutureInternet")
MS_DIR = ROOT / "08_manuscript_future_internet"
EXP_DIR = ROOT / "06_experiments_results"
VFI_DIR = ROOT / "09_submission_bundle_future_internet" / "vfi_reviewer_audit"
VFI_DIR.mkdir(parents=True, exist_ok=True)

def sha256_f(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()

def betainc_reg(a: float, b: float, x: float) -> float:
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    eps, fpmin = 3.0e-14, 1.0e-300
    def _cf(aa: float, bb: float, xx: float) -> float:
        c = 1.0
        d = 1.0 - (aa + bb) * xx / (aa + 1.0)
        if abs(d) < fpmin:
            d = fpmin
        d = 1.0 / d
        h = d
        for m in range(1, 250):
            m2 = 2 * m
            num = m * (bb - m) * xx / ((aa - 1.0 + m2) * (aa + m2))
            d = 1.0 + num * d
            if abs(d) < fpmin:
                d = fpmin
            c = 1.0 + num / c
            if abs(c) < fpmin:
                c = fpmin
            d = 1.0 / d
            h *= d * c
            num = -(aa + m) * (aa + bb + m) * xx / ((aa + m2) * (aa + 1.0 + m2))
            d = 1.0 + num * d
            if abs(d) < fpmin:
                d = fpmin
            c = 1.0 + num / c
            if abs(c) < fpmin:
                c = fpmin
            d = 1.0 / d
            delta = d * c
            h *= delta
            if abs(delta - 1.0) < eps:
                break
        return h
    lb = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
    bt = math.exp(lb + a * math.log(x) + b * math.log(1.0 - x))
    if x < (a + 1.0) / (a + b + 2.0):
        return bt * _cf(a, b, x) / a
    return 1.0 - bt * _cf(b, a, 1.0 - x) / b

def cp_ci95(k: int, n: int) -> list[float]:
    assert 0 <= k <= n and n > 0
    def _inv(aa: float, bb: float, tgt: float) -> float:
        lo, hi = 0.0, 1.0
        for _ in range(80):
            mid = 0.5 * (lo + hi)
            if betainc_reg(aa, bb, mid) < tgt:
                lo = mid
            else:
                hi = mid
        return 0.5 * (lo + hi)
    lo = 0.0 if k == 0 else 100.0 * _inv(float(k), float(n - k + 1), 0.025)
    hi = 100.0 if k == n else 100.0 * _inv(float(k + 1), float(n - k), 0.975)
    return [round(lo, 4), round(hi, 4)]

report: dict = {"issue1_minimax": {}, "issue2_recall": [], "p1_reanalysis": []}

report["issue1_minimax"]["p10_math"] = {
    "detected": 1420,
    "total_strikes": 1426,
    "escaped": 6,
    "det_pct": round(1420 / 1426 * 100.0, 4),
    "esc_pct": round(6 / 1426 * 100.0, 4),
    "esc_ci95_pct": cp_ci95(6, 1426),
    "det_ci95_pct": cp_ci95(1420, 1426),
}

for p in sorted(EXP_DIR.rglob("*.csv")) if EXP_DIR.exists() else []:
    txt = p.read_text(encoding="utf-8", errors="ignore")
    rel = p.relative_to(ROOT).as_posix()
    if any(w in txt for w in ("0.9216", "0.9176", "92.16", "91.76")):
        lines = [
            ln[:160] for ln in txt.splitlines()
            if any(w in ln for w in ("0.9216", "0.9176", "92.16", "91.76", "recall"))
        ]
        report["issue2_recall"].append(
            {"path": rel, "sha256": sha256_f(p), "lines": lines[:8]}
        )

rt_p = next(EXP_DIR.rglob("v10_blinded_redteam_evaluation.csv"), None)
if rt_p:
    for r in csv.DictReader(rt_p.open(encoding="utf-8")):
        q = int(r["query_budget_Q"])
        k_far = int(round(float(r["far_pct"]) * q / 100.0))
        k_asr = int(round(float(r["asr_pct"]) * q / 100.0))
        assert 0 <= k_asr <= k_far <= q
        report["p1_reanalysis"].append({
            "source_csv": rt_p.name,
            "sha256": sha256_f(rt_p),
            "metric": r["strategy"],
            "n_units": q,
            "k_far": k_far,
            "far_ci95": cp_ci95(k_far, q),
            "k_asr": k_asr,
            "asr_ci95": cp_ci95(k_asr, q),
        })

code_checks = {"csprng": [], "hmac_sha256": [], "const_1ct_132103": []}
for ext in ("*.c", "*.cpp", "*.h", "*.py"):
    for p in sorted(ROOT.rglob(ext)):
        if ".git" in p.parts or "09_submission_bundle" in p.as_posix():
            continue
        t = p.read_text(encoding="utf-8", errors="ignore")
        rel = p.relative_to(ROOT).as_posix()
        if any(k in t for k in ("RAND_bytes", "secrets.", "SystemRandom", "urandom")):
            code_checks["csprng"].append(rel)
        if "HMAC" in t and "256" in t:
            code_checks["hmac_sha256"].append(rel)
        if "132103" in t:
            code_checks["const_1ct_132103"].append(rel)
report["p1b_code_assumptions"] = {k: v[:10] for k, v in code_checks.items()}

out_json = VFI_DIR / "vfi_phase_a_report.json"
out_json.write_text(json.dumps(report, indent=2), encoding="utf-8")

print("[PHASE A OK] P10 escape:", report["issue1_minimax"]["p10_math"])
print("[PHASE A OK] Issue 2 Recall CSV matches:", len(report["issue2_recall"]))
for item in report["issue2_recall"]:
    print(" ->", item["path"], "sha256=" + item["sha256"][:12])
print("[PHASE A OK] Code checks:", {k: len(v) for k, v in code_checks.items()})
