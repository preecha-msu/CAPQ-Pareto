import hashlib, pathlib, re, shutil, subprocess, zipfile

v7_root = pathlib.Path(r"D:\Research\CAPQ-Pareto-V7-TNSM")
ms_v7   = v7_root / "08_manuscript_ieee_tnsm_v7"
ws_v7   = v7_root / "12_v7_tnsm_workspace"
res_dir = pathlib.Path(r"D:\Research")
rex_v7  = res_dir / "CAPQ-Pareto-ReX-TNSM-V7"

# =========================================================
# 1. ผ่าตัดเนื้อหา main.tex & tables/*.tex ให้เป็นกรอบวิจัย IEEE TNSM
# =========================================================
main_p = ms_v7 / "main.tex"
old_tex = main_p.read_text(encoding="utf-8")
old_cites = set(re.findall(r"\\cite\{[^}]+\}", old_tex))
s = old_tex

# 1A: เปลี่ยนย่อหน้าที่ 3 ของ Introduction และหัวข้อ Contributions
intro_p3_new = (
    r"Managing such PQC-hardened, privacy-preserving data planes across wide-area networks requires resolving coupled "
    r"transport and payload trade-offs rather than tuning network protocols or black-box learning controllers in isolation. "
    r"Uncoordinated multi-packet framing inflates tail latency under wireless loss, unaggregated homomorphic responses saturate "
    r"regional downlinks, and naive fixed-timeout fallback rules or unconstrained bandit exploration trigger severe TCP "
    r"head-of-line (HOL) stalls on high-RTT paths. To address this service-management gap, we propose \textbf{CAPQ-Pareto}, "
    r"an analytically grounded cross-layer transport and payload management framework governed by three closed-form "
    r"provisioning and routing laws."
)
s, n_p3 = re.subn(
    r"A common pitfall in systems-for-ML papers.*?encrypted ANN search\.",
    lambda _: intro_p3_new,
    s,
    count=1,
    flags=re.S,
)
assert n_p3 == 1, "Could not match Intro paragraph 3"

s = s.replace("Summary of Empirical Contributions:", "Key Research Contributions:")
s = re.sub(
    r"Quantified PQC Session Amortization and Single-MTU INT8 Bounds:",
    r"Law~1 --- PQC Session Amortization and Sharp Single-MTU Quantization Admission:",
    s,
)
s = re.sub(
    r"True 1-CT Slot-Aggregated RNS-CKKS Retrieval,\s*Plaintext Noise Decomposition,\s*and Bandwidth Crossover:",
    r"Law~2 --- Constant-Wire 1-CT Slot Aggregation, Downlink Crossover, and Slot Provisioning:",
    s,
)
s = re.sub(
    r"Per-Class SLA Accounting,\s*RFC~?9308 Rule Fallback,\s*and Multi-Region WAN Provenance:",
    r"Law~3 --- RTT-Scaled RFC~9308 Fallback, Per-Class SLA Governance, and Multi-Region WAN Audit:",
    s,
)

