from __future__ import annotations
import hashlib, json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MS   = ROOT / '08_manuscript_future_internet'
BUND = ROOT / '09_submission_bundle_future_internet'
AUD  = BUND / 'vfi_reviewer_audit'
MANIFEST = BUND / 'SHA256SUMS_FUTURE_INTERNET.txt'

def main() -> int:
    verified = 0
    for line in MANIFEST.read_text(encoding='utf-8').splitlines():
        if not line or line.startswith('#'): continue
        digest, rel = line.split(None, 1)
        p = ROOT / rel.strip()
        assert p.is_file(), f'Missing artifact: {rel}'
        assert hashlib.sha256(p.read_bytes()).hexdigest() == digest, f'SHA-256 mismatch: {rel}'
        verified += 1

    mt = (MS / 'main.tex').read_text(encoding='utf-8')
    st = (MS / 'supplement.tex').read_text(encoding='utf-8')
    s22 = (MS / 'tables_mdpi' / 'tab_s22_p10_campaign_loco_sensitivity.tex').read_text(encoding='utf-8')

    # Gate A: Unified V4 identity (zero stale V1/V2/V3 release identifiers)
    for nm, tx in [('main.tex', mt), ('supplement.tex', st)]:
        stale = re.findall(r'FutureInternet-(?:\\allowbreak\{\})?[vV][123]\b', tx)
        assert not stale, f'Stale release token in {nm}: {stale}'

    # Gate B: Exact Table S22-S25 mapping on Main Page 19 & Body
    assert 'audit for \\texttt{P10} (Table~S22)' in mt, 'Table S22 LOCO mapping missing in main.tex!'
    assert 'raw-log statistical reanalysis (Table~S23)' in mt, 'Table S23 reanalysis mapping missing in main.tex!'
    assert 'proof-to-code verification matrix (Table~S24)' in mt, 'Table S24 proof-to-code mapping missing in main.tex!'
    assert 'clean-room table recomputation (Table~S25)' in mt, 'Table S25 clean-room mapping missing in main.tex!'
    assert 'Supplementary Table~S22 audits all $16$ campaigns' in mt, 'Body LOCO paragraph does not cite Table S22!'

    # Gate C: Statistical rigor — Empirical DEFF separated from Beta-Binomial DEFF_BB = 1.000 & zero flawed causal claim
    assert 'DEFF}_{\\mathrm{BB}}=1.000' in s22 and 'cannot represent underdispersion' in s22
    assert 'mathematically explains why 10k percentile cluster-bootstrap' not in mt
    assert 'mathematically explains why 10k percentile cluster-bootstrap' not in s22

    # Gate D: Abstract 16/16 campaign-level exact 95% CI [79.41%, 100.00%]
    assert 'achieving full availability (campaign-level exact 95\\% CI: $[79.41\\%,\\,100.00\\%]$)' in mt

    print(f'[V4 AUDIT SUITE PASS] {verified} SHA-256 artifacts verified | Table S22-S25 100% aligned | Empirical DEFF vs Beta-Binomial (DEFF_BB=1.000) separated | Abstract 16/16 CI clarified.')
    return 0

if __name__ == '__main__':
    sys.exit(main())
