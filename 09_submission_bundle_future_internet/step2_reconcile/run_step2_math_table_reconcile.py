from __future__ import annotations
import csv
import hashlib
import json
import math
import re
import shutil
from pathlib import Path

ROOT = Path(r"D:\Research\CAPQ-Pareto-FutureInternet")
MS_DIR = ROOT / "08_manuscript_future_internet"
EXP_DIR = ROOT / "06_experiments_results"
OUT_DIR = ROOT / "09_submission_bundle_future_internet" / "step2_reconcile"
BAK_DIR = OUT_DIR / "backups"
BAK_DIR.mkdir(parents=True, exist_ok=True)

def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()

def betainc_reg(a: float, b: float, x: float) -> float:
    if x <= 0.0: return 0.0
    if x >= 1.0: return 1.0
    eps, fpmin = 3.0e-14, 1.0e-300
    def _cf(aa: float, bb: float, xx: float) -> float:
        c = 1.0
        d = 1.0 - (aa + bb) * xx / (aa + 1.0)
        if abs(d) < fpmin: d = fpmin
        d = 1.0 / d
        h = d
        for m in range(1, 250):
            m2 = 2 * m
            num = m * (bb - m) * xx / ((aa - 1.0 + m2) * (aa + m2))
            d = 1.0 + num * d
            if abs(d) < fpmin: d = fpmin
            c = 1.0 + num / c
            if abs(c) < fpmin: c = fpmin
            d = 1.0 / d
            h *= d * c
            num = -(aa + m) * (aa + bb + m) * xx / ((aa + m2) * (aa + 1.0 + m2))
            d = 1.0 + num * d
            if abs(d) < fpmin: d = fpmin
            c = 1.0 + num / c
            if abs(c) < fpmin: c = fpmin
            d = 1.0 / d
            delta = d * c
            h *= delta
            if abs(delta - 1.0) < eps: break
        return h
    lbeta = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
    bt = math.exp(lbeta + a * math.log(x) + b * math.log(1.0 - x))
    if x < (a + 1.0) / (a + b + 2.0):
        return bt * _cf(a, b, x) / a
    return 1.0 - bt * _cf(b, a, 1.0 - x) / b

def cp_ci95(k: int, n: int) -> tuple[float, float]:
    assert 0 <= k <= n and n > 0
    def _inv(aa: float, bb: float, tgt: float) -> float:
        lo, hi = 0.0, 1.0
        for _ in range(80):
            mid = 0.5 * (lo + hi)
            if betainc_reg(aa, bb, mid) < tgt: lo = mid
            else: hi = mid
        return 0.5 * (lo + hi)
    lo = 0.0 if k == 0 else 100.0 * _inv(float(k), float(n - k + 1), 0.025)
    hi = 100.0 if k == n else 100.0 * _inv(float(k + 1), float(n - k), 0.975)
    return lo, hi

print("=== STEP 2 VERIFICATION SUMMARY ===")

# Ensure supplement.tex is copied into 08_manuscript_future_internet if present in repo
supp_dst = MS_DIR / "supplement.tex"
if not supp_dst.is_file():
    for cand in [
        ROOT / "08_manuscript_future_internet" / "supplement_single.tex",
        ROOT / "IEEE_TDSC_Submission_Package_V14" / "06_Overleaf_SingleFile_Project" / "supplement.tex",
    ] + sorted(ROOT.rglob("supplement*.tex")):
        if cand.is_file() and ".git" not in cand.parts:
            shutil.copy2(cand, supp_dst)
            print(f"[COPIED SUPPLEMENT] {cand.relative_to(ROOT)} -> 08_manuscript_future_internet/supplement.tex")
            break

# 1. Inspect M1 (Miller-Madow source CSV/JSON)
mm_files = sorted(list(EXP_DIR.rglob("*miller*")) + list(EXP_DIR.rglob("*entropy*")) + list(EXP_DIR.rglob("*leakage_attacks*.csv")))
print(f"[M1 Files] {[p.name for p in mm_files[:5]]}")
for p in ROOT.rglob("*"):
    if p.is_file() and p.suffix in (".csv", ".json", ".py") and ".git" not in p.parts:
        t = p.read_text(encoding="utf-8", errors="ignore")
        if "6.5977" in t or "6.5530" in t:
            for line in t.splitlines():
                if "6.5977" in line or "6.5530" in line or "miller" in line.lower():
                    if not p.name.endswith(".tex"):
                        print(f"  [M1 SRC {p.name}] {line.strip()[:120]}")

