import hashlib, pathlib, re, shutil, subprocess, zipfile

v7_root = pathlib.Path(r"D:\Research\CAPQ-Pareto-V7-TNSM")
ms_v7   = v7_root / "08_manuscript_ieee_tnsm_v7"
res_dir = pathlib.Path(r"D:\Research")
rex_v7  = res_dir / "CAPQ-Pareto-ReX-TNSM-V7"
wsl_ms  = "/mnt/d/Research/CAPQ-Pareto-V7-TNSM/08_manuscript_ieee_tnsm_v7"
main_p  = ms_v7 / "main.tex"

# 1. ตรวจข้อความหน้า 1 ของ main.pdf ด้วย UTF-8 ยืนยันว่าไม่มีการซ้อนทับ
p1_txt = subprocess.check_output(
    ["wsl", "-e", "pdftotext", "-f", "1", "-l", "1", f"{wsl_ms}/main.pdf", "-"],
    encoding="utf-8",
    errors="replace",
)
p1_up = p1_txt.upper().replace("-\n", "-")
assert "SLA-AWARE" in p1_up and "INTRODUCTION" in p1_up, "Page 1 heading check failed!"
assert not any("SLA-AWARE" in ln and "INTRODUCTION" in ln for ln in p1_txt.upper().splitlines()), "Heading still overlaps Index Terms!"
for ln in p1_txt.splitlines():
    if any(k in ln.upper() for k in ("INDEX TERMS", "SLA-AWARE", "INTRODUCTION")):
        print("  [PAGE 1 LINE]", ln)
assert r"\IEEEraisesectionheading" not in main_p.read_text(encoding="utf-8")
print("[VERIFIED PAGE 1 UTF-8] 'SLA-aware' and 'I. INTRODUCTION' cleanly separated!")

# 2. คอมไพล์ supplement.pdf (ลิงก์คลังหลักสะอาดไร้ /tree/v6)
subprocess.run(
    ["wsl", "-e", "bash", "-lc", f"set -e; cd '{wsl_ms}' && pdflatex -interaction=nonstopmode -halt-on-error supplement.tex >/dev/null && pdflatex -interaction=nonstopmode -halt-on-error supplement.tex >/dev/null"],
    check=True,
)
s_log = (ms_v7 / "supplement.log").read_text(encoding="utf-8", errors="ignore")
s_pg  = int(re.search(r"Output written on supplement\.pdf \((\d+) pages?", s_log).group(1))
s_oh  = max([float(x) for x in re.findall(r"Overfull \\hbox \(([0-9.]+)pt too wide\)", s_log)], default=0.0)
print(f"[VERIFIED supplement.pdf] Pages={s_pg} | MaxOverfullH={s_oh:.2f}pt")
assert s_pg == 5 and s_oh == 0.0

# 3. คัดลอก PDF, Overleaf ZIP และอัปเดต Flat ReX ใน D:\Research\ ให้เป็นชุดล่าสุดทั้งหมด
out_main = res_dir / "CAPQ-Pareto-Main-IEEE-TNSM-V7.pdf"
out_supp = res_dir / "CAPQ-Pareto-Supplement-IEEE-TNSM-V7.pdf"
out_cov  = res_dir / "CAPQ-Pareto-Cover-Letter-IEEE-TNSM-V7.pdf"
out_png  = res_dir / "CAPQ-Pareto-Fig1-Preview-IEEE-TNSM-V7.png"
out_zip  = res_dir / "CAPQ-Pareto-Overleaf-IEEE-TNSM-V7.zip"
out_man  = res_dir / "CAPQ-Pareto-SHA256-Manifest-IEEE-TNSM-V7.txt"

shutil.copy2(ms_v7 / "main.pdf", out_main)
shutil.copy2(ms_v7 / "supplement.pdf", out_supp)

with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
    for fn in ("main.tex", "supplement.tex", "references.bib", "cover_letter.tex"):
        zf.write(ms_v7 / fn, arcname=fn)
    for tf in sorted((ms_v7 / "tables").glob("*.tex")):
        zf.write(tf, arcname="tables/" + tf.name)
    for ff in sorted((ms_v7 / "figures").glob("*.pdf")):
        if not any(old_tok in ff.name for old_tok in ("_v4_", "_v5_")):
            zf.write(ff, arcname="figures/" + ff.name)

def inline_inputs(tex_str: str, base_dir: pathlib.Path) -> str:
    out_lines = []
    for line in tex_str.splitlines():
        if "\\input{" in line.split("%", 1)[0]:
            line = re.sub(
                r"\\input\{([^}]+)\}",
                lambda m: inline_inputs((base_dir / (m.group(1).strip() if (base_dir / m.group(1).strip()).is_file() else m.group(1).strip() + ".tex")).read_text(encoding="utf-8").rstrip(), base_dir),
                line,
            )
        out_lines.append(line)
    return "\n".join(out_lines) + "\n"

flat_tex = inline_inputs(main_p.read_text(encoding="utf-8"), ms_v7)
flat_tex = re.sub(r"(\\includegraphics(?:\[[^\]]*\])?\{)(?:figures/)?([^}]+)(\})", r"\1\2\3", flat_tex)
(rex_v7 / "main.tex").write_text(flat_tex, encoding="utf-8", newline="\n")
shutil.copy2(ms_v7 / "figures" / "fig6_factorial_and_leakage_audit.pdf", rex_v7 / "latex_support_files" / "fig6_factorial_and_leakage_audit.pdf")

def sha64(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()

man_lines = ["# CAPQ-Pareto V7 (IEEE TNSM 10-Page Final) Verified Manifest (Zenodo DOI: 10.5281/zenodo.24575614)"]
print("\n=== READY FOR UPLOAD IN D:\\Research ===")
for dp in [out_main, out_supp, out_cov, out_png, out_zip]:
    h = sha64(dp)
    man_lines.append(f"{h}  {dp.name}")
    print(f"  {dp.name:<46} | {dp.stat().st_size:10,d} B | SHA256={h[:16]}...")
out_man.write_text("\n".join(man_lines) + "\n", encoding="utf-8", newline="\n")