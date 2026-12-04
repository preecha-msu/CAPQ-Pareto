import pathlib, re, shutil, subprocess

v7_root = pathlib.Path(r"D:\Research\CAPQ-Pareto-V7-TNSM")
ms_v6   = v7_root / "08_manuscript_ieee_tcc_v6"
ms_v7   = v7_root / "08_manuscript_ieee_tnsm_v7"

# 1. คืนค่าไฟล์ตั้งต้นที่สะอาดจาก 08_manuscript_ieee_tcc_v6
for fn in ["main.tex", "supplement.tex", "references.bib", "cover_letter.tex"]:
    if (ms_v6 / fn).is_file():
        shutil.copy2(ms_v6 / fn, ms_v7 / fn)

def is_unescaped(s: str, idx: int) -> bool:
    bs, j = 0, idx - 1
    while j >= 0 and s[j] == "\\":
        bs += 1
        j -= 1
    return (bs % 2) == 0

def extract_macro_arg(s: str, macro: str):
    idx = s.find(macro)
    if idx == -1:
        return None
    ob = s.find("{", idx + len(macro))
    if ob == -1:
        return None
    depth = 0
    for i in range(ob, len(s)):
        if is_unescaped(s, i):
            if s[i] == "{":
                depth += 1
            elif s[i] == "}":
                depth -= 1
                if depth == 0:
                    return (idx, ob, i, s[ob + 1 : i])
    raise ValueError(f"Unbalanced braces in {macro}")

# 2. แปลง main.tex เป็นคลาสมาตรฐาน IEEE ComSoc / TNSM [journal]{IEEEtran}
s = (ms_v7 / "main.tex").read_text(encoding="utf-8")
s = re.sub(r"\\documentclass\[[^\]]*\]\{IEEEtran\}", r"\\documentclass[journal]{IEEEtran}", s, count=1)

# แปลง [nocompress]{cite} ของ compsoc เป็น {cite} มาตรฐาน IEEE ComSoc
s = s.replace(r"\usepackage[nocompress]{cite}", r"\usepackage{cite}")

# แปลง \IEEEcompsocitemizethanks{...} ด้วยตัวนับวงเล็บสมดุลเป็น \thanks{...}
res_th = extract_macro_arg(s, r"\IEEEcompsocitemizethanks")
if res_th:
    t_idx, _, t_cb, t_inner = res_th
    parts = [p.strip().rstrip("%").strip() for p in t_inner.split(r"\IEEEcompsocthanksitem") if p.strip()]
    thanks_str = "%\n".join(f"\\thanks{{{p}}}" for p in parts)
    s = s[:t_idx] + thanks_str + s[t_cb + 1 :]

# ย้ายบล็อก \IEEEtitleabstractindextext{...} ไปวางหลัง \maketitle ด้วยตัวนับวงเล็บสมดุล
res_ab = extract_macro_arg(s, r"\IEEEtitleabstractindextext")
if res_ab:
    a_idx, _, a_cb, a_inner = res_ab
    clean_ab = a_inner.lstrip("% \t\r\n").strip()
    s = s[:a_idx] + s[a_cb + 1 :]
    s = s.replace(r"\IEEEdisplaynontitleabstractindextext", "")
    s = s.replace(r"\IEEEpeerreviewmaketitle", "")
    s = s.replace(r"\maketitle", "\\maketitle\n\n" + clean_ab + "\n", 1)

# อัปเดต Title, Running Header, Abstract (182 คำ) และ Index Terms สำหรับ IEEE TNSM
res_ti = extract_macro_arg(s, r"\title")
assert res_ti is not None
new_title = (
    r"CAPQ-Pareto: Cross-Layer Transport and Payload Management for "
    r"SLA-Aware Post-Quantum and Confidential Retrieval Over Wide-Area Networks"
)
s = s[: res_ti[1] + 1] + new_title + s[res_ti[2] :]

s = re.sub(
    r"\\markboth\{[^}]*\}\s*%?\s*\{[^}]*\}",
    r"\\markboth{IEEE TRANSACTIONS ON NETWORK AND SERVICE MANAGEMENT}{NOIUMKAR: CAPQ-PARETO CROSS-LAYER TRANSPORT AND PAYLOAD MANAGEMENT}",
    s,
    count=1,
)

