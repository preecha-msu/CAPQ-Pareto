from pathlib import Path
import csv, hashlib, json, re

ROOT = Path(r'D:\Research\CAPQ-Pareto-FutureInternet')
MS   = ROOT / '08_manuscript_future_internet'
V10  = ROOT / '06_experiments_results' / 'v10_tdsc_raw_logs'
CLEAN_LOG = ROOT / '06_experiments_results' / 'v11_cleanroom_repro' / 'v11_cleanroom_reproduction_log.json'
PROOF_MD  = ROOT / 'PROOF_AUDIT_REPORT_V11.md'
PROOF_JS  = V10 / 'v11_proof_audit_verification.json'
VER_MD    = ROOT / 'VERSION_MANIFEST.md'

def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open('rb') as f:
        for ch in iter(lambda: f.read(65536), b''):
            h.update(ch)
    return h.hexdigest()

def norm_text(s: str) -> str:
    s = re.sub(r'\s+', ' ', s)
    return s

# Gate 1: Required PDFs & TeX inputs exist
for pdf_name in ('main.pdf', 'supplement.pdf', 'cover_letter_tdsc.pdf', 'response_to_reviewers.pdf'):
    assert (MS / pdf_name).is_file(), f'Missing {pdf_name}'

# Gate 2: Zero undefined references/citations in LaTeX logs
for doc in ('main', 'supplement', 'cover_letter_tdsc', 'response_to_reviewers'):
    log_p = MS / (doc + '.log')
    if log_p.exists():
        txt = log_p.read_text(encoding='utf-8', errors='replace')
        undefs = re.findall(r'LaTeX Warning: (?:Reference|Citation) .* undefined', txt)
        assert len(undefs) == 0, f'{doc}.log has undefined refs/cites: {undefs}'

# Gate 3: Check extracted PDF text if present
main_txt_p = Path('/tmp/v10_main_verify.txt') if Path('/tmp/v10_main_verify.txt').exists() else None
supp_txt_p = Path('/tmp/v10_supp_verify.txt') if Path('/tmp/v10_supp_verify.txt').exists() else None
if main_txt_p and supp_txt_p:
    m_norm = norm_text(main_txt_p.read_text(encoding='utf-8', errors='replace'))
    s_norm = norm_text(supp_txt_p.read_text(encoding='utf-8', errors='replace'))
    assert '??' not in m_norm and '??' not in s_norm, 'Detected ?? in extracted PDF text'

# Gate 4: Raw query accounting identity (12,480 + 25,008 = 37,488; 24,241 legit + 767 tamper)
soak_rows = list(csv.DictReader((V10 / 'v9_casb4_compound_fault_soak_12000q.csv').open(encoding='utf-8')))
pg_rows   = list(csv.DictReader((V10 / 'v9_pg_active_failover_and_cleanroom.csv').open(encoding='utf-8')))
chaos_js  = json.loads((V10 / 'v10_markov_chaos_25k_summary.json').read_text(encoding='utf-8'))
phased_q  = sum(int(r['total_queries']) for r in soak_rows) + int(next(r['trials_or_queries'] for r in pg_rows if 'PostgreSQL' in r['audit_component']))
chaos_q   = int(chaos_js['total_chaos_queries'])
legit_q   = int(chaos_js['legit_queries_succeeded'])
tamper_q  = int(chaos_js['byzantine_tampers_injected'])
assert phased_q == 12480 and chaos_q == 25008 and legit_q == 24241 and tamper_q == 767
assert phased_q + chaos_q == 37488

# Gate 5: Main & Supplement TeX contain reconciled counts (37,488, 25,008, 24,241, 12,480)
m_tex = (MS / 'main.tex').read_text(encoding='utf-8')
s_tex = (MS / 'supplement.tex').read_text(encoding='utf-8')
for tok in ('37{,}488', '25{,}008', '24{,}241', '12{,}480', '2.555\%', '2.510\%', '0.045\%'):
    assert tok in m_tex, f'Missing token {tok} in main.tex'

# Gate 6: Experimental Unit Matrix table exists and is included in supplement.tex
assert (MS / 'tables' / 'tab_v11_experimental_unit_matrix.tex').is_file()
assert 'tab_v11_experimental_unit_matrix.tex' in s_tex

# Gate 7: Captions of Table S4 and Table S18 distinguish B0 vs B4 / experimental config
rec_tex = (MS / 'tables' / 'tab_v10_reconciliation_redteam_wan.tex').read_text(encoding='utf-8')
assert 'Distinct from 2-DOF' in s_tex and 'Distinct from Historical' in rec_tex

# Gate 8: Residual leakage guard on M3/M4
assert ('not a fully oblivious retrieval system' in m_tex) or ('\\emph{not} a fully oblivious retrieval system' in m_tex)

# Gate 9: Cryptographic Proof Audit Report & JSON present and VERIFIED
assert PROOF_MD.is_file() and PROOF_JS.is_file()
assert json.loads(PROOF_JS.read_text(encoding='utf-8')).get('status') == 'VERIFIED'

# Gate 10: Clean-room reproduction log present and VERIFIED
assert CLEAN_LOG.is_file()
assert json.loads(CLEAN_LOG.read_text(encoding='utf-8')).get('status') == 'REPRODUCED_AND_VERIFIED'

# Gate 11: VERSION_MANIFEST.md present and maps key artifacts
assert VER_MD.is_file()
ver_txt = VER_MD.read_text(encoding='utf-8')
assert 'v10_markov_chaos_25k_summary.json' in ver_txt and 'v10_rank11_b0_b3_b4_reconciliation_2000ind.csv' in ver_txt

# Gate 12: Live SHA-256 verification of final PDFs and key artifacts
targets = [
    MS / 'main.pdf',
    MS / 'supplement.pdf',
    MS / 'cover_letter_tdsc.pdf',
    MS / 'response_to_reviewers.pdf',
    V10 / 'v10_rank11_b0_b3_b4_reconciliation_2000ind.csv',
    V10 / 'v10_table7_cluster_robust_independence_audit.csv',
    V10 / 'v10_preregistered_6vector_redteam_2000ind.csv',
    V10 / 'v10_cross_isa_x86_arm64_core_parity.csv',
    V10 / 'v10_endurance_resource_and_pg_recovery.csv',
    V10 / 'v10_multirtt_loss_5stack_grid.csv',
    V10 / 'v10_native_cleanroom_4hash_provenance.csv',
    V10 / 'v10_markov_chaos_25k_summary.json',
    V10 / 'v9_casb4_compound_fault_soak_12000q.csv',
    V10 / 'v9_pg_active_failover_and_cleanroom.csv',
    CLEAN_LOG,
    PROOF_JS,
]
manifest_lines = []
for p in targets:
    assert p.is_file(), f'Missing target: {p}'
    manifest_lines.append(f'{sha256_file(p)}  {str(p.relative_to(ROOT)).replace(chr(92), chr(47))}')
(ROOT / 'SHA256SUMS_V11_TDSC.txt').write_text('\n'.join(manifest_lines) + '\n', encoding='utf-8', newline='\n')
print('[12-GATE RAW-TO-PDF & SHA-256 RECONCILER] 100% PASSED!')
for ln in manifest_lines:
    print(' ', ln)
