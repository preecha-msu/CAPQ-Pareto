from __future__ import annotations
import csv, hashlib, json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MS   = ROOT / "08_manuscript_future_internet"
BUND = ROOT / "09_submission_bundle_future_internet"
FIN  = BUND / "FINAL_FUTURE_INTERNET_SUBMISSION"
AUD  = BUND / "vfi_reviewer_audit"
EXP  = ROOT / "06_experiments_results"

def sha256_f(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()

sha_p = FIN / "SHA256SUMS_FUTURE_INTERNET.txt"
entries = [
    ln.strip().split(None, 1)
    for ln in sha_p.read_text(encoding="utf-8").splitlines()
    if ln.strip() and not ln.startswith("#")
]
assert len(entries) >= 142, f"Expected >=142 manifest entries, got {len(entries)}"
for exp_sha, rel in entries:
    fp = ROOT / rel
    assert fp.is_file(), f"Missing file in manifest: {rel}"
    act_sha = sha256_f(fp)
    assert act_sha == exp_sha, f"SHA-256 mismatch on {rel}: {act_sha} != {exp_sha}"

forbid = [
    r"primary exact Clopper--Pearson",
    r"conservative\s+\$\\mathrm\{DEFF\}\\ge\s*1",
    r"bootstrap sensitivity 95\\% CI",
    r"FutureInternet-(?:\\allowbreak\{\})?V4",
    r"Revision~\\texttt\{V4\}",
    r"\\begin\{adjustbox\}",
]
for sp in [MS / "main.tex", MS / "supplement.tex", *sorted((MS / "tables_mdpi").glob("*.tex"))]:
    tx = sp.read_text(encoding="utf-8")
    for pat in forbid:
        assert not re.search(pat, tx), f"Forbidden pattern `{pat}` found in {sp.name}"

for fn, exp_figs in [("main.tex", 5), ("supplement.tex", 13)]:
    tx = (MS / fn).read_text(encoding="utf-8")
    imgs = re.findall(r"\\includegraphics(?:\[[^\]]*\])?\{([^}]+)\}", tx)
    assert len(imgs) == exp_figs, f"{fn}: expected {exp_figs} figures, got {len(imgs)}"
    for im in imgs:
        p_im = MS / im
        ok = p_im.is_file() if p_im.suffix else any((MS / (im + e)).is_file() for e in (".pdf", ".png"))
        assert ok, f"Missing figure asset: {im}"

mt = (MS / "main.tex").read_text(encoding="utf-8")
with (EXP / "v11_cleanroom_repro/v14_p10_isolated_16campaigns_raw.csv").open("r", encoding="utf-8") as f:
    p10 = list(csv.DictReader(f))
assert len(p10) == 16
assert sum(int(r["mm_det"]) for r in p10) == 1420 and sum(int(r["mm_deliv"]) for r in p10) == 1426
assert sum(int(r["legit_ok"]) for r in p10) == 21417 and sum(int(r["unc_det"]) for r in p10) == 1157
assert "99.30, 99.86" in mt and "25{,}008" in mt and "767/767" in mt

with (EXP / "v10_tdsc_raw_logs/v10_controlled_5stack_transport.csv").open("r", encoding="utf-8") as f:
    r5 = list(csv.DictReader(f))
te_reg = next(r for r in r5 if r["test_id"] == "Test_E" and "36ms" in r["net_profile"])
td_reg = next(r for r in r5 if r["test_id"] == "Test_D" and "36ms" in r["net_profile"])
assert round(float(te_reg["q_p99_ms"]), 2) == 37.49 and round(float(td_reg["q_p99_ms"]), 2) == 109.31
assert "37.49~ms" in mt and "109.31~ms" in mt

with (EXP / "v10_tdsc_raw_logs/v10_long_horizon_leakage_100k.csv").open("r", encoding="utf-8") as f:
    r_laa = list(csv.DictReader(f))
assert len(r_laa) == 36 and "0.081" in mt and "0.143" in mt

p10_audit = json.loads((AUD / "vfi_v5_p10_statistical_audit.json").read_text(encoding="utf-8"))
assert p10_audit["primary_ci_10k_cluster_bootstrap_pct"] == [99.3, 99.86]
assert p10_audit["empirical_deff_cochran"] == 0.661 and p10_audit["beta_binomial_boundary_deff"] == 1.0

print(
    f"[V5 FULL ZERO-TRUST VERIFICATION PASS] {len(entries)} SHA-256 artifacts verified | "
    "0 CI/V4/adjustbox conflicts | 18/18 figures & raw-CSV numerical invariants confirmed."
)