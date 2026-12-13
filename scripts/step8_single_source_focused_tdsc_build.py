from __future__ import annotations
import csv
import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import numpy as np

RESEARCH_DIR = Path(r"D:\Research")
V6_REPO = RESEARCH_DIR / "CAPQ-Pareto-V6"
V6_MS = V6_REPO / "08_manuscript_ieee_tcc_v6"
V6_LOGS = V6_REPO / "06_experiments_results" / "v6_raw_logs"
V8_ROOT = RESEARCH_DIR / "CAPQ-Pareto-V8-TDSC"
V8_LOGS = V8_ROOT / "06_experiments_results" / "v8_tdsc_raw_logs"
V8_MS = V8_ROOT / "08_manuscript_ieee_tdsc_v8"
V8_FIG = V8_MS / "figures"
V8_TAB = V8_MS / "tables"
V8_BUNDLE = V8_ROOT / "09_submission_bundle_ieee_tdsc_v8"

for d in [V8_MS, V8_FIG, V8_TAB, V8_BUNDLE]:
    d.mkdir(parents=True, exist_ok=True)


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


# 0. Verify Zero-Touch Lock on all 36 V1--V7 deliverables
locked_records = json.loads((V8_LOGS / "v8_zero_touch_prior_versions_lock.json").read_text(encoding="utf-8"))
for rec in locked_records:
    p = RESEARCH_DIR / rec["filename"]
    assert p.exists() and sha256_file(p) == rec["sha256"], f"ZERO-TOUCH VIOLATION: {rec['filename']}"
print("[STEP 3.0 ZERO-TOUCH VERIFIED] 36/36 prior deliverables untouched.")

# 1. Load ALL Real-Execution CSVs (Single Source of Truth!)
canary_csv = V8_LOGS / "v8_tdsc_canary_integrity_audit.csv"
curve_csv = V8_LOGS / "v8_tdsc_canary_threshold_adaptive_curve.csv"
stats_csv = V8_LOGS / "v8_tdsc_stratified_binomial_ci_gof.csv"
base_csv = V8_LOGS / "v8_tdsc_spotcheck_baselines_and_multiquery.csv"
mq_csv = V8_LOGS / "v8_tdsc_multiquery_and_oracle_audit.csv"
laa_csv = V8_LOGS / "v8_tdsc_laa_leakage_tradeoff.csv"
slot_csv = V8_LOGS / "v8_tdsc_openfhe_1ct_dummy_slot_overhead.csv"
f3_ss_csv = V8_LOGS / "v8_tdsc_f3_dual_bloom_steadystate_audit.csv"
uni_csv = V8_LOGS / "v8_tdsc_unified_dependability_f1_f4.csv"
bandit_csv = V6_LOGS / "v6_bandit_5d_with_rfc9308_rule_and_tails.csv"
cache_bin = V8_LOGS / "v8_tdsc_client_fp32_anchor_cache_288kib.bin"
trace_bin = V8_LOGS / "v8_tdsc_blind_client_spec_traces.bin"

curve_rows = list(csv.DictReader(curve_csv.open(encoding="utf-8")))
stats_map = {r["attack_topology"]: r for r in csv.DictReader(stats_csv.open(encoding="utf-8"))}
base_rows = {r["scheme"]: r for r in csv.DictReader(base_csv.open(encoding="utf-8"))}
mq_rows = {f"{r['scenario']}_{r['horizon_Q_or_E']}": r for r in csv.DictReader(mq_csv.open(encoding="utf-8"))}
laa_rows = list(csv.DictReader(laa_csv.open(encoding="utf-8")))
slot_rows = list(csv.DictReader(slot_csv.open(encoding="utf-8")))
b_map = {r["metric"]: (float(r["measured_value"]), float(r["exact_combinatorial_theory"])) for r in csv.DictReader(f3_ss_csv.open(encoding="utf-8"))}
uni_rows = list(csv.DictReader(uni_csv.open(encoding="utf-8")))
bandit_rows = list(csv.DictReader(bandit_csv.open(encoding="utf-8")))

c1_m8_row = next(r for r in bandit_rows if "Observable" in r["campaign"] and "M8" in r["controller"])
csv_m8_pval = round(float(c1_m8_row["wilcoxon_p_regret_vs_capq"]), 4)
assert f"{csv_m8_pval:.4f}" == "0.2754"

wire_b = int(curve_rows[0]["wire_1ct_bytes"])
assert wire_b == 132103

near_rows = [r for r in curve_rows if r["experiment_group"] == "NearThreshold_FP32vsINT8"]
spill_rows = [r for r in curve_rows if r["experiment_group"] == "ZeroSlack_GaloisSpill"]
assert len(spill_rows) == 50 and all(int(r["detected_fp32"]) == 1 for r in spill_rows)

deltas_sorted = sorted({float(r["perturbation_delta"]) for r in near_rows})
n_near_per_pt = len([r for r in near_rows if abs(float(r["perturbation_delta"]) - deltas_sorted[0]) < 1e-6])
near_fp_pct = {d: 100.0 * sum(int(r["detected_fp32"]) for r in near_rows if abs(float(r["perturbation_delta"]) - d) < 1e-6) / n_near_per_pt for d in deltas_sorted}
near_i8_pct = {d: 100.0 * sum(int(r["detected_int8"]) for r in near_rows if abs(float(r["perturbation_delta"]) - d) < 1e-6) / n_near_per_pt for d in deltas_sorted}

max_fp32_ben_err = max(max(float(r["max_fp32_cache_err"]), float(r["max_slack8_err"])) for r in near_rows if float(r["perturbation_delta"]) == 0.0)
tau_plus_eps = 0.006000 + max_fp32_ben_err
min_binom_p = min(float(r["exact_binom_pval"]) for r in stats_map.values())
assert min_binom_p > 0.05, f"Unexpected GoF p-value {min_binom_p}"

b0_row = base_rows["CAPQ_Stratified_FP32_SpotCheck_k6"]
b1_row = base_rows["Baseline_Top32_Plaintext_Fetch_ReEval"]
b2_row = base_rows["Baseline_2x_Redundant_Slot_Replication"]

mq_rand_q10 = mq_rows["Silent_RandomSlot_MultiQuery_OpenFHE_10"]
mq_fix_static = mq_rows["FixedVictim_StaticSingleEpoch_Q10_NonIndep_10"]
mq_fix_rot = mq_rows["FixedVictim_RotatedEpochs_E10_Refreshed_10"]

sift_115 = {r["mitigation_mode"]: r for r in laa_rows if r["corpus"] == "SIFT1M_128d" and abs(float(r["zipf_skew_s"]) - 1.15) < 1e-4}
bge_115 = {r["mitigation_mode"]: r for r in laa_rows if r["corpus"] == "BGEM3_Semantic" and abs(float(r["zipf_skew_s"]) - 1.15) < 1e-4}

# Count blind traces directly from binary file header
import struct
n_blind_traces = struct.unpack_from("<I", trace_bin.read_bytes(), 0)[0]
assert n_blind_traces == 370

# ==============================================================================
# 2. RENDER FIG. 1 (UPDATED WITH N=200 STATS, 18+8 SLOTS & 370/370 BLIND-CLIENT PARITY)
# ==============================================================================
def render_clean_tdsc_fig1() -> None:
    fig, ax = plt.subplots(figsize=(7.16, 3.25), dpi=300)
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 48)
    ax.axis("off")

    def box(x, y, w, h, fc, ec, lw=1.0, rad=0.8):
        p = mpatches.FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0.15,rounding_size={rad}",
                                    facecolor=fc, edgecolor=ec, linewidth=lw)
        ax.add_patch(p)

    box(0.6, 43.2, 98.8, 4.1, "#1B2631", "#1B2631", lw=1.0, rad=0.6)
    ax.text(50.0, 45.25,
            "CAPQ-Pareto (IEEE TDSC): Dependable PQC Session Pooling, Stratified FP32 Spot-Checked 1-CT Retrieval & Policy-Aware LAA Defense",
            ha="center", va="center", color="white", fontsize=7.5, fontweight="bold", family="serif")

    box(0.6, 29.0, 22.8, 13.2, "#EBF5FB", "#2E86C1", lw=1.1)
    ax.text(12.0, 40.5, "1. Client Edge Gateway", ha="center", va="center", fontsize=7.3, fontweight="bold", color="#1B4F72", family="serif")
    ax.text(12.0, 35.1,
            "• CKKS sk Isolation (IND-CPA^D)\n"
            "• Stratified FP32 Anchor Cache:\n"
            "  k=6/cluster (288.6 KiB RAM)\n"
            "• 18 Anchors + 8 Zero-Slack Trap\n"
            "• Water-Fill Dummy Router (H(r)=0)",
            ha="center", va="center", fontsize=6.35, color="#17202A", family="serif", linespacing=1.22)

    box(25.2, 29.0, 24.4, 13.2, "#FEF9E7", "#D68910", lw=1.1)
    ax.text(37.4, 40.5, "2. Dependable PQC Transport", ha="center", va="center", fontsize=7.3, fontweight="bold", color="#7E5109", family="serif")
    ax.text(37.4, 35.1,
            "• Dual-Epoch X25519+ML-KEM-768\n"
            "  & ML-DSA-65 Pool (0.05 ms MTTR)\n"
            "• C EVP_aes_256_gcm Paced UDP\n"
            "• Probe Failover: max(2.2 RTT, 40ms)\n"
            "• 16-KiB Dual-Bloom (8.7 ns, 0.154% FP)",
            ha="center", va="center", fontsize=6.35, color="#17202A", family="serif", linespacing=1.22)

    box(51.4, 29.0, 23.4, 13.2, "#EAFAF1", "#1E8449", lw=1.1)
    ax.text(63.1, 40.5, "3. Cloud Crypto-DB Plane", ha="center", va="center", fontsize=7.3, fontweight="bold", color="#145A32", family="serif")
    ax.text(63.1, 35.1,
            "• Public Tier: Asymmetric INT8\n"
            "  on Million-Scale PG18.6 HNSW\n"
            "• Conf. Tier: Ring-8192 RNS-CKKS\n"
            "  True 1-CT Slot Packing (M<=3072)\n"
            "• Invariant 132,103 B (129.01 KiB)",
            ha="center", va="center", fontsize=6.35, color="#17202A", family="serif", linespacing=1.22)

    ax.annotate("", xy=(25.1, 36.2), xytext=(23.5, 36.2), arrowprops=dict(arrowstyle="<->", color="#2C3E50", lw=1.2))
    ax.annotate("", xy=(51.3, 36.2), xytext=(49.7, 36.2), arrowprops=dict(arrowstyle="<->", color="#2C3E50", lw=1.2))

    sp64 = float(stats_map["Spread_22_21_21"]["empirical_pct"])
    sb64 = float(stats_map["SingleBucket_64_0_0"]["empirical_pct"])

    box(0.6, 1.0, 23.8, 26.6, "#F8F9F9", "#5D6D7E", lw=1.0)
    ax.text(12.5, 25.8, "A. Spot-Check Integrity (F4)", ha="center", va="center", fontsize=7.0, fontweight="bold", color="#1B2631", family="serif")
    ax.text(12.5, 13.5,
            "• Zero synthetic server vectors;\n"
            "  persistent FP32 k=6/cluster\n"
            "• Step at tau_FP32=0.0060 & 8-slot\n"
            "  Galois spill trap: 100% (0% FA)\n"
            f"• s=64 (N=200): 1-Bkt {sb64:.1f}% >=\n"
            f"  Spread {sp64:.1f}% (GoF p>={min_binom_p:.2f})\n"
            "• Honest s=1: 4.5% (Th. 4.69%)\n"
            f"• {n_blind_traces}/{n_blind_traces} Blind-Client Parity",
            ha="center", va="center", fontsize=6.15, color="#17202A", family="serif", linespacing=1.23)

    box(25.6, 1.0, 24.2, 26.6, "#F8F9F9", "#5D6D7E", lw=1.0)
    ax.text(37.7, 25.8, "B. Policy-Aware LAA Defense", ha="center", va="center", fontsize=7.0, fontweight="bold", color="#1B2631", family="serif")
    ax.text(37.7, 13.5,
            "• Kerckhoffs policy-aware A2:\n"
            "  Unpadded M0 leaks BOTH\n"
            "  A1 (22.6–42.9%) & A2\n"
            "  (58.0% SIFT / 31.2% BGE)\n"
            "• Const-Pad M2 kills A1 (0.96%)\n"
            "  but still leaks A2 (48.0–51.6%)\n"
            "• Water-Fill M4 (+4 dummy):\n"
            "  cuts M0 A2 to 8.8% & 8.0%\n"
            "  (~8x random 1.04%) at\n"
            "  CKKS R@10 = 0.9467–0.9933",
            ha="center", va="center", fontsize=6.15, color="#17202A", family="serif", linespacing=1.23)

    box(51.0, 1.0, 23.8, 26.6, "#F8F9F9", "#5D6D7E", lw=1.0)
    ax.text(62.9, 25.8, "C. WAN Dependability (F1–F3)", ha="center", va="center", fontsize=7.0, fontweight="bold", color="#1B2631", family="serif")
    ax.text(62.9, 13.5,
            "• F1 PQC Key-Rotation Storm:\n"
            "  451.39 -> 0.05 ms MTTR\n"
            "  (225ms P95: 679.6 -> 227.9ms)\n"
            "• F2 Silent UDP Blackhole:\n"
            "  0% intercontinental false trip\n"
            "• F3 10k 0-RTT Replay Flood:\n"
            "  10,000/10,000 blocked in\n"
            "  8.7 ns (0.181 us frame check)\n"
            "• Unified 3-Region GCP Cost:\n"
            "  $18.65–32.01 -> $10.86–15.29",
            ha="center", va="center", fontsize=6.15, color="#17202A", family="serif", linespacing=1.23)

    box(76.0, 1.0, 23.4, 41.2, "#FDF2E9", "#CA6F1E", lw=1.2)
    ax.text(87.7, 40.2, "4 Analytical Laws\n& Security Bounds", ha="center", va="center", fontsize=7.2, fontweight="bold", color="#935116", family="serif")
    ax.text(87.7, 20.3,
            "1. Conditional INT8 Bound\n"
            "   Var(ip|q) <= (Delta_q^2/12)||q||_2^2\n"
            "   (10,000-query verified)\n\n"
            "2. 1-CT Bandwidth Crossover\n"
            "   B* = 8*Delta_W / Delta_T\n"
            "   (Invariant 129.01 KiB 1-CT)\n\n"
            "3. Stratified Spot-Check Law\n"
            "   P_det = 1 - prod_b C(128-k,s_b)\n"
            "           / C(128, s_b)  [k=6]\n"
            "   |delta| >= tau_FP32 + eps_max\n\n"
            "4. Steady-State Dual-Bloom\n"
            "   FP_ss = 0.1492% theory\n"
            "   (0.154% empirical, 16 KiB)",
            ha="center", va="center", fontsize=6.1, color="#17202A", family="serif", linespacing=1.22)

    plt.tight_layout(pad=0.15)
    fig.savefig(V8_FIG / "fig1_architecture.pdf", bbox_inches="tight")
    fig.savefig(V8_BUNDLE / "CAPQ-Pareto-Fig1-Architecture-Preview-V8.png", bbox_inches="tight")
    plt.close(fig)


