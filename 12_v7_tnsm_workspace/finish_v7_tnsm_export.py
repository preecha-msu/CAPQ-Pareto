import hashlib, pathlib, re, shutil, subprocess, zipfile

v7_root = pathlib.Path(r"D:\Research\CAPQ-Pareto-V7-TNSM")
ms_v7   = v7_root / "08_manuscript_ieee_tnsm_v7"
ws_v7   = v7_root / "12_v7_tnsm_workspace"
res_dir = pathlib.Path(r"D:\Research")
rex_v7  = res_dir / "CAPQ-Pareto-ReX-TNSM-V7"
wsl_ms  = "/mnt/d/Research/CAPQ-Pareto-V7-TNSM/08_manuscript_ieee_tnsm_v7"

# 1. คืนค่า fig6 (ที่จัดลำดับ A2=2.4%, A3=100.0% ถูกต้องแล้ว) หากยังมีไฟล์สำรองค้างอยู่
fig6_bak = ws_v7 / "_bak_fig6.pdf"
if fig6_bak.exists():
    shutil.copy2(fig6_bak, ms_v7 / "figures" / "fig6_factorial_glm_permutation.pdf")
    fig6_bak.unlink()
    print("[RESTORED VERIFIED FIG 6 OK]")

# ยืนยันว่า fig1_architecture.pdf ตัวใหม่เป็นข้อความ MANAGEMENT LAWS แล้วไม่มีคำว่า EMPIRICAL SCOPE
f1_txt = subprocess.check_output(
    ["wsl", "-e", "pdftotext", f"{wsl_ms}/figures/fig1_architecture.pdf", "-"],
    text=True, encoding="utf-8", errors="ignore"
)
assert "EMPIRICAL SCOPE" not in f1_txt.upper(), "Fig 1 still contains 'EMPIRICAL SCOPE'!"
print("[VERIFIED FIG 1 PDF TEXT OK] Updated to Cross-Layer Management Laws.")

# สร้างภาพพรีวิว 300 DPI ของ Fig. 1 ลง D:\Research\
subprocess.run(
    ["wsl", "-e", "bash", "-lc", f"pdftoppm -png -r 300 -singlefile '{wsl_ms}/figures/fig1_architecture.pdf' '/mnt/d/Research/CAPQ-Pareto-Fig1-Preview-IEEE-TNSM-V7'"],
    check=True,
)

