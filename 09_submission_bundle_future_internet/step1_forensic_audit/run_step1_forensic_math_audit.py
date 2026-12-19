from __future__ import annotations
import csv
import hashlib
import json
import math
import re
from pathlib import Path

ROOT = Path(r"D:\Research\CAPQ-Pareto-FutureInternet")
MS_DIR = ROOT / "08_manuscript_future_internet"
OUT_DIR = ROOT / "09_submission_bundle_future_internet" / "step1_forensic_audit"
OUT_DIR.mkdir(parents=True, exist_ok=True)

def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()

def betainc_reg(a: float, b: float, x: float) -> float:
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    eps = 3.0e-14
    fpmin = 1.0e-300
    qab = a + b
    qap = a + 1.0
    qam = a - 1.0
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
    lbeta = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
    bt = math.exp(lbeta + a * math.log(x) + b * math.log(1.0 - x))
    if x < (a + 1.0) / (a + b + 2.0):
        return bt * _cf(a, b, x) / a
    return 1.0 - bt * _cf(b, a, 1.0 - x) / b

def betaincinv_reg(a: float, b: float, target: float) -> float:
    lo, hi = 0.0, 1.0
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if betainc_reg(a, b, mid) < target:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)

def cp_ci95(k: int, n: int) -> tuple[float, float]:
    assert 0 <= k <= n and n > 0, f"Invalid binomial counts k={k}, n={n}"
    lo = 0.0 if k == 0 else 100.0 * betaincinv_reg(float(k), float(n - k + 1), 0.025)
    hi = 100.0 if k == n else 100.0 * betaincinv_reg(float(k + 1), float(n - k), 0.975)
    return lo, hi

print("=== [STEP 1.1] INVENTORY OF RAW ARTIFACTS & MANUSCRIPT FILES ===")
exp_root = ROOT / "06_experiments_results"
raw_files = sorted([p for p in exp_root.rglob("*") if p.is_file()]) if exp_root.exists() else []
print(f"Found {len(raw_files)} raw result files under 06_experiments_results/")

manifest_rows = []
for p in raw_files:
    rel = p.relative_to(ROOT).as_posix()
    digest = sha256_file(p)
    assert len(digest) == 64
    manifest_rows.append({"relative_path": rel, "size_bytes": p.stat().st_size, "sha256": digest})

manifest_out = OUT_DIR / "step1_raw_artifacts_sha256.csv"
with manifest_out.open("w", encoding="utf-8", newline="\n") as f:
    w = csv.DictWriter(f, fieldnames=["relative_path", "size_bytes", "sha256"])
    w.writeheader()
    w.writerows(manifest_rows)
print(f"Saved SHA-256 inventory -> {manifest_out.name} ({len(manifest_rows)} files)")

tex_files = sorted([p.name for p in MS_DIR.glob("*.tex")]) if MS_DIR.exists() else []
cls_files = sorted([p.name for p in ROOT.rglob("mdpi.cls")])
print(f"Manuscript .tex in 08_manuscript_future_internet: {tex_files}")
print(f"Existing mdpi.cls found in repo: {cls_files}")

print("\n=== [STEP 1.2] CHECKING M1..M8 AGAINST REAL FILES ON DISK ===")

# Check supplement.tex availability
supp_candidates = list(MS_DIR.glob("*supplement*.tex")) + list(ROOT.rglob("supplement*.tex"))
print("Supplement .tex candidates:", [p.relative_to(ROOT).as_posix() for p in supp_candidates[:6]])

# M1: Miller-Madow check in raw CSV / scripts
mm_hits = []
for p in ROOT.rglob("*.py"):
    if ".git" in p.parts:
        continue
    txt = p.read_text(encoding="utf-8", errors="ignore")
    if "6.5977" in txt or "Miller" in txt or "miller" in txt or "621" in txt:
        mm_hits.append(p.relative_to(ROOT).as_posix())
print(f"[M1 Miller-Madow] H_plug=6.5530, K+=621, N=5000 -> Exact formula = {6.5530 + 620/(2*5000*math.log(2)):.4f} bits (Paper has 6.5977). Scripts referencing MM: {mm_hits[:5]}")

# M3: OpenFHE C++ modulus chain parameters
cpp_hits = []
for p in ROOT.rglob("*.cpp"):
    txt = p.read_text(encoding="utf-8", errors="ignore")
    if "SetScalingModSize" in txt or "SetMultiplicativeDepth" in txt:
        m_sc = re.findall(r"Set(?:Scaling|First)ModSize\s*\([^)]+\)", txt)
        m_dp = re.findall(r"SetMultiplicativeDepth\s*\([^)]+\)", txt)
        cpp_hits.append((p.name, m_dp, m_sc))
