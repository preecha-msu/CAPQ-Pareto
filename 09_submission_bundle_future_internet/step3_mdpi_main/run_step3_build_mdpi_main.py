from __future__ import annotations
import hashlib
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(r"D:\Research\CAPQ-Pareto-FutureInternet")
MS_DIR = ROOT / "08_manuscript_future_internet"
DEF_DIR = MS_DIR / "Definitions"
OUT_DIR = ROOT / "09_submission_bundle_future_internet" / "step3_mdpi_main"
DEF_DIR.mkdir(parents=True, exist_ok=True)
OUT_DIR.mkdir(parents=True, exist_ok=True)

# 1. Write self-contained, 100% TeXLive-compatible MDPI Future Internet class (Definitions/mdpi_fi.cls)
#    Mirrors MDPI single-column layout (asymmetric left academic margin, continuous line numbers,
#    journal header/footer, structured front-matter & back-matter macros) without fragile missing font deps.
mdpi_cls_code = r"""\NeedsTeXFormat{LaTeX2e}
\ProvidesClass{Definitions/mdpi_fi}[2026/12/19 MDPI Future Internet Submission Layout Class]
\LoadClass[10pt,a4paper]{article}

\RequirePackage[T1]{fontenc}
\RequirePackage[utf8]{inputenc}
\RequirePackage{lmodern}
\RequirePackage[a4paper,left=3.2cm,right=1.8cm,top=2.2cm,bottom=2.3cm,headheight=15pt]{geometry}
\RequirePackage{fancyhdr}
\RequirePackage{lastpage}
\RequirePackage{lineno}
\RequirePackage{titlesec}
\RequirePackage{enumitem}
\RequirePackage{changepage}
\RequirePackage{float}
\RequirePackage{caption}

\captionsetup{font={small},labelfont={bf},labelsep=period,justification=justified,singlelinecheck=false}
\setlength{\parindent}{0.55cm}
\setlength{\parskip}{2pt}
\linespread{1.08}

\pagestyle{fancy}
\fancyhf{}
\fancyhead[L]{\footnotesize \textit{Future Internet} \textbf{2026}, \textit{18}, x}
\fancyhead[R]{\footnotesize \thepage\ of \pageref*{LastPage}}
\fancyfoot[L]{\footnotesize \textit{Future Internet} \textbf{2026}, \textit{18}, x. \url{https://doi.org/10.3390/fi1800000}}
\fancyfoot[R]{\footnotesize \textbf{MDPI}}
\renewcommand{\headrulewidth}{0.4pt}
\renewcommand{\footrulewidth}{0.4pt}

\titleformat{\section}{\large\bfseries}{\thesection.}{0.5em}{}
\titleformat{\subsection}{\normalsize\bfseries\itshape}{\thesubsection.}{0.5em}{}
\titleformat{\subsubsection}{\normalsize\itshape}{\thesubsubsection.}{0.5em}{}
\titlespacing*{\section}{0pt}{11pt plus 2pt minus 2pt}{4pt}
\titlespacing*{\subsection}{0pt}{8pt plus 2pt minus 1pt}{3pt}

\newcommand{\fiTitle}[1]{\gdef\@fiTitle{#1}}
\newcommand{\fiAuthor}[1]{\gdef\@fiAuthor{#1}}
\newcommand{\fiAffil}[1]{\gdef\@fiAffil{#1}}
\newcommand{\fiCorresp}[1]{\gdef\@fiCorresp{#1}}
\newcommand{\fiAbstract}[1]{\gdef\@fiAbstract{#1}}
\newcommand{\fiKeywords}[1]{\gdef\@fiKeywords{#1}}

\newcommand{\makefipaperheader}{%
  \thispagestyle{fancy}%
  \noindent{\small\textit{Article}}\\[4pt]
  {\LARGE\bfseries\raggedright \@fiTitle \par}\vspace{8pt}
  {\normalsize\bfseries \@fiAuthor \par}\vspace{5pt}
  {\footnotesize \@fiAffil \par}\vspace{3pt}
  {\footnotesize \@fiCorresp \par}\vspace{8pt}
  \noindent\rule{\textwidth}{0.5pt}\vspace{4pt}
  \noindent{\small\textbf{Abstract:} \@fiAbstract \par}\vspace{5pt}
  \noindent{\small\textbf{Keywords:} \@fiKeywords \par}\vspace{4pt}
  \noindent\rule{\textwidth}{0.5pt}\vspace{8pt}
  \linenumbers
}

\newcommand{\mdpiBackItem}[2]{\vspace{4pt}\noindent\textbf{#1:} {\small #2}\par}
\endinput
"""
(DEF_DIR / "mdpi_fi.cls").write_text(mdpi_cls_code.lstrip(), encoding="utf-8", newline="\n")

