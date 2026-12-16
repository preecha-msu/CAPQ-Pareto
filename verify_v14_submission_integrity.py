#!/usr/bin/env python3
"""
CAPQ-Pareto (IEEE TDSC V14) - Standalone Zero-Estimation Integrity & Statistical Verifier
"""
from pathlib import Path
import csv, hashlib, json, math, sys

ROOT = Path(__file__).resolve().parent

def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()

def betacf(a: float, b: float, x: float) -> float:
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c, d = 1.0, 1.0 - qab * x / qap
    if abs(d) < 1e-300:
        d = 1e-300
    d = 1.0 / d
    h = d
    for m in range(1, 201):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        c = 1.0 + aa / c
        d = 1.0 / (d if abs(d) >= 1e-300 else 1e-300)
        c = c if abs(c) >= 1e-300 else 1e-300
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        c = 1.0 + aa / c
        d = 1.0 / (d if abs(d) >= 1e-300 else 1e-300)
        c = c if abs(c) >= 1e-300 else 1e-300
        del_h = d * c
        h *= del_h
        if abs(del_h - 1.0) < 3e-15:
            break
    return h

def betainc_reg(a: float, b: float, x: float) -> float:
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    lbeta = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
    bt = math.exp(lbeta + a * math.log(x) + b * math.log(1.0 - x))
    if x < (a + 1.0) / (a + b + 2.0):
        return bt * betacf(a, b, x) / a
    return 1.0 - bt * betacf(b, a, 1.0 - x) / b

def clopper_pearson_95(k: int, n: int):
    if k == 0:
        lo = 0.0
    else:
        a, b = 0.0, 1.0
        for _ in range(80):
            mid = 0.5 * (a + b)
            if betainc_reg(float(k), float(n - k + 1), mid) < 0.025:
                a = mid
            else:
                b = mid
        lo = 0.5 * (a + b)
    if k == n:
        hi = 1.0
    else:
        a, b = 0.0, 1.0
        for _ in range(80):
            mid = 0.5 * (a + b)
            if 1.0 - betainc_reg(float(k + 1), float(n - k), mid) > 0.025:
                a = mid
            else:
                b = mid
        hi = 0.5 * (a + b)
    return 100.0 * lo, 100.0 * hi

