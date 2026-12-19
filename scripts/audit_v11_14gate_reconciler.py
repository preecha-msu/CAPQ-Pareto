from pathlib import Path
import csv, hashlib, json, re, subprocess

ROOT = Path(r'D:\Research\CAPQ-Pareto-FutureInternet')
MS   = ROOT / '08_manuscript_future_internet'
V10  = ROOT / '06_experiments_results' / 'v10_tdsc_raw_logs'
CLEAN= ROOT / '06_experiments_results' / 'v11_cleanroom_repro'

def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open('rb') as f:
        for ch in iter(lambda: f.read(65536), b''):
            h.update(ch)
    return h.hexdigest()

# Gate 1: All 4 PDFs exist
for name in ('main.pdf', 'supplement.pdf', 'cover_letter_tdsc.pdf', 'response_to_reviewers.pdf'):
    assert (MS / name).is_file(), f'Missing {name}'

# Gate 2: Zero undefined refs/cites in logs
for doc in ('main', 'supplement', 'cover_letter_tdsc', 'response_to_reviewers'):
    lp = MS / (doc + '.log')
    if lp.exists():
        lt = lp.read_text(encoding='utf-8', errors='replace')
        assert len(re.findall(r'LaTeX Warning: (?:Reference|Citation) .* undefined', lt)) == 0, f'Undef in {doc}'

# Gate 3: No ?? in extracted PDF text
for tp in (Path('/tmp/v10_main_verify.txt'), Path('/tmp/v10_supp_verify.txt')):
    if tp.exists():
        assert '??' not in tp.read_text(encoding='utf-8', errors='replace'), f'Found ?? in {tp}'

# Gate 4: Query accounting 12,480 + 25,008 = 37,488
soak_rows = list(csv.DictReader((V10 / 'v9_casb4_compound_fault_soak_12000q.csv').open(encoding='utf-8')))
pg_rows   = list(csv.DictReader((V10 / 'v9_pg_active_failover_and_cleanroom.csv').open(encoding='utf-8')))
chaos_js  = json.loads((V10 / 'v10_markov_chaos_25k_summary.json').read_text(encoding='utf-8'))
phased_q  = sum(int(r['total_queries']) for r in soak_rows) + int(next(r['trials_or_queries'] for r in pg_rows if 'PostgreSQL' in r['audit_component']))
assert phased_q + int(chaos_js['total_chaos_queries']) == 37488

# Gate 5: Reconciled CIs in main.tex
m_tex = (MS / 'main.tex').read_text(encoding='utf-8')
assert '[99.82,100.00]\%' in m_tex and '[99.98, 100.00]\%' in m_tex
assert '[0.18,100.00]\%' not in m_tex and '[0.02, 100.00]\%' not in m_tex

# Gate 6: Experimental unit matrix linked
s_tex = (MS / 'supplement.tex').read_text(encoding='utf-8')
assert 'tab_v11_experimental_unit_matrix.tex' in s_tex

# Gate 7: Captions of S4 & S18 distinguish B0 vs B4
rec_tex = (MS / 'tables' / 'tab_v10_reconciliation_redteam_wan.tex').read_text(encoding='utf-8')
assert 'Distinct from 2-DOF' in s_tex and 'Distinct from Historical' in rec_tex

# Gate 8: Residual timing leakage scope preserved
assert 'not a fully oblivious retrieval system' in m_tex or '\\emph{not} a fully oblivious retrieval system' in m_tex

# Gate 9: Cryptographic proof audit verified
assert json.loads((V10 / 'v11_proof_audit_verification.json').read_text(encoding='utf-8')).get('status') == 'VERIFIED'

# Gate 10: Clean-room reproduction & unseen/multicampaign artifacts exist
assert (CLEAN / 'v11_cleanroom_reproduction_log.json').is_file()
assert (CLEAN / 'v11_multicampaign_chaos_results.csv').is_file()
assert (CLEAN / 'v11_unseen_seed_b0_b3_b4_2000.csv').is_file()