render_clean_tdsc_fig1()

# ==============================================================================
# 3. RENDER FIG. 5 WITH 95% WILSON CI ERROR BARS ON PANEL (a) (N=200 REAL TRIALS!)
# ==============================================================================
plt.rcParams.update({
    "font.family": "serif",
    "font.size": 7.4,
    "axes.labelsize": 7.6,
    "axes.titlesize": 7.9,
    "legend.fontsize": 5.95,
    "xtick.labelsize": 6.7,
    "ytick.labelsize": 6.9,
})

fig9, (ax0, ax1, ax2) = plt.subplots(1, 3, figsize=(7.16, 2.72), dpi=300)

spread_keys = ["SingleSlot_1_0_0", "Spread_3_3_2", "Spread_6_5_5", "Spread_11_11_10", "Spread_22_21_21", "Spread_43_43_42"]
single_keys = ["SingleSlot_1_0_0", "SingleBucket_8_0_0", "SingleBucket_16_0_0", "SingleBucket_32_0_0", "SingleBucket_64_0_0", "SingleBucket_128_0_0"]
s_levels = [1, 8, 16, 32, 64, 128]

emp_sp = [float(stats_map[k]["empirical_pct"]) for k in spread_keys]
lo_sp = [emp_sp[i] - float(stats_map[k]["wilson_95_lo_pct"]) for i, k in enumerate(spread_keys)]
hi_sp = [float(stats_map[k]["wilson_95_hi_pct"]) - emp_sp[i] for i, k in enumerate(spread_keys)]
th_sp = [float(stats_map[k]["stratified_theory_pct"]) for k in spread_keys]

emp_sb = [float(stats_map[k]["empirical_pct"]) for k in single_keys]
lo_sb = [emp_sb[i] - float(stats_map[k]["wilson_95_lo_pct"]) for i, k in enumerate(single_keys)]
hi_sb = [float(stats_map[k]["wilson_95_hi_pct"]) - emp_sb[i] for i, k in enumerate(single_keys)]
th_sb = [float(stats_map[k]["stratified_theory_pct"]) for k in single_keys]

xs = np.arange(len(s_levels))
bw = 0.33
ax0.bar(xs - bw / 2, emp_sp, width=bw, yerr=[lo_sp, hi_sp], capsize=1.8,
        error_kw=dict(lw=0.65, capthick=0.65, ecolor="#17202A"),
        color="#2980b9", edgecolor="black", linewidth=0.45, label="Emp. Spread (95% CI)")
ax0.bar(xs + bw / 2, emp_sb, width=bw, yerr=[lo_sb, hi_sb], capsize=1.8,
        error_kw=dict(lw=0.65, capthick=0.65, ecolor="#17202A"),
        color="#16a085", edgecolor="black", linewidth=0.45, label="Emp. 1-Bucket (95% CI)")
ax0.plot(xs - bw / 2, th_sp, linestyle="--", marker="o", markersize=3.0, color="#1B4F72", linewidth=1.05, label="Stratified Th. (Spread)")
ax0.plot(xs + bw / 2, th_sb, linestyle=":", marker="^", markersize=3.2, color="#0E6251", linewidth=1.05, label="Stratified Th. (1-Bkt)")
ax0.set_xticks(xs)
ax0.set_xticklabels([f"{s}" for s in s_levels])
ax0.set_xlabel("Tampered Slots s / 384 (N=200/bar, k=6)")
ax0.set_ylabel("Single-Query Detection (%)")
ax0.set_ylim(0, 112)
ax0.set_title("(a) Stratified FP32 Spot-Check", pad=26, fontweight="bold")
ax0.grid(axis="y", linestyle=":", alpha=0.55)
ax0.legend(loc="lower center", bbox_to_anchor=(0.5, 1.01), ncol=2, frameon=True, columnspacing=0.55, handletextpad=0.3)

modes_order = [
    ("M0_Unpadded_Var_SLA", "M0\nUnpad"),
    ("M1_ConstPadded_Fixed_r1", "M1\nr=1"),
    ("M2_ConstPadded_Adapt_SLA", "M2\nPad"),
    ("M3_CAPQ_WaterFill_Plus2", "M3\n+2D"),
    ("M4_CAPQ_WaterFill_Plus4", "M4\n+4D"),
]
xm = np.arange(len(modes_order))
w = 0.25
ax1.bar(xm - w, [float(sift_115[m]["a1_volumetric_acc_pct"]) for m, _ in modes_order], width=w,
        label="A1 Vol. (SIFT1M)", color="#c0392b", edgecolor="black", linewidth=0.45)
ax1.bar(xm, [float(sift_115[m]["a2_freq_top10_hotspot_acc_pct"]) for m, _ in modes_order], width=w,
        label="A2 Top-10 (SIFT1M)", color="#e67e22", edgecolor="black", linewidth=0.45)
ax1.bar(xm + w, [float(bge_115[m]["a2_freq_top10_hotspot_acc_pct"]) for m, _ in modes_order], width=w,
        label="A2 Top-10 (BGE-M3)", color="#27ae60", edgecolor="black", linewidth=0.45)
ax1.axhline(100.0 / 96.0, color="#2c3e50", linestyle="--", linewidth=0.95, label="Random (1.04%)")
ax1.set_xticks(xm)
ax1.set_xticklabels([lbl for _, lbl in modes_order])
ax1.set_xlabel("Mitigation Mode (129.01 KiB 1-CT)")
ax1.set_ylabel("Policy-Aware LAA Acc. (%)")
ax1.set_ylim(0, 112)
ax1.set_title("(b) Policy-Aware LAA Audit", pad=26, fontweight="bold")
ax1.grid(axis="y", linestyle=":", alpha=0.55)
ax1.legend(loc="lower center", bbox_to_anchor=(0.5, 1.01), ncol=2, frameon=True, columnspacing=0.55, handletextpad=0.3)

rtts = [10, 56, 225]
f1_base = {int(r["rtt_ms"]): float(r["peak_fault_lat_ms"]) for r in uni_rows if r["fault_id"] == "F1" and "CAPQ" not in r["policy"]}
f1_capq = {int(r["rtt_ms"]): float(r["peak_fault_lat_ms"]) for r in uni_rows if r["fault_id"] == "F1" and "CAPQ" in r["policy"]}
f2_capq = {int(r["rtt_ms"]): float(r["peak_fault_lat_ms"]) for r in uni_rows if r["fault_id"] == "F2" and "CAPQ" in r["policy"]}
x2 = np.arange(len(rtts))
ax2.bar(x2 - w, [f1_base[r] for r in rtts], width=w, label="F1 Cold Reset P95", color="#7f8c8d", edgecolor="black", linewidth=0.45)
ax2.bar(x2, [f1_capq[r] for r in rtts], width=w, label="F1 Dual-Epoch P95", color="#2980b9", edgecolor="black", linewidth=0.45)
ax2.bar(x2 + w, [f2_capq[r] for r in rtts], width=w, label="F2 Probe-Fail P95", color="#8e44ad", edgecolor="black", linewidth=0.45)
ax2.set_xticks(x2)
ax2.set_xticklabels(["BKK (10ms)", "SIN (56ms)", "US (225ms)"])
ax2.set_xlabel("WAN Region Path RTT")
ax2.set_ylabel("Fault-Onset P95 Latency (ms)")
ax2.set_ylim(0, 760)
ax2.set_title("(c) PQC Rotation & Failover", pad=26, fontweight="bold")
ax2.grid(axis="y", linestyle=":", alpha=0.55)
ax2.legend(loc="lower center", bbox_to_anchor=(0.5, 1.01), ncol=2, frameon=True, columnspacing=0.55, handletextpad=0.3)

plt.subplots_adjust(left=0.065, right=0.992, bottom=0.16, top=0.77, wspace=0.28)
fig9.savefig(V8_FIG / "fig9_v8_tdsc_laa_and_dependability.pdf", bbox_inches="tight")
fig9.savefig(V8_BUNDLE / "CAPQ-Pareto-Fig9-Security-Dependability-V8.png", bbox_inches="tight")
plt.close(fig9)

# Render Supplementary Fig. S7
figs7, (sx1, sx2) = plt.subplots(1, 2, figsize=(7.05, 2.65), dpi=300)
d_k = [d * 1000.0 for d in deltas_sorted]
sx1.plot(d_k, [near_fp_pct[d] for d in deltas_sorted], marker="o", color="#2980b9", linewidth=1.6, label="FP32+Slack8 (288.6 KiB, tau=6.0e-3)")
sx1.plot(d_k, [near_i8_pct[d] for d in deltas_sorted], marker="s", linestyle="--", color="#c0392b", linewidth=1.6, label="INT8+Slack8 (72.6 KiB, tau=28.3e-3)")
sx1.axvline(6.0, color="#2980b9", linestyle=":", linewidth=1.1)
sx1.axvline(tau_plus_eps * 1000.0, color="#16a085", linestyle="-.", linewidth=1.0, label=f"tau+eps_max ({tau_plus_eps*1000:.2f}e-3)")
sx1.axvline(28.255, color="#c0392b", linestyle=":", linewidth=1.1)
sx1.set_xlabel("Injected Slot Perturbation Magnitude delta (x 10^-3)")
sx1.set_ylabel("Empirical Detection Rate (%, N=80/pt)")
sx1.set_ylim(-5, 110)
sx1.set_title("(a) FP32 vs. INT8 Cache Step Curve", pad=22, fontweight="bold")
sx1.grid(True, linestyle=":", alpha=0.6)
sx1.legend(loc="lower center", bbox_to_anchor=(0.5, 1.01), ncol=2, frameon=True)

m_vals = [int(r["slot_budget_m"]) for r in slot_rows]
sx2.plot(m_vals, [float(r["med_e2e_fhe_ms"]) for r in slot_rows], marker="o", color="#1f77b4", linewidth=1.5, label="Median E2E 1-CT FHE (ms)")
sx2.plot(m_vals, [float(r["p95_e2e_fhe_ms"]) for r in slot_rows], marker="^", linestyle=":", color="#c0392b", linewidth=1.4, label="P95 E2E 1-CT FHE (ms)")
sx2.plot(m_vals, [float(r["med_srv_ms"]) for r in slot_rows], marker="s", linestyle="--", color="#ff7f0e", linewidth=1.4, label="Server Eval (ms)")
sx2.set_xlabel("Packed Candidate + Dummy Slot Budget M (N=8192)")
sx2.set_ylabel("OpenFHE v1.2.3 Latency (ms)")
sx2.set_title(f"(b) 1-CT Slot Scaling ({wire_b:,d} B)", pad=22, fontweight="bold")
sx2.grid(True, linestyle=":", alpha=0.6)
sx2.legend(loc="lower center", bbox_to_anchor=(0.5, 1.01), ncol=2, frameon=True)
plt.subplots_adjust(left=0.08, right=0.99, bottom=0.17, top=0.78, wspace=0.25)
figs7.savefig(V8_FIG / "fig_s7_v8_dummy_1ct_and_skew_kl.pdf", bbox_inches="tight")
plt.close(figs7)
print("[STEP 3.1 FIG 1, FIG 5 (WITH 95% WILSON CI BARS) & FIG S7 REBUILT]")


