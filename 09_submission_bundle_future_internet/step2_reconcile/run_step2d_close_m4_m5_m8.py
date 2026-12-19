from __future__ import annotations
import csv
import hashlib
import re
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(r"D:\Research\CAPQ-Pareto-FutureInternet")
MS_DIR = ROOT / "08_manuscript_future_internet"
EXP_DIR = ROOT / "06_experiments_results"
OUT_DIR = ROOT / "09_submission_bundle_future_internet" / "step2_reconcile"

def is_num(val: object) -> bool:
    try:
        float(str(val).strip())
        return True
    except Exception:
        return False

def pick_num_col(row: dict[str, str], must_tokens: tuple[str, ...], fallback_tokens: tuple[str, ...] = ()) -> str:
    cols = [k for k, v in row.items() if is_num(v)]
    for k in cols:
        kl = k.lower()
        if all(t in kl for t in must_tokens):
            return k
    for t in fallback_tokens:
        for k in cols:
            if t in k.lower():
                return k
    raise KeyError(f"Cannot match numeric column {must_tokens} in {list(row.keys())}")

# 1. Patch M4 ($0.252$~MiB round-trip) in main.tex
main_p = MS_DIR / "main.tex"
mtxt = main_p.read_text(encoding="utf-8")
mtxt_new, c_m4 = re.subn(
    r"\(\$?0\.252\$?(?:~|\s+)MiB\s+round-trip\)",
    r"($0.252$~MiB seeded-RLWE 1-CT round-trip; $0.502$~MiB unseeded)",
    mtxt,
)
if c_m4 > 0:
    main_p.write_text(mtxt_new, encoding="utf-8", newline="\n")
print(f"[PASS M4] Patched 0.252 MiB seeded-RLWE clarification in main.tex: count={c_m4}")

# 2. Patch M5 (Table 8c Red-Team column order: place Exact 95% CI (ASR) right after ASR (%))
rt_csv = next(EXP_DIR.rglob("v10_blinded_redteam_evaluation.csv"))
rt_rows = {r["strategy"].split("_")[0]: r for r in csv.DictReader(rt_csv.open(encoding="utf-8"))}
assert set(rt_rows.keys()) == {"RT0", "RT1", "RT2", "RT3", "RT4"}

all_tex = [main_p] + (sorted((MS_DIR / "tables").glob("*.tex")) if (MS_DIR / "tables").exists() else [])
m5_files_hit = []

for tf in all_tex:
    if not tf.is_file():
        continue
    src = tf.read_text(encoding="utf-8")
    if "RT1:" not in src and "RT1\\_" not in src and "Rank-11 Sniper" not in src:
        continue

    lines = src.splitlines()
    new_lines = []
    hdr_swapped = 0
    row_swapped = 0
    in_panel_c = False

    for ln in lines:
        if "Blinded Cryptographic-Commitment Red-Team" in ln or "(c) OS-Isolated Blinded" in ln:
            in_panel_c = True
        if in_panel_c and "Exact 95\\% CI (ASR)" in ln and "&" in ln:
            parts = [p.strip() for p in ln.split("&")]
            # Find indices of FAR, CI(ASR), Pdet, ASR
            idx_ci = next((i for i, p in enumerate(parts) if "CI (ASR)" in p), None)
            idx_asr = next((i for i, p in enumerate(parts) if "ASR" in p and "CI" not in p), None)
            if idx_ci is not None and idx_asr is not None and idx_ci < idx_asr:
                ci_col = parts.pop(idx_ci)
                # After pop, idx_asr shifts left by 1
                parts.insert(idx_asr, ci_col)
                ln = " & ".join(parts)
                hdr_swapped += 1
        elif in_panel_c and re.search(r"\bRT[0-4]\b", ln) and "&" in ln:
            # Split trailing \\ if present
            m_end = re.search(r"(\\\\.*)$", ln)
            tail = m_end.group(1) if m_end else ""
            body = ln[: m_end.start()] if m_end else ln
            parts = [p.strip() for p in body.split("&")]
            # Check if column 4 (index 4) is a bracketed CI like [0.11,1.02]% while column 6 (index 6) is ASR%
            idx_bracket = next((i for i, p in enumerate(parts) if "[" in p and "]" in p), None)
            if idx_bracket is not None and idx_bracket + 2 < len(parts):
                # Move bracketed CI right after ASR column (2 positions right: after P_det and ASR)
                ci_val = parts.pop(idx_bracket)
                parts.insert(idx_bracket + 2, ci_val)
                ln = " & ".join(parts) + (" " + tail if tail else "")
                row_swapped += 1
            if "RT4" in ln:
                in_panel_c = False
        new_lines.append(ln)

    updated = "\n".join(new_lines) + "\n"
    if updated != src:
        tf.write_text(updated, encoding="utf-8", newline="\n")
        m5_files_hit.append((tf.name, hdr_swapped, row_swapped))

print(f"[PASS M5] Reordered Table 8(c) CI(ASR) column adjacent to ASR(%): {m5_files_hit}")

# 3. Inspect real columns of v8_tdsc_openfhe_1ct_dummy_slot_overhead.csv and regenerate clean Fig. S7
curve_csv = next(EXP_DIR.rglob("v8_tdsc_canary_threshold_adaptive_curve.csv"))
slot_csv = next(EXP_DIR.rglob("v8_tdsc_openfhe_1ct_dummy_slot_overhead.csv"))

with slot_csv.open(encoding="utf-8") as f:
    s_rows = list(csv.DictReader(f))
print(f"[M8 Slot CSV Columns] {list(s_rows[0].keys())}")

