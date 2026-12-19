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

iso_rows = list(csv.DictReader((CLEAN / 'v13_isolated_16campaigns_raw.csv').open(encoding='utf-8')))
R = len(iso_rows)
tot_q     = sum(int(r['total_q']) for r in iso_rows)
legit_q   = sum(int(r['legit_q']) for r in iso_rows)
legit_ok  = sum(int(r['legit_ok']) for r in iso_rows)
flt_ep    = sum(int(r['fault_episodes']) for r in iso_rows)
rec_ep    = sum(int(r['recovered_episodes']) for r in iso_rows)
rep_inj   = sum(int(r['replay_inj']) for r in iso_rows)
rep_blk   = sum(int(r['replay_blk']) for r in iso_rows)
atk_inj   = sum(int(r['attack_inj']) for r in iso_rows)
atk_det   = sum(int(r['attack_det']) for r in iso_rows)
atk_esc   = sum(int(r['attack_esc']) for r in iso_rows)
camp_pass = sum(int(r['campaign_pass']) for r in iso_rows)
camp_ze   = sum(int(r['campaign_zero_escape']) for r in iso_rows)
camps_with_escape = R - camp_ze

rng = random.Random(2026121613)
per_camp_det_rates = [int(r['attack_det']) / float(max(1, int(r['attack_inj']))) for r in iso_rows]
boot_det = []
for _ in range(10000):
    samp = [rng.choice(per_camp_det_rates) for _ in range(R)]
    boot_det.append(sum(samp) / float(R) * 100.0)
boot_det.sort()

camp_pass_rates = [float(int(r['campaign_pass'])) for r in iso_rows]
pass_span = max(camp_pass_rates) - min(camp_pass_rates)

v10_chaos = json.loads((V10 / 'v10_markov_chaos_25k_summary.json').read_text(encoding='utf-8'))
v10_lq = int(v10_chaos['legit_queries_total'])
v10_lo = int(v10_chaos['legit_queries_succeeded'])

summary = {
    'v10_p9_25008q_stream': {
        'total_queries': int(v10_chaos['total_chaos_queries']),
        'query_level_empirical': f'{v10_lo}/{v10_lq} (100.00%)',
        'nominal_iid_query_cp95_pct': cp95_pct(v10_lo, v10_lq),
        'non_iid_warning': 'Single-run 16-thread Markov stream; sequential queries are non-i.i.d. (not independent Bernoulli trials).'
    },
    'v13_16_isolated_campaigns': {
        'independent_campaigns_R': R,
        'total_queries': tot_q,
        'query_level_legit_empirical': f'{legit_ok}/{legit_q} ({legit_ok/max(1,legit_q)*100:.2f}%)',
        'campaign_level_pass': f'{camp_pass}/{R}',
        'campaign_level_pass_cp95_pct': cp95_pct(camp_pass, R),
        'cluster_bootstrap_pass_degenerate_at_boundary': (pass_span == 0.0),
        'episode_level_fault_events': flt_ep,
        'episode_level_recovery_events': rec_ep,
        'replay_blocked': f'{rep_blk}/{rep_inj}',
        'attack_attempt_detection': f'{atk_det}/{atk_inj} ({atk_det/max(1,atk_inj)*100:.2f}%)',
        'attack_attempt_cluster_boot95_pct': [round(boot_det[250], 2), round(boot_det[9750], 2)],
        'attack_attempt_escape_rate_pct': round(atk_esc / max(1, atk_inj) * 100.0, 2),
        'campaigns_zero_escape': f'{camp_ze}/{R}',
        'campaigns_with_at_least_one_escape': f'{camps_with_escape}/{R}',
        'campaign_escape_rate_pct': round(camps_with_escape / float(R) * 100.0, 2),
        'campaign_zero_escape_cp95_pct': cp95_pct(camp_ze, R),
    },
    'raw_csv_sha256': sha256_file(CLEAN / 'v13_isolated_16campaigns_raw.csv'),
}
out_p = V10 / 'v13_statistical_reanalysis.json'
out_p.write_text(json.dumps(summary, indent=2) + '\n', encoding='utf-8', newline='\n')
print('V13_STATS:', json.dumps(summary['v13_16_isolated_campaigns']))
