from __future__ import annotations
import subprocess
from pathlib import Path
import matplotlib.image as mpimg
import numpy as np

ROOT = Path(r"D:\Research\CAPQ-Pareto-V8-TDSC")
MS = ROOT / "08_manuscript_ieee_tdsc_v8"
OUT = MS / "visual_page_audit_png"
OUT.mkdir(parents=True, exist_ok=True)
for old_png in OUT.glob("*.png"):
    old_png.unlink()

s_ms = MS.resolve().as_posix()
w_ms = f"/mnt/{s_ms[0].lower()}{s_ms[2:]}"
w_out = f"{w_ms}/visual_page_audit_png"

subprocess.run(["wsl", "-e", "pdftoppm", "-png", "-r", "200", f"{w_ms}/main.pdf", f"{w_out}/main_page"], check=True)
subprocess.run(["wsl", "-e", "pdftoppm", "-png", "-r", "150", f"{w_ms}/supplement.pdf", f"{w_out}/supp_page"], check=True)

main_pngs = sorted(OUT.glob("main_page-*.png"))
supp_pngs = sorted(OUT.glob("supp_page-*.png"))
assert len(main_pngs) == 10, f"Expected 10 rendered main PNG pages, got {len(main_pngs)}"
assert len(supp_pngs) == 12, f"Expected 12 rendered supplement PNG pages, got {len(supp_pngs)}"

print("=== [STEP 4.1] PIXEL-LEVEL PAGE MARGIN & NON-BLANK VISUAL AUDIT (MAIN 10 PAGES @ 200 DPI) ===")
for idx, p in enumerate(main_pngs, 1):
    img = mpimg.imread(str(p))
    gray = img[..., :3].mean(axis=2) if img.ndim == 3 else img
    h, w = gray.shape
    # Outer 12-pixel physical paper edge must remain pure white (zero clipped glyphs/boxes bleeding off page!)
    edge_bleed = int(((gray[:12, :] < 0.85).sum()) + ((gray[-12:, :] < 0.85).sum()) +
                     ((gray[:, :12] < 0.85).sum()) + ((gray[:, -12:] < 0.85).sum()))
    ink_ratio = 100.0 * float((gray < 0.85).sum()) / float(h * w)
    assert edge_bleed == 0, f"Page {idx} ({p.name}) has {edge_bleed} dark pixels bleeding into outer physical margin!"
    assert 4.0 <= ink_ratio <= 35.0, f"Page {idx} abnormal ink density {ink_ratio:.2f}%!"
    print(f"  Page {idx:02d} ({p.name}: {w}x{h}px) | Outer-Edge Bleed = {edge_bleed} px | Ink Density = {ink_ratio:5.2f}% [CLEAN]")

print(f"[VISUAL PNG EXPORT READY] All 10 main pages + 12 supplement pages saved in: {OUT}")