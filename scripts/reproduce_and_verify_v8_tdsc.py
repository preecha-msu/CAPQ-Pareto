from pathlib import Path
import hashlib

V8_ROOT = Path(__file__).resolve().parent.parent
MANIFEST = V8_ROOT / "09_submission_bundle_ieee_tdsc_v8" / "SHA256SUMS_V8_TDSC.txt"

def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()

lines = [ln.strip() for ln in MANIFEST.read_text(encoding="utf-8").splitlines() if ln.strip()]
for ln in lines:
    exp_hash, rel_p = ln.split("  ", 1)
    fp = V8_ROOT / rel_p
    assert fp.is_file(), f"Missing artifact: {fp}"
    got = sha256_file(fp)
    assert len(exp_hash) == 64 and got == exp_hash, f"SHA-256 mismatch on {rel_p}: {got} != {exp_hash}"
    print(f"[OK] {got}  {rel_p}")
print(f"[ALL {len(lines)} V8 IEEE TDSC ARTIFACTS CRYPTOGRAPHICALLY VERIFIED]")
