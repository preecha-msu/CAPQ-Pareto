import hashlib, pathlib, re, shutil, subprocess, zipfile

v7_root = pathlib.Path(r"D:\Research\CAPQ-Pareto-V7-TNSM")
ms_v7   = v7_root / "08_manuscript_ieee_tnsm_v7"
res_dir = pathlib.Path(r"D:\Research")
rex_v7  = res_dir / "CAPQ-Pareto-ReX-TNSM-V7"
wsl_ms  = "/mnt/d/Research/CAPQ-Pareto-V7-TNSM/08_manuscript_ieee_tnsm_v7"
main_p  = ms_v7 / "main.tex"

raw_tex = main_p.read_text(encoding="utf-8")
# ล้างบล็อกปรับช่องไฟเดิมออกก่อนเพื่อทดสอบค่าที่โปร่งและสมดุลที่สุด
base_tex = re.sub(
    r"\n% Clean IEEEtran float spacing.*?(?=\\begin\{document\})",
    "\n",
    raw_tex,
    flags=re.S,
)

chosen_stretch = None
for stretch in ["0.990", "0.985", "0.980", "0.975", "0.970", "0.965"]:
    tuning_blk = (
        "\n% Clean IEEEtran float & math spacing for 10-page ComSoc/TNSM budget\n"
        f"\\renewcommand{{\\baselinestretch}}{{{stretch}}}\n"
        "\\setlength{\\textfloatsep}{5.5pt plus 1.5pt minus 1.5pt}\n"
        "\\setlength{\\dbltextfloatsep}{5.5pt plus 1.5pt minus 1.5pt}\n"
        "\\setlength{\\floatsep}{4.5pt plus 1.0pt minus 1.0pt}\n"
        "\\setlength{\\dblfloatsep}{4.5pt plus 1.0pt minus 1.0pt}\n"
        "\\setlength{\\abovecaptionskip}{2.0pt}\n"
        "\\setlength{\\belowcaptionskip}{0pt}\n"
        "\\AtBeginDocument{%\n"
        "  \\setlength{\\abovedisplayskip}{4.5pt plus 1.5pt minus 1.5pt}%\n"
        "  \\setlength{\\belowdisplayskip}{4.5pt plus 1.5pt minus 1.5pt}%\n"
        "}\n"
    )
    cand_tex = base_tex.replace(r"\begin{document}", tuning_blk + r"\begin{document}", 1)
    main_p.write_text(cand_tex, encoding="utf-8", newline="\n")
    cmd = (
        f"set -e; cd '{wsl_ms}' && "
        f"pdflatex -interaction=nonstopmode -halt-on-error main.tex >/dev/null && "
        f"pdflatex -interaction=nonstopmode -halt-on-error main.tex >/dev/null"
    )
    subprocess.run(["wsl", "-e", "bash", "-lc", cmd], check=True)
    log_txt = (ms_v7 / "main.log").read_text(encoding="utf-8", errors="ignore")
    pages = int(re.search(r"Output written on main\.pdf \((\d+) pages?", log_txt).group(1))
    over_h = max([float(x) for x in re.findall(r"Overfull \\hbox \(([0-9.]+)pt too wide\)", log_txt)], default=0.0)
    over_v = max([float(x) for x in re.findall(r"Overfull \\vbox \(([0-9.]+)pt too high\)", log_txt)], default=0.0)
    undef  = len(re.findall(r"LaTeX Warning: (?:Reference|Citation).*undefined", log_txt))
    print(f"  [PROBE stretch={stretch}] Pages={pages} | MaxOverfullH={over_h:.2f}pt | MaxOverfullV={over_v:.2f}pt | Undefined={undef}")
    if pages <= 10 and over_h == 0.0 and over_v == 0.0 and undef == 0:
        chosen_stretch = stretch
        break

assert chosen_stretch is not None, "Could not fit into 10 pages cleanly"
print(f"[LOCKED OPTIMAL 10-PAGE LAYOUT] baselinestretch={chosen_stretch} -> 10 pages ($0 MOPC), 0.00pt Overfull!")

# อัปเดตไฟล์ส่งมอบทั้งหมดใน D:\Research\ และโฟลเดอร์ Flat ReX ให้ตรงกับฉบับ 10 หน้า
out_main = res_dir / "CAPQ-Pareto-Main-IEEE-TNSM-V7.pdf"
out_supp = res_dir / "CAPQ-Pareto-Supplement-IEEE-TNSM-V7.pdf"
out_cov  = res_dir / "CAPQ-Pareto-Cover-Letter-IEEE-TNSM-V7.pdf"
out_png  = res_dir / "CAPQ-Pareto-Fig1-Preview-IEEE-TNSM-V7.png"
out_zip  = res_dir / "CAPQ-Pareto-Overleaf-IEEE-TNSM-V7.zip"
out_man  = res_dir / "CAPQ-Pareto-SHA256-Manifest-IEEE-TNSM-V7.txt"

shutil.copy2(ms_v7 / "main.pdf", out_main)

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

def sha64(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()

man_lines = ["# CAPQ-Pareto V7 (IEEE TNSM 10-Page Edition) Verified Manifest (Zenodo DOI: 10.5281/zenodo.24575614)"]
print("\n=== FINAL 10-PAGE IEEE TNSM V7 DELIVERABLES IN D:\\Research ===")
for dp in [out_main, out_supp, out_cov, out_png, out_zip]:
    h = sha64(dp)
    man_lines.append(f"{h}  {dp.name}")
    print(f"  {dp.name:<46} | {dp.stat().st_size:10,d} B | SHA256={h[:16]}...")
out_man.write_text("\n".join(man_lines) + "\n", encoding="utf-8", newline="\n")