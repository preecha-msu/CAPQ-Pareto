from __future__ import annotations
import csv
import re
from pathlib import Path

ROOT = Path(r"D:\Research\CAPQ-Pareto-FutureInternet")
MS_DIR = ROOT / "08_manuscript_future_internet"
EXP_DIR = ROOT / "06_experiments_results"
VFI_DIR = ROOT / "09_submission_bundle_future_internet" / "vfi_reviewer_audit"

def count_cols(spec: str) -> int:
    out, i = 0, 0
    while i < len(spec):
        if spec[i] in "@><!":
            i += 1
            while i < len(spec) and spec[i].isspace(): i += 1
            if i < len(spec) and spec[i] == "{":
                d = 1; i += 1
                while i < len(spec) and d > 0:
                    if spec[i] == "{": d += 1
                    elif spec[i] == "}": d -= 1
                    i += 1
            continue
        if spec[i] in "pmbMB":
            out += 1; i += 1
            while i < len(spec) and spec[i].isspace(): i += 1
            if i < len(spec) and spec[i] == "{":
                d = 1; i += 1
                while i < len(spec) and d > 0:
                    if spec[i] == "{": d += 1
                    elif spec[i] == "}": d -= 1
                    i += 1
            continue
        if spec[i] == "*":
            i += 1
            while i < len(spec) and spec[i].isspace(): i += 1
            d = 1; i += 1; ns = []
            while i < len(spec) and d > 0:
                if spec[i] == "{": d += 1
                elif spec[i] == "}": d -= 1
                if d > 0: ns.append(spec[i])
                i += 1
            num = int("".join(ns).strip())
            while i < len(spec) and spec[i].isspace(): i += 1
            d = 1; i += 1; ss = []
            while i < len(spec) and d > 0:
                if spec[i] == "{": d += 1
                elif spec[i] == "}": d -= 1
                if d > 0: ss.append(spec[i])
                i += 1
            out += num * count_cols("".join(ss))
            continue
        if spec[i] in "lcrX":
            out += 1
        i += 1
    return out

# Load exact RT0..RT4 truth directly from v10_blinded_redteam_evaluation.csv
rt_csv = next(EXP_DIR.rglob("v10_blinded_redteam_evaluation.csv"))
rt_map = {}
for r in csv.DictReader(rt_csv.open(encoding="utf-8")):
    code = r["strategy"].split("_")[0]
    rt_map[code] = r

DESC_MAP = {
    "RT0": ("RT0: Benign Control", "Zero perturbation ($\\delta=0$)"),
    "RT1": ("RT1: Grey-Box Rank-11 Sniper", "Minimax midpoint ($s=3$)"),
    "RT2": ("RT2: Nelder--Mead Margin Opt.", "Expected-FAR tie-zone"),
    "RT3": ("RT3: Multi-Slot Top-10 Supp.+Boost", "Coordinated top-$10$ shift"),
    "RT4": ("RT4: Sub-Threshold Micro-Skimming", "$1.4\\tau_{\\mathrm{hyb}}$ tie-zone"),
}

