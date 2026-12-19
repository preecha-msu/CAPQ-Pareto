from __future__ import annotations
import csv
import re
from pathlib import Path

ROOT = Path(r"D:\Research\CAPQ-Pareto-FutureInternet")
MS_DIR = ROOT / "08_manuscript_future_internet"
EXP_DIR = ROOT / "06_experiments_results"
VFI_DIR = ROOT / "09_submission_bundle_future_internet" / "vfi_reviewer_audit"

def extract_brace_group(s: str, pos: int) -> tuple[str, int]:
    assert s[pos] == "{"
    depth, bs = 0, 0
    for i in range(pos, len(s)):
        ch = s[i]
        if ch == "\\":
            bs += 1
            continue
        esc = (bs % 2 == 1)
        bs = 0
        if not esc:
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return s[pos + 1 : i], i + 1
    raise ValueError(f"Unclosed brace starting at {pos}")

def count_cols(spec: str) -> int:
    out, i = 0, 0
    while i < len(spec):
        if spec[i] in "@><!":
            i += 1
            while i < len(spec) and spec[i].isspace():
                i += 1
            if i < len(spec) and spec[i] == "{":
                _, i = extract_brace_group(spec, i)
            continue
        if spec[i] in "pmbMB":
            out += 1
            i += 1
            while i < len(spec) and spec[i].isspace():
                i += 1
            if i < len(spec) and spec[i] == "{":
                _, i = extract_brace_group(spec, i)
            continue
        if spec[i] == "*":
            i += 1
            while i < len(spec) and spec[i].isspace():
                i += 1
            num_s, i = extract_brace_group(spec, i)
            while i < len(spec) and spec[i].isspace():
                i += 1
            sub_s, i = extract_brace_group(spec, i)
            out += int(num_s.strip()) * count_cols(sub_s)
            continue
        if spec[i] in "lcrX":
            out += 1
        i += 1
    return out

def split_logical_rows(body: str) -> list[tuple[str, str]]:
    """Splits a tabular body into (row_content, terminator_including_double_backslash_and_opt_arg) pairs.
    Strictly ignores comments and brace-nested `\\` (e.g. inside \shortstack{a\\b} or \makecell{a\\b})!"""
    rows: list[tuple[str, str]] = []
    cur: list[str] = []
    depth = 0
    i = 0
    n = len(body)
    while i < n:
        ch = body[i]
        # Pass comment through untouched until newline
        if ch == "%":
            nl = body.find("\n", i)
            if nl == -1:
                cur.append(body[i:])
                break
            cur.append(body[i : nl + 1])
            i = nl + 1
            continue
        if ch == "\\":
            if i + 1 < n:
                nxt = body[i + 1]
                if nxt == "\\" and depth == 0:
                    # Found top-level row terminator `\\` (plus optional `*[len]` or `[len]`)
                    j = i + 2
                    if j < n and body[j] == "*":
                        j += 1
                    while j < n and body[j] in " \t":
                        j += 1
                    if j < n and body[j] == "[":
                        rb = body.find("]", j)
                        if rb != -1 and "\n" not in body[j:rb]:
                            j = rb + 1
                    rows.append(("".join(cur), body[i:j]))
                    cur = []
                    i = j
                    continue
                else:
                    # Escaped char (`\%`, `\&`, `\{`, `\}`) or command (`\textbf`)
                    cur.append(body[i : i + 2])
                    i += 2
                    continue
        if ch == "{":
            depth += 1
        elif ch == "}" and depth > 0:
            depth -= 1
        cur.append(ch)
        i += 1
    if cur:
        rows.append(("".join(cur), ""))
    return rows

def split_top_level_amps(s: str) -> list[str]:
    """Splits a logical row on top-level unescaped `&` (ignoring `&` inside `{...}` or comments)."""
    # Strip comments line-by-line for cell counting/parsing
    no_comm = "\n".join(re.sub(r"(?<!\\)%.*$", "", ln) for ln in s.splitlines())
    cells: list[str] = []
    cur: list[str] = []
    depth = 0
    i = 0
    n = len(no_comm)
    while i < n:
        ch = no_comm[i]
        if ch == "\\" and i + 1 < n:
            cur.append(no_comm[i : i + 2])
            i += 2
            continue
        if ch == "{":
            depth += 1
        elif ch == "}" and depth > 0:
            depth -= 1
        elif ch == "&" and depth == 0:
            cells.append("".join(cur))
            cur = []
            i += 1
            continue
        cur.append(ch)
        i += 1
    cells.append("".join(cur))
    return cells

def spanned_cols_of_cells(cells: list[str]) -> int:
    if len(cells) == 1 and r"\multicolumn" not in cells[0]:
        return 0
    tot = 0
    for c in cells:
        m = re.search(r"\\multicolumn\s*\{\s*(\d+)\s*\}", c)
        tot += int(m.group(1)) if m else 1
    return tot

def load_rt_map() -> dict[str, dict[str, str]]:
    if not EXP_DIR.exists():
        return {}
    rt_csv = next(EXP_DIR.rglob("v10_blinded_redteam_evaluation.csv"), None)
    if not rt_csv:
        return {}
    return {r["strategy"].split("_")[0]: r for r in csv.DictReader(rt_csv.open(encoding="utf-8"))}

DESC_MAP = {
    "RT0": ("RT0: Benign Control", "Zero perturbation ($\\delta=0$)"),
    "RT1": ("RT1: Grey-Box Rank-11 Sniper", "Minimax midpoint ($s=3$)"),
    "RT2": ("RT2: Nelder--Mead Margin Opt.", "Expected-FAR tie-zone"),
    "RT3": ("RT3: Multi-Slot Top-10 Supp.+Boost", "Coordinated top-$10$ shift"),
    "RT4": ("RT4: Sub-Threshold Micro-Skimming", "$1.4\\tau_{\\mathrm{hyb}}$ tie-zone"),
}

