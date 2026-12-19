from pathlib import Path
import csv, hashlib, json, math, random

ROOT  = Path(r'D:\Research\CAPQ-Pareto-FutureInternet')
CLEAN = ROOT / '06_experiments_results' / 'v11_cleanroom_repro'
V10   = ROOT / '06_experiments_results' / 'v10_tdsc_raw_logs'

def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open('rb') as f:
        for ch in iter(lambda: f.read(65536), b''):
            h.update(ch)
    return h.hexdigest()

def betacf(a: float, b: float, x: float) -> float:
    eps, fpmin = 3.0e-14, 1.0e-300
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c, d = 1.0, 1.0 - qab * x / qap
    if abs(d) < fpmin: d = fpmin
    d = 1.0 / d
    h = d
    for m in range(1, 201):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < fpmin: d = fpmin
        c = 1.0 + aa / c
        if abs(c) < fpmin: c = fpmin
        d = 1.0 / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < fpmin: d = fpmin
        c = 1.0 + aa / c
        if abs(c) < fpmin: c = fpmin
        d = 1.0 / d
        del_v = d * c
        h *= del_v
        if abs(del_v - 1.0) <= eps:
            break
    return h

def betainc_reg(a: float, b: float, x: float) -> float:
    if x <= 0.0: return 0.0
    if x >= 1.0: return 1.0
    lbeta = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
    bt = math.exp(lbeta + a * math.log(x) + b * math.log(1.0 - x))
    if x < (a + 1.0) / (a + b + 2.0):
        return bt * betacf(a, b, x) / a
    return 1.0 - bt * betacf(b, a, 1.0 - x) / b

def betaincinv_reg(a: float, b: float, target: float) -> float:
    lo, hi = 0.0, 1.0
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if betainc_reg(a, b, mid) < target:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)

def cp95_pct(k: int, n: int):
    if n <= 0: return [None, None]
    lo = 0.0 if k <= 0 else 100.0 * betaincinv_reg(float(k), float(n - k + 1), 0.025)
    hi = 100.0 if k >= n else 100.0 * betaincinv_reg(float(k + 1), float(n - k), 0.975)
    return [round(lo, 2), round(hi, 2)]

def ratio_cluster_boot95(rows, num_k, den_k, seed=2026121614, B=10000):
    rng = random.Random(seed)
    R = len(rows)
    vals = []
    for _ in range(B):
        samp = [rows[rng.randrange(R)] for _ in range(R)]
        sn = sum(int(r[num_k]) for r in samp)
        sd = sum(int(r[den_k]) for r in samp)
        vals.append((sn / float(max(1, sd))) * 100.0)
    vals.sort()
    return [round(vals[250], 2), round(vals[9750], 2)]

rows = list(csv.DictReader((CLEAN / 'v14_p10_isolated_16campaigns_raw.csv').open(encoding='utf-8')))
R = len(rows)
tot_q     = sum(int(r['total_q']) for r in rows)
legit_q   = sum(int(r['legit_q']) for r in rows)
legit_ok  = sum(int(r['legit_ok']) for r in rows)
flt_ep    = sum(int(r['fault_ep']) for r in rows)
rec_ep    = sum(int(r['rec_ep']) for r in rows)
rep_inj   = sum(int(r['replay_inj']) for r in rows)
rep_blk   = sum(int(r['replay_blk']) for r in rows)
unc_inj   = sum(int(r['unc_inj']) for r in rows)
unc_det   = sum(int(r['unc_det']) for r in rows)
mm_inj    = sum(int(r['mm_inj']) for r in rows)
mm_det    = sum(int(r['mm_det']) for r in rows)
full_av   = sum(int(r['full_legit_avail']) for r in rows)
unc_ze    = sum(int(r['unc_zero_escape']) for r in rows)
mm_ze     = sum(int(r['mm_zero_escape']) for r in rows)

out = {
    'R': R,
    'total_queries': tot_q,
    'fault_episodes': flt_ep,
    'recovery_episodes': rec_ep,
    'legit_query': {
        'ok': legit_ok, 'total': legit_q,
        'pct': round(legit_ok / max(1, legit_q) * 100.0, 2),
        'cluster_boot95_pct': ratio_cluster_boot95(rows, 'legit_ok', 'legit_q', 2026121614),
    },
    'full_avail_campaigns': {'k': full_av, 'n': R, 'cp95_pct': cp95_pct(full_av, R)},
    'replay_blocked': {'ok': rep_blk, 'total': rep_inj, 'pct': round(rep_blk / max(1, rep_inj) * 100.0, 2)},
    'uncomp_attempt': {
        'det': unc_det, 'inj': unc_inj,
        'pct': round(unc_det / max(1, unc_inj) * 100.0, 2),
        'cluster_boot95_pct': ratio_cluster_boot95(rows, 'unc_det', 'unc_inj', 2026121615),
    },
    'uncomp_zero_escape_campaigns': {'k': unc_ze, 'n': R, 'cp95_pct': cp95_pct(unc_ze, R)},
    'minimax3_attempt': {
        'det': mm_det, 'inj': mm_inj,
        'pct': round(mm_det / max(1, mm_inj) * 100.0, 2),
        'cluster_boot95_pct': ratio_cluster_boot95(rows, 'mm_det', 'mm_inj', 2026121616),
    },
    'minimax3_zero_escape_campaigns': {'k': mm_ze, 'n': R, 'cp95_pct': cp95_pct(mm_ze, R)},
    'raw_csv_sha256': sha256_file(CLEAN / 'v14_p10_isolated_16campaigns_raw.csv'),
}
p_out = V10 / 'v14_p1_to_p10_statistical_audit.json'
p_out.write_text(json.dumps(out, indent=2) + '\n', encoding='utf-8', newline='\n')
print('V14_P10_AUDIT:', json.dumps(out))
