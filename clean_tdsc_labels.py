from pathlib import Path
import re

root = Path(r"D:\Research\CAPQ-Pareto-FutureInternet\08_manuscript_future_internet")

# 1. Clean IEEE header/markboth/old branch URL in supplement.tex
supp = root / "supplement.tex"
s = supp.read_text(encoding="utf-8")
s = re.sub(r"^\\author\{.*?\n", "", s, count=1, flags=re.M)
s = re.sub(r"^Repository:.*tree/tdsc-submission-v10.*\n", "", s, count=1, flags=re.M)
s = re.sub(r"^\\markboth\{IEEE TRANSACTIONS.*?\n", "", s, count=1, flags=re.M)
s = s.replace("IEEEtran.bst", "mdpi-ref")
supp.write_text(s, encoding="utf-8", newline="\n")

# 2. Rename legacy table labels across .tex files consistently
repls = [
    ("tab:crossover_tdsc", "tab:crossover_retrieval"),
    ("tab:v8_tdsc_audit", "tab:v8_security_audit"),
]
for p in list(root.glob("*.tex")) + list((root / "tables_mdpi").glob("*.tex")):
    if p.exists():
        t = p.read_text(encoding="utf-8")
        for a, b in repls:
            t = t.replace(a, b)
        t = t.replace("IEEEtran.bst", "mdpi-ref")
        p.write_text(t, encoding="utf-8", newline="\n")
print("Patched headers & labels.")