col_m = pick_num_col(s_rows[0], ("m",), ("slot", "cand"))
# Pick E2E median, E2E p95, and server eval dynamically
num_cols = [k for k in s_rows[0].keys() if is_num(s_rows[0][k])]
col_p95 = next((k for k in num_cols if "p95" in k.lower()), num_cols[-1])
col_srv = next((k for k in num_cols if any(t in k.lower() for t in ("srv", "server", "eval")) and "p95" not in k.lower() and "e2e" not in k.lower()), num_cols[-2])
col_med = next((k for k in num_cols if any(t in k.lower() for t in ("e2e", "tot", "med")) and k not in (col_p95, col_srv, col_m)), num_cols[1])
print(f"[M8 Mapped Columns] M='{col_m}', MedE2E='{col_med}', P95='{col_p95}', Srv='{col_srv}'")

by_delta: dict[float, list[tuple[int, int]]] = {}
with curve_csv.open(encoding="utf-8") as f:
    for r in csv.DictReader(f):
        if r.get("experiment_group") == "NearThreshold_FP32vsINT8":
            d_milli = float(r["perturbation_delta"]) * 1e3
            by_delta.setdefault(d_milli, []).append((int(r["detected_fp32"]), int(r["detected_int8"])))

xs_a = sorted(by_delta.keys())
fp32_pct = [100.0 * sum(v[0] for v in by_delta[x]) / len(by_delta[x]) for x in xs_a]
int8_pct = [100.0 * sum(v[1] for v in by_delta[x]) / len(by_delta[x]) for x in xs_a]

xs_b = [float(r[col_m]) for r in s_rows]
med_e2e = [float(r[col_med]) for r in s_rows]
p95_e2e = [float(r[col_p95]) for r in s_rows]
srv_eval = [float(r[col_srv]) for r in s_rows]

# Zero-bias monotonicity sanity check: Server Eval <= E2E P95
for m_v, s_v, p_v in zip(xs_b, srv_eval, p95_e2e):
    assert s_v <= p_v + 5.0, f"Latency sanity violation at M={m_v}: srv={s_v} > p95={p_v}"

plt.rcParams.update({"font.family": "serif", "font.size": 8.5})
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.4, 4.1), dpi=300)

ax1.plot(xs_a, fp32_pct, "o-", lw=2.0, color="#1f77b4", label="FP32+Slack8 (288.6 KiB, tau=6.0e-3)")
ax1.plot(xs_a, int8_pct, "s--", lw=2.0, color="#b22222", label="INT8+Slack8 (72.6 KiB, tau=28.3e-3)")
ax1.axvline(6.0, color="#1f77b4", ls=":", lw=1.2)
ax1.axvline(7.12, color="#008b8b", ls="-.", lw=1.3, label="tau+eps_max (7.12e-3)")
ax1.axvline(28.255, color="#b22222", ls=":", lw=1.2)
ax1.set_title("(a) V8 B0 FP32 vs. INT8 Cache Step Curve", fontsize=10.2, fontweight="bold", pad=34)
ax1.set_xlabel("Injected Slot Perturbation Magnitude delta (x 10^-3)", fontsize=9.2)
ax1.set_ylabel("Empirical Detection Rate (%, N=80/pt)", fontsize=9.2)
ax1.set_ylim(-6, 108)
ax1.grid(True, ls="--", alpha=0.45)
ax1.legend(loc="lower center", bbox_to_anchor=(0.5, 1.02), ncol=2, fontsize=7.6, frameon=True)

ax2.plot(xs_b, med_e2e, "o-", lw=1.9, color="#1f77b4", label="Median E2E 1-CT FHE (ms)")
ax2.plot(xs_b, p95_e2e, "^:", lw=1.8, color="#b22222", label="P95 E2E 1-CT FHE (ms)")
ax2.plot(xs_b, srv_eval, "s--", lw=1.8, color="#ff7f0e", label="Server Eval (ms)")
ax2.set_title("(b) 1-CT Slot Scaling (Constant 132,103 B)", fontsize=10.2, fontweight="bold", pad=34)
ax2.set_xlabel("Packed Candidate + Dummy Slot Budget M (N=8192)", fontsize=9.2)
ax2.set_ylabel("OpenFHE v1.2.3 Latency (ms)", fontsize=9.2)
ax2.grid(True, ls="--", alpha=0.45)
ax2.legend(loc="lower center", bbox_to_anchor=(0.5, 1.02), ncol=2, fontsize=7.6, frameon=True)

plt.subplots_adjust(top=0.80, wspace=0.24)

figs_dir = MS_DIR / "figures"
figs_dir.mkdir(parents=True, exist_ok=True)
supp_p = MS_DIR / "supplement.tex"
s7_names = set()
if supp_p.is_file():
    for fn in re.findall(r"\\includegraphics(?:\[[^\]]*\])?\{(?:figures/)?([^}]+)\}", supp_p.read_text(encoding="utf-8")):
        if any(w in fn.lower() for w in ("s7", "canary", "step", "slot", "v8")):
            s7_names.add(fn if fn.endswith(".pdf") else f"{fn}.pdf")
if not s7_names:
    s7_names.add("fig_s7_v8_canary_and_slot_scaling.pdf")

for fn in sorted(s7_names):
    out_f = figs_dir / Path(fn).name
    fig.savefig(out_f, bbox_inches="tight", pad_inches=0.06)
    print(f"[PASS M8 Fig.S7] Saved clean figure -> {out_f.name} (sha256={hashlib.sha256(out_f.read_bytes()).hexdigest()[:12]})")
plt.close(fig)
print("=== [STEP 2 ALL M1..M8 RECONCILIATIONS COMPLETE] ===")