# 2. Parse existing reconciled main.tex body cleanly (preserving every verified equation, table, figure, and reference)
src_tex = (MS_DIR / "main.tex").read_text(encoding="utf-8")

# Extract custom preamble math macros (\newtheorem, \DeclareMathOperator, \newcommand) safely
preamble_part, doc_part = src_tex.split(r"\begin{document}", 1)
body_part, _ = doc_part.rsplit(r"\end{document}", 1)

kept_macros = []
for ln in preamble_part.splitlines():
    s = ln.strip()
    if any(s.startswith(cmd) for cmd in (r"\newtheorem", r"\DeclareMathOperator", r"\newcommand", r"\providecommand")):
        if "IEEE" not in s and "markboth" not in s:
            kept_macros.append(ln)

# Strip IEEE front-matter up to the first \section{Introduction} (or \IEEEraisesectionheading{\section{Introduction}})
m_intro = re.search(r"(?:\\IEEEraisesectionheading\{)?\\section\{Introduction\}\}?", body_part, flags=re.I)
assert m_intro is not None, "Could not locate \\section{Introduction} in main.tex"
core_content = body_part[m_intro.end():]

# Strip IEEE Acknowledgments + Biography after \end{thebibliography} (we will place MDPI Back-Matter right BEFORE References per MDPI standard!)
m_bib = re.search(r"(\\begin\{thebibliography\}.*?\\end\{thebibliography\})", core_content, flags=re.S)
bib_cmd_match = re.search(r"(\\bibliographystyle\{[^}]+\}\s*\\bibliography\{[^}]+\})", core_content, flags=re.S)

if m_bib:
    bib_block = m_bib.group(1)
    pre_bib = core_content[:m_bib.start()]
elif bib_cmd_match:
    bib_block = bib_cmd_match.group(1)
    pre_bib = core_content[:bib_cmd_match.start()]
else:
    raise RuntimeError("Could not locate bibliography block in main.tex")

# Remove trailing IEEE Acknowledgment section from pre_bib so we don't duplicate MDPI structured Back-Matter
pre_bib = re.sub(
    r"\\section\*?\{Acknowledgments[^}]*\}.*$",
    "",
    pre_bib,
    flags=re.S | re.I,
).rstrip()

# Remove author thanks/footnotes & IEEEparstart macros if any slipped into body
pre_bib = re.sub(r"\\IEEEPARstart\{([^}]*)\}\{([^}]*)\}", r"\1\2", pre_bib)
pre_bib = pre_bib.replace(r"\newpage", "").replace(r"\clearpage", "")