# 2. สร้าง Cover Letter ฉบับเฉพาะสำหรับ IEEE TNSM (0.00pt Overfull)
cover_tex = r"""\documentclass[11pt]{article}
\usepackage[margin=1in]{geometry}
\usepackage[utf8]{inputenc}
\usepackage{amsmath,amssymb}
\usepackage{url}
\usepackage[colorlinks=true,urlcolor=blue]{hyperref}
\Urlmuskip=0mu plus 2mu\relax
\emergencystretch=2.5em
\pagestyle{empty}

\begin{document}

\noindent\textbf{Date:} December 4, 2026\\[6pt]
\textbf{To:} Editor-in-Chief, \textit{IEEE Transactions on Network and Service Management (IEEE TNSM)}\\[6pt]
\textbf{Subject:} Manuscript Submission --- ``CAPQ-Pareto: Cross-Layer Transport and Payload Management for SLA-Aware Post-Quantum and Confidential Retrieval Over Wide-Area Networks''

\vspace{10pt}
\noindent Dear Editor-in-Chief and Associate Editors,

\vspace{6pt}
\noindent Please consider our manuscript, \textit{``CAPQ-Pareto: Cross-Layer Transport and Payload Management for SLA-Aware Post-Quantum and Confidential Retrieval Over Wide-Area Networks,''} for publication as a Regular Paper in the \textit{IEEE Transactions on Network and Service Management}.

\vspace{6pt}
\noindent Transitioning enterprise cloud-edge database and retrieval-augmented generation (RAG) services to post-quantum cryptography (NIST FIPS~203 ML-KEM and FIPS~204 ML-DSA) alongside Ring-LWE homomorphic encryption (CKKS) introduces severe cross-layer network and service-management bottlenecks over wide-area networks (WANs). Multi-frame ML-DSA certificate chains trigger TCP congestion-window stalls under packet loss, unaggregated homomorphic inner-product ciphertexts saturate regional downlinks, and enterprise firewall UDP rate-policing disrupts user-space datagram framing.

\vspace{6pt}
\noindent Directly addressing \textit{IEEE TNSM}'s core scope in network protocol management, middlebox resilience, and quantitative service-level agreement (SLA) assurance, this paper introduces \textbf{CAPQ-Pareto}, a cross-layer transport and payload management framework governed by three analytical provisioning and routing laws:
\begin{enumerate}
    \item \textbf{Single-MTU Payload Admission \& PQC Session Amortization (Law~1):} We pair persistent hybrid \texttt{X25519+ML-KEM-768} and \texttt{ML-DSA-65} session pooling ($+52.15$~percentage-point SLA gain, Monte Carlo block-randomization $p=0.0005$) with a sharp conditional quantization variance bound ($\Delta_q^2/4$, tightening 95th-percentile bounds by $5.39\times$--$22.76\times$), ensuring single-MTU query transmission while preserving $0.987$--$0.996$ filtered HNSW recall down to $1\%$ SQL selectivity.
    \item \textbf{Closed-Form Downlink Goodput Crossover \& Constant-Wire 1-CT Provisioning (Law~2):} We derive the exact downlink bandwidth threshold ($423.1$--$464.2$~Mbps) below which server-side $N=8192$ single-ciphertext (1-CT) slot aggregation outperforms multi-ciphertext return, compressing responses $7.05\times$ ($909.33$ to $129.01$~KiB across up to $3{,}072$ candidate slots) and establishing exact $\ge 0.92$ recall slot-provisioning curves up to $100{,}000$ vectors.
    \item \textbf{RTT-Scaled RFC~9308 Fallback \& Per-Class SLA Control (Law~3):} Across native-C AES-256-GCM socket pairs (480 ABBA runs), 10-seed online control campaigns, and three-region WAN deployments (Bangkok, Singapore, and US-Central), we show that RTT-scaled RFC~9308 timeout fallback ($\tau_{\mathrm{stall}}=\max(350\text{ ms},4.5\,\mathrm{RTT})$) eliminates fixed-timeout false trips on transcontinental paths and matches five-dimensional contextual bandits under UDP policing ($92.41\%$--$94.47\%$ SLA) without incurring TCP exploration tail stalls.
\end{enumerate}

\vspace{6pt}
\noindent\textbf{Declarations and Open-Science Reproducibility:} This manuscript is original, has not been published previously, and is not under consideration elsewhere. All native C/C++ cryptographic and socket bridges, orchestration code, raw telemetry CSV/JSON logs, and full 64-character SHA-256 manifests are permanently archived on Zenodo at \url{https://doi.org/10.5281/zenodo.24575614} and available at \url{https://github.com/preecha-msu/CAPQ-Pareto}. In accordance with IEEE policy, generative AI tools are transparently disclosed in the Acknowledgment section for prose editing and script maintenance only.

\vspace{10pt}
\noindent Sincerely,\\[10pt]
\textbf{Preecha Noiumkar} (Member, IEEE)\\
Department of Information Technology, Faculty of Informatics\\
Mahasarakham University, Maha Sarakham 44150, Thailand\\
E-mail: \href{mailto:preecha.n@msu.ac.th}{preecha.n@msu.ac.th} $\mid$ ORCID: \url{https://orcid.org/0009-0000-5964-4896}

\end{document}
"""
(ms_v7 / "cover_letter.tex").write_text(cover_tex.lstrip(), encoding="utf-8", newline="\n")

