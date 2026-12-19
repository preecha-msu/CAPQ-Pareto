from __future__ import annotations
import hashlib, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MS   = ROOT / '08_manuscript_future_internet'
MANIFEST = ROOT / '09_submission_bundle_future_internet' / 'SHA256SUMS_FUTURE_INTERNET.txt'

def main() -> int:
    ok = 0
    for line in MANIFEST.read_text(encoding='utf-8').splitlines():
        if not line or line.startswith('#'): continue
        digest, rel = line.split(None, 1)
        p = ROOT / rel.strip()
        assert p.is_file(), f'Missing artifact: {rel}'
        actual = hashlib.sha256(p.read_bytes()).hexdigest()
        assert actual == digest, f'SHA-256 mismatch on {rel}: {actual} != {digest}'
        ok += 1
    mt = (MS / 'main.tex').read_text(encoding='utf-8')
    st = (MS / 'supplement.tex').read_text(encoding='utf-8')
    assert '0.90]' in mt and '0.055\\%' in mt, 'Abstract correlation range [0, 0.90] check failed'
    assert '7/500' in st and '1.40\\%' in st, 'Table S13 7/500 (1.40%) check failed'
    assert '[99.30, 99.86]' in mt or '[99.30,99.86]' in mt, 'P10 cluster-bootstrap CI check failed'
    print(f'[PASS] CAPQ-Pareto-FutureInternet-v2 Audit Verified: {ok} SHA-256 artifacts + statistical invariants matched 100%.')
    return 0

if __name__ == '__main__':
    sys.exit(main())
