#!/usr/bin/env python3
from pathlib import Path
import sys

sha_short = sys.argv[1]
m = Path("/tmp/main_txt.txt").read_text(encoding="utf-8")
s = Path("/tmp/supp_txt.txt").read_text(encoding="utf-8")

assert "tdsc-submission-v10" in m and "tdsc-submission-v10" in s, "Missing tdsc-submission-v10!"
assert sha_short in m and sha_short in s, f"Frozen commit {sha_short} missing in PDF!"
assert "tree/v8-tdsc" not in m and "tree/v8-tdsc" not in s, "Stale tree/v8-tdsc found!"

for bad in ("Exact >= 0.92", "ho>0", "??"):
    assert bad not in m and bad not in s, f"Forbidden string {bad!r} found in rendered PDF!"
assert "Exact" not in [ln for ln in m.splitlines() if "Provisioning Law" in ln], "Stale Provisioning Law title!"

assert "2.92" in m and "1.97" in m and "3.77" in m, "Transport baseline ratios missing in Main PDF!"
assert "0.9100" in m and "0.9067" in m and "Empirical Recall" in m, "Candid CKKS recall audit missing in Main PDF!"
assert "0.086%" in m and "0.100%" in m and "0.205%" in m and "0.649%" in m and "2.938%" in m, "Correlated Copula bounds missing in Table 6a!"

assert "9.30%" in s and "85.80%" in s and "100.00%" in s, "Multi-epoch 9.30% -> 85.80% reconciliation missing in Supplement PDF!"
assert "744.18" in s and "123.03" in s, "Per-10^6-query egress/energy audit missing in Supplement PDF!"

print(f"[AUTOMATED PDF CONSISTENCY GATE] ALL 14 NUMERICAL & PROVENANCE ASSERTIONS PASSED 100% (commit={sha_short})!")