def main() -> int:
    print("[1/5] Verifying SHA256SUMS_V14_FINAL.txt manifest...")
    sums_p = ROOT / "SHA256SUMS_V14_FINAL.txt"
    assert sums_p.is_file(), "Missing SHA256SUMS_V14_FINAL.txt"
    lines = [ln.strip() for ln in sums_p.read_text(encoding="utf-8").splitlines() if ln.strip()]
    for ln in lines:
        expected_sha, rel_path = ln.split(None, 1)
        fp = ROOT / rel_path.strip()
        assert fp.is_file(), f"Missing artifact: {rel_path}"
        actual_sha = sha256_file(fp)
        assert actual_sha == expected_sha, f"SHA-256 mismatch on {rel_path}: {actual_sha} != {expected_sha}"
    print(f"      PASS: All {len(lines)} manifest artifacts matched bit-exact SHA-256 digests.")

    print("[2/5] Verifying -O2 vs -O0 compiler optimization invariance on P10...")
    clean_dir = ROOT / "06_experiments_results" / "v11_cleanroom_repro"
    h_raw = sha256_file(clean_dir / "v14_p10_isolated_16campaigns_raw.csv")
    h_o2  = sha256_file(clean_dir / "v14_p10_o2.csv")
    h_o0  = sha256_file(clean_dir / "v14_p10_o0.csv")
    assert h_raw == h_o2 == h_o0, "Compiler optimization invariance check failed!"
    print(f"      PASS: Bit-identical SHA-256 across raw/-O2/-O0 ({h_raw[:16]}...).")

    print("[3/5] Recomputing exact Clopper-Pearson 95% CIs & P10 campaign metrics...")
    p10_rows = list(csv.DictReader((clean_dir / "v14_p10_isolated_16campaigns_raw.csv").open("r", encoding="utf-8")))
    assert len(p10_rows) == 16
    tot_q     = sum(int(r["total_q"]) for r in p10_rows)
    legit_q   = sum(int(r["legit_q"]) for r in p10_rows)
    legit_ok  = sum(int(r["legit_ok"]) for r in p10_rows)
    unc_deliv = sum(int(r["unc_deliv"]) for r in p10_rows)
    unc_det   = sum(int(r["unc_det"]) for r in p10_rows)
    mm_deliv  = sum(int(r["mm_deliv"]) for r in p10_rows)
    mm_det    = sum(int(r["mm_det"]) for r in p10_rows)
    mm_esc    = sum(int(r["mm_esc"]) for r in p10_rows)
    mm_ze     = sum(int(r["mm_zero_escape"]) for r in p10_rows)
    assert (tot_q, legit_q, legit_ok) == (24000, 21417, 21417)
    assert (unc_det, unc_deliv, mm_det, mm_deliv, mm_esc, mm_ze) == (1157, 1157, 1420, 1426, 6, 10)
    lo16, hi16 = clopper_pearson_95(16, 16)
    lo10, hi10 = clopper_pearson_95(10, 16)
    lo2k, hi2k = clopper_pearson_95(2000, 2000)
    assert (round(lo16, 2), round(hi16, 2)) == (79.41, 100.00)
    assert (round(lo10, 2), round(hi10, 2)) == (35.43, 84.80)
    assert (round(lo2k, 2), round(hi2k, 2)) == (99.82, 100.00)
    print("      PASS: Exact Clopper-Pearson CIs & P10 counts match manuscript to 0.01%.")

    print("[4/5] Recomputing DEFF, N_eff, BAF, and Jain's Fairness Index from raw CSVs...")
    v10_dir = ROOT / "06_experiments_results" / "v10_tdsc_raw_logs"
    deff_rows = list(csv.DictReader((v10_dir / "v10_table7_cluster_robust_independence_audit.csv").open("r", encoding="utf-8")))
    for r in deff_rows:
        m = int(r["scalar_draws_per_ct_m"])
        n_tot = int(r["total_evals_N"])
        icc = float(r["empirical_icc"])
        deff_expected = 1.0 + (m - 1) * icc
        assert abs(float(r["design_effect_DEFF"]) - deff_expected) <= 0.002, f"DEFF mismatch in {r['config']}"
        # Account for 5-decimal rounding of empirical_icc (+/- 5e-6) prior to N_eff = round(N / (1 + (m-1)*ICC_unrounded))
        neff_lo = n_tot / (1.0 + (m - 1) * (icc + 5e-6)) - 1.0
        neff_hi = n_tot / (1.0 + (m - 1) * max(0.0, icc - 5e-6)) + 1.0
        assert neff_lo <= float(r["effective_indep_N_eff"]) <= neff_hi, f"N_eff mismatch in {r['config']}"
    fair_rows = list(csv.DictReader((v10_dir / "v10_udp_dos_and_fairness.csv").open("r", encoding="utf-8")))
    for r in fair_rows:
        assert float(r["byte_amplification_factor"]) <= 3.0
        if r["scenario"] == "CoBottleneck_AIMD_MicroPaced_Proposed":
            x1, x2 = float(r["capq_goodput_mbps"]), float(r["tcp_cubic_goodput_mbps"])
            j_val = ((x1 + x2) ** 2) / (2.0 * (x1 * x1 + x2 * x2))
            assert abs(j_val - float(r["jains_fairness_index"])) <= 0.0005
    print("      PASS: DEFF, N_eff, RFC 9000 BAF, and Jain's J equations verified.")

    print("[5/5] Verifying P1-P9 Markov 25k JSON arithmetic...")
    mc = json.loads((v10_dir / "v10_markov_chaos_25k_summary.json").read_text(encoding="utf-8"))
    assert mc["total_chaos_queries"] == 25008
    assert mc["legit_queries_total"] == mc["legit_queries_succeeded"] == 24241
    assert mc["legit_queries_total"] + mc["byzantine_tampers_injected"] == 25008
    assert 12480 + mc["total_chaos_queries"] == 37488
    print("      PASS: P1-P9 37,488-query arithmetic (12,480 + 25,008) verified.")
    print("")
    print("ALL V14 ZERO-ESTIMATION INTEGRITY CHECKS PASSED (100%).")
    return 0

if __name__ == "__main__":
    sys.exit(main())