# Gate 11: VERSION_MANIFEST.md separates V8/V9 from V10/V11
vm_txt = (ROOT / 'VERSION_MANIFEST.md').read_text(encoding='utf-8')
assert 'Partition A: Historical Locked Baselines' in vm_txt and 'EXP-V11-CAMP16' in vm_txt

# Gate 12: Universal CI sanity check across TeX files (lo <= hi and no inverted 100% bounds)
ci_pat = re.compile(r'\[\s*([0-9]+(?:\.[0-9]+)?)\s*,\s*([0-9]+(?:\.[0-9]+)?)\s*\]\s*\\%')
for tf in [MS / 'main.tex', MS / 'supplement.tex'] + sorted((MS / 'tables').glob('*.tex')):
    for lo_s, hi_s in ci_pat.findall(tf.read_text(encoding='utf-8', errors='replace')):
        lo_v, hi_v = float(lo_s), float(hi_s)
        assert lo_v <= hi_v + 1e-9, f'Inverted CI [{lo_v}, {hi_v}] in {tf.name}'
        if abs(hi_v - 100.0) < 1e-9:
            assert lo_v >= 50.0, f'Suspicious low bound with 100.00% upper bound [{lo_v}, {hi_v}] in {tf.name}'

# Gate 13: main.pdf page count check (report & verify <= 14 if pdfinfo available)
p_info = subprocess.run(['wsl', '-u', 'root', '-e', 'pdfinfo', '/mnt/d/Research/CAPQ-Pareto-FutureInternet/08_manuscript_future_internet/main.pdf'], capture_output=True, text=True)
m_pg = re.search(r'^Pages:\s*(\d+)', p_info.stdout or '', re.M)
pages_num = int(m_pg.group(1)) if m_pg else -1
assert pages_num == 14, f'main.pdf exceeded 14 pages: {pages_num}'
print(f'main.pdf page count = {pages_num} (<= 14 OK)')

# Gate 14: Write SHA256SUMS_V12_FINAL.txt
targets = [
    MS / 'main.pdf', MS / 'supplement.pdf', MS / 'cover_letter_tdsc.pdf', MS / 'response_to_reviewers.pdf',
    ROOT / 'VERSION_MANIFEST.md', ROOT / 'PROOF_AUDIT_REPORT_V11.md',
    V10 / 'v11_recalculated_cis_audit.json', V10 / 'v12_campaign_statistical_reanalysis.json', V10 / 'v12_formal_proof_audit.json',
    CLEAN / 'cleanroom_zero_reuse_b0_b3_b4.csv', CLEAN / 'cleanroom_redteam_wan_fault.csv',
    ROOT / 'PROOF_AUDIT_REPORT_V12.md', ROOT / 'INDEPENDENT_CLEANROOM_REPRODUCTION_REPORT_V12.md', V10 / 'v11_proof_audit_verification.json',
    CLEAN / 'v11_cleanroom_reproduction_log.json', CLEAN / 'v11_multicampaign_chaos_results.csv', CLEAN / 'v11_unseen_seed_b0_b3_b4_2000.csv',
    V10 / 'v10_rank11_b0_b3_b4_reconciliation_2000ind.csv', V10 / 'v10_table7_cluster_robust_independence_audit.csv',
    V10 / 'v10_preregistered_6vector_redteam_2000ind.csv', V10 / 'v10_markov_chaos_25k_summary.json',
    V10 / 'v9_casb4_compound_fault_soak_12000q.csv', V10 / 'v9_pg_active_failover_and_cleanroom.csv',
]
lines = [f'{sha256_file(p)}  {str(p.relative_to(ROOT)).replace(chr(92), chr(47))}' for p in targets if p.is_file()]
(ROOT / 'SHA256SUMS_V12_FINAL.txt').write_text('\n'.join(lines) + '\n', encoding='utf-8', newline='\n')
print('[14-GATE RECONCILER & UNIVERSAL CI SANITY] PASSED! Wrote SHA256SUMS_V12_FINAL.txt')
for ln in lines:
    print(' ', ln)
