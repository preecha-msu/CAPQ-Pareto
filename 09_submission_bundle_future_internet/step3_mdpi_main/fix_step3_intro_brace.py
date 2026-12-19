from pathlib import Path
import re

p = Path(r"D:\Research\CAPQ-Pareto-FutureInternet\08_manuscript_future_internet\main_mdpi.tex")
txt = p.read_text(encoding="utf-8")
txt_new, n = re.subn(r"(\\label\{sec:intro\})\s*\}+", r"\1", txt, count=1)
assert n == 1, f"Expected 1 stray brace after \\label{{sec:intro}}, got {n}"
p.write_text(txt_new, encoding="utf-8", newline="\n")
print(f"[FIXED] Removed stray brace after \\label{{sec:intro}} (count={n})")