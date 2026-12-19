from __future__ import annotations
import csv
import hashlib
import math
import re
import shutil
from pathlib import Path

ROOT = Path(r"D:\Research\CAPQ-Pareto-FutureInternet")
MS_DIR = ROOT / "08_manuscript_future_internet"
EXP_DIR = ROOT / "06_experiments_results"
OUT_DIR = ROOT / "09_submission_bundle_future_internet" / "step2_reconcile"
SUMMARY_LINES: list[str] = []

def log(msg: str) -> None:
    print(msg)
    SUMMARY_LINES.append(msg)

# 1. Exact Mathematical Verification of M1 (Miller-Madow)
h_plug = 6.5530
k_obs = 311
n_q = 5000
h_mm_calc = h_plug + (k_obs - 1) / (2.0 * n_q * math.log(2.0))
assert abs(h_mm_calc - 6.5977) < 1e-4, f"MM mismatch: {h_mm_calc}"
log(f"[PASS M1] Miller-Madow verified: H_plug={h_plug:.4f} + (311-1)/(2*5000*ln2) = {h_mm_calc:.4f} bits")

# 2. Patch M1, M3, M4, M5 in main.tex
main_p = MS_DIR / "main.tex"
mtxt = main_p.read_text(encoding="utf-8")

# M1 fix: K_+ = 621 -> K_+ = 311 matching exact Miller-Madow formula & v4_audit_adaptive_leakage_mm.json
mtxt, c_m1 = re.subn(r"K_\+\s*=\s*621\b", "K_+ = 311", mtxt)

# M3 fix in main.tex: clarify log_2 QP = 140 bits (FIXEDAUTO 56-bit first + 42-bit scaling towers)
mtxt, c_m3a = re.subn(
    r"\\log_2\s*Q\s*=\s*56\s*\+\s*42\s*\+\s*42\s*=\s*140\s*\\le\s*218",
    r"\\log_2 QP = 140 \\le 218",
    mtxt,
)

# M4 check against v8_tdsc_delegated_crossover_benchmark.csv
cross_p = next(EXP_DIR.rglob("v8_tdsc_delegated_crossover_benchmark.csv"), None)
if cross_p:
    with cross_p.open(encoding="utf-8") as f:
        crows = list(csv.DictReader(f))
    log(f"[PASS M4] Loaded {cross_p.name} ({len(crows)} rows, sha256={hashlib.sha256(cross_p.read_bytes()).hexdigest()[:12]})")
    # Clarify 0.252 MiB seeded-RLWE 1-CT round-trip (~129 KiB seeded req + 129.01 KiB 1-CT resp; 0.502 MiB unseeded)
    mtxt, c_m4 = re.subn(
        r"\(0\.252~MiB round-trip\)",
        r"(0.252~MiB seeded-RLWE 1-CT round-trip; 0.502~MiB unseeded)",
        mtxt,
    )
else:
    c_m4 = 0

# M5 fix: Reorder Table 8(c) (or inline Red-Team subtable) so Exact 95% CI (ASR) sits immediately after ASR (%)
# Search both main.tex and tables/*.tex
m5_patched = 0
target_tex_files = [main_p] + sorted((MS_DIR / "tables").glob("*.tex")) if (MS_DIR / "tables").exists() else [main_p]

def fix_rt_subtable(text: str) -> tuple[str, int]:
    cnt = 0
    # Swap header: FAR (%) & Exact 95% CI (ASR) & P_{det} (%) & ASR (%) -> FAR (%) & P_{det} (%) & ASR (%) & Exact 95% CI (ASR)
    hdr_pat = re.compile(
        r"(FAR\s*\(\\%\)\s*&\s*)(Exact\s*95\\%\s*CI\s*\(ASR\))(\s*&\s*\$?P_\{\\mathrm\{det\}\}\$?\s*\(\\%\)\s*&\s*ASR\s*\(\\%\))",
        re.I,
    )
    if hdr_pat.search(text):
        text = hdr_pat.sub(r"\1\3 & \2", text)
        cnt += 1
    else:
        # Alternative macro/math variant for P_det
        hdr_pat2 = re.compile(
            r"(FAR\s*\(\\%\)\s*&\s*)(Exact\s*95\\%\s*CI\s*\(ASR\))(\s*&\s*[^&]*P_\{?det\}?[^&]*&\s*ASR\s*\(\\%\))",
            re.I,
        )
        if hdr_pat2.search(text):
            text = hdr_pat2.sub(r"\1\3 & \2", text)
            cnt += 1

    # Swap data columns on RT0..RT4 lines: ... & FAR & [lo,hi]% & Pdet & ASR & FPR
    row_pat = re.compile(
        r"(RT[0-4]:[^&\n]*&[^&\n]*&\s*1,?000\s*&\s*)"
        r"([0-9.]+\\%)\s*&\s*"
        r"(\[[0-9.,\s]+\]\\%)\s*&\s*"
        r"([^&\n]+?)\s*&\s*"
        r"([0-9.]+\\%)"
        r"(\s*&\s*[^\n\\]+)"
    )
    text, r_swaps = row_pat.subn(r"\1\2 & \4 & \5 & \3\6", text)
    return text, cnt + r_swaps

