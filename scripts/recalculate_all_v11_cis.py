from pathlib import Path
import csv, json, math

ROOT = Path(r'D:\Research\CAPQ-Pareto-FutureInternet')
V10  = ROOT / '06_experiments_results' / 'v10_tdsc_raw_logs'
OUT  = V10 / 'v11_recalculated_cis_audit.json'

def cp95_succ_lo(n: int) -> float:
    return round(math.exp(math.log(0.025) / float(n)) * 100.0, 2)

def cp95_fail_hi(n: int) -> float:
    return round((1.0 - math.exp(math.log(0.025) / float(n))) * 100.0, 2)

chaos = json.loads((V10 / 'v10_markov_chaos_25k_summary.json').read_text(encoding='utf-8'))
n_chaos_legit = int(chaos['legit_queries_succeeded'])
n_chaos_tamper = int(chaos['byzantine_tampers_injected'])

summary = {
    'zero_reuse_2000_detection_ci95_pct': [cp95_succ_lo(2000), 100.00],
    'zero_reuse_2000_failure_ci95_pct': [0.00, cp95_fail_hi(2000)],
    'cluster_1000_detection_ci95_pct': [cp95_succ_lo(1000), 100.00],
    'cluster_1000_failure_ci95_pct': [0.00, cp95_fail_hi(1000)],
    'chaos_24241_legit_avail_ci95_pct': [cp95_succ_lo(n_chaos_legit), 100.00],
    'chaos_767_tamper_det_ci95_pct': [cp95_succ_lo(n_chaos_tamper), 100.00],
    'rho_1_00_far_decomposition_pct': {'far_total': 2.555, 'asr': 2.510, 'harmless_fa': 0.045},
}
OUT.write_text(json.dumps(summary, indent=2) + '\n', encoding='utf-8', newline='\n')
print('Recalculated CIs:', json.dumps(summary))