# 2. Inspect M4 (v8_tdsc_delegated_crossover_benchmark.csv)
cross_p = next(EXP_DIR.rglob("v8_tdsc_delegated_crossover_benchmark.csv"), None)
if cross_p:
    with cross_p.open(encoding="utf-8") as f:
        c_rows = list(csv.DictReader(f))
    print(f"[M4 Crossover CSV] sha256={sha256_file(cross_p)[:16]}... cols={list(c_rows[0].keys())}")
    for r in c_rows:
        if "1M" in str(r) and "1024" in str(r):
            print(f"  1Mx1024 row: {r}")

# 3. Inspect M5 (v10_blinded_redteam_evaluation.csv)
rt_p = next(EXP_DIR.rglob("v10_blinded_redteam_evaluation.csv"), None)
if rt_p:
    with rt_p.open(encoding="utf-8") as f:
        rt_rows = list(csv.DictReader(f))
    print(f"[M5 Red-Team CSV] sha256={sha256_file(rt_p)[:16]}... rows={len(rt_rows)}")
    for r in rt_rows:
        # Edge-case check: ASR <= FAR
        far_v = float(next(v for k, v in r.items() if "far" in k.lower() and "ci" not in k.lower()))
        asr_v = float(next(v for k, v in r.items() if "asr" in k.lower() and "ci" not in k.lower()))
        assert asr_v <= far_v + 1e-9, f"ASR > FAR violation in {r}"
        print(f"  {r}")

# 4. Inspect M6 (v5_steady_rapl_omp_energy_gum_u95.csv)
rapl_p = next(EXP_DIR.rglob("v5_steady_rapl_omp_energy_gum_u95.csv"), None)
if rapl_p:
    with rapl_p.open(encoding="utf-8") as f:
        rp_rows = list(csv.DictReader(f))
    print(f"[M6 RAPL CSV] sha256={sha256_file(rapl_p)[:16]}... cols={list(rp_rows[0].keys())}")
    for r in rp_rows:
        vals = [f"{k}={v}" for k, v in r.items() if any(w in k.lower() for w in ("mode", "omp", "thread", "gross", "net", "u95"))]
        print("  " + ", ".join(vals[:6]))

# 5. Apply clean deterministic text fixes (M2, M6-ref, M7-typos) inside 08_manuscript_future_internet ONLY
for tex_name in ("main.tex", "supplement.tex"):
    tp = MS_DIR / tex_name
    if not tp.is_file():
        continue
    shutil.copy2(tp, BAK_DIR / f"{tex_name}.bak")
    txt = tp.read_text(encoding="utf-8")
    orig = txt

    # M7: 3 residual typos
    txt, n_w = re.subn(r"(leakage-aware)[\s~]+ware\b", r"\1", txt)
    txt, n_r = re.subn(r"reduction(?:\{\})?on\b", "reduction on", txt)
    txt, n_c = re.subn(r"\(C(?=\\texttt\{CAPQ-UDP\}|CAPQ-UDP)", "(C ", txt)

    # M2: Clarify stochastic marginal (\Delta_q^2/6) vs deterministic nearest marginal (\Delta_q^2/12)
    txt, n_q = re.subn(
        r"exact conditional MSE\s*\$\\Delta_q\^2/4\$\s*\(versus marginal\s*\$\\Delta_q\^2/12\$\)",
        r"sharp conditional stochastic variance bound $\\Delta_q^2/4$ (versus stochastic marginal $\\Delta_q^2/6$ and deterministic nearest-rounding marginal $\\Delta_q^2/12$)",
        txt,
    )

    # M6: Fix wrong Supp. Table S6 reference for RAPL GUM U95 -> Supp. Table S7
    txt, n_s7 = re.subn(
        r"(GUM\s+\$U_\{95\}\$[^)]*Supp\.\s*Table~)S6\b",
        r"\g<1>S7",
        txt,
    )

    if txt != orig:
        tp.write_text(txt, encoding="utf-8", newline="\n")
    print(f"[PATCHED {tex_name}] ware={n_w}, reductionon={n_r}, CCAPQ={n_c}, Prop1_M2={n_q}, RAPL_TabS7={n_s7}")

# Check mdpi.cls availability in system or repo
mdpi_cls = list(ROOT.rglob("mdpi.cls"))
print(f"[TEMPLATE CHECK] mdpi.cls in FutureInternet repo: {[p.relative_to(ROOT).as_posix() for p in mdpi_cls]}")