new_abstract = (
    r"\begin{abstract}" + "\n"
    r"Deploying post-quantum cryptography (PQC) alongside homomorphic vector retrieval across wide-area networks (WANs) introduces tightly coupled service-management bottlenecks: multi-packet ML-DSA certificate chains trigger TCP congestion-window stalls under loss, multi-ciphertext RNS-CKKS responses saturate WAN downlinks, and enterprise UDP policing disrupts user-space datagram framing. We present CAPQ-Pareto, a cross-layer transport and payload management framework governed by three analytical provisioning rules for heterogeneous SQL and vector query streams. First, persistent X25519+ML-KEM-768 and ML-DSA-65 session pooling eliminates multi-RTT handshake amplification ($+52.15$~percentage-point SLA gain, block-randomization $p=0.0005$), while single-MTU asymmetric INT8 framing---backed by a sharp conditional variance bound ($\Delta_q^2/4$, tightening 95th-percentile bounds by $5.39\times$--$22.76\times$)---preserves $0.987$--$0.996$ filtered HNSW recall down to $1\%$ SQL selectivity. Second, we derive the closed-form downlink goodput crossover ($423$--$464$~Mbps) below which $N=8192$ single-ciphertext (1-CT) slot aggregation outperforms multi-ciphertext return, shrinking responses $7.05\times$ to $129.01$~KiB and establishing exact slot-provisioning curves up to $100{,}000$~vectors. Third, across native-C socket benchmarks and three-region WAN campaigns, RTT-scaled RFC~9308 fallback avoids fixed-timeout false trips on transcontinental paths and matches five-dimensional contextual bandits under UDP policing ($92.41\%$--$94.47\%$ SLA) without exploration tail penalties." + "\n"
    r"\end{abstract}"
)
s, n_ab = re.subn(r"\\begin\{abstract\}.*?\\end\{abstract\}", lambda _: new_abstract, s, count=1, flags=re.S)
assert n_ab == 1

new_kw = (
    r"\begin{IEEEkeywords}" + "\n"
    r"Network and service management, post-quantum TLS, QUIC/UDP fallback, SLA-aware traffic engineering, homomorphic vector retrieval, wide-area networks." + "\n"
    r"\end{IEEEkeywords}"
)
s, n_kw = re.subn(r"\\begin\{IEEEkeywords\}.*?\\end\{IEEEkeywords\}", lambda _: new_kw, s, count=1, flags=re.S)
assert n_kw == 1
(ms_v7 / "main.tex").write_text(s, encoding="utf-8", newline="\n")

# 3. แปลง supplement.tex ให้เป็นหัวกระดาษและชื่อเรื่องใหม่ของ IEEE TNSM
sp = (ms_v7 / "supplement.tex").read_text(encoding="utf-8")
sp = re.sub(r"\\documentclass\[[^\]]*\]\{IEEEtran\}", r"\\documentclass[journal]{IEEEtran}", sp, count=1)
sp = sp.replace("IEEE TRANSACTIONS ON CLOUD COMPUTING", "IEEE TRANSACTIONS ON NETWORK AND SERVICE MANAGEMENT")
sp = re.sub(
    r"Electronic Supplementary Material for ``[^']+''",
    f"Electronic Supplementary Material for ``{new_title}''",
    sp,
)
(ms_v7 / "supplement.tex").write_text(sp, encoding="utf-8", newline="\n")

# 4. คอมไพล์ทั้ง main.tex และ supplement.tex พร้อมตัวดัก Error รายบรรทัด
wsl_ms = "/mnt/d/Research/CAPQ-Pareto-V7-TNSM/08_manuscript_ieee_tnsm_v7"
for doc, use_bib in [("main", True), ("supplement", False)]:
    bib_step = f"bibtex {doc} && " if use_bib else ""
    cmd = (
        f"set -e; cd '{wsl_ms}' && "
        f"pdflatex -interaction=nonstopmode -halt-on-error {doc}.tex && "
        f"{bib_step}"
        f"pdflatex -interaction=nonstopmode -halt-on-error {doc}.tex && "
        f"pdflatex -interaction=nonstopmode -halt-on-error {doc}.tex"
    )
    res = subprocess.run(["wsl", "-e", "bash", "-lc", cmd], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if res.returncode != 0:
        log_p = ms_v7 / f"{doc}.log"
        log_tail = "\n".join(log_p.read_text(encoding="utf-8", errors="ignore").splitlines()[-45:]) if log_p.exists() else ""
        raise RuntimeError(f"Compile failed on {doc}.tex:\n--- LOG TAIL ---\n{log_tail}\n--- STDERR ---\n{res.stderr}")

    log_txt = (ms_v7 / f"{doc}.log").read_text(encoding="utf-8", errors="ignore")
    pages = int(re.search(r"Output written on " + doc + r"\.pdf \((\d+) pages", log_txt).group(1))
    over_h = [float(x) for x in re.findall(r"Overfull \\hbox \(([0-9.]+)pt too wide\)", log_txt)]
    over_v = [float(x) for x in re.findall(r"Overfull \\vbox \(([0-9.]+)pt too high\)", log_txt)]
    undef  = len(re.findall(r"LaTeX Warning: (?:Reference|Citation).*undefined", log_txt))
    print(f"[TNSM {doc}.pdf OK] Pages={pages} | MaxOverfullH={max(over_h, default=0.0):.2f}pt (count={len(over_h)}) | MaxOverfullV={max(over_v, default=0.0):.2f}pt | Undefined={undef}")

# 5. สแกนโครงสร้างหัวข้อปัจจุบันและจุดที่อ้างเลขหัวข้อแบบตายตัวเพื่อเตรียมผ่าตัดเนื้อหา Step 2
secs = re.findall(r"\\(section|subsection)\{([^}]+)\}", s)
print("\n=== CURRENT SECTIONS IN main.tex ===")
for stype, stitle in secs:
    prefix = "  " if stype == "subsection" else ""
    print(f"{prefix}- [{stype}] {stitle}")
hard_secs = re.findall(r"Section~?\d+(?:\.\d+)?", s)
print(f"Hardcoded Arabic section refs in prose: {hard_secs}")