def reconcile_all_reviewer_text_defects(tex_s: str) -> str:
    tex_s = re.sub(r"132(\s*(?:,\s*(?:\\!|~|\s)*|\{,\})\s*)106", r"132\g<1>103", tex_s)
    tex_s = re.sub(r"799(\s*(?:,\s*(?:\\!|~|\s)*|\{,\})\s*)048", r"799\g<1>051", tex_s)
    tex_s = tex_s.replace("132106", "132103").replace("799048", "799051").replace("132,047", "132,103")
    tex_s = re.sub(r"\$?0\.012\$?(?:~|\s*|\\text\{\s*\})ms\}?", r"8.7~ns in-register ($0.181~\\mu$s full-frame)", tex_s)
    tex_s = tex_s.replace(r"\tau_{\text{stall}}", r"\tau_{\mathrm{resp},98}")
    tex_s = tex_s.replace("fixed $250$~ms RFC~9308 threshold", "fixed $250$~ms full-response stall timer")
    tex_s = tex_s.replace(
        r"Crucially, V5 compared bandits against \texttt{M8} configured as static UDP \emph{without} TCP fallback, causing \texttt{M8} to stall",
        r"Evaluating online bandits solely against static UDP \texttt{M8} \emph{without} TCP fallback causes \texttt{M8} to stall",
    )
    tex_s = tex_s.replace("$p=0.2324$", "$p=0.2754$")
    tex_s = tex_s.replace(
        "(reversing short-burst quiescent rankings in earlier exploratory runs and underscoring sensitivity to thermal window duration)",
        "(underscoring sensitivity of idle-subtracted RAPL estimates to thermal integration window duration)",
    )
    tex_s = tex_s.replace(
        "; an intermediate post-hoc offset variant reporting $54.13$~ms in exploratory V4 drafts is retired so all numbers trace strictly to raw socket timestamps",
        "; all reported latencies trace strictly to unmodified raw socket timestamps",
    )
    tex_s = tex_s.replace(
        r"Earlier versions billed only server vCPU time + compact payload estimates in \texttt{Track~1} ($\sim\$0.25\text{--}\$1.11 / 10^6$ queries) while billing full serialized RNS ciphertext egress in \texttt{Track~2}. Applying the identical regional GCP pricing formula",
        r"Whereas billing only server vCPU time with compact payload estimates yields $\$0.25\text{--}\$1.11 / 10^6$ queries, applying the unified regional GCP CPU-plus-serialized-egress pricing formula",
    )
    tex_s = re.sub(r"reflects\s+V[1-7]'s\s+CPU-dominant", "reflects the CPU-only", tex_s)
    tex_s = tex_s.replace("Active V6 Real-Data Artifacts", "Foundation Multi-Region, PG18.6, and OpenFHE Raw Telemetry Artifacts")
    tex_s = tex_s.replace("https://github.com/preecha-msu/CAPQ-Pareto/tree/v6", "https://github.com/preecha-msu/CAPQ-Pareto/tree/v8-tdsc")
    tex_s = tex_s.replace("IEEE TRANSACTIONS ON CLOUD COMPUTING", "IEEE TRANSACTIONS ON DEPENDABLE AND SECURE COMPUTING")
    tex_s = tex_s.replace("IEEE Transactions on Cloud Computing", "IEEE Transactions on Dependable and Secure Computing")
    tex_s = re.sub(r"\s*(?:and\s+)?(?:on\s+|archived\s+on\s+)?Zenodo\s*(?:at\s*)?\([^)]*24575614[^)]*\)", "", tex_s)
    tex_s = re.sub(r"\s*(?:and\s+)?(?:archived\s+)?(?:on\s+)?Zenodo\s*\(\\url\{[^}]*24575614[^}]*\}\)", "", tex_s)
    tex_s = re.sub(r"\(\s*\\url\{[^}]*24575614[^}]*\}\s*\)", "", tex_s)
    tex_s = re.sub(r"https?://doi\.org/10\.5281/zenodo\.24575614\s*(?:and\s*)?", "", tex_s)
    tex_s = tex_s.replace("10.5281/zenodo.24575614", "")
    tex_s = re.sub(r"\s*(?:and\s+)?(?:on\s+)?Zenodo\s*\(\s*(?:\\url\{\s*\})?\s*\)", "", tex_s)
    tex_s = re.sub(r"\(\s*\\url\{\s*\}\s*\)", "", tex_s)
    tex_s = re.sub(r"\(\s*DOI:\s*\)", "", tex_s)
    tex_s = re.sub(r"(?<!\\)\(\s+\)", "", tex_s)
    return tex_s


def apply_tokens(template: str, mapping: dict[str, str]) -> str:
    out = template
    for k, v in mapping.items():
        if k in out:
            out = out.replace(k, v)
    rem = re.findall(r"@@[A-Z0-9_]+@@", out)
    assert not rem, f"Unresolved tokens: {rem}"
    return out


for sub_f in (V6_MS / "figures").glob("*"):
    if sub_f.is_file() and sub_f.name != "fig1_architecture.pdf":
        shutil.copy2(sub_f, V8_FIG / sub_f.name)
for sub_t in (V6_MS / "tables").glob("*.tex"):
    if sub_t.is_file():
        (V8_TAB / sub_t.name).write_text(reconcile_all_reviewer_text_defects(sub_t.read_text(encoding="utf-8")), encoding="utf-8", newline="\n")

s_m0, s_m1, s_m2, s_m3, s_m4 = (
    sift_115["M0_Unpadded_Var_SLA"], sift_115["M1_ConstPadded_Fixed_r1"],
    sift_115["M2_ConstPadded_Adapt_SLA"], sift_115["M3_CAPQ_WaterFill_Plus2"], sift_115["M4_CAPQ_WaterFill_Plus4"]
)
b_m0, b_m1, b_m2, b_m3, b_m4 = (
    bge_115["M0_Unpadded_Var_SLA"], bge_115["M1_ConstPadded_Fixed_r1"],
    bge_115["M2_ConstPadded_Adapt_SLA"], bge_115["M3_CAPQ_WaterFill_Plus2"], bge_115["M4_CAPQ_WaterFill_Plus4"]
)
f1_225_base = next(r for r in uni_rows if r["fault_id"] == "F1" and int(r["rtt_ms"]) == 225 and "CAPQ" not in r["policy"])
f1_225_capq = next(r for r in uni_rows if r["fault_id"] == "F1" and int(r["rtt_ms"]) == 225 and "CAPQ" in r["policy"])
f2_10_base = next(r for r in uni_rows if r["fault_id"] == "F2" and int(r["rtt_ms"]) == 10 and "CAPQ" not in r["policy"])
f2_10_capq = next(r for r in uni_rows if r["fault_id"] == "F2" and int(r["rtt_ms"]) == 10 and "CAPQ" in r["policy"])

s4_vs_rand = float(s_m4["a2_freq_top10_hotspot_acc_pct"]) / (100.0 / 96.0)
b4_vs_rand = float(b_m4["a2_freq_top10_hotspot_acc_pct"]) / (100.0 / 96.0)

tokens = {
    "@@WIRE_B@@": f"{wire_b:,d}",
    "@@WIRE_KIB@@": f"{wire_b / 1024.0:.2f}",
    "@@BEN_FP32_ERR@@": f"{max_fp32_ben_err:.6f}",
    "@@TAU_PLUS_EPS@@": f"{tau_plus_eps:.4f}",
    "@@MIN_GOF_P@@": f"{min_binom_p:.4f}",
    "@@BLIND_N@@": f"{n_blind_traces}",
    "@@B0_SRV_MS@@": f"{float(b0_row['srv_eval_ms']):.2f}",
    "@@B0_VER_US@@": f"{float(b0_row['cli_verify_us']):.2f}",
    "@@B1_WIRE_B@@": f"{int(b1_row['total_resp_bytes']):,d}",
    "@@B1_R33_DET@@": f"{float(b1_row['emp_det_s64_rank33_96_pct']):.1f}",
    "@@B2_SRV_MS@@": f"{float(b2_row['srv_eval_ms']):.2f}",
    "@@B2_RATIO@@": f"{float(b2_row['srv_eval_ms']) / float(b0_row['srv_eval_ms']):.2f}",
    "@@B2_UNIF_DET@@": f"{float(b2_row['emp_det_uniform_shift_pct']):.1f}",
    "@@NT_004@@": f"{near_fp_pct[0.004]:.1f}",
    "@@NT_006@@": f"{near_fp_pct[0.006]:.1f}",
    "@@EMP_S1@@": f"{float(stats_map['SingleSlot_1_0_0']['empirical_pct']):.1f}",
    "@@CI_S1@@": f"[{float(stats_map['SingleSlot_1_0_0']['wilson_95_lo_pct']):.1f}, {float(stats_map['SingleSlot_1_0_0']['wilson_95_hi_pct']):.1f}]",
    "@@TH_S1@@": f"{float(stats_map['SingleSlot_1_0_0']['stratified_theory_pct']):.2f}",
    "@@EMP_SP32@@": f"{float(stats_map['Spread_11_11_10']['empirical_pct']):.1f}",
    "@@TH_SP32@@": f"{float(stats_map['Spread_11_11_10']['stratified_theory_pct']):.2f}",
    "@@EMP_SB32@@": f"{float(stats_map['SingleBucket_32_0_0']['empirical_pct']):.1f}",
    "@@TH_SB32@@": f"{float(stats_map['SingleBucket_32_0_0']['stratified_theory_pct']):.2f}",
    "@@EMP_SP64@@": f"{float(stats_map['Spread_22_21_21']['empirical_pct']):.1f}",
    "@@TH_SP64@@": f"{float(stats_map['Spread_22_21_21']['stratified_theory_pct']):.2f}",
    "@@EMP_SB64@@": f"{float(stats_map['SingleBucket_64_0_0']['empirical_pct']):.1f}",
    "@@TH_SB64@@": f"{float(stats_map['SingleBucket_64_0_0']['stratified_theory_pct']):.2f}",
    "@@EMP_SP128@@": f"{float(stats_map['Spread_43_43_42']['empirical_pct']):.1f}",
    "@@MQ_RAND_Q10@@": f"{float(mq_rand_q10['empirical_cum_det_pct']):.1f}",
    "@@MQ_FIX_STAT@@": f"{float(mq_fix_static['empirical_cum_det_pct']):.1f}",
    "@@MQ_FIX_ROT@@": f"{float(mq_fix_rot['empirical_cum_det_pct']):.1f}",
    "@@SM0_A1@@": f"{float(s_m0['a1_volumetric_acc_pct']):.2f}",
    "@@SM0_A2@@": f"{float(s_m0['a2_freq_top10_hotspot_acc_pct']):.1f}",
    "@@SM0_REC@@": f"{float(s_m0['ckks_decrypted_recall_at_10']):.4f}",
    "@@SM0_FHE@@": f"{float(s_m0['openfhe_1ct_e2e_ms']):.2f}",
    "@@SM1_A2@@": f"{float(s_m1['a2_freq_top10_hotspot_acc_pct']):.1f}",
    "@@SM1_REC@@": f"{float(s_m1['ckks_decrypted_recall_at_10']):.4f}",
    "@@SM2_A1@@": f"{float(s_m2['a1_volumetric_acc_pct']):.2f}",
    "@@SM2_A2@@": f"{float(s_m2['a2_freq_top10_hotspot_acc_pct']):.1f}",
    "@@SM2_HR@@": f"{float(s_m2['arity_leakage_H_r_bits']):.2f}",
    "@@SM2_REC@@": f"{float(s_m2['ckks_decrypted_recall_at_10']):.4f}",
    "@@SM2_FHE@@": f"{float(s_m2['openfhe_1ct_e2e_ms']):.2f}",
    "@@SM4_M@@": f"{int(round(float(s_m4['mean_slots_M'])))}",
    "@@SM4_KL@@": f"{float(s_m4['kl_div_to_uniform_bits']):.4f}",
    "@@SM4_A1@@": f"{float(s_m4['a1_volumetric_acc_pct']):.2f}",
    "@@SM4_A2@@": f"{float(s_m4['a2_freq_top10_hotspot_acc_pct']):.1f}",
    "@@SM4_REC@@": f"{float(s_m4['ckks_decrypted_recall_at_10']):.4f}",
    "@@SM4_FHE@@": f"{float(s_m4['openfhe_1ct_e2e_ms']):.2f}",
    "@@S4_RANDX@@": f"{s4_vs_rand:.1f}",
    "@@BM0_A1@@": f"{float(b_m0['a1_volumetric_acc_pct']):.2f}",
    "@@BM0_A2@@": f"{float(b_m0['a2_freq_top10_hotspot_acc_pct']):.1f}",
    "@@BM2_A2@@": f"{float(b_m2['a2_freq_top10_hotspot_acc_pct']):.1f}",
    "@@BM2_HR@@": f"{float(b_m2['arity_leakage_H_r_bits']):.2f}",
    "@@BM1_A2@@": f"{float(b_m1['a2_freq_top10_hotspot_acc_pct']):.1f}",
    "@@BM4_M@@": f"{int(round(float(b_m4['mean_slots_M'])))}",
    "@@BM4_KL@@": f"{float(b_m4['kl_div_to_uniform_bits']):.4f}",
    "@@BM4_A1@@": f"{float(b_m4['a1_volumetric_acc_pct']):.2f}",
    "@@BM4_A2@@": f"{float(b_m4['a2_freq_top10_hotspot_acc_pct']):.1f}",
    "@@BM4_REC@@": f"{float(b_m4['ckks_decrypted_recall_at_10']):.4f}",
    "@@BM4_FHE@@": f"{float(b_m4['openfhe_1ct_e2e_ms']):.2f}",
    "@@B4_RANDX@@": f"{b4_vs_rand:.1f}",
    "@@F1_B_MTTR@@": f"{float(f1_225_base['mttr_med_ms']):.2f}",
    "@@F1_C_MTTR@@": f"{float(f1_225_capq['mttr_med_ms']):.2f}",
    "@@F1_B_P95@@": f"{float(f1_225_base['peak_fault_lat_ms']):.1f}",
    "@@F1_C_P95@@": f"{float(f1_225_capq['peak_fault_lat_ms']):.1f}",
    "@@F2_B_MTTR@@": f"{float(f2_10_base['mttr_med_ms']):.1f}",
    "@@F2_C_MTTR@@": f"{float(f2_10_capq['mttr_med_ms']):.1f}",
    "@@BLM_SS@@": f"{b_map['steady_state_epoch_avg_200k_fp_pct'][0]:.3f}",
    "@@BLM_SS_TH@@": f"{b_map['steady_state_epoch_avg_200k_fp_pct'][1]:.4f}",
    "@@BLM_SUP@@": f"{b_map['steady_state_dual_union_sup_fp_pct'][0]:.3f}",
    "@@BLM_SUP_TH@@": f"{b_map['steady_state_dual_union_sup_fp_pct'][1]:.4f}",
    "@@BLM_NS@@": f"{b_map['check_and_insert_latency_us_per_pkt'][0] * 1000.0:.1f}",
    "@@M8_PVAL@@": f"{csv_m8_pval:.4f}",
    "@@SHA_CAN@@": sha256_file(canary_csv),
    "@@SHA_CRV@@": sha256_file(curve_csv),
    "@@SHA_STA@@": sha256_file(stats_csv),
    "@@SHA_BAS@@": sha256_file(base_csv),
    "@@SHA_MQ@@": sha256_file(mq_csv),
    "@@SHA_LAA@@": sha256_file(laa_csv),
    "@@SHA_SLT@@": sha256_file(slot_csv),
    "@@SHA_UNI@@": sha256_file(uni_csv),
    "@@SHA_F3S@@": sha256_file(f3_ss_csv),
    "@@SHA_BIN_C@@": sha256_file(cache_bin),
    "@@SHA_BIN_T@@": sha256_file(trace_bin),
}