def repair_tabular_blocks(tex_path: Path) -> int:
    txt = tex_path.read_text(encoding="utf-8")
    pat = re.compile(r"(\\begin\{tabular\}(?:\[[^\]]*\])?\{([^}]*)\})(.*?)(\\end\{tabular\})", re.S)
    fixes = 0

    def _fix_blk(m: re.Match) -> str:
        nonlocal fixes
        begin_tag, spec, body, end_tag = m.group(1), m.group(2), m.group(3), m.group(4)
        ncols = count_cols(spec)
        if ncols <= 0 or ("RT1" not in body and "&" not in body):
            return m.group(0)

        new_lines = []
        for ln in body.splitlines():
            stripped = ln.strip()
            if not stripped or stripped.startswith("%") or r"\multicolumn" in stripped:
                new_lines.append(ln)
                continue
            # Count unescaped '&' on this physical row
            amps = len(re.findall(r"(?<!\\)&", ln))
            if amps > 0 and amps + 1 != ncols:
                print(f"  [DETECTED COL MISMATCH in {tex_path.name}] spec_cols={ncols}, row_cols={amps+1}: {stripped[:100]}")
                # If this is an RT0..RT4 row or RT header row, reconstruct cleanly to exact ncols!
                m_rt = re.search(r"\b(RT[0-4])\b", ln)
                if m_rt and m_rt.group(1) in rt_map:
                    c = m_rt.group(1)
                    r = rt_map[c]
                    nm, atk = DESC_MAP[c]
                    q_str = f"{int(r['query_budget_Q']):,d}"
                    far_s = f"{float(r['far_pct']):.2f}\\%"
                    det_s = "N/A (Benign)" if "N/A" in r["detection_rate_pct"] else f"{float(r['detection_rate_pct']):.2f}\\%"
                    asr_s = f"{float(r['asr_pct']):.2f}\\%"
                    aci_s = r["asr_ci95"].replace(",", ", ") + "\\%"
                    fpr_s = f"{float(r['benign_fpr_pct']):.2f}\\% ({r['benign_fpr_ci95'].replace(',', ', ')}\\%)"
                    if ncols == 8:
                        cells = [nm, atk, q_str, far_s, det_s, asr_s, aci_s, fpr_s]
                    elif ncols == 7:
                        cells = [nm, q_str, far_s, det_s, asr_s, aci_s, fpr_s]
                    elif ncols == 6:
                        cells = [nm, q_str, far_s, det_s, f"{asr_s} ({aci_s})", fpr_s]
                    else:
                        # Trim or pad safely to ncols
                        raw_parts = [p.strip() for p in re.split(r"(?<!\\)&", stripped.rstrip("\\").strip())]
                        cells = (raw_parts[:ncols-1] + [", ".join(raw_parts[ncols-1:])]) if len(raw_parts) > ncols else (raw_parts + ["---"]*(ncols - len(raw_parts)))
                    ln = " & ".join(cells) + r" \\"
                    fixes += 1
                elif "Exact 95" in ln or "FAR" in ln:
                    if ncols == 8:
                        ln = r"Strategy & Attack Vector & Budget $Q$ & FAR (\%) & $P_{\mathrm{det}}$ (\%) & ASR (\%) & Exact 95\% CI (ASR) & Benign FPR (\%) \\"
                    elif ncols == 7:
                        ln = r"Strategy & Budget $Q$ & FAR (\%) & $P_{\mathrm{det}}$ (\%) & ASR (\%) & Exact 95\% CI (ASR) & Benign FPR (\%) \\"
                    elif ncols == 6:
                        ln = r"Strategy & Budget $Q$ & FAR (\%) & $P_{\mathrm{det}}$ (\%) & ASR (95\% CI) & Benign FPR (\%) \\"
                    fixes += 1
                else:
                    # Generic excess '&' trimmer preserving trailing \\
                    m_tr = re.search(r"(\\\\.*)$", ln)
                    tail = m_tr.group(1) if m_tr else ""
                    core = ln[:m_tr.start()] if m_tr else ln
                    pts = [p.strip() for p in re.split(r"(?<!\\)&", core)]
                    if len(pts) > ncols:
                        pts = pts[:ncols-1] + [" ".join(pts[ncols-1:])]
                        ln = " & ".join(pts) + (" " + tail if tail else "")
                        fixes += 1
            new_lines.append(ln)
        return begin_tag + "\n".join(new_lines) + end_tag

    new_txt = pat.sub(_fix_blk, txt)
    if new_txt != txt:
        tex_path.write_text(new_txt, encoding="utf-8", newline="\n")
    return fixes

main_p = MS_DIR / "main.tex"
lines_m = main_p.read_text(encoding="utf-8").splitlines()
print("=== CONTEXT AROUND main.tex LINE 428 ===")
for idx in range(max(0, 395), min(len(lines_m), 435)):
    print(f"  L{idx+1:03d}: {lines_m[idx][:115]}")

total_fixed = 0
for tp in [main_p, MS_DIR / "supplement.tex"] + sorted((MS_DIR / "tables_mdpi").glob("*.tex")):
    if tp.is_file():
        total_fixed += repair_tabular_blocks(tp)

# Make master_vfi_finalize.py idempotent when \fiAbstract already updated
mf_p = VFI_DIR / "master_vfi_finalize.py"
mf_txt = mf_p.read_text(encoding="utf-8")
mf_txt = mf_txt.replace(
    'assert n_i1 == 1, f"Failed to replace \\\\fiAbstract: count={n_i1}"',
    'assert "0.421%" in mtxt, "Abstract missing 0.421%!"'
)
mf_p.write_text(mf_txt, encoding="utf-8", newline="\n")
print(f"[REPAIRED TABULAR ALIGNMENT] Total rows fixed = {total_fixed}")