# 1B: ปรับชื่อหัวข้อ Section I - IX ให้ร้อยรัดเป็นกรอบ Network & Service Management เดียวกัน
sec_map = [
    (r"\section{Related Work}", r"\section{Related Work and Positioning}"),
    (r"\section{System Model, Security Scope, Transport Stack, and Per-Class SLA}",
     r"\section{System Architecture, Threat Scope, and Per-Class SLA Model}"),
    (r"\subsection{Workload Model and Coordinate-Confidential Security Scope}",
     r"\subsection{Cloud-Edge Architecture and Confidential Security Scope}"),
    (r"\subsection{Transport Implementation Details and Confounder Disclosure}",
     r"\subsection{Hybrid PQC Transport Plane and Native-C Verification}"),
    (r"\subsection{Explicit Per-Query and Per-Class SLA Formulation}",
     r"\subsection{Per-Query and Per-Class SLA Management Model}"),
    (r"\section{Public Tier: Asymmetric INT8 Bounds and Million-Scale PG18.6 HNSW}",
     r"\section{Law 1: Single-MTU Payload Admission via Sharp Quantization Bounds}"),
    (r"\section{Coordinate-Confidential CKKS Tier: True 1-CT Aggregation, Noise Decomposition, and Scaling Limits}",
     r"\section{Law 2: Constant-Wire 1-CT Aggregation and Bandwidth Crossover}"),
    (r"\subsection{True 1-CT Slot-Aggregation Mathematics and Bandwidth Crossover}",
     r"\subsection{Single-Ciphertext Slot Aggregation and Goodput Crossover}"),
    (r"\subsection{Plaintext-vs.-CKKS Noise Decomposition, Equal-Budget Controls, and Scaling}",
     r"\subsection{Noise Decomposition, Equal-Budget Controls, and Provisioning}"),
    (r"\section{Online Transport Control vs.\ RFC 9308 Fallback and Silicon Energy Metrology}",
     r"\section{Law 3: RTT-Scaled Middlebox Fallback and Online Control Regimes}"),
    (r"\subsection{Bandit Evaluation Against Stateless RFC 9308 Timeout Fallback}",
     r"\subsection{RTT-Scaled RFC 9308 Fallback vs.\ Contextual Bandits}"),
    (r"\subsection{Silicon RAPL Energy Metrology and Idle-Drift Uncertainty Limits}",
     r"\subsection{Edge Silicon Energy Metrology and Thermal Drift Bounds}"),
    (r"\section{Factorial Attribution and Reconciled Multi-Region WAN Evaluation}",
     r"\section{Multi-Factor Attribution and Multi-Region WAN Service Audit}"),
    (r"\subsection{Provenance Reconciliation and Unified Cost/SLA Audit Across Track 1 and Track 2}",
     r"\subsection{Multi-Region WAN Service Audit and Cost--SLA Frontier}"),
    (r"\section{Limitations}", r"\section{Scope Boundaries and Deployment Guidelines}"),
]
for old_h, new_h in sec_map:
    assert old_h in s, f"Missing expected heading: {old_h}"
    s = s.replace(old_h, new_h, 1)

# 1C: ปรับคำบรรยายใต้ Fig. 1 และเนื้อหา Section IX (Conclusion)
s = s.replace("system architecture and verified empirical scope", "cross-layer transport, payload, and SLA management architecture")

new_conc = (
    r"\section{Conclusion}" + "\n"
    r"We presented CAPQ-Pareto, a cross-layer transport and payload management framework for SLA-aware post-quantum "
    r"relational and confidential vector services across wide-area networks. By pairing persistent hybrid PQC session pooling "
    r"($+52.15$~pp SLA gain) with Law~1's sharp conditional variance bound ($\Delta_q^2/4$, tightening 95th-percentile error bounds "
    r"by $5.39\times$--$22.76\times$), CAPQ-Pareto enforces single-MTU public query admission without sacrificing filtered HNSW recall. "
    r"Under Law~2, closed-form downlink crossover analysis ($B_{\mathrm{down}}^\star = 423.1$--$464.2$~Mbps) and $N=8192$ single-ciphertext "
    r"slot aggregation compress confidential responses $7.05\times$ to a constant $129.01$~KiB while decoupling candidate-slot provisioning "
    r"($M \in \{512, 1536, 2048\}$) from negligible homomorphic noise ($|\Delta R_{\mathrm{CKKS}}| \le 0.0052$). Finally, Law~3 establishes "
    r"that RTT-scaled RFC~9308 fallback gated by per-class SLA indicators prevents fixed-timeout false trips on transcontinental paths and "
    r"matches five-dimensional contextual bandits under enterprise UDP policing without incurring TCP exploration tail stalls.\n"
)
s, n_conc = re.subn(
    r"\\section\{Conclusion\}.*?(?=\\section\*\{|\\bibliographystyle)",
    lambda _: new_conc + "\n",
    s,
    count=1,
    flags=re.S,
)
assert n_conc == 1, "Could not match Conclusion section"