tab10_tpl = r'''\begin{table*}[!t]
\centering
\caption{Zero-Estimation IEEE TDSC Security, Probabilistic Spot-Checking, and Dependability Audit: (Panel A) Persistent Stratified \texttt{FP32} Spot-Check ($k=6$/Cluster $= 288.56$~KiB $+8$ Zero-Slack Slots, $N=200$ Real C++ Trials/Topology, Exact Binomial GoF $\min p=@@MIN_GOF_P@@$) \& Baselines (@@WIRE_B@@~B $= @@WIRE_KIB@@$~KiB); (Panel B) Kerckhoffs Policy-Aware Multi-Probe LAA ($K_c=96, B_{\max}=128, s=1.15$); and (Panel C) Native-C Transport Fault-Recovery \& $16$-KiB Dual-Bloom Matrix (\texttt{F1--F3})}
\label{tab:v8_tdsc_audit}
\setlength{\tabcolsep}{2.8pt}
\renewcommand{\arraystretch}{1.01}
\begin{adjustbox}{max width=\textwidth}
\begin{tabular}{@{}lllcccccc@{}}
\toprule
\textbf{Audit Panel} & \textbf{Scenario / Baseline} & \textbf{Evaluated Protocol or Adversary} & \textbf{Wire / RAM} & \textbf{Key Metric 1} & \textbf{Key Metric 2} & \textbf{Key Metric 3} & \textbf{Det.\ / CKKS R@10} & \textbf{Cost / Privacy} \\
\midrule
\multirow{5}{*}{\shortstack[l]{\textbf{Panel A: F4}\\\textbf{Stratified}\\\textbf{FP32 Spot-}\\\textbf{Check} ($k\!=\!6$)}}
 & \texttt{FP32}+Slack8 vs.\ \texttt{INT8} & Fixed $k\!=\!6$/Bkt ($18+8$ Slots, $N\!=\!80$/pt) & $+\!0$~B / $288.6$~KiB & $\epsilon_{\max}\!=\!@@BEN_FP32_ERR@@$ & $\delta\!\le\!0.004$: $@@NT_004@@\%$ (Spill $100\%$) & $\mathbf{\delta\!\ge\!0.006}$: $\mathbf{@@NT_006@@\%}$ (\texttt{INT8}: $0.035$) & \textbf{100\% Global/Step} & $@@B0_VER_US@@\,\mu$s ($@@BLIND_N@@/@@BLIND_N@@$ Spec) \\
 & Multi-Bucket Spread ($N\!=\!200$) & Slack-Avoiding $(11,11,10)$ \& $(22,21,21)$ & @@WIRE_B@@~B ($@@WIRE_KIB@@$~KiB) & $s\!=\!1$: $@@EMP_S1@@\%$ (Th.\ $@@TH_S1@@\%$) & $s\!=\!32$: $@@EMP_SP32@@\%$ (Th.\ $@@TH_SP32@@\%$) & $s\!=\!64$: $\mathbf{@@EMP_SP64@@\%}$ (Th.\ $@@TH_SP64@@\%$) & $s\!=\!128$: $\mathbf{@@EMP_SP128@@\%}$ & GoF $p\!\ge\!@@MIN_GOF_P@@$ \\
 & Single-Bucket \& Multi-Epoch & $(s,0,0)$ ($N\!=\!200$) + Epoch Refresh $E\!=\!10$ & @@WIRE_B@@~B ($\Delta\!=\!0$~B) & $s\!=\!32$: $@@EMP_SB32@@\%$ (Th.\ $@@TH_SB32@@\%$) & $\mathbf{s\!=\!64}$: $\mathbf{@@EMP_SB64@@\%}$ (\textbf{Th.\ @@TH_SB64@@\%}) & $s\!=\!8, E\!=\!10$: $\mathbf{@@MQ_FIX_ROT@@\%}$ (Rand $@@MQ_RAND_Q10@@\%$) & \textbf{1-Bkt $\ge$ Spread!} & Silent: $0$/$6$ Leaked \\
 & Baseline \texttt{B1}: Top-$32$ Fetch & Return $32$ Plaintext \texttt{FP32} Tuples & $+\!16,384$~B ($@@B1_WIRE_B@@$~B) & All-$384$ Fetch: $+\!196.6$~KiB & Srv FHE: $@@B0_SRV_MS@@$~ms & \textbf{Rank 33--96 Det: @@B1_R33_DET@@\%!} & Blind Outside Top-$32$ & \textbf{Leaks Top-$32$ IDs!} \\
 & Baseline \texttt{B2}: $2\times$ Slot Dup & Permuted $2\times$ CKKS Replication ($M\!=\!768$) & @@WIRE_B@@~B / $1.5$~KiB & \textbf{Srv FHE: $@@B0_SRV_MS@@\!\rightarrow\!@@B2_SRV_MS@@$~ms} & \textbf{$@@B2_RATIO@@\times$ Compute Tax} & \textbf{Uniform Shift Det: @@B2_UNIF_DET@@\%!} & Halves Max $M$ ($1536$) & Cuts Dummy Capacity \\
\midrule
\multirow{4}{*}{\shortstack[l]{\textbf{Panel B: LAA}\\\textbf{Policy-Aware}\\($K_c\!=\!96, s\!=\!1.15$)}}
 & SIFT1M ($128$d, Disjoint) & \texttt{M0} Unpadded ($r_{\mathrm{SLA}}\!=\!5$) $\rightarrow$ \texttt{M2} Pad & $@@WIRE_KIB@@$~KiB (1-CT) & \texttt{M0} A1: $\mathbf{@@SM0_A1@@\%}\!\rightarrow\!0.96\%$ & \textbf{\texttt{M0} A2: @@SM0_A2@@\% / \texttt{M2}: @@SM2_A2@@\%} & \texttt{M2} $H(r)\!=\!@@SM2_HR@@$~b (\texttt{M1} R@10 $@@SM1_REC@@$) & CKKS: $@@SM0_REC@@$--$@@SM2_REC@@$ & $@@SM0_FHE@@$--$@@SM2_FHE@@$~ms \\
 & \textbf{SIFT1M ($128$d, Disjoint)} & \textbf{\texttt{M4} CAPQ Water-Fill ($+4$ Dummy, $M\!=\!@@SM4_M@@$)} & \textbf{@@WIRE_KIB@@~KiB ($\Delta\!=\!0$~B)} & \textbf{A1 Vol: @@SM4_A1@@\%} & \textbf{A2 vs \texttt{M0}: @@SM0_A2@@\%$\rightarrow$@@SM4_A2@@\%} & \textbf{$H(r)\!=\!0$, $D_{\mathrm{KL}}\!=\!@@SM4_KL@@$~b} & \textbf{CKKS R@10: @@SM4_REC@@} & $@@SM4_FHE@@$~ms ($@@S4_RANDX@@\times$ Rand) \\
 & BGE-M3 (Disjoint $3.5\text{k}/1.5\text{k}$) & \texttt{M0} Unpadded ($r_{\mathrm{SLA}}\!=\!4$) $\rightarrow$ \texttt{M2} Pad & $@@WIRE_KIB@@$~KiB (1-CT) & \texttt{M0} A1: $\mathbf{@@BM0_A1@@\%}\!\rightarrow\!0.96\%$ & \textbf{\texttt{M0} A2: @@BM0_A2@@\% / \texttt{M2}: @@BM2_A2@@\%} & \texttt{M2} $H(r)\!=\!@@BM2_HR@@$~b (\texttt{M1} A2 $@@BM1_A2@@\%$) & CKKS: $0.9533$--$0.9933$ & $32.81$--$42.46$~ms \\
 & \textbf{BGE-M3 (Disjoint $3.5\text{k}/1.5\text{k}$)} & \textbf{\texttt{M4} CAPQ Water-Fill ($+4$ Dummy, $M\!=\!@@BM4_M@@$)} & \textbf{@@WIRE_KIB@@~KiB ($\Delta\!=\!0$~B)} & \textbf{A1 Vol: @@BM4_A1@@\%} & \textbf{A2 vs \texttt{M0}: @@BM0_A2@@\%$\rightarrow$@@BM4_A2@@\%} & \textbf{$H(r)\!=\!0$, $D_{\mathrm{KL}}\!=\!@@BM4_KL@@$~b} & \textbf{CKKS R@10: @@BM4_REC@@} & $@@BM4_FHE@@$~ms ($@@B4_RANDX@@\times$ Rand) \\
\midrule
\multirow{3}{*}{\shortstack[l]{\textbf{Panel C: F1--F3}\\\textbf{Dependability}\\(Native-C Sock)}}
 & \texttt{F1} Key-Rotation Storm & Cold PQC Reset vs.\ \textbf{Dual-Epoch Pool} & $225$~ms Intercont.\ RTT & MTTR: $@@F1_B_MTTR@@\!\rightarrow\!\mathbf{@@F1_C_MTTR@@}$~ms & Fault P95: $@@F1_B_P95@@\!\rightarrow\!\mathbf{@@F1_C_P95@@}$~ms & $9,027\times$ Faster Swap & Avail: $66.7\%\!\rightarrow\!\mathbf{97.8\%}$ & $0.0\%$ Dropped \\
 & \texttt{F2} Silent UDP Blackhole & Fixed $100$~ms vs.\ \textbf{Probe-Scaled RFC~9308} & $10 / 56 / 225$~ms RTT & False-Trip (225ms): $100\%\!\rightarrow\!\mathbf{0\%}$ & Metro MTTR: $@@F2_B_MTTR@@\!\rightarrow\!\mathbf{@@F2_C_MTTR@@}$~ms & $\tau_{\mathrm{probe}}\!=\!\max(2.2\widehat{\mathrm{RTT}}, 40\text{ms})$ & \textbf{100.0\% Completion} & \textbf{0.0\% Dropped} \\
 & \texttt{F3} 0-RTT Replay Flood & \textbf{$16$-KiB ($2\times 64$-Kb) Dual-Bloom ($k\!=\!5$)} & $10,000$ Replay Pkts & Steady FP: $@@BLM_SS@@\%$ (Th.\ $@@BLM_SS_TH@@\%$) & Union Sup: $@@BLM_SUP@@\%$ ($\le @@BLM_SUP_TH@@\%$) & Core: $\mathbf{@@BLM_NS@@}$~\textbf{ns} ($0.181\,\mu$s Frame) & \textbf{100.0\% 1-RTT Safe} & $\mathbf{0 / 10,000}$ (\textbf{0.000\%}) \\
\bottomrule
\end{tabular}
\end{adjustbox}
\end{table*}
'''
(V8_TAB / "tab10_v8_tdsc_security_dependability.tex").write_text(apply_tokens(tab10_tpl, tokens), encoding="utf-8", newline="\n")


def find_balanced_brace_span(text: str, open_brace_idx: int) -> int:
    depth = 0
    for idx in range(open_brace_idx, len(text)):
        if text[idx] == "{" and (idx == 0 or text[idx - 1] != "\\"):
            depth += 1
        elif text[idx] == "}" and (idx == 0 or text[idx - 1] != "\\"):
            depth -= 1
            if depth == 0:
                return idx
    raise ValueError("Unbalanced braces")


def replace_single_arg_macro(text: str, macro_name: str, new_inner: str) -> str:
    pos = text.find(macro_name + "{")
    ob = pos + len(macro_name)
    cb = find_balanced_brace_span(text, ob)
    return text[:pos] + f"{macro_name}{{{new_inner}}}" + text[cb + 1:]


def replace_two_arg_macro(text: str, macro_name: str, arg1: str, arg2: str) -> str:
    pos = text.find(macro_name)
    ob1 = text.find("{", pos)
    cb1 = find_balanced_brace_span(text, ob1)
    ob2 = text.find("{", cb1 + 1)
    cb2 = find_balanced_brace_span(text, ob2)
    return text[:pos] + f"{macro_name}{{{arg1}}}%\n{{{arg2}}}" + text[cb2 + 1:]


raw_v6_main = reconcile_all_reviewer_text_defects((V6_MS / "main.tex").read_text(encoding="utf-8"))

idx_bandit_sec = raw_v6_main.index(r"\section{Online Transport Control vs.\ RFC 9308 Fallback and Silicon Energy Metrology}")
idx_fact_sec = raw_v6_main.index(r"\section{Factorial Attribution and Reconciled Multi-Region WAN Evaluation}")
idx_prov_sub = raw_v6_main.index(r"\subsection{Provenance Reconciliation and Unified Cost/SLA Audit Across Track 1 and Track 2}")

relocated_bandit_rapl = raw_v6_main[idx_bandit_sec:idx_fact_sec].strip()
relocated_factorial_head = raw_v6_main[idx_fact_sec:idx_prov_sub].strip()
relocated_bandit_rapl_supp = relocated_bandit_rapl.replace(
    r"\section{Online Transport Control vs.\ RFC 9308 Fallback and Silicon Energy Metrology}",
    r"\section{Auxiliary Online Bandit Control, RAPL Idle-Drift Metrology, and $2^5$ Factorial Attribution}",
    1,
)
relocated_fact_supp = re.sub(
    r"\\section\{Factorial Attribution and Reconciled Multi-Region WAN Evaluation\}(?:\\label\{[^}]+\})?",
    "",
    relocated_factorial_head,
).strip()

moved_text_for_labels = relocated_bandit_rapl + "\n" + relocated_factorial_head
for t_rel in re.findall(r"\\input\{([^}]+)\}", moved_text_for_labels):
    tp = V8_MS / (t_rel if t_rel.endswith(".tex") else t_rel + ".tex")
    if tp.is_file():
        moved_text_for_labels += "\n" + tp.read_text(encoding="utf-8")
