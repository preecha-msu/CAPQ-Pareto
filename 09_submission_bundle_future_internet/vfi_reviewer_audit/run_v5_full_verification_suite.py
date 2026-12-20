from __future__ import annotations
import csv, hashlib, json, re, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MS   = ROOT / "08_manuscript_future_internet"
BUND = ROOT / "09_submission_bundle_future_internet"
FIN  = BUND / "FINAL_FUTURE_INTERNET_SUBMISSION"
AUD  = BUND / "vfi_reviewer_audit"
EXP  = ROOT / "06_experiments_results"

def sha256_f(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()

# 1. Verify all 64-hex SHA-256 digests in SHA256SUMS_FUTURE_INTERNET.txt
sha_p = FIN / "SHA256SUMS_FUTURE_INTERNET.txt"
entries = [
    ln.strip().split(None, 1)
    for ln in sha_p.read_text(encoding="utf-8").splitlines()
    if ln.strip() and not ln.startswith("#")
]
assert len(entries) >= 145, f"Expected >=145 manifest entries, got {len(entries)}"
for exp_sha, rel in entries:
    fp = ROOT / rel
    assert fp.is_file(), f"Missing file in manifest: {rel}"
    assert sha256_f(fp) == exp_sha, f"SHA-256 mismatch on {rel}"

# 2. Verify zero Primary-CI conflicts, zero V4 tags (including in .cls!), and zero adjustbox
forbid = [
    r"primary exact Clopper--Pearson",
    r"conservative\s+\$\\mathrm\{DEFF\}\\ge\s*1",
    r"bootstrap sensitivity 95\\% CI",
    r"FutureInternet-(?:\\allowbreak\{\})?V4",
    r"Revision~\\texttt\{V4\}",
    r"\\begin\{adjustbox\}",
]
check_files = [
    MS / "main.tex", MS / "template.tex", MS / "supplement.tex",
    MS / "Definitions/mdpi.cls", MS / "Definitions/mdpi_fi.cls",
    *sorted((MS / "tables_mdpi").glob("*.tex")),
]
for sp in check_files:
    tx = sp.read_text(encoding="utf-8")
    for pat in forbid:
        assert not re.search(pat, tx), f"Forbidden pattern `{pat}` in {sp.name}"

# 3. Verify MDPI ACS Citation Style (0 IEEE quoted titles, 0 citation-order mismatches) & Abstract <= 230 words
for fn, exp_bib in [("main.tex", 35), ("supplement.tex", 4)]:
    tx = (MS / fn).read_text(encoding="utf-8")
    assert "\\documentclass[futureinternet," in tx and "{Definitions/mdpi}" in tx
    bib_idx = tx.find("\\begin{thebibliography}")
    body, bib_sec = tx[:bib_idx], tx[bib_idx:]
    assert "``" not in bib_sec, f"IEEE quoted title remained in {fn} bibliography!"
    bib_order = re.findall(r"\\bibitem\{([^}]+)\}", bib_sec)
    first_seen = []
    for m in re.finditer(r"\\cite[a-zA-Z*]*\{([^}]+)\}", body):
        for k in m.group(1).split(","):
            kk = k.strip()
            if kk and kk not in first_seen:
                first_seen.append(kk)
    assert bib_order == first_seen and len(bib_order) == exp_bib, f"Citation order mismatch in {fn}!"

mt = (MS / "main.tex").read_text(encoding="utf-8")
m_abs = re.search(r"\\abstract\{(.*?)\}\s*\n\\keyword\{", mt, flags=re.S)
assert m_abs is not None
pl = re.sub(r"\{,\}", ",", m_abs.group(1))
pl = re.sub(r"\\allowbreak\{\}", "", pl)
pl = re.sub(r"\\(?:textbf|texttt|emph|mathrm|mathsf|text)\{([^}]*)\}", r"\1", pl)
pl = re.sub(r"\\[a-zA-Z]+", " ", pl)
pl = re.sub(r"[~$\\{}]", " ", pl)
abs_words = len([w for w in pl.split() if any(c.isalnum() for c in w)])
assert 180 <= abs_words <= 230, f"Abstract word count {abs_words} outside MDPI target [180, 230]"

# 4. Verify Overleaf/Susy Source ZIP contains template.tex, main.tex, and Definitions/mdpi.cls
with zipfile.ZipFile(FIN / "CAPQ-Pareto-Source-FutureInternet-MDPI.zip", "r") as zf:
    znames = set(zf.namelist())
    assert {"template.tex", "main.tex", "supplement.tex", "Definitions/mdpi.cls"} <= znames

# 5. Cross-check raw CSV numerical invariants
with (EXP / "v11_cleanroom_repro/v14_p10_isolated_16campaigns_raw.csv").open("r", encoding="utf-8") as f:
    p10 = list(csv.DictReader(f))
assert sum(int(r["mm_det"]) for r in p10) == 1420 and sum(int(r["mm_deliv"]) for r in p10) == 1426
assert "99.30, 99.86" in mt and "25{,}008" in mt and "767" in mt

print(
    f"[V5 MDPI-ACS ZERO-TRUST SUITE PASS] {len(entries)} SHA-256 artifacts | "
    f"Abstract={abs_words} words | 35+4 sorted ACS refs (0 IEEE quotes, 0 order mismatch) | "
    "template.tex + Definitions/mdpi.cls verified!"
)