# Reframe opening paragraph of Introduction for Future Internet's Edge-Cloud Network & Cross-Layer Transport scope
# while keeping 100% of factual claims and numbers intact!
old_opening_pat = re.compile(
    r"Delegating confidential vector retrieval requires separating core cryptographic guarantees from systems enablers\."
    r".*?serve as practical systems enablers\.",
    flags=re.S,
)
fi_opening = (
    r"Delivering latency-critical relational and confidential vector retrieval across wide-area networks (WANs) "
    r"between resource-constrained edge gateways and untrusted cloud servers requires co-designing post-quantum "
    r"transport framing, bandwidth-aware ciphertext aggregation, and leakage-controlled query routing. "
    r"\textbf{Cross-Layer Network Transport and Verifiable Payload Co-Design:} "
    r"Within \texttt{CAPQ-Pareto}, our \texttt{CAPQ-UDP} post-quantum transport plane (dual-epoch "
    r"\texttt{X25519+ML-KEM-768} session pooling, AIMD micro-paced datagram framing, and RTT-scaled RFC~9308 TCP failover) "
    r"and deterministic water-filling multi-probe router sustain interactive WAN delivery while attenuating coarse-bucket "
    r"hotspot exposure, paired with \textbf{\texttt{CAPQ-DualScalar} (\texttt{B4})}, which binds dual-scalar affine relations "
    r"across single-ciphertext (1-CT) packed \texttt{RNS-CKKS} slices to detect pre-transport score manipulation under "
    r"RLWE and \texttt{ML-DSA-65} owner-signed anchors."
)
pre_bib, n_open = old_opening_pat.subn(lambda _: fi_opening, pre_bib, count=1)

# Replace IEEE TDSC prose self-references with neutral domain wording ("Recent dependable security and networked systems studies")
pre_bib, n_tdsc_prose = re.subn(r"Recent IEEE TDSC studies", "Recent dependable security and networked-systems studies", pre_bib)

# Convert two-column floats (table*, figure*) to single-column MDPI floats ([!htbp]) for natural pagination without huge gaps
pre_bib = re.sub(r"\\begin\{table\*\}(?:\[[^\]]*\])?", r"\\begin{table}[!htbp]", pre_bib)
pre_bib = pre_bib.replace(r"\end{table*}", r"\end{table}")
pre_bib = re.sub(r"\\begin\{figure\*\}(?:\[[^\]]*\])?", r"\\begin{figure}[!htbp]", pre_bib)
pre_bib = pre_bib.replace(r"\end{figure*}", r"\end{figure}")
pre_bib = re.sub(r"\\begin\{table\}\[!t\]", r"\\begin{table}[!htbp]", pre_bib)
pre_bib = re.sub(r"\\begin\{figure\}\[!t\]", r"\\begin{figure}[!htbp]", pre_bib)

# Scale single-column IEEE \columnwidth graphics cleanly for single-column MDPI width (0.82\textwidth prevents oversized single graphs)
pre_bib = re.sub(r"width=1\.0\\columnwidth", r"width=0.84\\textwidth", pre_bib)
pre_bib = re.sub(r"width=0\.9[0-9]*\\columnwidth", r"width=0.82\\textwidth", pre_bib)
pre_bib = re.sub(r"width=\\columnwidth", r"width=0.82\\textwidth", pre_bib)

# Also create MDPI-compatible copies of tables/*.tex in tables_mdpi/*.tex so table* inside \input{tables/...} converts cleanly!
tab_src_dir = MS_DIR / "tables"
tab_mdpi_dir = MS_DIR / "tables_mdpi"
if tab_src_dir.is_dir():
    tab_mdpi_dir.mkdir(parents=True, exist_ok=True)
    for tf in sorted(tab_src_dir.glob("*.tex")):
        tt = tf.read_text(encoding="utf-8")
        tt = re.sub(r"\\begin\{table\*\}(?:\[[^\]]*\])?", r"\\begin{table}[!htbp]", tt)
        tt = tt.replace(r"\end{table*}", r"\end{table}")
        tt = re.sub(r"\\begin\{table\}\[!t\]", r"\\begin{table}[!htbp]", tt)
        tt = tt.replace(r"\columnwidth", r"\textwidth")
        # Wrap plain tabular tables that lack resizebox/adjustbox in max width=\textwidth guard against Overfull \hbox
        if r"\resizebox" not in tt and r"adjustbox" not in tt and r"\begin{tabular}" in tt:
            tt = tt.replace(r"\begin{tabular}", r"\begin{adjustbox}{max width=\textwidth}\begin{tabular}", 1)
            tt = tt.replace(r"\end{tabular}", r"\end{tabular}\end{adjustbox}", 1)
        (tab_mdpi_dir / tf.name).write_text(tt, encoding="utf-8", newline="\n")
    pre_bib = pre_bib.replace(r"\input{tables/", r"\input{tables_mdpi/")

