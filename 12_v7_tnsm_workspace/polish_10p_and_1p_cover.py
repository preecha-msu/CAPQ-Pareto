import hashlib, pathlib, re, shutil, subprocess, zipfile

v7_root = pathlib.Path(r"D:\Research\CAPQ-Pareto-V7-TNSM")
ms_v7   = v7_root / "08_manuscript_ieee_tnsm_v7"
res_dir = pathlib.Path(r"D:\Research")
rex_v7  = res_dir / "CAPQ-Pareto-ReX-TNSM-V7"
wsl_ms  = "/mnt/d/Research/CAPQ-Pareto-V7-TNSM/08_manuscript_ieee_tnsm_v7"

# 1. ปรับช่องไฟ Float & Display Math มาตรฐาน IEEEtran ใน main.tex เพื่อดึง 30 บรรทัดเข้าหน้า 10
main_p = ms_v7 / "main.tex"
m_txt = main_p.read_text(encoding="utf-8")
float_tuning = (
    "\n% Clean IEEEtran float spacing for 10-page ComSoc/TNSM budget\n"
    "\\setlength{\\textfloatsep}{6.5pt plus 1.5pt minus 1.5pt}\n"
    "\\setlength{\\dbltextfloatsep}{6.5pt plus 1.5pt minus 1.5pt}\n"
    "\\setlength{\\floatsep}{5.0pt plus 1.0pt minus 1.0pt}\n"
    "\\setlength{\\dblfloatsep}{5.0pt plus 1.0pt minus 1.0pt}\n"
    "\\setlength{\\abovecaptionskip}{2.5pt}\n"
    "\\setlength{\\belowcaptionskip}{0pt}\n"
)
if "Clean IEEEtran float spacing" not in m_txt:
    m_txt = m_txt.replace(r"\begin{document}", float_tuning + r"\begin{document}", 1)
    main_p.write_text(m_txt, encoding="utf-8", newline="\n")

# 2. ปรับระยะขอบและช่องไฟของ cover_letter.tex ให้จบใน 1 หน้าคมกริบ
cov_p = ms_v7 / "cover_letter.tex"
c_txt = cov_p.read_text(encoding="utf-8")
c_txt = c_txt.replace(r"\documentclass[11pt]{article}", r"\documentclass[10pt]{article}")
c_txt = c_txt.replace(r"\usepackage[margin=1in]{geometry}", r"\usepackage[margin=0.78in]{geometry}")
c_txt = c_txt.replace(r"\vspace{10pt}", r"\vspace{4pt}").replace(r"\vspace{6pt}", r"\vspace{3pt}")
c_txt = c_txt.replace(r"\begin{enumerate}", "\\begin{enumerate}\\setlength{\\itemsep}{2pt}\\setlength{\\parskip}{0pt}")
cov_p.write_text(c_txt, encoding="utf-8", newline="\n")

# 3. คอมไพล์ใหม่ทั้ง 3 ฉบับและตรวจคุณภาพ 0.00pt Overfull
for doc, use_bib in [("main", True), ("supplement", False), ("cover_letter", False)]:
    bib_cmd = f"bibtex {doc} && " if use_bib else ""
    cmd = (
        f"set -e; cd '{wsl_ms}' && "
        f"pdflatex -interaction=nonstopmode -halt-on-error {doc}.tex >/dev/null && "
        f"{bib_cmd}"
        f"pdflatex -interaction=nonstopmode -halt-on-error {doc}.tex >/dev/null && "
        f"pdflatex -interaction=nonstopmode -halt-on-error {doc}.tex >/dev/null"
    )
    subprocess.run(["wsl", "-e", "bash", "-lc", cmd], check=True)
    log_txt = (ms_v7 / f"{doc}.log").read_text(encoding="utf-8", errors="ignore")
    pages = int(re.search(r"Output written on " + doc + r"\.pdf \((\d+) pages?", log_txt).group(1))
    over_h = [float(x) for x in re.findall(r"Overfull \\hbox \(([0-9.]+)pt too wide\)", log_txt)]
    over_v = [float(x) for x in re.findall(r"Overfull \\vbox \(([0-9.]+)pt too high\)", log_txt)]
    undef  = len(re.findall(r"LaTeX Warning: (?:Reference|Citation).*undefined", log_txt))
    print(f"[VERIFIED {doc + '.pdf':<18}] Pages={pages:2d} | MaxOverfullH={max(over_h, default=0.0):5.2f}pt | MaxOverfullV={max(over_v, default=0.0):5.2f}pt | Undefined={undef}")
    assert max(over_h, default=0.0) == 0.0 and max(over_v, default=0.0) == 0.0 and undef == 0
    if doc == "cover_letter":
        assert pages == 1, f"Expected 1-page cover letter, got {pages}"

# 4. อัปเดตไฟล์ส่งมอบทั้งหมดใน D:\Research\ และโฟลเดอร์ Flat ReX
out_main = res_dir / "CAPQ-Pareto-Main-IEEE-TNSM-V7.pdf"
out_supp = res_dir / "CAPQ-Pareto-Supplement-IEEE-TNSM-V7.pdf"
out_cov  = res_dir / "CAPQ-Pareto-Cover-Letter-IEEE-TNSM-V7.pdf"
out_png  = res_dir / "CAPQ-Pareto-Fig1-Preview-IEEE-TNSM-V7.png"
out_zip  = res_dir / "CAPQ-Pareto-Overleaf-IEEE-TNSM-V7.zip"
out_man  = res_dir / "CAPQ-Pareto-SHA256-Manifest-IEEE-TNSM-V7.txt"

shutil.copy2(ms_v7 / "main.pdf", out_main)
shutil.copy2(ms_v7 / "supplement.pdf", out_supp)
shutil.copy2(ms_v7 / "cover_letter.pdf", out_cov)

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

man_lines = ["# CAPQ-Pareto V7 (IEEE TNSM) Verified Submission Manifest (Zenodo DOI: 10.5281/zenodo.24575614)"]
for dp in [out_main, out_supp, out_cov, out_png, out_zip]:
    man_lines.append(f"{sha64(dp)}  {dp.name}")
out_man.write_text("\n".join(man_lines) + "\n", encoding="utf-8", newline="\n")
print("[ALL V7 TNSM DELIVERABLES REFRESHED OK]")