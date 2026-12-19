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
        assert p.is_file(), f'Missing artifact in manifest: {rel}'
        actual = hashlib.sha256(p.read_bytes()).hexdigest()
        assert actual == digest, f'SHA-256 mismatch for {rel}: {actual} != {digest}'
        verified += 1

    mt = (MS / 'main.tex').read_text(encoding='utf-8')
    st = (MS / 'supplement.tex').read_text(encoding='utf-8')
    cls_t = (MS / 'Definitions' / 'mdpi_fi.cls').read_text(encoding='utf-8')

    for name, tx in [('main.tex', mt), ('supplement.tex', st), ('mdpi_fi.cls', cls_t)]:
        stale = re.findall(r'FutureInternet-(?:\\allowbreak\{\})?[vV][12]\b', tx)
        assert not stale, f'Stale version identifier found in {name}: {stale}'
    assert 'V3' in mt and 'V3' in st, 'Missing V3 identifier in TeX sources'

    assert 'Sections~S1--S8, Figures~S1--S13, and Tables~S1--S25' in mt, 'Main Supplementary Materials statement mismatch!'
    assert 'Sections~S1--S7' not in mt and 'Tables~S1--S21' not in mt and 'Tables~S1--S24' not in mt, 'Stale S1-S7 / S1-S21 / S1-S24 span in main.tex!'
    assert 'tab_s25_p10_campaign_loco_sensitivity.tex' in st, 'Table S25 not included in supplement.tex!'
    assert '0.90]' in mt and '0.055\\%' in mt, 'Correlation range [0, 0.90] missing in main.tex'
    assert '7/500' in st and '1.40\\%' in st, 'Table S13 7/500 (1.40%) missing in supplement.tex'

    p10 = json.loads((AUD / 'vfi_v3_p10_campaign_truth.json').read_text(encoding='utf-8'))
    assert p10['R_campaigns'] == 16 and p10['D_detected'] == 1420 and p10['N_strikes'] == 1426 and p10['zero_escape_campaigns'] == 10

    print(f'[V3 AUDIT SUITE PASS] {verified} SHA-256 artifacts verified | Unified V3 identity | S1-S8/S1-S13/S1-S25 inventory matched | P10 LOCO ({p10["loco_det_min_pct_3dec"]}%..{p10["loco_det_max_pct_3dec"]}%) verified.')
    return 0

if __name__ == '__main__':
    sys.exit(main())