# Ensure inline tables in pre_bib also never exceed \textwidth
def guard_inline_tables(s: str) -> str:
    out = []
    pos = 0
    for m in re.finditer(r"\\begin\{table\}.*?\\end\{table\}", s, flags=re.S):
        out.append(s[pos:m.start()])
        blk = m.group(0)
        blk = blk.replace(r"\columnwidth", r"\textwidth")
        if r"\resizebox" not in blk and r"adjustbox" not in blk and r"\begin{tabular}" in blk:
            blk = blk.replace(r"\begin{tabular}", r"\begin{adjustbox}{max width=\textwidth}\begin{tabular}", 1)
            blk = blk.replace(r"\end{tabular}", r"\end{tabular}\end{adjustbox}", 1)
        out.append(blk)
        pos = m.end()
    out.append(s[pos:])
    return "".join(out)

pre_bib = guard_inline_tables(pre_bib)

# 3. Construct complete MDPI Future Internet manuscript (main_mdpi.tex) with 100% real data & MDPI Back-Matter
mdpi_title = (
    r"CAPQ-Pareto: Cross-Layer Post-Quantum WAN Transport, Verifiable Single-Ciphertext "
    r"Aggregation, and Leakage-Aware Multi-Probe Routing for Edge--Cloud Retrieval"
)

mdpi_abstract = (
    r"Delegating hybrid relational and confidential vector similarity search from resource-constrained edge gateways "
    r"to untrusted cloud servers across wide-area networks (WANs) introduces four coupled networking and security bottlenecks: "
    r"post-quantum handshake and head-of-line (HoL) stalls under burst packet loss, multi-ciphertext homomorphic downlink bloat, "
    r"pre-transport inner-product slot tampering, and multi-probe access-pattern leakage-abuse attacks (LAAs). "
    r"We present \textbf{CAPQ-Pareto}, a cross-layer edge--cloud transport, payload-aggregation, and verifiable confidential "
    r"retrieval architecture. First, our native-C \texttt{CAPQ-UDP} transport plane combines dual-epoch hybrid "
    r"\texttt{X25519+ML-KEM-768} session pooling, 16-KiB dual-Bloom 0-RTT replay filtering (8.7~ns check), AIMD micro-pacing "
    r"(Jain's fairness $J=0.9050$--$0.9608$ alongside TCP Cubic), and RTT-scaled RFC~9308 TCP failover, cutting OpenSSL~3.5.5 "
    r"36~ms/2\%-loss WAN warm 1-CT P99 latency by $2.92\times$ versus native-C hybrid-PQC RFC~9000 QUIC (37.49 vs.\ 109.31~ms) "
    r"and $1.97\times$ versus PQC-TLS~1.3 TCP (73.81~ms) while sustaining $100.00\%$ legitimate completion across 12,480 phased "
    r"soak/restart queries, $24{,}241/24{,}241$ Markov chaos queries, and $21{,}417/21{,}417$ queries across $R=16$ unseen-seed "
    r"campaigns (95\% CI $[79.41, 100.00]\%$). Second, \texttt{RNS-CKKS} single-ciphertext (1-CT) slot aggregation compresses "
    r"responses $7.05\times$ to $132{,}103$~B (129.01~KiB, analytical downlink crossover $B^*=426.16$~Mbps), paired with "
    r"\texttt{ML-DSA-65} owner-signed FP32 cluster anchors ($k=6$, 293.50~KiB) and \texttt{CAPQ-DualScalar} (\texttt{B4}, "
    r"$\tau_{\mathrm{hyb}}=1.5\times 10^{-4}$), yielding $0/2{,}000$ ($0.00\%$) false rejections, $100.00\%$ primary-slice Rank-11 "
    r"hijack detection, and $0.055\%$--$0.10\%$ 3-slice minimax co-tampering escape ($99.58\%$ detection across $1{,}420/1{,}426$ "
    r"near-margin chaos strikes). Third, deterministic water-filling dummy probes cut single-epoch LAA hotspot identification from "
    r"$58.0\%$ to $8.8\%$ (\texttt{SIFT1M}) and $31.2\%$ to $8.0\%$ (\texttt{BGE-M3}), decaying to $0.081$--$0.143$~bits across "
    r"$100{,}000$ rotated-epoch queries while characterizing the 25K-vector single-node CPU sub-250~ms SLA boundary and "
    r"three-region cloud egress economics."
)