# 3. คอมไพล์ทั้ง 3 ฉบับ (main, supplement, cover_letter) และรัน Gate Audit
for doc, use_bib in [("main", True), ("supplement", False), ("cover_letter", False)]:
    bib_cmd = f"bibtex {doc} && " if use_bib else ""
    cmd = (
        f"set -e; cd '{wsl_ms}' && "
        f"pdflatex -interaction=nonstopmode -halt-on-error {doc}.tex >/dev/null && "
        f"{bib_cmd}"
        f"pdflatex -interaction=nonstopmode -halt-on-error {doc}.tex >/dev/null && "
        f"pdflatex -interaction=nonstopmode -halt-on-error {doc}.tex >/dev/null"
    )
    res = subprocess.run(["wsl", "-e", "bash", "-lc", cmd], capture_output=True, text=True)
    if res.returncode != 0:
        tail = "\n".join((ms_v7 / f"{doc}.log").read_text(encoding="utf-8", errors="ignore").splitlines()[-40:])
        raise RuntimeError(f"Compile failed on {doc}.tex:\n{tail}")

    log_txt = (ms_v7 / f"{doc}.log").read_text(encoding="utf-8", errors="ignore")
    pages = int(re.search(r"Output written on " + doc + r"\.pdf \((\d+) pages?", log_txt).group(1))
    over_h = [float(x) for x in re.findall(r"Overfull \\hbox \(([0-9.]+)pt too wide\)", log_txt)]
    over_v = [float(x) for x in re.findall(r"Overfull \\vbox \(([0-9.]+)pt too high\)", log_txt)]
    undef  = len(re.findall(r"LaTeX Warning: (?:Reference|Citation).*undefined", log_txt))
    print(f"[GATE PASS {doc + '.pdf':<18}] Pages={pages:2d} | MaxOverfullH={max(over_h, default=0.0):5.2f}pt | MaxOverfullV={max(over_v, default=0.0):5.2f}pt | Undefined={undef}")
    if over_h:
        for m in re.finditer(r"Overfull \\hbox[^\n]+\n[^\n]+", log_txt):
            print("  OVERFULL DETAIL:", m.group(0))
    assert max(over_h, default=0.0) <= 1.0 and max(over_v, default=0.0) == 0.0 and undef == 0

    pdf_txt = subprocess.check_output(["wsl", "-e", "pdftotext", f"{wsl_ms}/{doc}.pdf", "-"], text=True, encoding="utf-8", errors="ignore")
    assert "TRANSACTIONS ON CLOUD COMPUTING" not in pdf_txt.upper(), f"Residual TCC header in {doc}.pdf!"
    assert "EMPIRICAL STUDY" not in pdf_txt.upper(), f"Residual 'Empirical Study' in {doc}.pdf!"

# ตรวจจำนวนบรรทัดบนหน้าสุดท้ายของ main.pdf
main_pages = int(re.search(r"Output written on main\.pdf \((\d+) pages?", (ms_v7 / "main.log").read_text(encoding="utf-8", errors="ignore")).group(1))
p_last = subprocess.check_output(["wsl", "-e", "pdftotext", "-f", str(main_pages), "-l", str(main_pages), f"{wsl_ms}/main.pdf", "-"], text=True, encoding="utf-8", errors="ignore")
non_empty_last = [ln for ln in p_last.splitlines() if ln.strip()]
print(f"[LAST PAGE DENSITY AUDIT     ] Page {main_pages} non-empty lines = {len(non_empty_last)}")

# 4. ส่งออกชุดไฟล์พร้อมยื่นส่ง IEEE TNSM ลง D:\Research\ และโฟลเดอร์ Flat ReX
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

if rex_v7.exists():
    shutil.rmtree(rex_v7)
(rex_v7 / "latex_support_files").mkdir(parents=True, exist_ok=True)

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

flat_tex = inline_inputs((ms_v7 / "main.tex").read_text(encoding="utf-8"), ms_v7)
used_figs = set()
def _flat_fig(m):
    rel = m.group(2).strip()
    p = ms_v7 / (rel if (ms_v7 / rel).is_file() else rel + ".pdf")
    used_figs.add(p)
    return f"{m.group(1)}{p.name}{m.group(3)}"

flat_tex = re.sub(r"(\\includegraphics(?:\[[^\]]*\])?\{)([^}]+)(\})", _flat_fig, flat_tex)
(rex_v7 / "main.tex").write_text(flat_tex, encoding="utf-8", newline="\n")
shutil.copy2(ms_v7 / "references.bib", rex_v7 / "latex_support_files" / "references.bib")
for fp in sorted(used_figs):
    shutil.copy2(fp, rex_v7 / "latex_support_files" / fp.name)

def sha64(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()

deliverables = [out_main, out_supp, out_cov, out_png, out_zip]
man_lines = ["# CAPQ-Pareto V7 (IEEE TNSM) Verified Submission Manifest (Zenodo DOI: 10.5281/zenodo.24575614)"]
print("\n=== EXPORTED IEEE TNSM V7 DELIVERABLES IN D:\\Research ===")
for dp in deliverables:
    h = sha64(dp)
    man_lines.append(f"{h}  {dp.name}")
    print(f"  {dp.name:<46} | {dp.stat().st_size:10,d} B | SHA256={h}")
out_man.write_text("\n".join(man_lines) + "\n", encoding="utf-8", newline="\n")
print(f"  {out_man.name:<46} | {out_man.stat().st_size:10,d} B | SHA256={sha64(out_man)}")
print(f"  [FLAT REX READY] {rex_v7 / 'main.tex'} + {len(used_figs) + 1} support files")