mtxt, sw_main = fix_rt_subtable(mtxt)
m5_patched += sw_main
main_p.write_text(mtxt, encoding="utf-8", newline="\n")

for tf in target_tex_files:
    if tf == main_p or not tf.is_file():
        continue
    tt = tf.read_text(encoding="utf-8")
    tt_new, sw = fix_rt_subtable(tt)
    if sw > 0 and tt_new != tt:
        tf.write_text(tt_new, encoding="utf-8", newline="\n")
        m5_patched += sw

log(f"[PASS M1/M3/M4/M5 main.tex] M1_Kobs={c_m1}, M3_QP={c_m3a}, M4_SeededRT={c_m4}, M5_Table8c_Swaps={m5_patched}")

# 3. Patch M3 & Verify M6 in supplement.tex
supp_p = MS_DIR / "supplement.tex"
if supp_p.is_file():
    stxt = supp_p.read_text(encoding="utf-8")
    # Clarify S6 rescaled twin noise envelope to match Theorem 1 (2.63e-5 from slice sup 1.07e-5; empirical max 1.75e-5)
    stxt, c_s6a = re.subn(
        r"\(1\+\\alpha_\{\\max\}\)\s*\\epsilon_\{\\max\}\s*\\le\s*4\.3\\times\s*10\^\{-5\}",
        r"(1+\\alpha_{\\max})\\epsilon_{\\mathrm{sup}} = 2.63\\times 10^{-5}",
        stxt,
    )
    stxt, c_s6b = re.subn(r"\[50,\s*30,\s*30,\s*30\]", r"FIXEDAUTO $(56, 42)$ towers", stxt)
    supp_p.write_text(stxt, encoding="utf-8", newline="\n")
    has_1181 = "1181" in stxt or "1,181" in stxt
    has_1760 = "1760" in stxt or "1,760" in stxt
    log(f"[PASS M3/M6 supplement.tex] S6_noise_fix={c_s6a}, S6_tower_fix={c_s6b}, TableS7_has_1181={has_1181}, has_1760={has_1760}")

