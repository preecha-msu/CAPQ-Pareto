from __future__ import annotations
import hashlib, json, re, subprocess, zipfile
from pathlib import Path

ROOT = Path(r"D:\Research\CAPQ-Pareto-FutureInternet")
MS   = ROOT / "08_manuscript_future_internet"
FIN  = ROOT / "09_submission_bundle_future_internet" / "FINAL_FUTURE_INTERNET_SUBMISSION"
OVZ  = Path(r"D:\Research\CAPQ-Pareto-Overleaf-IEEE-TCC.zip")

def sha12(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()[:12]

def pdf_text(p: Path) -> str:
    wp = "/mnt/" + p.resolve().as_posix()[0].lower() + p.resolve().as_posix()[2:]
    raw = subprocess.check_output(["wsl", "-u", "root", "-e", "pdftotext", wp, "-"], text=True, errors="replace")
    return " ".join(raw.replace("-\n", "").split())

def pdf_pages(p: Path) -> str:
    wp = "/mnt/" + p.resolve().as_posix()[0].lower() + p.resolve().as_posix()[2:]
    out = subprocess.check_output(["wsl", "-u", "root", "-e", "pdfinfo", wp], text=True, errors="replace")
    m = re.search(r"^Pages:\s+(\d+)", out, re.M)
    return m.group(1) if m else "?"

main_pdf = FIN / "CAPQ-Pareto-Main-FutureInternet-MDPI.pdf"
supp_pdf = FIN / "CAPQ-Pareto-Supplement-FutureInternet-MDPI.pdf"
src_zip  = FIN / "CAPQ-Pareto-Source-FutureInternet-MDPI.zip"

print("=== [1] PDF BUILD & LOG DIAGNOSTIC ===")
for lbl, pdf_p, log_p in [
    ("MAIN", main_pdf, FIN / "main_compile.log"),
    ("SUPP", supp_pdf, FIN / "supplement_compile.log"),
]:
    lg = log_p.read_text(encoding="utf-8", errors="replace") if log_p.is_file() else ""
    undef = len(re.findall(r"(?:Reference|Citation) .* undefined", lg))
    ovfs = [float(x) for x in re.findall(r"Overfull \\hbox \(([0-9.]+)pt too wide\)", lg)]
    max_ovf = max(ovfs) if ovfs else 0.0
    print(f"  {lbl}: pages={pdf_pages(pdf_p)}, size={pdf_p.stat().st_size:,d} B, sha={sha12(pdf_p)}, undef={undef}, ovf_cnt={len(ovfs)}, max_ovf={max_ovf:.2f}pt")

print("\n=== [2] RENDERED PDF TEXT CONTENT AUDIT (ZERO-BIAS) ===")
m_txt = pdf_text(main_pdf)
s_txt = pdf_text(supp_pdf)

must_main = ["0.421%", "1,420/1,426", "0.055%", "0.115%", "Why Co-Design Transport", "CAPQ-Pareto-FutureInternet-v1", "Operational Degradation Telemetry"]
must_supp = ["CAPQ-Pareto-FutureInternet-v1", "V-FI Pre-Submission Statistical Reanalysis", "Author-Conducted Formal Proof Verification"]
banned_any = ["Independent Proof Audit", "10.3390/fi1800000", "leakage-aware ware", "reductionon"]

print("  Main required tokens present:", {k: (k in m_txt) for k in must_main})
print("  Main Table 6 Note present   :", ("Provenance Note on" in m_txt or "0.9216" in m_txt and "0.9176" in m_txt))
print("  Supp required tokens present:", {k: (k in s_txt) for k in must_supp})
print("  Banned tokens found (must be False):", {k: (k.lower() in m_txt.lower() or k.lower() in s_txt.lower()) for k in banned_any})

print("\n=== [3] ZIP SELF-CONTAINMENT & SHA-256 MANIFEST GATE ===")
for zlbl, zp in [("SUSY_SRC_ZIP", src_zip), ("OVERLEAF_ZIP", OVZ)]:
    with zipfile.ZipFile(zp, "r") as zf:
        names = set(zf.namelist())
        missing = []
        for fn in ("main.tex", "supplement.tex"):
            tx = zf.read(fn).decode("utf-8")
            for inc in re.findall(r"\\input\{([^}]+)\}", tx):
                tn = inc if inc.endswith(".tex") else inc + ".tex"
                if tn not in names: missing.append(tn)
            for fig in re.findall(r"\\includegraphics(?:\[[^\]]*\])?\{([^}]+)\}", tx):
                gn = fig if Path(fig).suffix else fig + ".pdf"
                if gn not in names: missing.append(gn)
        print(f"  {zlbl}: size={zp.stat().st_size:,d} B, sha={sha12(zp)}, entries={len(names)}, missing_refs={missing}")

man_p = FIN / "SHA256SUMS_FUTURE_INTERNET.txt"
lines = [ln for ln in man_p.read_text(encoding="utf-8").splitlines() if ln and not ln.startswith("#")]
bad = [ln.split("  ",1)[1] for ln in lines if not (ROOT / ln.split("  ",1)[1]).is_file() or hashlib.sha256((ROOT / ln.split("  ",1)[1]).read_bytes()).hexdigest() != ln.split("  ",1)[0]]
png_cnt = len(list((FIN / "png_all_pages_300dpi").glob("*.png"))) if (FIN / "png_all_pages_300dpi").is_dir() else 0
print(f"  SHA256SUMS: {len(lines)-len(bad)}/{len(lines)} matched (mismatches={len(bad)}) | 300-DPI PNGs={png_cnt} | CoverLetter={(FIN/'Cover_Letter_FutureInternet.txt').is_file()}")