mdpi_keywords = (
    r"edge--cloud networks; post-quantum transport; QUIC and UDP fallback; RFC 9308 failover; "
    r"approximate homomorphic encryption; verifiable vector retrieval; leakage-abuse mitigation; wide-area network dependability"
)

mdpi_back_matter = r"""
\vspace{10pt}
\noindent\rule{\textwidth}{0.4pt}

\mdpiBackItem{Supplementary Materials}{The following supporting information can be downloaded with this manuscript: Sections~S1--S7, Figures~S1--S13, and Tables~S1--S21 (complete conditional quantization proofs, 1-CT link-bandwidth crossover schedules, operational fault-injection audits, stateless RFC~9308 vs.\ online bandit evaluations, Intel RAPL GUM $U_{95}$ energy metrology, $2^5$ Monte Carlo block-permutation attribution, million-scale PostgreSQL~18.6 HNSW concurrency benchmarks, four-game hybrid security reductions, non-Gaussian copula stress tests, and full 64-character SHA-256 artifact manifests).}

\mdpiBackItem{Author Contributions}{Conceptualization, methodology, software, formal analysis, investigation, resources, data curation, writing---original draft preparation, writing---review and editing, visualization, and validation: P.N. The author has read and agreed to the published version of the manuscript.}

\mdpiBackItem{Funding}{This research project was financially supported by the Faculty of Informatics, Mahasarakham University, Thailand.}

\mdpiBackItem{Institutional Review Board Statement}{Not applicable.}

\mdpiBackItem{Informed Consent Statement}{Not applicable.}

\mdpiBackItem{Data Availability Statement}{All C17/C++20 transport and \texttt{OpenFHE~v1.2.3} harnesses, Python evaluation pipelines, raw CSV/JSON execution logs, clean-room OCI reproduction containers, and 64-character hexadecimal SHA-256 provenance manifests are publicly available at \url{https://github.com/preecha-msu/CAPQ-Pareto/tree/tdsc-submission-v10}. \textit{Artifact Provenance Note:} The immutable experimental code, raw execution logs, and locked SHA-256 digests are anchored at release tag \texttt{tdsc-submission-v10} (frozen artifact commit \texttt{b21ec9cb5b}, clean-room validation workspace \texttt{99bc99b}), from which this \textit{Future Internet} manuscript package is compiled without altering any underlying experimental measurements.}

\mdpiBackItem{Acknowledgments}{The author thanks the Faculty of Informatics, Mahasarakham University, for laboratory and cloud computing support. \textit{Generative AI Disclosure:} Generative AI tools were used exclusively for English language polishing and \LaTeX\ formatting diagnostics; all cryptographic proofs, C/C++ implementations, live and emulated network experiments, and statistical analyses were designed, executed, and verified by the author.}

\mdpiBackItem{Conflicts of Interest}{The author declares no conflicts of interest. The funders had no role in the design of the study; in the collection, analyses, or interpretation of data; in the writing of the manuscript; or in the decision to publish the results.}

\section*{Abbreviations}
\noindent The following abbreviations are used in this manuscript:\\[4pt]
\noindent\begin{tabular}{@{}ll@{\hspace{1.4cm}}ll@{}}
1-CT & Single-Ciphertext Aggregation & LAA & Leakage-Abuse Attack \\
AEAD & Authenticated Encryption with Associated Data & ML-DSA & Module-Lattice-Based Digital Signature Algorithm \\
AIMD & Additive-Increase Multiplicative-Decrease & ML-KEM & Module-Lattice-Based Key-Encapsulation Mechanism \\
ANN & Approximate Nearest Neighbor & MTTR & Mean Time to Recovery \\
ASR & Attack Success Rate & PIR & Private Information Retrieval \\
BAF & Byte Amplification Factor & PQC & Post-Quantum Cryptography \\
CASB & CAPQ-Adaptive Security Benchmark & QUIC & UDP-Based Multiplexed and Secure Transport (RFC 9000) \\
CKKS & Cheon--Kim--Kim--Song Homomorphic Scheme & RAPL & Running Average Power Limit \\
CSPRNG & Cryptographically Secure Pseudorandom Number Generator & RLWE & Ring Learning With Errors \\
DOF & Degrees of Freedom & RNS & Residue Number System \\
FAR / FRR & False Acceptance Rate / False Rejection Rate & RTT & Round-Trip Time \\
FHE & Fully Homomorphic Encryption & SLA & Service-Level Agreement \\
HNSW & Hierarchical Navigable Small World & WAN & Wide-Area Network \\
\end{tabular}
\vspace{8pt}
"""