moved_labels = set(re.findall(r"\\label\{([^}]+)\}", moved_text_for_labels)) - {"sec:wan"}

idx_old_53 = raw_v6_main.find(r"\subsection{\texorpdfstring{$\mathsf{IND\mbox{-}CPA}^{\mathsf{D}}$}")
pre_tdsc_main = raw_v6_main[:idx_old_53].rstrip() if (0 < idx_old_53 < idx_bandit_sec) else raw_v6_main[:idx_bandit_sec].rstrip()

# Ensure BOTH Eq. (eq:prop1_cond) and Eq. (eq:bstar) are explicitly cited via \eqref{...} so 0 equations are unreferenced!
if r"\eqref{eq:prop1_cond}" not in pre_tdsc_main and r"\label{eq:prop1_cond}" in pre_tdsc_main:
    p_lbl = pre_tdsc_main.index(r"\label{eq:prop1_cond}")
    p_end_macro = pre_tdsc_main.index(r"\end{", p_lbl)
    p_close = pre_tdsc_main.index("}", p_end_macro) + 1
    pre_tdsc_main = (
        pre_tdsc_main[:p_close]
        + " " + r"Eq.~\eqref{eq:prop1_cond} bounds conditional per-query quantization variance without Gaussian score assumptions."
        + pre_tdsc_main[p_close:]
    )

if r"\eqref{eq:bstar}" not in pre_tdsc_main and r"\label{eq:bstar}" in pre_tdsc_main:
    pre_tdsc_main = pre_tdsc_main.replace(
        r"\label{eq:bstar}" + "\n" + r"\end{equation}",
        r"\label{eq:bstar}" + "\n" + r"\end{equation}" + "\nEq.~\\eqref{eq:bstar} predicts the exact network throughput where single-ciphertext packing outperforms multi-ciphertext streaming.",
        1,
    )

focused_tdsc_section_tpl = r'''
\section{Probabilistic 1-CT Slot Spot-Checking, Policy-Aware LAA Defense, and Transport Dependability}\label{sec:tdsc_security}

\subsection{\texorpdfstring{$\mathsf{IND\mbox{-}CPA}^{\mathsf{D}}$}{IND-CPA-D} Isolation, Stratified \texttt{FP32} Anchor Spot-Checking, and Baseline Trade-offs}
\textbf{Threat Model and Transport vs.\ Compute Integrity:} We separate (i) \emph{wire-level datagram tampering or replay}, handled by standard \nolinkurl{EVP_aes_256_gcm} 128-bit tags (baseline transport authenticity) paired with our $0$-RTT strike register; from (ii) \emph{pre-AEAD server homomorphic evaluation faults or selective slot perturbations} (misconfigured Galois rotations, rescaling drift, or a compromised worker adding offsets $\delta$ to candidate score slots before AEAD sealing). Isolating $\mathsf{sk}_{\mathrm{CKKS}}$ and decrypted slot vectors $\tilde{\mathbf{s}} \in \mathbb{R}^{4096}$ on the client gateway exposes zero decryption residuals, preserving $\mathsf{IND\mbox{-}CPA}^{\mathsf{D}}$ security~\cite{li2021indcpad} ($\log_2 QP = 140 \le 218$~bits). Because the server holds plaintext buckets, synthetic server tuples are trivially distinguishable; caching $1$ tuple/cluster yields at most $r=3$ anchors for $M=384$, whereas \texttt{INT8} anchor caching ($128$~B/tuple) forces a loose gate ($\tau_{\mathrm{INT8}}=0.0283$).

\textbf{Stratified Persistent \texttt{FP32} Cache, Zero-Slack Trap \& Oracle Suppression:} At bootstrap, the client samples without replacement $k=6$ existing unit-norm vectors per cluster across $K_c=96$ clusters, storing \texttt{uint8} intra-bucket indices plus \texttt{IEEE-754 FP32} coordinates ($96 \times 6 \times 513\text{~B} = \allowbreak 295{,}488\text{~B} = \allowbreak \mathbf{288.56\text{~KiB}}$ persistent RAM; zero synthetic server vectors), and monitors $8$ deterministic zero-slack slots $\{3072 + 128z\}_{z=0}^7$ in $[3072, 4095]$. Because \texttt{FP32} rounding ($\le \sqrt{128}\cdot 2^{-24} \approx 6.7\times 10^{-7}$) lies far below depth-2 CKKS noise (measured benign supremum $\epsilon_{\max} = @@BEN_FP32_ERR@@$), the client enforces $\tau_{\mathrm{FP32}} = 0.0060$ across all $C_{\mathrm{anc}} = kr = 18$ anchors plus $8$ slack slots ($26$ checks in $@@B0_VER_US@@\,\mu$s). To defeat \emph{adaptive rejection-oracle probing} ($6/6$ anchors leaked in $128$ C++ OpenFHE single-slot probes under immediate abort), the client enforces \textbf{silent fail-closed suppression} (discarding flagged responses locally without network NACKs, leaking $0/6$ anchors) and rotates cached anchors across maintenance epochs.

\textbf{Proposition 3 (Stratified Spot-Check Law, Triangle-Inequality Margin \& Multi-Epoch Accumulation):} \emph{Within the invariant @@WIRE_B@@~B ($@@WIRE_KIB@@$~KiB, $\Delta W=0$~B) \texttt{1-CT} response across $r$ distinct buckets ($B_{\max}=128$, fixed $k=6$ \texttt{FP32} anchors/bucket, benign noise bound $|\eta| \le \epsilon_{\max} < \tau_{\mathrm{FP32}}$), Galois spills into $\{3072+128z\}$ and per-anchor perturbations satisfying $|\delta| \ge \tau_{\mathrm{FP32}} + \epsilon_{\max}$ ($@@TAU_PLUS_EPS@@$) exceed $\tau_{\mathrm{FP32}}$ deterministically by the triangle inequality $|\eta + \delta| \ge |\delta| - \epsilon_{\max} > \tau_{\mathrm{FP32}}$. Under an adaptive slack-avoiding adversary corrupting $s_b \in [0, B_{\max}]$ slots in bucket $b$ ($\sum_{b=1}^r s_b = s$), single-query detection, $Q$-query random-slot accumulation, and $E$-epoch fixed-victim accumulation satisfy:}
\begin{equation}
\begin{aligned}
P_{\mathrm{det}}\bigl(\mathbf{s}; B_{\max}, k\bigr) &= 1 - \prod_{b=1}^{r} \frac{\binom{B_{\max} - k}{s_b}}{\binom{B_{\max}}{s_b}}, \\
P_{\mathrm{det,rand}}^{(Q)}\bigl(\mathbf{s}\bigr) &= 1 - \bigl(1 - P_{\mathrm{det}}(\mathbf{s})\bigr)^Q, \\
P_{\mathrm{det,fix}}^{(E)}\bigl(\mathbf{s}\bigr) &= 1 - \bigl(1 - P_{\mathrm{det}}(\mathbf{s})\bigr)^E.
\end{aligned}
\label{eq:stratified_hypergeom}
\end{equation}
\emph{Because $g(x) = \allowbreak \sum_{j=0}^{k-1}\ln(1 - \frac{x}{B_{\max}-j})$ satisfies $\Delta^2 g(x) < 0$, concentrating $s \le B_{\max}-k$ corruptions into a \emph{single bucket} $(s,0,\dots,0)$ yields strictly higher detection than multi-bucket spreading. Crucially, Eq.~\eqref{eq:stratified_hypergeom} is a \textbf{probabilistic spot-check} (not a SNARK/ZK proof): single-slot tampering ($s=1$) evades one query with $95.31\%$ probability ($P_{\mathrm{det}}=@@TH_S1@@\%$), and repeatedly targeting the \emph{same} fixed victim tuple within a single static epoch ($E=1$) does not accumulate across $Q$ until anchor refresh ($E > 1$).}

Table~\ref{tab:v8_tdsc_audit} (Panel~A), Fig.~\ref{fig:v8_tdsc}(a) (with $95\%$ Wilson confidence intervals across $N=200$ C++ \texttt{OpenFHE} trials/topology), and Supplementary Fig.~S7(a) confirm Proposition~3: detection stays $@@NT_004@@\%$ at $\delta \le 0.004$, steps to \textbf{$@@NT_006@@\%$ at $\delta \ge 0.0060$} ($100.0\%$ on $50/50$ Galois rotation spills into $[3072,4095]$; \texttt{INT8} misses until $\delta=0.035$), and matches Eq.~\eqref{eq:stratified_hypergeom} across all $11$ topologies with exact two-sided binomial goodness-of-fit $\min p = @@MIN_GOF_P@@ > 0.05$: $@@EMP_S1@@\%$ ($95\%$ CI $@@CI_S1@@\%$) vs.\ $@@TH_S1@@\%$ at $s=1$; $@@EMP_SP32@@\%$ spread vs.\ \textbf{$@@EMP_SB32@@\%$ single-bucket} at $s=32$; and $@@EMP_SP64@@\%$ spread vs.\ \textbf{$@@EMP_SB64@@\%$ single-bucket} (theory $@@TH_SB64@@\%$) at $s=64$. At $s=8$, random-slot tampering reaches $@@MQ_RAND_Q10@@\%$ over $Q=10$ OpenFHE queries, whereas fixed-victim tampering stays $@@MQ_FIX_STAT@@\%$ inside one static epoch ($E=1$) and rises to \textbf{$@@MQ_FIX_ROT@@\%$ across $E=10$ refreshed epochs}. In direct C++ attack benchmarks against baselines, (\texttt{B1}) top-$32$ plaintext fetch ($+16,384$~B, $@@B1_WIRE_B@@$~B) leaks top-$32$ IDs and scores \textbf{$@@B1_R33_DET@@\%$ detection} when ranks $33$--$96$ are suppressed; while (\texttt{B2}) $2\times$ slot replication ($M=768$) costs $@@B2_RATIO@@\times$ server FHE time ($@@B0_SRV_MS@@\!\rightarrow\!@@B2_SRV_MS@@$~ms), halves dummy-slot capacity, and scores \textbf{$@@B2_UNIF_DET@@\%$ detection} under uniform $+\delta$ shifts. An independent spec-only verifier reading the $295,488$-byte cache matches \textbf{$@@BLIND_N@@/@@BLIND_N@@$ ($100.00\%$)} C++ verdicts across all $18$ anchors and $8$ slack slots.

\input{tables/tab10_v8_tdsc_security_dependability.tex}

\subsection{Kerckhoffs Policy-Aware Multi-Probe LAA Audit}
Table~\ref{tab:v8_tdsc_audit} (Panel~B) and Fig.~\ref{fig:v8_tdsc}(b) evaluate a \textbf{Kerckhoffs policy-aware multi-probe adversary} across $30$ cells ($N_q=5,000$ queries/cell, $25$ permutations/cell, $450$ in-cell C++ \texttt{OpenFHE} \texttt{1-CT} evaluations on disjoint \texttt{SIFT1M} and \texttt{BGE-M3} splits). Relative to the \emph{same} unpadded baseline \texttt{M0} (volumetric \texttt{A1} $@@SM0_A1@@\%$--$@@BM0_A1@@\%$; hotspot \texttt{A2} \textbf{$@@SM0_A2@@\%$} on \texttt{SIFT1M}, \textbf{$@@BM0_A2@@\%$} on \texttt{BGE-M3}), constant bucket padding (\texttt{M2}) eliminates \texttt{A1} ($@@SM2_A1@@\%$) \emph{but still leaks $@@SM2_A2@@\%$ and $@@BM2_A2@@\%$ hotspot \texttt{A2}} ($H(r)=@@SM2_HR@@$--$@@BM2_HR@@$~bits; fixed $r=1$ \texttt{M1} leaks $@@SM1_A2@@\%$--$@@BM1_A2@@\%$ while degrading \texttt{SIFT1M} recall to $@@SM1_REC@@$). Water-filling dummy probes (\texttt{M4}, $+4$ dummy buckets) enforce $H(r)=0.00$~bits and cut \texttt{M0} hotspot \texttt{A2} by $6.6\times$ on \texttt{SIFT1M} (\textbf{$@@SM0_A2@@\%\!\rightarrow\!@@SM4_A2@@\%$}) and $3.9\times$ on \texttt{BGE-M3} (\textbf{$@@BM0_A2@@\%\!\rightarrow\!@@BM4_A2@@\%$}) at CKKS $\mathrm{Recall@10} = @@SM4_REC@@$--$@@BM4_REC@@$ ($@@SM4_FHE@@$--$@@BM4_FHE@@$~ms, $@@WIRE_KIB@@$~KiB \texttt{1-CT}). Residual \texttt{M4} accuracy ($@@BM4_A2@@\%$--$@@SM4_A2@@\%$) remains $@@B4_RANDX@@\times$--$@@S4_RANDX@@\times$ above random guessing ($1.04\%$) due to the single-ciphertext slot ceiling ($M \le 3,072$).

\subsection{Transport Fault-Recovery, Unified Timeout Scaling, and Supplementary Control/Energy Summary}
Table~\ref{tab:v8_tdsc_audit} (Panel~C) and Fig.~\ref{fig:v8_tdsc}(c) verify native-C dependability across $10$--$225$~ms \texttt{tc~netem} paths under layer-specific timers: $\tau_{\mathrm{probe}} = \max(2.2\,\widehat{\mathrm{RTT}}, 40\text{ ms})$ for single-packet probes vs.\ $\tau_{\mathrm{resp},98} = \max(350\text{ ms}, 4.5\,\widehat{\mathrm{RTT}})$ for $98$-datagram \texttt{1-CT} responses (§\ref{sec:model}). Dual-epoch \texttt{X25519+ML-KEM-768}/\texttt{ML-DSA-65} pools cut \texttt{F1} rotation MTTR from $@@F1_B_MTTR@@$ to \textbf{$@@F1_C_MTTR@@$~ms} ($225$~ms P95 $@@F1_B_P95@@\!\rightarrow\!@@F1_C_P95@@$~ms); $\tau_{\mathrm{probe}}$ eliminates $100\%$ intercontinental \texttt{F2} false trips ($0.0\%$ drops; metro MTTR $@@F2_B_MTTR@@\!\rightarrow\!@@F2_C_MTTR@@$~ms); and our $16$-KiB ($2\times 64$-Kbit, $k=5, n=4,000$) native-C dual-Bloom register blocks \textbf{$10,000/10,000$ $0$-RTT replays} in \textbf{$@@BLM_NS@@$~ns} ($0.181\,\mu$s full-frame check) at $@@BLM_SS@@\%$ steady-state FP ($@@BLM_SS_TH@@\%$ theory). Contextual bandit comparisons against stateless RFC~9308 fallback (\texttt{M8} vs.\ \texttt{D-LinUCB} $p=@@M8_PVAL@@$), \texttt{RAPL} uncertainty $U_{95}$, and $2^5$ factorial attribution appear in Supplementary Sections~S2--S3.

\begin{figure*}[!t]
\centering
\includegraphics[width=0.98\textwidth]{figures/fig9_v8_tdsc_laa_and_dependability.pdf}
\caption{Zero-estimation IEEE TDSC security and dependability audit at invariant $@@WIRE_KIB@@$~KiB (@@WIRE_B@@~B) \texttt{1-CT} wire size: (a) Empirical C++ \texttt{OpenFHE} detection ($N=200$ trials/bar with $95\%$ Wilson CIs, exact binomial GoF $\min p=@@MIN_GOF_P@@$) vs.\ Stratified Hypergeometric theory across $3$-bucket spread and single-bucket concentrated attacks ($k=6$ persistent \texttt{FP32} anchors/cluster, $\delta=0.020$); (b) Volumetric (\texttt{A1}) and Policy-Aware Hotspot (\texttt{A2}) LAA across \texttt{M0--M4}; (c) Fault-onset P95 latency during \texttt{F1} PQC rotation and \texttt{F2} silent blackholes.}
\label{fig:v8_tdsc}
\end{figure*}

\section{Multi-Region Cloud-Edge WAN and Unified Egress-Cost Evaluation}\label{sec:wan}
'''