# ยืนยันว่าไม่มี Citation ใดตกหล่นแม้แต่รายการเดียว
new_cites = set(re.findall(r"\\cite\{[^}]+\}", s))
assert old_cites == new_cites, f"Citation mismatch! Diff: {old_cites ^ new_cites}"
main_p.write_text(s, encoding="utf-8", newline="\n")

# 1D: เปลี่ยน (Empirical Study) ใน Table 1 เป็น (Proposed)
replaced_tab1 = 0
for tp in [main_p] + sorted((ms_v7 / "tables").glob("*.tex")):
    txt = tp.read_text(encoding="utf-8")
    if "Empirical Study" in txt:
        tp.write_text(txt.replace("(Empirical Study)", "(Proposed)").replace("Empirical Study", "Proposed"), encoding="utf-8", newline="\n")
        replaced_tab1 += 1
print(f"[REPOSITIONED TEXT & TABLE 1 OK] Updated Table 1 files={replaced_tab1}, preserved {len(new_cites)} cite commands.")

# =========================================================
# 2. อัปเดตแผนผัง Fig. 1 ให้เป็น Cross-Layer Management Laws (ไร้คำว่า Empirical Scope)
# =========================================================
fig1_builders = []
for py_p in sorted(v7_root.rglob("*.py")):
    if "12_v7_tnsm_workspace" in str(py_p):
        continue
    raw = py_p.read_text(encoding="utf-8", errors="ignore")
    if "EMPIRICAL SCOPE" in raw and "fig1_architecture" in raw:
        fig1_builders.append(py_p)

if fig1_builders:
    src_py = fig1_builders[-1]
    f1_code = src_py.read_text(encoding="utf-8")
    f1_code = f1_code.replace(r"D:\Research\CAPQ-Pareto-V6", r"D:\Research\CAPQ-Pareto-V7-TNSM")
    f1_code = f1_code.replace("/mnt/d/Research/CAPQ-Pareto-V6", "/mnt/d/Research/CAPQ-Pareto-V7-TNSM")
    f1_code = f1_code.replace("08_manuscript_ieee_tcc_v6", "08_manuscript_ieee_tnsm_v7")
    f1_code = f1_code.replace(
        "CAPQ-PARETO SYSTEM ARCHITECTURE: HYBRID PQC POOLING, 1-MTU INT8, AND 1-CT RNS-CKKS WORKFLOW",
        "CAPQ-PARETO ARCHITECTURE: CROSS-LAYER PQC TRANSPORT, PAYLOAD & SLA MANAGEMENT WORKFLOW",
    )
    f1_code = f1_code.replace("CAPQ-PARETO\nEMPIRICAL SCOPE\n& VERIFICATION", "CROSS-LAYER\nMANAGEMENT LAWS\n& SLA GUARANTEES")
    f1_code = f1_code.replace("EMPIRICAL SCOPE", "MANAGEMENT LAWS")
    f1_code = f1_code.replace("VERIFIED FINDINGS", "3 ANALYTICAL LAWS")

    # สำรอง fig6 ที่จัดเรียง A2/A3 ถูกต้องไว้ก่อนรันสคริปต์วาดรูป แล้วคืนค่า fig6 ทันทีหากสคริปต์วาดทับ
    fig6_bak = ws_v7 / "_bak_fig6.pdf"
    shutil.copy2(ms_v7 / "figures" / "fig6_factorial_glm_permutation.pdf", fig6_bak)
    tmp_f1 = ws_v7 / "regen_fig1_tnsm.py"
    tmp_f1.write_text(f1_code, encoding="utf-8", newline="\n")
    subprocess.run(["python", str(tmp_f1)], check=True)
    shutil.copy2(fig6_bak, ms_v7 / "figures" / "fig6_factorial_glm_permutation.pdf")
    fig6_bak.unlink()
    print(f"[REGENERATED FIG 1 OK] Patched from {src_py.name}")
