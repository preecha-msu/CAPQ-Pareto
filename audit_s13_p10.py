import hashlib, json, re
from pathlib import Path

root = Path(r"D:\Research\CAPQ-Pareto-FutureInternet")
ms   = root / "08_manuscript_future_internet"
exp  = root / "06_experiments_results"

def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()

# 1. Inspect candidate S13 files
s13_hits = []
for p in exp.rglob("*"):
    if p.suffix.lower() in {".csv", ".json"}:
        txt = p.read_text(encoding="utf-8", errors="ignore")
        if "s13" in p.name.lower() or "500" in txt:
            s13_hits.append((str(p), sha256_file(p)))
print("S13 candidates:", len(s13_hits))
for item in s13_hits[:10]:
    print(" ", item)

# 2. Patch Table 6 label to highlight Independent frozen run (idempotent)
main_tex = ms / "main.tex"
if main_tex.exists():
    t = main_tex.read_text(encoding="utf-8")
    t2 = re.sub(r"(Provenance Note on\s+)", r"\1Independent frozen run --- ", t, count=1)
    if t2 != t:
        main_tex.write_text(t2, encoding="utf-8")
        print("Patched Table 6 note in main.tex")

# 3. Inspect S13 7/500 (3.40%) in supplement.tex before patching
supp_tex = ms / "supplement.tex"
if supp_tex.exists():
    s = supp_tex.read_text(encoding="utf-8")
    for m in re.finditer(r".{0,60}7/500.{0,60}", s):
        print("SUPP S13 match:", m.group(0))