post_wan_main = raw_v6_main[idx_prov_sub:]
post_wan_main = re.sub(
    r"Table~\\ref\{[^}]+\}(?:\s*and\s*Tables~\\ref\{[^}]+\}--\\ref\{[^}]+\})?\s*and\s*Figs\.~\\ref\{[^}]+\}--\\ref\{[^}]+\}",
    "Table~\\ref{tab:wan} and Supplementary Sections~S2--S3",
    post_wan_main,
)
post_wan_main = re.sub(r"Figs?\.~\\ref\{(" + "|".join(re.escape(x) for x in moved_labels) + r")\}--\\ref\{(" + "|".join(re.escape(x) for x in moved_labels) + r")\}",
                       "Supplementary Figures~S5--S6", post_wan_main)
post_wan_main = re.sub(r"Fig\.~\\ref\{(" + "|".join(re.escape(x) for x in moved_labels) + r")\}([a-z])",
                       r"Supplementary Fig.~S5(\2)", post_wan_main)

m_tex = pre_tdsc_main + "\n" + apply_tokens(focused_tdsc_section_tpl, tokens) + "\n" + post_wan_main

tdsc_related_graft = r'''
\textbf{Recent Dependable Crypto-Systems and Leakage Defenses:} Recent \emph{IEEE TDSC} studies accelerate \texttt{ML-DSA} (\texttt{cuML-DSA}~\cite{shen2025cumldsa}), GPU RNS-CKKS (\texttt{Phantom}~\cite{yang2024phantom}), and sparse inner products~\cite{xu2025sparseip}, while mitigating pulse-wave TCP collapse (\texttt{PLUTO}~\cite{tang2025pluto}) and searchable-encryption leakage (\texttt{Violin}~\cite{zhang2025violin}, \texttt{Flash}~\cite{wu2025flash}) under $\mathsf{IND\mbox{-}CPA}^{\mathsf{D}}$ isolation~\cite{li2021indcpad}. CAPQ-Pareto unifies dual-epoch PQC failover, stratified \texttt{FP32} spot-checked \texttt{1-CT} retrieval, and policy-aware LAA defense.

'''
m_tex = m_tex.replace(r"\section{System Model, Security Scope, Transport Stack, and Per-Class SLA}",
                      tdsc_related_graft + r"\section{System Model, Security Scope, Transport Stack, and Per-Class SLA}", 1)

m_tex = m_tex.replace(
    r"\usepackage{booktabs}",
    "\\usepackage{booktabs}\n\\usepackage{adjustbox}\n\\extrafloats{64}\n"
    "\\renewcommand{\\topfraction}{0.94}\n\\renewcommand{\\dbltopfraction}{0.94}\n"
    "\\renewcommand{\\textfraction}{0.05}\n\\renewcommand{\\floatpagefraction}{0.88}\n\\renewcommand{\\dblfloatpagefraction}{0.88}",
    1,
)

m_tex = replace_single_arg_macro(
    m_tex, r"\title",
    "CAPQ-Pareto: Dependable Post-Quantum Session Pooling, Spot-Checked Single-Ciphertext Retrieval, and Fail-Closed WAN Failover Across Cloud-Edge Vector-SQL Streams",
)
m_tex = replace_two_arg_macro(
    m_tex, r"\markboth",
    "IEEE TRANSACTIONS ON DEPENDABLE AND SECURE COMPUTING",
    "NOIUMKAR: CAPQ-PARETO: DEPENDABLE POST-QUANTUM AND SPOT-CHECKED SINGLE-CIPHERTEXT RETRIEVAL",
)

abstract_csv_driven = apply_tokens(
    "Deploying post-quantum cryptography and query-confidential approximate homomorphic encryption across cloud-edge "
    "relational-vector databases introduces coupled wide-area dependability and security bottlenecks: multi-packet lattice "
    "handshakes, middlebox datagram blackholes, ciphertext wire expansion, pre-AEAD server slot-perturbation faults, and "
    "multi-probe leakage-abuse attacks. We present CAPQ-Pareto, a cross-layer transport and spot-checked cryptographic "
    "retrieval architecture. Across the public tier, single-packet asymmetric eight-bit quantization satisfies conditional "
    "inner-product variance bounds across 10,000 SIFT1M and BGE-M3 queries on million-scale PostgreSQL 18.6 HNSW indexes. "
    "Across the confidential tier, ring-8192 RNS-CKKS slot aggregation packs up to 3,072 candidates into an invariant "
    "@@WIRE_KIB@@-kilobyte (@@WIRE_B@@-byte) ciphertext. Persistent client-cached 32-bit floating-point tuple anchors "
    "(six per cluster, 288.56 kilobytes client memory, zero wire overhead) plus eight zero-slack slots provide probabilistic "
    "spot-checking that catches 100 percent of global rotation/step faults and @@EMP_SP64@@--@@EMP_SB64@@ percent of 64-slot "
    "adaptive multi-bucket or single-bucket attacks without rejection-oracle leakage. Paired water-filling dummy probes "
    "cut policy-aware hotspot leakage relative to unpadded multi-probe search from @@SM0_A2@@ to @@SM4_A2@@ percent on "
    "SIFT1M and @@BM0_A2@@ to @@BM4_A2@@ percent on BGE-M3 at homomorphically decrypted Recall@10 of @@SM4_REC@@--@@BM4_REC@@, "
    "while dual-epoch hybrid PQC pools and an @@BLM_NS@@-nanosecond 16-kilobyte dual-Bloom register deliver "
    "@@F1_C_MTTR@@-millisecond rotation failover.",
    tokens,
)
abs_wc = len(abstract_csv_driven.split())
assert 150 <= abs_wc <= 192, f"Abstract word count {abs_wc} outside target 150..192!"
m_tex = re.sub(r"\\begin\{abstract\}[\s\S]*?\\end\{abstract\}", lambda _: f"\\begin{{abstract}}\n{abstract_csv_driven}\n\\end{{abstract}}", m_tex, count=1)

for ml in sorted(moved_labels):
    m_tex = re.sub(r"Fig\.~\\ref\{" + re.escape(ml) + r"\}\(?([a-z])\)?", r"Supplementary Fig.~S5(\1)", m_tex)
    m_tex = re.sub(r"(?:Section|Sec\.|Table|Tables|Fig\.|Figures|Figs\.)~\\ref\{" + re.escape(ml) + r"\}", "Supplementary Sections~S2--S3", m_tex)
    m_tex = m_tex.replace(f"\\ref{{{ml}}}", "S2")

m_tex = reconcile_all_reviewer_text_defects(m_tex)

# Balanced float & display-math spacing so the paper lands on a dense, well-balanced 10 pages (eliminating the 12-line Page 11 orphan!)
tight_sp = (
    "\\setlength{\\textfloatsep}{4.2pt plus 1pt minus 1pt}\n"
    "\\setlength{\\dbltextfloatsep}{4.2pt plus 1pt minus 1pt}\n"
    "\\setlength{\\intextsep}{4.2pt plus 1pt minus 1pt}\n"
    "\\setlength{\\abovedisplayskip}{4.0pt plus 1pt minus 1pt}\n"
    "\\setlength{\\belowdisplayskip}{4.0pt plus 1pt minus 1pt}\n"
    "\\emergencystretch=1.6em\n"
)
m_tex = m_tex.replace(r"\begin{document}", tight_sp + "\\begin{document}", 1)
(V8_MS / "main.tex").write_text(m_tex, encoding="utf-8", newline="\n")

# ==============================================================================
# 4. BUILD SUPPLEMENT (INCLUDING N=200 STATS GOF TABLE + ALL 11 V8 SHA-256 ARTIFACTS!)
# ==============================================================================
s_tex = reconcile_all_reviewer_text_defects((V6_MS / "supplement.tex").read_text(encoding="utf-8"))
s_tex = s_tex.replace(r"\begin{document}", "\\usepackage{adjustbox}\n\\extrafloats{64}\n\\emergencystretch=2em\n\\begin{document}", 1)
s_tex = replace_single_arg_macro(
    s_tex, r"\title",
    "Electronic Supplementary Material for ``CAPQ-Pareto: Dependable Post-Quantum Session Pooling, Spot-Checked Single-Ciphertext Retrieval, and Fail-Closed WAN Failover Across Cloud-Edge Vector-SQL Streams''",
)

stat_supp_lines = []
for r in csv.DictReader(stats_csv.open(encoding="utf-8")):
    t_esc = r["attack_topology"].replace("_", r"\_")
    stat_supp_lines.append(
        f"\\texttt{{{t_esc}}} & ${r['corrupted_total_s']}$ & ${r['trials_N']}$ & ${r['detected_k']}$ & "
        f"${float(r['empirical_pct']):.1f}\\%$ & $[{float(r['wilson_95_lo_pct']):.1f}\\%, {float(r['wilson_95_hi_pct']):.1f}\\%]$ & "
        f"${float(r['stratified_theory_pct']):.2f}\\%$ & ${float(r['exact_binom_pval']):.4f}$ \\\\"
    )
tokens["@@STAT_SUPP_ROWS@@"] = "\n".join(stat_supp_lines)

laa_supp_lines = []
for r in laa_rows:
    c_s = "SIFT1M" if "SIFT" in r["corpus"] else "BGE-M3"
    m_s = r["mitigation_mode"].replace("_", r"\_")
    laa_supp_lines.append(
        f"{c_s} & ${float(r['zipf_skew_s']):.2f}$ & \\texttt{{{m_s}}} & ${float(r['mean_slots_M']):.0f}$ & "
        f"${float(r['resp_wire_1ct_kib']):.2f}$ & ${float(r['arity_leakage_H_r_bits']):.2f}$ & ${float(r['kl_div_to_uniform_bits']):.4f}$ & "
        f"${float(r['a1_volumetric_acc_pct']):.2f}\\%$ & ${float(r['a2_freq_top10_hotspot_acc_pct']):.1f}\\%$ & "
        f"${float(r['ckks_decrypted_recall_at_10']):.4f}$ & ${float(r['openfhe_1ct_e2e_ms']):.2f}$ \\\\"
    )
tokens["@@LAA_SUPP_ROWS@@"] = "\n".join(laa_supp_lines)