full_mdpi_tex = (
    "% [Future Internet MDPI Single-Column Manuscript] Auto-built from verified V10 artifacts (Zero Estimation).\n"
    r"\documentclass{Definitions/mdpi_fi}" + "\n"
    r"\usepackage{amsmath,amssymb,amsfonts,amsthm}" + "\n"
    r"\usepackage{mathtools}" + "\n"
    r"\usepackage{graphicx}" + "\n"
    r"\usepackage{booktabs}" + "\n"
    r"\usepackage{multirow}" + "\n"
    r"\usepackage{array}" + "\n"
    r"\usepackage{adjustbox}" + "\n"
    r"\usepackage{xcolor}" + "\n"
    r"\usepackage[numbers,sort&compress]{natbib}" + "\n"
    r"\usepackage[colorlinks=true,linkcolor=blue!60!black,citecolor=blue!60!black,urlcolor=blue!60!black]{hyperref}" + "\n"
    r"\emergencystretch=1.5em" + "\n"
    + ("\n".join(kept_macros) + "\n" if kept_macros else "")
    + "\n"
    + f"\\fiTitle{{{mdpi_title}}}\n"
    + r"\fiAuthor{Preecha Noiumkar\textsuperscript{1,*} \,(\href{https://orcid.org/0009-0000-5964-4896}{ORCID: 0009-0000-5964-4896})}" + "\n"
    + r"\fiAffil{\textsuperscript{1}Department of Information Technology, Faculty of Informatics, Mahasarakham University, Maha Sarakham 44150, Thailand}" + "\n"
    + r"\fiCorresp{\textsuperscript{*}Correspondence: \href{mailto:preecha.n@msu.ac.th}{preecha.n@msu.ac.th}}" + "\n"
    + f"\\fiAbstract{{{mdpi_abstract}}}\n"
    + f"\\fiKeywords{{{mdpi_keywords}}}\n\n"
    + r"\begin{document}" + "\n"
    + r"\makefipaperheader" + "\n\n"
    + r"\section{Introduction}\label{sec:intro}" + "\n"
    + pre_bib + "\n\n"
    + mdpi_back_matter + "\n"
    + bib_block + "\n"
    + r"\end{document}" + "\n"
)