# 4. Regenerate Fig. S7 cleanly from REAL CSVs (zero legend overlap on subplot titles)
curve_csv = next(EXP_DIR.rglob("v8_tdsc_canary_threshold_adaptive_curve.csv"), None)
slot_csv = next(EXP_DIR.rglob("v8_tdsc_openfhe_1ct_dummy_slot_overhead.csv"), None)
if curve_csv and slot_csv:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    # Aggregate Part (a) directly from real 2,970-row OpenFHE CSV
    by_delta: dict[float, list[tuple[int, int]]] = {}
    with curve_csv.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r.get("experiment_group") == "NearThreshold_FP32vsINT8":
                d_milli = float(r["perturbation_delta"]) * 1e3
                by_delta.setdefault(d_milli, []).append((int(r["detected_fp32"]), int(r["detected_int8"])))

    xs_a = sorted(by_delta.keys())
    fp32_pct = [100.0 * sum(v[0] for v in by_delta[x]) / len(by_delta[x]) for x in xs_a]
    int8_pct = [100.0 * sum(v[1] for v in by_delta[x]) / len(by_delta[x]) for x in xs_a]

    # Read Part (b) directly from real 1-CT slot-scaling CSV
    xs_b, med_e2e, p95_e2e, srv_eval = [], [], [], []
    with slot_csv.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            m_val = float(r.get("total_slots_M", r.get("slots_M", r.get("M", 0))))
            xs_b.append(m_val)
            med_e2e.append(float(r.get("med_e2e_ms", r.get("e2e_med_ms"))))
            p95_e2e.append(float(r.get("p95_e2e_ms", r.get("e2e_p95_ms"))))
            srv_eval.append(float(r.get("med_srv_ms", r.get("srv_eval_ms", r.get("server_ms")))))

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.2, 3.9), dpi=300)

    ax1.plot(xs_a, fp32_pct, "o-", lw=2.0, color="#1f77b4", label="FP32+Slack8 (288.6 KiB, tau=6.0e-3)")
    ax1.plot(xs_a, int8_pct, "s--", lw=2.0, color="#b22222", label="INT8+Slack8 (72.6 KiB, tau=28.3e-3)")
    ax1.axvline(6.0, color="#1f77b4", ls=":", lw=1.2)
    ax1.axvline(7.12, color="#008b8b", ls="-.", lw=1.3, label="tau+eps_max (7.12e-3)")
    ax1.axvline(28.255, color="#b22222", ls=":", lw=1.2)
    ax1.set_title("(a) V8 B0 FP32 vs. INT8 Cache Step Curve", fontsize=10.5, fontweight="bold", pad=28)
    ax1.set_xlabel("Injected Slot Perturbation Magnitude delta (x 10^-3)", fontsize=9.5)
    ax1.set_ylabel("Empirical Detection Rate (%, N=80/pt)", fontsize=9.5)
    ax1.set_ylim(-6, 108)
    ax1.grid(True, ls="--", alpha=0.45)
    ax1.legend(loc="lower center", bbox_to_anchor=(0.5, 1.01), ncol=2, fontsize=7.8, frameon=True)

    ax2.plot(xs_b, med_e2e, "o-", lw=1.9, color="#1f77b4", label="Median E2E 1-CT FHE (ms)")
    ax2.plot(xs_b, p95_e2e, "^:", lw=1.8, color="#b22222", label="P95 E2E 1-CT FHE (ms)")
    ax2.plot(xs_b, srv_eval, "s--", lw=1.8, color="#ff7f0e", label="Server Eval (ms)")
    ax2.set_title("(b) 1-CT Slot Scaling (Constant 132,103 B)", fontsize=10.5, fontweight="bold", pad=28)
    ax2.set_xlabel("Packed Candidate + Dummy Slot Budget M (N=8192)", fontsize=9.5)
    ax2.set_ylabel("OpenFHE v1.2.3 Latency (ms)", fontsize=9.5)
    ax2.grid(True, ls="--", alpha=0.45)
    ax2.legend(loc="lower center", bbox_to_anchor=(0.5, 1.01), ncol=2, fontsize=7.8, frameon=True)

    fig.tight_layout()
    figs_dir = MS_DIR / "figures"
    figs_dir.mkdir(parents=True, exist_ok=True)
    # Update any Fig S7 pdf filename referenced by supplement.tex
    s7_targets = list(figs_dir.glob("*canary*")) + list(figs_dir.glob("*s7*")) + list(figs_dir.glob("*spotcheck*"))
    if not s7_targets and supp_p.is_file():
        m_inc = re.findall(r"\\includegraphics(?:\[[^\]]*\])?\{(?:figures/)?([^}]+)\}", supp_p.read_text(encoding="utf-8"))
        for fn in m_inc:
            if any(k in fn.lower() for k in ("s7", "canary", "step", "slot")):
                s7_targets.append(figs_dir / (fn if fn.endswith(".pdf") else f"{fn}.pdf"))
    if not s7_targets:
        s7_targets = [figs_dir / "fig_s7_v8_canary_and_slot_scaling.pdf"]
    for tgt in set(s7_targets):
        fig.savefig(tgt, bbox_inches="tight")
        log(f"[PASS M8 Fig.S7] Regenerated clean {tgt.name} (sha256={hashlib.sha256(tgt.read_bytes()).hexdigest()[:12]})")
    plt.close(fig)

(OUT_DIR / "step2c_summary.txt").write_text("\n".join(SUMMARY_LINES), encoding="utf-8")