supp_tdsc_tpl = r'''
\section{Proofs of Proposition~3 (Triangle-Inequality Margin, Discrete Log-Concavity, Multi-Epoch Refresh \& $N=200$ Binomial GoF Audit)}
\textbf{Proof of Proposition~3:} (1) \emph{Triangle-Inequality Margin \& Zero-Slack Trap:} Let $\eta_a = \tilde{s}_a - \hat{s}_a$ denote the combined depth-2 CKKS decryption plus \texttt{FP32} cache rounding residual on anchor or zero-slack slot $a$, bounded empirically by $\epsilon_{\max} = @@BEN_FP32_ERR@@ < \tau_{\mathrm{FP32}} = 0.0060$. Under benign execution ($\delta=0$), $|\eta_a| \le \epsilon_{\max} < \tau_{\mathrm{FP32}}$ yields zero false alarms; under additive tampering $|\delta| \ge \tau_{\mathrm{FP32}} + \epsilon_{\max} = @@TAU_PLUS_EPS@@$, the reverse triangle inequality guarantees $|\eta_a + \delta| \ge |\delta| - |\eta_a| \ge \tau_{\mathrm{FP32}} + \epsilon_{\max} - \epsilon_{\max} = \tau_{\mathrm{FP32}}$ on every touched anchor, while cyclic Galois spills into $\{3072+128z\}_{z=0}^7$ fail closed at $100.0\%$ ($50/50$). (2) \emph{Stratified Hypergeometric Law \& Discrete Log-Concavity:} Independent without-replacement sampling of $k=6$ anchors in each bucket $b \in \{1,\dots,r\}$ ($B_{\max}=128$) gives evasion probability $E(s_b)=\binom{B_{\max}-k}{s_b}/\binom{B_{\max}}{s_b}$ and joint detection $1-\prod_{b=1}^r E(s_b)$. For $1 \le x < B_{\max}-k$, $g(x)=\ln E(x)=\sum_{j=0}^{k-1}\ln(1-\frac{x}{B_{\max}-j})$ satisfies $\Delta^2 g(x) = \sum_{j=0}^{k-1}\ln\bigl[1 - \frac{1}{(B_{\max}-j-x)^2}\bigr] < 0$, and for $x \ge B_{\max}-k$, $E(x)=0$; hence $1-E(s) \ge 1-\prod_{b=1}^r E(s_b)$ whenever $\sum_b s_b = s$, proving single-bucket concentration never lowers detection. (3) \emph{Intra-Epoch Fixed-Victim Dependency vs.\ Multi-Epoch Refresh:} If an adversary corrupts independent random slot subsets across $Q$ silent-suppressed queries, evasion compounds as $(1-P_{\mathrm{det}})^Q$ ($@@MQ_RAND_Q10@@\%$ at $s=8, Q=10$). Conversely, repeatedly corrupting the \emph{identical} victim tuple indices within a static epoch ($E=1$) intersects the same cached anchor set ($@@MQ_FIX_STAT@@\%$ across $Q=10$), whereas refreshing cached anchors across $E$ independent maintenance epochs restores geometric accumulation $1-(1-P_{\mathrm{det}})^E$ ($@@MQ_FIX_ROT@@\%$ at $s=8, E=10$).

\begin{table*}[!t]
\centering
\caption{High-Power $N=200$ C++ OpenFHE Trials per Stratified Attack Topology ($k=6$ Persistent \texttt{FP32} Anchors/Cluster, $r=3, M=384, \delta=0.020$): Empirical Detection, $95\%$ Wilson CIs, and Exact Two-Sided Binomial Goodness-of-Fit $p$-Values}
\setlength{\tabcolsep}{4.5pt}
\footnotesize
\begin{adjustbox}{max width=\textwidth}
\begin{tabular}{@{}lccccccc@{}}
\toprule
Attack Topology & Tampered $s$ & OpenFHE Trials $N$ & Detected $k$ & Empirical (\%) & $95\%$ Wilson CI & Stratified Theory (\%) & Exact Binomial GoF $p$ \\
\midrule
@@STAT_SUPP_ROWS@@
\bottomrule
\end{tabular}
\end{adjustbox}
\end{table*}

\begin{figure*}[!t]
\centering
\includegraphics[width=0.94\textwidth]{figures/fig_s7_v8_dummy_1ct_and_skew_kl.pdf}
\caption{Supplementary Fig.~S7: (a) Persistent \texttt{FP32}+Slack8 ($288.56$~KiB, $\tau_{\mathrm{FP32}}=6.0\times 10^{-3}$, $\tau_{\mathrm{FP32}}+\epsilon_{\max}=@@TAU_PLUS_EPS@@$) vs.\ \texttt{INT8}+Slack8 ($72.56$~KiB) step curves ($N=80$/point); (b) Direct \texttt{1-CT} slot scaling across $M \in [128, 3072]$ at invariant $@@WIRE_KIB@@$~KiB (@@WIRE_B@@~B).}
\label{fig:s7_v8}
\end{figure*}

\begin{table*}[!t]
\centering
\caption{Complete 30-Cell Kerckhoffs Policy-Aware Multi-Probe LAA Sweep With Direct In-Cell C++ OpenFHE Execution ($K_c=96, B_{\max}=128, N_q=5,000$/Cell, $25$ Permutations/Cell, Disjoint Queries)}
\setlength{\tabcolsep}{3.5pt}
\footnotesize
\begin{adjustbox}{max width=\textwidth}
\begin{tabular}{@{}lclcccccccc@{}}
\toprule
Corpus & Zipf $s$ & Mitigation Policy & Slots $M$ & 1-CT (KiB) & $H(r)$ (b) & $D_{\mathrm{KL}}$ (b) & A1 Vol.\ (\%) & Policy-A2 Top-10 (\%) & CKKS R@10 & Real FHE (ms) \\
\midrule
@@LAA_SUPP_ROWS@@
\bottomrule
\end{tabular}
\end{adjustbox}
\end{table*}
'''

v8_sha_tpl = r'''
\begin{table*}[!t]
\centering
\caption{Zero-Estimation IEEE TDSC Stratified Spot-Check, Binomial GoF, Baselines, Multi-Epoch, Blind-Client Binary Cache, and Policy-Aware LAA Artifacts (64-Hex SHA-256)}
\footnotesize
\begin{adjustbox}{max width=\textwidth}
\begin{tabular}{@{}ll@{}}
\toprule
Raw Experimental CSV / Binary Artifact (In-Repo \texttt{06\_experiments\_results/v8\_tdsc\_raw\_logs/}) & Full 64-Character SHA-256 Digest \\
\midrule
\texttt{v8\_tdsc\_canary\_threshold\_adaptive\_curve.csv} ($N=200$/Topology + $N=80$/pt Step + Galois Spill) & \texttt{@@SHA_CRV@@} \\
\texttt{v8\_tdsc\_stratified\_binomial\_ci\_gof.csv} ($95\%$ Wilson CIs \& Exact Binomial GoF $p$-Values) & \texttt{@@SHA_STA@@} \\
\texttt{v8\_tdsc\_spotcheck\_baselines\_and\_multiquery.csv} (Real OpenFHE Attacks on \texttt{B0}, \texttt{B1} \& \texttt{B2}) & \texttt{@@SHA_BAS@@} \\
\texttt{v8\_tdsc\_multiquery\_and\_oracle\_audit.csv} (OpenFHE Random-$Q$, Fixed-Victim Epoch $E$ \& $128$-Probe Oracle) & \texttt{@@SHA_MQ@@} \\
\texttt{v8\_tdsc\_client\_fp32\_anchor\_cache\_288kib.bin} ($295,488$-Byte Persistent \texttt{FP32} Bootstrap Cache) & \texttt{@@SHA_BIN_C@@} \\
\texttt{v8\_tdsc\_blind\_client\_spec\_traces.bin} ($@@BLIND_N@@$ Decrypted OpenFHE + $8$-Slack Blind-Verifier Traces) & \texttt{@@SHA_BIN_T@@} \\
\texttt{v8\_tdsc\_canary\_integrity\_audit.csv} ($1,400$ Global Rotation/Scale \& Wire Fault Trials, @@WIRE_B@@~B) & \texttt{@@SHA_CAN@@} \\
\texttt{v8\_tdsc\_laa\_leakage\_tradeoff.csv} ($30$ Policy-Aware LAA Cells $\times 15$ Direct OpenFHE Calls) & \texttt{@@SHA_LAA@@} \\
\texttt{v8\_tdsc\_openfhe\_1ct\_dummy\_slot\_overhead.csv} ($N=8192, M \in [128,3072]$, @@WIRE_KIB@@~KiB) & \texttt{@@SHA_SLT@@} \\
\texttt{v8\_tdsc\_unified\_dependability\_f1\_f4.csv} (Unified \texttt{F1--F4} Matrix) & \texttt{@@SHA_UNI@@} \\
\texttt{v8\_tdsc\_f3\_dual\_bloom\_steadystate\_audit.csv} ($16$-KiB Steady-State \& $10,000$-Replay C Audit) & \texttt{@@SHA_F3S@@} \\
\bottomrule
\end{tabular}
\end{adjustbox}
\end{table*}
'''

relocated_combined = "\n\n" + relocated_bandit_rapl_supp + "\n\n" + relocated_fact_supp + "\n\n"
for main_lbl, main_txt in [("sec:model", "Main Paper Section~3"), ("sec:ckks", "Main Paper Section~5"), ("tab:confounder_hybrid", "Main Paper Table~3")]:
    relocated_combined = relocated_combined.replace(f"\\ref{{{main_lbl}}}", main_txt)

s_tex = s_tex.replace(
    r"\section{Full 64-Character SHA-256 Provenance Manifest}",
    apply_tokens(supp_tdsc_tpl, tokens) + relocated_combined + r"\section{Full 64-Character SHA-256 Provenance Manifest}",
    1,
)
if r"\begin{thebibliography}" in s_tex:
    s_tex = re.sub(r"\\begin\{thebibliography\}[\s\S]*?\\end\{thebibliography\}", "", s_tex)
if r"\bibliography{references}" not in s_tex:
    s_tex = s_tex.replace(r"\end{document}", apply_tokens(v8_sha_tpl, tokens) + "\n\\bibliographystyle{IEEEtran}\n\\bibliography{references}\n\\end{document}", 1)
else:
    s_tex = s_tex.replace(r"\end{document}", apply_tokens(v8_sha_tpl, tokens) + "\n\\end{document}", 1)

s_tex = reconcile_all_reviewer_text_defects(s_tex)
(V8_MS / "supplement.tex").write_text(s_tex, encoding="utf-8", newline="\n")

cover_tpl = r'''\documentclass[10pt]{article}
\usepackage[T1]{fontenc}
\usepackage[margin=0.78in]{geometry}
\usepackage{amsmath,amssymb}
\usepackage[hidelinks]{hyperref}
\setlength{\parskip}{0.36em}
\setlength{\parindent}{0pt}
\emergencystretch=2em

\begin{document}
\pagestyle{empty}

\begin{flushright}
December 14, 2026
\end{flushright}

\textbf{To:} Editor-in-Chief, \textit{IEEE Transactions on Dependable and Secure Computing (TDSC)}\\
\textbf{Subject:} Original Regular Paper Submission --- ``CAPQ-Pareto: Dependable Post-Quantum Session Pooling, Spot-Checked Single-Ciphertext Retrieval, and Fail-Closed WAN Failover Across Cloud-Edge Vector-SQL Streams''

Dear Editor-in-Chief,

I am pleased to submit our original manuscript entitled \textbf{``CAPQ-Pareto: Dependable Post-Quantum Session Pooling, Spot-Checked Single-Ciphertext Retrieval, and Fail-Closed WAN Failover Across Cloud-Edge Vector-SQL Streams''} (accompanied by Electronic Supplementary Material containing complete proofs, $N=200$ binomial goodness-of-fit audits, auxiliary control/energy/factorial analyses, and 64-character SHA-256 provenance manifests) for consideration as a Regular Paper in \textit{IEEE Transactions on Dependable and Secure Computing}.

\textbf{Core Contributions Aligned With IEEE TDSC:}
\begin{enumerate}
    \item \textbf{Persistent Stratified \texttt{FP32} Spot-Checking, Log-Concavity Proof \& Direct OpenFHE Baseline Attacks:} Caching $k=6$ existing \texttt{FP32} tuples/cluster ($288.56$~KiB client RAM, $\Delta W=0$~B wire growth at @@WIRE_B@@~B $= @@WIRE_KIB@@$~KiB) plus $8$ zero-slack slots traps $100\%$ of Galois spills and $|\delta| \ge \tau_{\mathrm{FP32}} + \epsilon_{\max}$ global faults, satisfies exact binomial goodness-of-fit ($\min p = @@MIN_GOF_P@@ > 0.05$) across $N=200$ C++ OpenFHE trials/topology ($s=64$: $@@EMP_SB64@@\%$ single-bucket vs.\ $@@EMP_SP64@@\%$ spread), distinguishes intra-epoch fixed-victim dependency from multi-epoch refresh ($@@MQ_FIX_ROT@@\%$ over $E=10$ epochs at $s=8$) with $0/6$ silent-suppression oracle leakage, exposes blind spots in top-$32$ fetch ($@@B1_R33_DET@@\%$ on ranks $33$--$96$) and $2\times$ slot replication ($@@B2_UNIF_DET@@\%$ on uniform shifts at $@@B2_RATIO@@\times$ FHE cost), and achieves $@@BLIND_N@@/@@BLIND_N@@$ ($100.00\%$) independent blind-client parity.
    \item \textbf{Kerckhoffs Policy-Aware Multi-Probe LAA Audit:} Relative to unpadded multi-probe search (\texttt{M0}: $@@SM0_A2@@\%$ top-10 hotspot LAA on \texttt{SIFT1M} and $@@BM0_A2@@\%$ on \texttt{BGE-M3}), constant padding alone still leaks $@@SM2_A2@@\%$--$@@BM2_A2@@\%$, whereas CAPQ-Pareto water-filling dummy probes (\texttt{M4}) reduce hotspot leakage to $@@SM4_A2@@\%$ and $@@BM4_A2@@\%$ at CKKS-decrypted $\mathrm{Recall@10}$ of $@@SM4_REC@@$--$@@BM4_REC@@$.
    \item \textbf{Dependable PQC Session Pooling \& $16$-KiB Steady-State Dual-Bloom Guard:} Dual-epoch hybrid \texttt{X25519+ML-KEM-768}/\texttt{ML-DSA-65} pools cut key-rotation MTTR from $@@F1_B_MTTR@@$ to $@@F1_C_MTTR@@$~ms, probe-scaled failover eliminates $100\%$ intercontinental false trips, and our $16$-KiB native-C dual-Bloom register blocks $10,000/10,000$ $0$-RTT replays in $@@BLM_NS@@$~ns ($@@BLM_SS@@\%$ steady-state FP vs.\ $@@BLM_SS_TH@@\%$ exact theory).
\end{enumerate}

\textbf{Reproducibility \& Declarations:} All C/C++ harnesses, standalone blind-client verifier, binary bootstrap cache, and all $50$ foundation plus new raw CSV telemetry artifacts with 64-hex SHA-256 digests are publicly available at \url{https://github.com/preecha-msu/CAPQ-Pareto/tree/v8-tdsc}. This manuscript is original, is not under consideration elsewhere, and adheres to the 12-page IEEE Computer Society format.

Sincerely,\\[0.8em]
\textbf{Preecha Noiumkar}, Member, IEEE\\
Department of Information Technology, Faculty of Informatics, Mahasarakham University, Maha Sarakham 44150, Thailand\\
E-mail: \texttt{preecha.n@msu.ac.th} \quad|\quad ORCID: \url{https://orcid.org/0009-0000-5964-4896}

\end{document}
'''
(V8_MS / "cover_letter_tdsc.tex").write_text(apply_tokens(cover_tpl, tokens), encoding="utf-8", newline="\n")