out_mdpi_tex = MS_DIR / "main_mdpi.tex"
out_mdpi_tex.write_text(full_mdpi_tex, encoding="utf-8", newline="\n")
print(f"[GENERATED] {out_mdpi_tex.name} | opening_reframed={n_open}, tdsc_prose_cleaned={n_tdsc_prose}")

# 4. Compile main_mdpi.tex inside isolated WSL2 build sandbox and run Zero-Bias Diagnostic Checks
wsl_cmd = """
set -e
BDIR="/tmp/fi_step3_mdpi_build"
SRC="/mnt/d/Research/CAPQ-Pareto-FutureInternet/08_manuscript_future_internet"
OUT="/mnt/d/Research/CAPQ-Pareto-FutureInternet/09_submission_bundle_future_internet/step3_mdpi_main"

rm -rf "$BDIR"
mkdir -p "$BDIR" "$OUT"
cp -r "$SRC"/* "$BDIR"/
cd "$BDIR"

pdflatex -interaction=nonstopmode -halt-on-error main_mdpi.tex > pass1.log 2>&1
if grep -q "\\\\citation" main_mdpi.aux && [ -f references.bib ] && ! grep -q "\\\\begin{thebibliography}" main_mdpi.tex; then
    bibtex main_mdpi > bibtex.log 2>&1 || true
fi
pdflatex -interaction=nonstopmode -halt-on-error main_mdpi.tex > pass2.log 2>&1
pdflatex -interaction=nonstopmode -halt-on-error main_mdpi.tex > pass3.log 2>&1

cp main_mdpi.pdf "$OUT/CAPQ-Pareto-Main-FutureInternet-MDPI.pdf"
cp main_mdpi.pdf "$SRC/main_mdpi.pdf"
cp pass3.log "$OUT/main_mdpi_compile.log"

PAGES=$(pdfinfo main_mdpi.pdf | awk '/^Pages:/ {print $2}')
UNDEF=$(grep -cE "Citation .* undefined|Reference .* undefined" pass3.log || true)
MAX_OVF=$(grep -oE "Overfull \\\\hbox \\([0-9.]+pt too wide\\)" pass3.log | sed -E "s/.*\\(([0-9.]+)pt.*/\\1/" | sort -nr | head -n1)
echo "[WSL COMPILE PASS] CAPQ-Pareto-Main-FutureInternet-MDPI.pdf | Pages=${PAGES} | UndefinedRefs=${UNDEF} | MaxOverfull=${MAX_OVF:-0.00}pt"
if [ -n "$MAX_OVF" ]; then
    echo "  Top Overfull lines:"
    grep -E "Overfull \\\\hbox" pass3.log | head -n 6
fi
"""
res = subprocess.run(["wsl", "-u", "root", "-e", "bash", "-lc", wsl_cmd], capture_output=True, text=True)
if res.returncode != 0:
    print("[COMPILE ERROR STDOUT]:\n", res.stdout[-1500:])
    print("[COMPILE ERROR STDERR]:\n", res.stderr[-1500:])
    log_tail = subprocess.run(
        ["wsl", "-u", "root", "-e", "bash", "-lc", "tail -n 35 /tmp/fi_step3_mdpi_build/pass1.log 2>/dev/null || true"],
        capture_output=True, text=True,
    )
    print("[PASS1 LOG TAIL]:\n", log_tail.stdout)
    raise SystemExit(1)

print(res.stdout.strip())
pdf_out = OUT_DIR / "CAPQ-Pareto-Main-FutureInternet-MDPI.pdf"
print(f"[READY STEP 3 PDF] {pdf_out.name} ({pdf_out.stat().st_size:,d} B) | sha256={hashlib.sha256(pdf_out.read_bytes()).hexdigest()[:16]}...")