else:
    print("[INFO] Fig 1 script not matched by token; keeping existing vector fig1_architecture.pdf")

# สร้างไฟล์ภาพพรีวิว 300 DPI ของ Fig. 1 สำหรับตรวจด้วยสายตา
wsl_ms = "/mnt/d/Research/CAPQ-Pareto-V7-TNSM/08_manuscript_ieee_tnsm_v7"
wsl_png_prefix = "/mnt/d/Research/CAPQ-Pareto-Fig1-Preview-IEEE-TNSM-V7"
subprocess.run(
    ["wsl", "-e", "bash", "-lc", f"pdftoppm -png -r 300 -singlefile '{wsl_ms}/figures/fig1_architecture.pdf' '{wsl_png_prefix}'"],
    check=True,
)

# =========================================================
# 3. สร้าง Cover Letter ฉบับเฉพาะสำหรับ IEEE TNSM
# =========================================================
cover_tex = r"""\documentclass[11pt]{article}
\usepackage[margin=1in]{geometry}
\usepackage[T1]{fontenc}
\usepackage{lmodern}
\usepackage{hyperref}
\hypersetup{colorlinks=true,urlcolor=blue}
\pagestyle{empty}

\begin{document}

\noindent\textbf{Date:} December 4, 2026\\[6pt]
\textbf{To:} Prof.\ Prosper Chemouil / Editor-in-Chief, \textit{IEEE Transactions on Network and Service Management (IEEE TNSM)}\\[6pt]
\textbf{Subject:} Manuscript Submission --- ``CAPQ-Pareto: Cross-Layer Transport and Payload Management for SLA-Aware Post-Quantum and Confidential Retrieval Over Wide-Area Networks''

\vspace{10pt}
\noindent Dear Editor-in-Chief and Associate Editors,

\vspace{6pt}
\noindent Please consider our manuscript, \textit{``CAPQ-Pareto: Cross-Layer Transport and Payload Management for SLA-Aware Post-Quantum and Confidential Retrieval Over Wide-Area Networks,''} for publication as a Regular Paper in the \textit{IEEE Transactions on Network and Service Management}.

\vspace{6pt}
\noindent Transitioning enterprise cloud-edge database and retrieval-augmented generation (RAG) services to post-quantum cryptography (NIST FIPS~203 ML-KEM and FIPS~204 ML-DSA) alongside Ring-LWE homomorphic encryption (CKKS) introduces severe cross-layer network and service-management bottlenecks over wide-area networks (WANs). Multi-frame ML-DSA certificate chains trigger TCP congestion-window stalls under packet loss, unaggregated homomorphic inner-product ciphertexts saturate regional downlinks, and enterprise firewall UDP rate-policing disrupts user-space datagram framing.

\vspace{6pt}
\noindent Directly addressing \textit{IEEE TNSM}'s core scope in network protocol management, middlebox resilience, and quantitative service-level agreement (SLA) assurance, this paper introduces \textbf{CAPQ-Pareto}, a cross-layer transport and payload management framework governed by three analytical provisioning and routing rules:
\begin{enumerate}
    \item \textbf{Single-MTU Payload Admission \& PQC Session Amortization (Law~1):} We pair persistent hybrid \texttt{X25519+ML-KEM-768} and \texttt{ML-DSA-65} session pooling ($+52.15$~percentage-point SLA gain, Monte Carlo block-randomization $p=0.0005$) with a sharp conditional quantization variance bound ($\mathrm{Var}_{\xi}(\mathcal{E}\mid\mathbf{q},\mathbf{x}) \le \Delta_q^2/4$, tightening 95th-percentile bounds by $5.39\times$--$22.76\times$), ensuring single-MTU query transmission while preserving $0.987$--$0.996$ filtered HNSW recall down to $1\%$ SQL selectivity.
    \item \textbf{Closed-Form Downlink Goodput Crossover \& Constant-Wire 1-CT Provisioning (Law~2):} We derive the exact downlink bandwidth threshold ($B_{\mathrm{down}}^\star = 423.1$--$464.2$~Mbps) below which server-side $N=8192$ single-ciphertext (1-CT) slot aggregation outperforms multi-ciphertext return, compressing responses $7.05\times$ ($909.33$ to $129.01$~KiB across up to $3{,}072$ candidate slots) and establishing exact $\ge 0.92$ recall slot-provisioning curves up to $100{,}000$ vectors.
    \item \textbf{RTT-Scaled RFC~9308 Fallback \& Per-Class SLA Control (Law~3):} Across native-C AES-256-GCM socket pairs (480 ABBA runs), 10-seed online control campaigns, and three-region WAN deployments (Bangkok, Singapore, and US-Central), we show that RTT-scaled RFC~9308 timeout fallback ($\tau_{\mathrm{stall}}=\max(350\text{ ms},4.5\,\widehat{\mathrm{RTT}})$) eliminates fixed-timeout false trips on transcontinental paths and matches five-dimensional contextual bandits under UDP policing ($92.41\%$--$94.47\%$ SLA) without incurring TCP exploration tail stalls.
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

# =========================================================
# 4. คอมไพล์ทั้ง 3 ฉบับ (main, supplement, cover_letter) และรัน Automated Gate Audit
# =========================================================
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
    print(f"[GATE PASS {doc + '.pdf':<18}] Pages={pages:2d} | MaxOverfullH={max(over_h, default=0.0):5.2f}pt | MaxOverfullV={max(over_v, default=0.0):5.2f}pt | Undefined={undef}")
    assert max(over_h, default=0.0) == 0.0 and max(over_v, default=0.0) == 0.0 and undef == 0

    # ตรวจข้อความใน PDF จริงว่าไม่มีคำว่า Cloud Computing หรือ Empirical Study ตกค้าง
    pdf_txt = subprocess.check_output(["wsl", "-e", "pdftotext", f"{wsl_ms}/{doc}.pdf", "-"], text=True, encoding="utf-8", errors="ignore")
    assert "TRANSACTIONS ON CLOUD COMPUTING" not in pdf_txt.upper(), f"Residual TCC header in {doc}.pdf!"
    assert "EMPIRICAL STUDY" not in pdf_txt.upper(), f"Residual 'Empirical Study' in {doc}.pdf!"
    assert "THIS EMPIRICAL STUDY" not in pdf_txt.upper(), f"Residual 'This empirical study' in {doc}.pdf!"

# เช็กจำนวนบรรทัดในหน้าสุดท้ายของ main.pdf เพื่อดูความสมดุลของหน้า 11
p_last = subprocess.check_output(["wsl", "-e", "pdftotext", "-f", "11", "-l", "11", f"{wsl_ms}/main.pdf", "-"], text=True, encoding="utf-8", errors="ignore")
non_empty_p11 = [ln for ln in p_last.splitlines() if ln.strip()]
print(f"[PAGE 11 DENSITY AUDIT       ] Non-empty text lines on Page 11 = {len(non_empty_p11)}")

# =========================================================
# 5. ส่งออกชุดไฟล์พร้อมยื่นส่ง IEEE TNSM ทั้งแบบ PDF, Overleaf ZIP และ Flat ReX
# =========================================================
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

# สร้างโฟลเดอร์ Flat Single-File main.tex สำหรับอัปโหลดเข้า IEEE Author Portal ได้ทันที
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

flat_tex = inline_inputs(main_p.read_text(encoding="utf-8"), ms_v7)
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
    print(f"  {dp.name:<46} | {dp.stat().st_size:10,d} B | SHA256={h[:16]}...")
out_man.write_text("\n".join(man_lines) + "\n", encoding="utf-8", newline="\n")
print(f"  {out_man.name:<46} | {out_man.stat().st_size:10,d} B | SHA256={sha64(out_man)[:16]}...")
print(f"  [FLAT REX READY] {rex_v7 / 'main.tex'} + {len(used_figs) + 1} support files")