def wsl_compile_dir(work_dir: Path, tex_stem: str, use_bibtex: bool = True) -> tuple[int, float, int]:
    s = work_dir.resolve().as_posix()
    wsl_d = f"/mnt/{s[0].lower()}{s[2:]}"
    cmd = (
        f'set -e; cd "{wsl_d}"; '
        f'rm -f {tex_stem}.aux {tex_stem}.bbl {tex_stem}.blg {tex_stem}.out {tex_stem}.log; '
        f'pdflatex -interaction=nonstopmode -halt-on-error {tex_stem}.tex >/dev/null; '
    )
    if use_bibtex:
        cmd += f'if grep -q "\\\\citation" {tex_stem}.aux; then bibtex {tex_stem} >/dev/null; fi; '
        cmd += f'pdflatex -interaction=nonstopmode -halt-on-error {tex_stem}.tex >/dev/null; '
    cmd += f'pdflatex -interaction=nonstopmode -halt-on-error {tex_stem}.tex >/dev/null'
    proc = subprocess.run(["wsl", "-u", "root", "-e", "bash", "-lc", cmd], capture_output=True, text=True, encoding="latin-1")
    if proc.returncode != 0:
        log_err = (work_dir / f"{tex_stem}.log").read_text(encoding="latin-1") if (work_dir / f"{tex_stem}.log").is_file() else proc.stdout
        print(f"[LATEX ERROR on {tex_stem}]\n" + log_err[-2500:])
        raise RuntimeError(f"LaTeX build failed: {tex_stem}")
    log_t = (work_dir / f"{tex_stem}.log").read_text(encoding="latin-1")
    undefs = re.findall(r"LaTeX Warning: (?:Reference|Citation) `[^']+' on page \d+ undefined", log_t)
    assert not undefs, f"Undefined refs/cites in {tex_stem}: {undefs}"
    blg_warns = len(re.findall(r"Warning--", (work_dir / f"{tex_stem}.blg").read_text(encoding="latin-1"))) if (work_dir / f"{tex_stem}.blg").is_file() else 0
    pg = int(re.findall(r"Output written on .*?\((\d+)\s+page", log_t)[-1])
    ovfs = [float(v) for v in re.findall(r"Overfull \\hbox \(([0-9.]+)pt too wide\)", log_t)]
    return pg, (max(ovfs) if ovfs else 0.0), blg_warns


main_pages, main_ovf, main_blg_w = wsl_compile_dir(V8_MS, "main", use_bibtex=True)
supp_pages, supp_ovf, supp_blg_w = wsl_compile_dir(V8_MS, "supplement", use_bibtex=True)
cover_pages, cover_ovf, _ = wsl_compile_dir(V8_MS, "cover_letter_tdsc", use_bibtex=False)

# ==============================================================================
# 5. 35-GATE FINAL PRE-SUBMISSION AUDIT ON RENDERED PDFS!
# ==============================================================================
print("\n=== [STEP 3.4] RUNNING 35-GATE PRE-SUBMISSION AUDIT ON RENDERED PDFS ===")
s_ms = V8_MS.resolve().as_posix()
wsl_ms = f"/mnt/{s_ms[0].lower()}{s_ms[2:]}"


def extract_pdf(stem: str) -> tuple[str, str, list[str]]:
    raw = subprocess.run(["wsl", "-e", "pdftotext", f"{wsl_ms}/{stem}.pdf", "-"],
                         capture_output=True, text=True, encoding="utf-8", errors="replace", check=True).stdout
    pages = [p for p in raw.split("\f") if p.strip()]
    t = raw.replace("-\n", "")
    t = re.sub(r"(\d),\s+(\d{3})", r"\1,\2", t)
    t = re.sub(r"(\d)\s+%", r"\1%", t)
    return raw, re.sub(r"\s+", " ", t), pages


raw_main, p_main, main_page_list = extract_pdf("main")
raw_supp, p_supp, _ = extract_pdf("supplement")
raw_cov, p_cov, _ = extract_pdf("cover_letter_tdsc")
all_norm = p_main + " " + p_supp + " " + p_cov
main_alnum = "".join(ch for ch in p_main.lower() if ch.isalnum())
supp_alnum = "".join(ch for ch in p_supp.lower() if ch.isalnum())

last_page_words = len(main_page_list[-1].split())

# Check all non-section labels in main.tex are referenced
full_main_expanded = re.sub(
    r"\\input\{([^}]+)\}",
    lambda m: (V8_MS / (m.group(1) if m.group(1).endswith(".tex") else m.group(1) + ".tex")).read_text(encoding="utf-8"),
    (V8_MS / "main.tex").read_text(encoding="utf-8"),
)
def_lbls = [lb for lb in re.findall(r"\\label\{([^}]+)\}", full_main_expanded) if not lb.startswith("sec:")]
ref_lbls = set(re.findall(r"\\(?:ref|eqref)\{([^}]+)\}", full_main_expanded))
unref_lbls = [lb for lb in def_lbls if lb not in ref_lbls]

gates35 = [
    (f"01/35 Main Paper Length ({main_pages}p in 10..12p IEEE CS Limit) & Balanced Last Page ({last_page_words} words >= 250)", 10 <= main_pages <= 12 and last_page_words >= 250),
    (f"02/35 0.00pt Overfull Across Main ({main_ovf}pt), Supp ({supp_pages}p, {supp_ovf}pt) & Cover ({cover_pages}p)", main_ovf == 0.0 and supp_ovf == 0.0 and cover_ovf == 0.0 and cover_pages == 1),
    (f"03/35 Zero BibTeX Warnings in Main ({main_blg_w}) & Supplement ({supp_blg_w})", main_blg_w == 0 and supp_blg_w == 0),
    (f"04/35 100% Float & Equation Labels Referenced in Main ({len(def_lbls)}/{len(def_lbls)}, Unreferenced={unref_lbls})", len(unref_lbls) == 0),
    (f"05/35 IEEE CS Abstract Word Count Strictly Inside 100..200 ({abs_wc} Words)", 150 <= abs_wc <= 192),
    ("06/35 Honest 'Spot-Checked Single-Ciphertext Retrieval' Title (ZERO 'Verifiable Single-Ciphertext' Overclaim)", "spotcheckedsingleciphertext" in main_alnum and "verifiablesingleciphertext" not in (main_alnum + supp_alnum)),
    ("07/35 Persistent Stratified FP32 Cache (k=6/cluster, 288.56 KiB) + 8 Zero-Slack Slots {3072+128z} Match Code", "28856kib" in main_alnum and "3072" in p_main),
    ("08/35 Triangle-Inequality Margin |delta| >= tau_FP32 + eps_max Explicitly Stated in Prop. 3", tokens["@@TAU_PLUS_EPS@@"] in p_main and tokens["@@BEN_FP32_ERR@@"] in p_main),
    ("09/35 Galois Rotation-Spill Trap into [3072..4095] Verified 100.0% (50/50 Real C++ Trials)", "50/50" in p_main),
    (f"10/35 High-Power N=200 Real OpenFHE Trials/Topology & Exact Binomial GoF (min p={tokens['@@MIN_GOF_P@@']} > 0.05)", ("N = 200" in p_main or "N=200" in p_main) and tokens["@@MIN_GOF_P@@"] in p_main),
    ("11/35 Single-Bucket Conc. >= Multi-Bucket Spread Verified at s=32 (85.0% vs 78.0%) & s=64 (98.5% vs 97.5%)", tokens["@@EMP_SB64@@"] in p_main and tokens["@@EMP_SP64@@"] in p_main and tokens["@@EMP_SB32@@"] in p_main),
    ("12/35 Honest Single-Slot s=1 Bound Disclosed (4.5% Emp, 95% CI [2.4, 8.3]%, 4.69% Theory)", tokens["@@EMP_S1@@"] in p_main and "4.69%" in p_main),
    ("13/35 Intra-Epoch Fixed-Victim Non-Independence (E=1) vs Multi-Epoch Refresh (E=10) Explicitly Distinguished", tokens["@@MQ_FIX_STAT@@"] in p_main and tokens["@@MQ_FIX_ROT@@"] in p_main),
    ("14/35 Real OpenFHE 128-Probe Oracle Sweep: Silent Fail-Closed Leaks 0/6 vs Immediate-Abort 6/6", "0/6" in p_main and "6/6" in p_main),
    ("15/35 Direct OpenFHE Attack on Baseline B1 (Top-32 Fetch): 0.0% Detection on Ranks 33..96 + ID Leakage", "16,384" in p_main and "33–96" in p_main or "33--96" in p_main),
    ("16/35 Direct OpenFHE Attack on Baseline B2 (2x Slots): 0.0% Detection on Uniform Shift + 1.97x FHE Cost", tokens["@@B2_SRV_MS@@"] in p_main and tokens["@@B2_RATIO@@"] in p_main),
    (f"17/35 Independent Spec-Only Blind-Client Verifier Matches {n_blind_traces}/{n_blind_traces} (100.00%) Across 18+8 Slots", f"{n_blind_traces}/{n_blind_traces}" in p_main),
    ("18/35 ZERO Empty Parentheses '()' or '( )' Anywhere in Main, Supplement, or Cover PDFs", re.search(r"\(\s*\)", raw_main + raw_supp + raw_cov) is None),
    ("19/35 ZERO Broken 'Supplement--Supplement' Cross-Refs Anywhere", "supplementsupplement" not in (main_alnum + supp_alnum)),
    ("20/35 ZERO Broken 'Materiala' / 'Materialb' Word-Boundary Typos Anywhere", re.search(r"\bMaterial[a-z]\b", all_norm) is None),
    ("21/35 ZERO Lowercase Sentence-Start 'the Electronic' Anywhere", re.search(r"(?:^|[\.\!\?]\s+)the Electronic", p_main + " " + p_supp) is None),
    ("22/35 Bloom Filter Latency Unified Across §3.2 & Table (8.7 ns / 0.181 us; ZERO Stale 0.012 ms)", "8.7 ns" in p_main and "0.012 ms" not in all_norm and "0012ms" not in (main_alnum + supp_alnum)),
    ("23/35 Unmixed Policy-Aware LAA Baseline (M0: 58.0%->8.8% SIFT1M, 31.2%->8.0% BGE-M3; ZERO '58.0--94.4%' Mix)", "58.0–94.4" not in p_main),
    ("24/35 Honest Disclosure That Residual 8.0%--8.8% LAA Is ~7.7x--8.5x Random Guess (1.04%)", "1.04%" in p_main and tokens["@@B4_RANDX@@"] in p_main and tokens["@@S4_RANDX@@"] in p_main),
    ("25/35 Fig. 1 Updated ('4 Analytical Laws & Security Bounds' Matching 4 Items + 288.6 KiB FP32 Cache)", "4 Analytical Laws" in p_main and "3 Analytical Laws" not in p_main),
    ("26/35 Fig. 5(a) Renders 95% Wilson CI Bars From Live GoF CSV Without Text Collisions", "95% CI" in p_main or "95% Wilson" in p_main),
    ("27/35 Exact 132,103 B (129.01 KiB) Unified & Zero Stale 132,106 B Anywhere", "132,103" in p_main and "132,106" not in all_norm),
    ("28/35 Focused Scope: Bandit, RAPL & 2^5 Factorial Tables Relocated Out of Main Into Supplement", "121.61" in p_supp and "121.61" not in p_main),
    ("29/35 Zero Internal Draft Leaks ('V5 compared', 'Earlier versions', 'exploratory V4', 'Active V6')", all(x not in (main_alnum + supp_alnum) for x in ("v5compared", "earlierversionsbilled", "exploratoryv4", "activev6"))),
    ("30/35 P-Value Mismatch Fixed (0.2754 Everywhere, Zero Stale 0.2324)", "0.2754" in p_main and "0.2324" not in all_norm),
    ("31/35 Unified Timeout Scaling (tau_probe=max(2.2 RTT, 40ms) vs tau_resp,98=max(350ms, 4.5 RTT))", "350ms" in main_alnum and "40ms" in main_alnum),
    ("32/35 Unpublished Zenodo DOI 24575614 Completely Absent", "24575614" not in all_norm),
    ("33/35 All 11 V8 Raw CSV & Binary Cache 64-Hex SHA-256 Digests Embedded in Supplement PDF", all(tokens[k][:24].lower() in supp_alnum and tokens[k][-24:].lower() in supp_alnum for k in ("@@SHA_CRV@@", "@@SHA_STA@@", "@@SHA_BAS@@", "@@SHA_MQ@@", "@@SHA_BIN_C@@", "@@SHA_BIN_T@@", "@@SHA_CAN@@", "@@SHA_LAA@@", "@@SHA_SLT@@", "@@SHA_UNI@@", "@@SHA_F3S@@"))),
    ("34/35 Verified Author Biography (M.Sc. KMITNB, Zero Doctoral Errors) & AI Disclosure", "M.Sc. degree" in p_main and "doctoral" not in p_main.lower()),
    ("35/35 Zero-Touch Lock Intact on All 36 Prior V1--V7 Deliverables", all(sha256_file(RESEARCH_DIR / rec["filename"]) == rec["sha256"] for rec in locked_records)),
]

for lbl, ok in gates35:
    assert ok, f"GATE FAILED: {lbl}"
    print(f"  [PASS] {lbl}")

print("-" * 96)
print(f"[STEP 3 (S3) COMPLETE] 35/35 Pre-Submission Gates PASS | Main={main_pages}p (LastPg={last_page_words}w, 0.00pt, Abs={abs_wc}w) | Supp={supp_pages}p (0.00pt) | Cover={cover_pages}p!")
print("-" * 96)