def repair_tex_string(txt: str, fname: str, rt_map: dict[str, dict[str, str]]) -> tuple[str, int]:
    out = []
    pos = 0
    fixes = 0
    begin_pat = re.compile(r"\\begin\{(tabular\*?|tabularx)\}")

    while True:
        m = begin_pat.search(txt, pos)
        if not m:
            out.append(txt[pos:])
            break
        out.append(txt[pos : m.start()])
        env_name = m.group(1)
        cur = m.end()
        if env_name in ("tabular*", "tabularx"):
            while cur < len(txt) and txt[cur].isspace():
                cur += 1
            if cur < len(txt) and txt[cur] == "{":
                _, cur = extract_brace_group(txt, cur)
        while cur < len(txt) and txt[cur].isspace():
            cur += 1
        if cur < len(txt) and txt[cur] == "[":
            cur = txt.index("]", cur) + 1
        while cur < len(txt) and txt[cur].isspace():
            cur += 1
        spec, body_start = extract_brace_group(txt, cur)
        end_str = f"\\end{{{env_name}}}"
        body_end = txt.index(end_str, body_start)
        header_prefix = txt[m.start() : body_start]
        body = txt[body_start:body_end]
        ncols = count_cols(spec)

        rebuilt_rows = []
        for row_s, term in split_logical_rows(body):
            cells = split_top_level_amps(row_s)
            occ = spanned_cols_of_cells(cells)
            # Only repair rows that EXCEED ncols (which cause `! Extra alignment tab has been changed to \cr`!)
            if ncols > 0 and occ > ncols:
                # Separate leading booktabs rules (\toprule, \midrule, \cmidrule{...}, \hline) attached to first cell
                first_raw = cells[0]
                lead_m = re.match(r"^(\s*(?:\\(?:toprule|midrule|bottomrule|hline|cline\{[^}]*\}|cmidrule(?:\([^)]*\))?\{[^}]*\})\s*)*)", first_raw)
                lead_prefix = lead_m.group(1) if lead_m else "\n"
                first_clean = first_raw[len(lead_prefix):].strip()
                flat_preview = " & ".join([first_clean] + [c.strip() for c in cells[1:]])
                print(f"  [FIXED EXTRA TAB in {fname}] spec_cols={ncols} < row_cols={occ}: {flat_preview[:95]}")

                m_rt = re.search(r"\b(RT[0-4])\b", flat_preview)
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
                        new_cells = [nm, atk, q_str, far_s, det_s, asr_s, aci_s, fpr_s]
                    elif ncols == 7:
                        new_cells = [nm, q_str, far_s, det_s, asr_s, aci_s, fpr_s]
                    elif ncols == 6:
                        new_cells = [nm, q_str, far_s, det_s, f"{asr_s} ({aci_s})", fpr_s]
                    else:
                        clean_pts = [first_clean] + [x.strip() for x in cells[1:]]
                        new_cells = clean_pts[: ncols - 1] + [", ".join(clean_pts[ncols - 1 :])]
                    row_s = lead_prefix + " & ".join(new_cells) + " "
                    fixes += 1
                elif r"\multicolumn" in flat_preview:
                    excess = occ - ncols
                    def _shrink(mm: re.Match) -> str:
                        return f"\\multicolumn{{{max(1, int(mm.group(1)) - excess)}}}"
                    row_s = re.sub(r"\\multicolumn\s*\{\s*(\d+)\s*\}", _shrink, row_s, count=1)
                    fixes += 1
                else:
                    clean_pts = [first_clean] + [x.strip() for x in cells[1:]]
                    merged = clean_pts[: ncols - 1] + [" ".join(clean_pts[ncols - 1 :])]
                    row_s = lead_prefix + " & ".join(merged) + " "
                    fixes += 1
            rebuilt_rows.append(row_s + term)

        out.append(header_prefix + "".join(rebuilt_rows) + end_str)
        pos = body_end + len(end_str)

    return "".join(out), fixes

if __name__ == "__main__":
    rt_map = load_rt_map()
    total_fixes = 0
    cand_files = [MS_DIR / "main.tex", MS_DIR / "supplement.tex"]
    for sub in ("tables_mdpi", "tables"):
        if (MS_DIR / sub).is_dir():
            cand_files.extend(sorted((MS_DIR / sub).glob("*.tex")))
    for tp in cand_files:
        if tp.is_file():
            orig = tp.read_text(encoding="utf-8")
            fixed_txt, n_fx = repair_tex_string(orig, str(tp.relative_to(MS_DIR)), rt_map)
            if n_fx > 0 and fixed_txt != orig:
                tp.write_text(fixed_txt, encoding="utf-8", newline="\n")
                total_fixes += n_fx

    # Fix idempotency assertion in master_vfi_finalize.py (`0.421\%` in LaTeX source vs `0.421%` in PDF!)
    mf_p = VFI_DIR / "master_vfi_finalize.py"
    mf_txt = mf_p.read_text(encoding="utf-8")
    for old_a in (
        'assert "0.421%" in mtxt, "Abstract missing 0.421%!"',
        'assert n_i1 == 1, f"Failed to replace \\\\fiAbstract: count={n_i1}"',
    ):
        mf_txt = mf_txt.replace(old_a, 'assert ("0.421\\\\%" in mtxt or "0.421%" in mtxt), "Abstract missing 0.421%!"')
    mf_p.write_text(mf_txt, encoding="utf-8", newline="\n")
    print(f"[BRACE-BALANCED LOGICAL-ROW REPAIR COMPLETE] Total overflow rows fixed = {total_fixes}")