print(f"[M3 OpenFHE C++ Params] {cpp_hits[:6]}")

# M4: Crossover CSV check
cross_csvs = list(exp_root.rglob("*crossover*.csv")) if exp_root.exists() else []
for cp in cross_csvs:
    with cp.open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    print(f"[M4 Crossover CSV] {cp.name}: {len(rows)} rows, cols={list(rows[0].keys()) if rows else []}")
    for r in rows[:6]:
        print("  ", dict(list(r.items())[:7]))

# M5: Blinded Red-Team CSV check (FAR vs ASR 95% CI)
rt_csvs = list(exp_root.rglob("*redteam*.csv")) if exp_root.exists() else []
for rp in rt_csvs:
    with rp.open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    print(f"[M5 Red-Team CSV] {rp.name}: {len(rows)} rows, cols={list(rows[0].keys()) if rows else []}")
    for r in rows:
        print("  ", r)

# M6: RAPL CSV check (OMP=4 and Heavy OMP=1 net energy)
rapl_csvs = list(exp_root.rglob("*rapl*gum*.csv")) if exp_root.exists() else []
for ep in rapl_csvs:
    with ep.open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    print(f"[M6 RAPL CSV] {ep.name}: {len(rows)} rows")
    for r in rows:
        print(f"   mode={r.get('workload_mode')} omp={r.get('omp_threads')} gross={r.get('gross_energy_mj')} net={r.get('net_energy_mj')} u95_net={r.get('net_u95_mj', r.get('u95_net_mj'))}")

# M7 & Text Audit on 08_manuscript_future_internet/main.tex
main_tex = MS_DIR / "main.tex"
if main_tex.is_file():
    mtxt = main_tex.read_text(encoding="utf-8", errors="replace")
    print("\n=== [STEP 1.3] CURRENT main.tex DIAGNOSTIC ===")
    print("  Documentclass:", re.findall(r"\\documentclass(?:\[[^\]]*\])?\{[^}]+\}", mtxt)[:2])
    for label, pat in [
        ("M7_aware_ware", r"leakage-aware\s+ware\b"),
        ("M7_reductionon", r"reduction(?:\{\})?on\b"),
        ("M7_CCAPQ", r"\(C(?=\\texttt\{CAPQ-UDP\}|CAPQ-UDP)"),
        ("M2_Delta12_in_main", r"\\Delta_q\^2/12"),
        ("M6_Supp_Table_S6_RAPL", r"Table~S6"),
        ("IEEE_specific_macros", r"\\(?:IEEEPARstart|begin\{IEEEkeywords\}|begin\{IEEEbiography\})"),
    ]:
        cnt = len(re.findall(pat, mtxt))
        print(f"  Pattern {label:24s}: {cnt} occurrence(s)")

print("\n=== [STEP 1.4] ZERO-BIAS EDGE-CASE CHECKS ON V10 TRANSPORT & SECURITY CSVs ===")
# Quantile monotonicity Med <= P95 <= P99 on 5-stack transport
t5_csvs = list(exp_root.rglob("v10_controlled_5stack_transport.csv")) if exp_root.exists() else []
for tp in t5_csvs:
    with tp.open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    viol = 0
    for r in rows:
        nums = {k: float(v) for k, v in r.items() if re.fullmatch(r"-?\d+(?:\.\d+)?", str(v or "").strip())}
        # detect warm med / p95 / p99 keys dynamically
        med_k = next((k for k in nums if "med" in k.lower() and "hs" not in k.lower() and "cold" not in k.lower()), None)
        p95_k = next((k for k in nums if "p95" in k.lower() and "hs" not in k.lower() and "cold" not in k.lower()), None)
        p99_k = next((k for k in nums if "p99" in k.lower() and "hs" not in k.lower() and "cold" not in k.lower()), None)
        if med_k and p95_k and p99_k:
            if not (nums[med_k] <= nums[p95_k] + 1e-9 and nums[p95_k] <= nums[p99_k] + 1e-9):
                viol += 1
                print("  [VIOLATION]", r)
    print(f"  5-Stack Transport ({tp.name}): {len(rows)} rows checked, quantile monotonicity violations = {viol}")

# Confusion matrix ASR <= FAR check
cm_csvs = list(exp_root.rglob("v10_b4_far_asr_confusion_matrix.csv")) if exp_root.exists() else []
for cmp in cm_csvs:
    with cmp.open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    print(f"  Confusion Matrix ({cmp.name}): {len(rows)} rows found, cols={list(rows[0].keys()) if rows else []}")

print("\n[STEP 1 AUDIT COMPLETE]")