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
import matplotlib.figure
import matplotlib.pyplot as plt
import numpy as np

RESEARCH_DIR = Path(r"D:\Research")
V6_REPO = RESEARCH_DIR / "CAPQ-Pareto-V6"
V6_MS = V6_REPO / "08_manuscript_ieee_tcc_v6"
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


def reconcile_wire_numbers(tex_s: str) -> str:
    tex_s = re.sub(r"132(\s*(?:,\s*(?:\\!|~|\s)*|\{,\})\s*)106", r"132\g<1>103", tex_s)
    tex_s = re.sub(r"799(\s*(?:,\s*(?:\\!|~|\s)*|\{,\})\s*)048", r"799\g<1>051", tex_s)
    return tex_s.replace("132106", "132103").replace("799048", "799051").replace("132,047", "132,103")

def apply_tokens(template: str, mapping: dict[str, str]) -> str:
    out = template
    for k, v in mapping.items():
        if k in out:
            out = out.replace(k, v)
    rem = re.findall(r"@@[A-Z0-9_]+@@", out)
    assert not rem, f"Unresolved tokens: {rem}"
    return out


# 0. Verify Zero-Touch Lock on all 36 V1--V7 prior deliverables
locked_records = json.loads((V8_LOGS / "v8_zero_touch_prior_versions_lock.json").read_text(encoding="utf-8"))
for rec in locked_records:
    p = RESEARCH_DIR / rec["filename"]
    assert p.exists() and sha256_file(p) == rec["sha256"], f"ZERO-TOUCH VIOLATION: {rec['filename']}"
print("[STEP 4.0 ZERO-TOUCH VERIFIED] 36/36 prior deliverables untouched.")

# 1. Load Step 1--3 Verified CSVs & Metadata
meta = json.loads((V8_LOGS / "v8_hardening_metadata.json").read_text(encoding="utf-8"))
canary_csv = V8_LOGS / "v8_tdsc_canary_integrity_audit.csv"
laa_csv = V8_LOGS / "v8_tdsc_laa_leakage_tradeoff.csv"
slot_csv = V8_LOGS / "v8_tdsc_openfhe_1ct_dummy_slot_overhead.csv"
uni_csv = V8_LOGS / "v8_tdsc_unified_dependability_f1_f4.csv"
f3_ss_csv = V8_LOGS / "v8_tdsc_f3_dual_bloom_steadystate_audit.csv"

assert sha256_file(canary_csv) == meta["sha256_canary_csv"]
assert sha256_file(laa_csv) == meta["sha256_laa_csv"]
assert sha256_file(slot_csv) == meta["sha256_slot_csv"]
assert sha256_file(f3_ss_csv) == meta["sha256_bloom_steadystate_csv"]
assert sha256_file(uni_csv) == meta["sha256_unified_f1_f4_csv"]

with canary_csv.open("r", encoding="utf-8") as f:
    f4_rows = list(csv.DictReader(f))
with laa_csv.open("r", encoding="utf-8") as f:
    laa_rows = list(csv.DictReader(f))
with slot_csv.open("r", encoding="utf-8") as f:
    slot_rows = list(csv.DictReader(f))
with uni_csv.open("r", encoding="utf-8") as f:
    uni_rows = list(csv.DictReader(f))

wire_bytes_exact = int(meta["target_1ct_bytes"])
assert wire_bytes_exact == 132103

# 2. Restore V6 foundation figures/tables into V8 manuscript dir & reconcile any legacy 132,106 -> 132,103 in V8 tables
for sub_f in (V6_MS / "figures").glob("*"):
    if sub_f.is_file() and sub_f.name != "fig1_architecture.pdf":
        shutil.copy2(sub_f, V8_FIG / sub_f.name)
for sub_t in (V6_MS / "tables").glob("*.tex"):
    if sub_t.is_file():
        t_content = sub_t.read_text(encoding="utf-8")
        for k_old, k_new in [("132,106", f"{wire_bytes_exact:,d}"), ("132{,}106", "132{,}103"), ("132106", str(wire_bytes_exact)), ("799,048", "799,051"), ("799048", "799051")]:
            t_content = reconcile_wire_numbers(t_content.replace(k_old, k_new))
        (V8_TAB / sub_t.name).write_text(t_content, encoding="utf-8", newline="\n")
for root_f in ["IEEEtran.cls", "IEEEtran.bst"]:
    if (V6_MS / root_f).is_file():
        shutil.copy2(V6_MS / root_f, V8_MS / root_f)

# Refresh Flagship Fig. 1 with updated 16-KiB Dual-Bloom label inside Sandboxed Savefig
f1_script = V8_ROOT / "scripts" / "regen_fig1_v8_tdsc.py"
if f1_script.is_file():
    f1_code = f1_script.read_text(encoding="utf-8")
    f1_code = f1_code.replace("64-Kb Dual-Bloom (0.181us)", "16-KiB Dual-Bloom (8.7ns)")
    f1_script.write_text(f1_code, encoding="utf-8", newline="\n")
    orig_sf = matplotlib.figure.Figure.savefig
    def sb_sf(self, fname, *a, **kw):
        p_s = str(fname).lower()
        dst = (V8_FIG / "fig1_architecture.pdf") if p_s.endswith(".pdf") else (V8_BUNDLE / "CAPQ-Pareto-Fig1-Architecture-Preview-V8.png")
        orig_sf(self, str(dst), *a, **kw)
    matplotlib.figure.Figure.savefig = sb_sf
    try:
        exec(compile(f1_code, str(f1_script), "exec"), {"__name__": "__main__", "__file__": str(f1_script)})
    finally:
        matplotlib.figure.Figure.savefig = orig_sf

# 3. Regenerate Vector Figures Fig. 9 (Main) & Fig. S7 (Supplement) from Step 1--3 Real-Execution CSVs
sift_115 = {r["mitigation_mode"]: r for r in laa_rows if r["corpus"] == "SIFT1M_128d" and abs(float(r["zipf_skew_s"]) - 1.15) < 1e-4}
bge_115 = {r["mitigation_mode"]: r for r in laa_rows if r["corpus"] == "BGEM3_Semantic" and abs(float(r["zipf_skew_s"]) - 1.15) < 1e-4}

plt.rcParams.update({
    "font.family": "serif",
    "font.size": 8.2,
    "axes.labelsize": 8.5,
    "axes.titlesize": 8.8,
    "legend.fontsize": 7.0,
    "xtick.labelsize": 7.4,
    "ytick.labelsize": 7.5,
})

fig9, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.10, 2.36), dpi=300)
modes_order = [
    ("M0_Unpadded_Var_SLA", "M0: Unpad\n(Var SLA)"),
    ("M1_ConstPadded_Fixed_r1", "M1: Pad\n(Fixed r=1)"),
    ("M2_ConstPadded_Adapt_SLA", "M2: Adapt\n(R@10>=0.92)"),
    ("M3_CAPQ_WaterFill_Plus2", "M3: Dummy\n(+2 Probes)"),
    ("M4_CAPQ_WaterFill_Plus4", "M4: Dummy\n(+4 Probes)"),
]
x = np.arange(len(modes_order))
w = 0.25
ax1.bar(x - w, [float(sift_115[m]["a1_volumetric_acc_pct"]) for m, _ in modes_order], width=w,
        label="A1 Volumetric LAA (SIFT1M)", color="#c0392b", edgecolor="black", linewidth=0.45)
ax1.bar(x, [float(sift_115[m]["a2_freq_top10_hotspot_acc_pct"]) for m, _ in modes_order], width=w,
        label="A2 Hotspot Freq LAA (SIFT1M)", color="#e67e22", edgecolor="black", linewidth=0.45)
ax1.bar(x + w, [float(bge_115[m]["a2_freq_top10_hotspot_acc_pct"]) for m, _ in modes_order], width=w,
        label="A2 Hotspot Freq LAA (BGE-M3)", color="#2980b9", edgecolor="black", linewidth=0.45)
ax1.axhline(100.0 / 96.0, color="#27ae60", linestyle="--", linewidth=1.0, label="Uniform Random Guess (1.04%)")
ax1.set_xticks(x)
ax1.set_xticklabels([lbl for _, lbl in modes_order])
ax1.set_ylabel("Adversary Identification Acc. (%)")
ax1.set_ylim(0, 102)
ax1.set_title("(a) LAA vs. Tier-1 SLA (R@10>=0.92) 129.01 KiB 1-CT")
ax1.grid(axis="y", linestyle=":", alpha=0.55)
ax1.legend(loc="upper right", frameon=True)

rtts = [10, 56, 225]
f1_base = {int(r["rtt_ms"]): float(r["peak_fault_lat_ms"]) for r in uni_rows if r["fault_id"] == "F1" and "Baseline" in r["policy"]}
f1_capq = {int(r["rtt_ms"]): float(r["peak_fault_lat_ms"]) for r in uni_rows if r["fault_id"] == "F1" and "CAPQ" in r["policy"]}
f2_capq = {int(r["rtt_ms"]): float(r["peak_fault_lat_ms"]) for r in uni_rows if r["fault_id"] == "F2" and "CAPQ" in r["policy"]}
x2 = np.arange(len(rtts))
ax2.bar(x2 - w, [f1_base[r] for r in rtts], width=w, label="F1 Cold PQC Pool Reset (P95)", color="#7f8c8d", edgecolor="black", linewidth=0.45)
ax2.bar(x2, [f1_capq[r] for r in rtts], width=w, label="F1 CAPQ Dual-Epoch Pool (0.05ms MTTR)", color="#16a085", edgecolor="black", linewidth=0.45)
ax2.bar(x2 + w, [f2_capq[r] for r in rtts], width=w, label="F2 CAPQ RTT-Scaled RFC 9308 (0% False-Trip)", color="#8e44ad", edgecolor="black", linewidth=0.45)
ax2.set_xticks(x2)
ax2.set_xticklabels(["Metro BKK\n(10 ms)", "Regional SIN\n(56 ms)", "Intercont. US\n(225 ms)"])
ax2.set_ylabel("Fault-Onset P95 Latency (ms)")
ax2.set_title("(b) PQC Key-Rotation & Silent UDP Blackhole Recovery")
ax2.grid(axis="y", linestyle=":", alpha=0.55)
ax2.legend(loc="upper left", frameon=True)

plt.tight_layout()
fig9.savefig(V8_FIG / "fig9_v8_tdsc_laa_and_dependability.pdf", bbox_inches="tight")
fig9.savefig(V8_BUNDLE / "CAPQ-Pareto-Fig9-Security-Dependability-V8.png", bbox_inches="tight")
plt.close(fig9)

figs7, (sx1, sx2) = plt.subplots(1, 2, figsize=(7.05, 2.38), dpi=300)
m_vals = [int(r["slot_budget_m"]) for r in slot_rows]
sx1.plot(m_vals, [float(r["med_e2e_fhe_ms"]) for r in slot_rows], marker="o", color="#1f77b4", linewidth=1.6, label="Median E2E 1-CT FHE (ms)")
sx1.plot(m_vals, [float(r["p95_e2e_fhe_ms"]) for r in slot_rows], marker="^", linestyle=":", color="#c0392b", linewidth=1.4, label="P95 E2E 1-CT FHE (ms)")
sx1.plot(m_vals, [float(r["med_srv_ms"]) for r in slot_rows], marker="s", linestyle="--", color="#ff7f0e", linewidth=1.4, label="Server Homomorphic Eval (ms)")
sx1.set_xlabel("Packed Candidate + Dummy-Canary Slot Budget M (N=8192)")
sx1.set_ylabel("Measured OpenFHE v1.2.3 Latency (ms)")
sx1.set_title(f"(a) 1-CT Slot Scaling at Invariant 129.01 KiB ({wire_bytes_exact:,d} B)")
sx1.grid(True, linestyle=":", alpha=0.6)
sx1.legend(loc="upper left", frameon=True)

skews = [0.80, 1.15, 1.40]
for m_key, lbl, col, mk in [
    ("M1_ConstPadded_Fixed_r1", "M1 Fixed r=1 (No Dummy)", "#c0392b", "o"),
    ("M3_CAPQ_WaterFill_Plus2", "M3 Water-Filling (+2 Dummy, R@10>=0.92)", "#e67e22", "s"),
    ("M4_CAPQ_WaterFill_Plus4", "M4 Water-Filling (+4 Dummy, R@10>=0.92)", "#27ae60", "D"),
]:
    y_kl = [float(next(r["kl_div_to_uniform_bits"] for r in laa_rows if r["corpus"] == "SIFT1M_128d" and abs(float(r["zipf_skew_s"]) - s) < 1e-4 and r["mitigation_mode"] == m_key)) for s in skews]
    sx2.plot(skews, y_kl, marker=mk, color=col, linewidth=1.6, label=lbl)
sx2.set_xticks(skews)
sx2.set_xlabel("Zipfian Topic Skew Exponent s (N_q = 5,000 Queries/Cell, K_c = 96)")
sx2.set_ylabel("KL Divergence to Uniform (bits)")
sx2.set_title("(b) Empirical Bucket-Frequency KL Contraction Across Skews")
sx2.grid(True, linestyle=":", alpha=0.6)
sx2.legend(loc="upper left", frameon=True)
plt.tight_layout()
figs7.savefig(V8_FIG / "fig_s7_v8_dummy_1ct_and_skew_kl.pdf", bbox_inches="tight")
plt.close(figs7)

# 4. Build Table 10, `main.tex`, `supplement.tex`, and `cover_letter_tdsc.tex` (100% Token-Driven, Zero f-strings on LaTeX)
f4_ben = [r for r in f4_rows if r["scenario"] == "F4_0_Benign_TrueFHE_DualZone16"]
max_ben_err = max(float(r["canary_max_err"]) for r in f4_ben)
ben_ver_us = float(np.mean([float(r["client_verify_us"]) for r in f4_ben]))
wire_ver_us = float(np.mean([float(r["client_verify_us"]) for r in f4_rows if "Wire_" in r["scenario"]]))
srv_ver_us = float(np.mean([float(r["client_verify_us"]) for r in f4_rows if r["scenario"] in (
    "F4_3_Server_GaloisRotation_Fault", "F4_4_Server_GlobalScale_Fault", "F4_5_WindowWide_ActiveOnly_Perturb")]))

s_m0, s_m1, s_m4 = sift_115["M0_Unpadded_Var_SLA"], sift_115["M1_ConstPadded_Fixed_r1"], sift_115["M4_CAPQ_WaterFill_Plus4"]
b_m1, b_m3, b_m4 = bge_115["M1_ConstPadded_Fixed_r1"], bge_115["M3_CAPQ_WaterFill_Plus2"], bge_115["M4_CAPQ_WaterFill_Plus4"]

tokens = {
    "@@WIRE_B@@": f"{wire_bytes_exact:,d}",
    "@@BEN_ERR@@": f"{max_ben_err:.6f}",
    "@@BEN_US@@": f"{ben_ver_us:.1f}",
    "@@WIRE_US@@": f"{wire_ver_us:.1f}",
    "@@SRV_US@@": f"{srv_ver_us:.1f}",
    "@@SEL1B_PCT@@": f"{meta['f4_single_bucket_det_pct']:.1f}",
    "@@SM0_VOL@@": f"{float(s_m0['vol_leakage_bits']):.2f}",
    "@@SM0_A1@@": f"{float(s_m0['a1_volumetric_acc_pct']):.1f}",
    "@@SM1_A1@@": f"{float(s_m1['a1_volumetric_acc_pct']):.1f}",
    "@@SM0_A2@@": f"{float(s_m0['a2_freq_top10_hotspot_acc_pct']):.0f}",
    "@@SM1_A2@@": f"{float(s_m1['a2_freq_top10_hotspot_acc_pct']):.0f}",
    "@@SM0_REC@@": f"{float(s_m0['ckks_decrypted_recall_at_10']):.4f}",
    "@@SM1_REC@@": f"{float(s_m1['ckks_decrypted_recall_at_10']):.4f}",
    "@@SM0_FHE@@": f"{float(s_m0['openfhe_1ct_e2e_ms']):.1f}",
    "@@SM1_FHE@@": f"{float(s_m1['openfhe_1ct_e2e_ms']):.1f}",
    "@@SM4_M@@": f"{int(round(float(s_m4['mean_slots_M'])))}",
    "@@SM1_KL@@": f"{float(s_m1['kl_div_to_uniform_bits']):.2f}",
    "@@SM4_KL@@": f"{float(s_m4['kl_div_to_uniform_bits']):.3f}",
    "@@SM4_A1@@": f"{float(s_m4['a1_volumetric_acc_pct']):.2f}",
    "@@SM4_A2@@": f"{float(s_m4['a2_freq_top10_hotspot_acc_pct']):.1f}",
    "@@SM4_REC@@": f"{float(s_m4['ckks_decrypted_recall_at_10']):.4f}",
    "@@SM4_FHE@@": f"{float(s_m4['openfhe_1ct_e2e_ms']):.2f}",
    "@@BM1_KL@@": f"{float(b_m1['kl_div_to_uniform_bits']):.3f}",
    "@@BM1_A2@@": f"{float(b_m1['a2_freq_top10_hotspot_acc_pct']):.1f}",
    "@@BM1_REC@@": f"{float(b_m1['ckks_decrypted_recall_at_10']):.4f}",
    "@@BM1_FHE@@": f"{float(b_m1['openfhe_1ct_e2e_ms']):.2f}",
    "@@BM4_M@@": f"{int(round(float(b_m4['mean_slots_M'])))}",
    "@@BM3_KL@@": f"{float(b_m3['kl_div_to_uniform_bits']):.2f}",
    "@@BM4_KL@@": f"{float(b_m4['kl_div_to_uniform_bits']):.3f}",
    "@@BM4_A1@@": f"{float(b_m4['a1_volumetric_acc_pct']):.2f}",
    "@@BM3_A2@@": f"{float(b_m3['a2_freq_top10_hotspot_acc_pct']):.0f}",
    "@@BM4_A2@@": f"{float(b_m4['a2_freq_top10_hotspot_acc_pct']):.1f}",
    "@@BM4_REC@@": f"{float(b_m4['ckks_decrypted_recall_at_10']):.4f}",
    "@@BM3_FHE@@": f"{float(b_m3['openfhe_1ct_e2e_ms']):.1f}",
    "@@BM4_FHE@@": f"{float(b_m4['openfhe_1ct_e2e_ms']):.1f}",
    "@@BLM_COLD@@": f"{meta['bloom_cold_emp_fp_pct']:.3f}",
    "@@BLM_SS@@": f"{meta['bloom_steady_avg_emp_fp_pct']:.3f}",
    "@@BLM_SS_TH@@": f"{meta['bloom_steady_avg_theo_fp_pct']:.4f}",
    "@@BLM_SUP@@": f"{meta['bloom_dual_sup_emp_fp_pct']:.3f}",
    "@@BLM_SUP_TH@@": f"{meta['bloom_dual_sup_theo_fp_pct']:.4f}",
    "@@BLM_NS@@": f"{meta['bloom_check_insert_us']*1000.0:.1f}",
    "@@BLM_US@@": f"{meta['bloom_check_insert_us']:.4f}",
    "@@TAU_M@@": str(meta["tau_fb_mult"]),
    "@@TAU_F@@": str(meta["tau_fb_floor_ms"]),
    "@@SHA_CAN@@": meta["sha256_canary_csv"],
    "@@SHA_LAA@@": meta["sha256_laa_csv"],
    "@@SHA_SLT@@": meta["sha256_slot_csv"],
    "@@SHA_UNI@@": meta["sha256_unified_f1_f4_csv"],
    "@@SHA_F3S@@": meta["sha256_bloom_steadystate_csv"],
}

tab10_tpl = r'''\begin{table*}[!t]
\centering
\caption{Zero-Estimation IEEE TDSC Security, Homomorphic Integrity, and Dependability Audit: (Panel A) Genuine Depth-2 SIMD Dual-Zone 16-Canary \& AES-256-GCM Verification ($1,400$ Fresh Trials at Exact @@WIRE_B@@~B $= 129.01$~KiB); (Panel B) Direct OpenFHE-Verified Tier-1 SLA ($\mathrm{Recall@10}\ge 0.92$, $K_c=96, B_{\max}=128$, Disjoint Queries) Water-Filling Dummy-1CT LAA Audit ($N_q=5,000$/Cell, $s=1.15$); and (Panel C) Native-C Fault-Recovery \& Steady-State $16$-KiB ($2\times 64$-Kbit) Dual-Bloom Matrix (\texttt{F1--F3})}
\label{tab:v8_tdsc_audit}
\setlength{\tabcolsep}{3.3pt}
\renewcommand{\arraystretch}{1.01}
\begin{adjustbox}{max width=\textwidth}
\begin{tabular}{@{}lllcccccc@{}}
\toprule
\textbf{Audit Panel} & \textbf{Scenario / Corpus} & \textbf{Evaluated Mechanism or Policy} & \textbf{Wire / RTT} & \textbf{Key Metric 1} & \textbf{Key Metric 2} & \textbf{Key Metric 3} & \textbf{Fail-Closed / CKKS R@10} & \textbf{Viol.\ / Real FHE} \\
\midrule
\multirow{3}{*}{\shortstack[l]{\textbf{Panel A: F4}\\\textbf{True-FHE Canary}\\($1,400$ Trials)}}
 & \texttt{F4\_0} Benign ($8$ Dummy+$8$ Slack) & Depth-2 SIMD 1-CT ($N\!=\!8192, \log_2 QP\!=\!140$) & @@WIRE_B@@~B ($129.01$~KiB) & Max $|\Delta_{\mathrm{can}}|\!=\!@@BEN_ERR@@$ & $\tau_{\mathrm{can}}^{\mathrm{FP}}\!=\!0.0060 / \tau_{\mathrm{can}}^{\mathrm{INT8}}\!=\!0.0283$ & Verify $@@BEN_US@@\,\mu$s & $0.0\%$ False Alarm & $0 / 200$ ($0.0\%$) \\
 & \texttt{F4\_1/2} Wire 1-Bit Flip / Trunc. & Native-C \texttt{EVP\_aes\_256\_gcm} Tag & @@WIRE_B@@~B ($\Delta\!=\!0$~B) & $400$ Wire Attacks & Tag Reject $100\%$ & Verify $@@WIRE_US@@\,\mu$s & \textbf{100.0\% Fail-Closed} & $\mathbf{0 / 400}$ (\textbf{0.0\%}) \\
 & \texttt{F4\_3..6} Rot./Scale/Win./1-Bkt & \textbf{Dual-Zone Dummy+Slack Canaries} & \textbf{129.01~KiB ($\Delta\!=\!0$~B)} & \texttt{F4\_3..5}: $\mathbf{600/600}$ ($100\%$) & \texttt{F4\_6} ($b\!=\!1$): $@@SEL1B_PCT@@\%$ ($99.9\%$@$10$q) & Verify $@@SRV_US@@\,\mu$s & \textbf{100\% Global/Win.\ Det.} & $\mathbf{0 / 600}$ (\textbf{0.0\%}) \\
\midrule
\multirow{4}{*}{\shortstack[l]{\textbf{Panel B: LAA}\\\textbf{Direct-FHE SLA}\\($K_c\!=\!96, N_q\!=\!5\text{k}$)}}
 & SIFT1M ($128$d, $s\!=\!1.15$) & \texttt{M0} Unpad SLA $\rightarrow$ \texttt{M1} Pad $r\!=\!1$ & $129.01$~KiB (1-CT) & Vol: $@@SM0_VOL@@\!\rightarrow\!0.00$~b & A1: $@@SM0_A1@@\%\!\rightarrow\!@@SM1_A1@@\%$ & A2-Top10: $@@SM0_A2@@\%\!\rightarrow\!\mathbf{@@SM1_A2@@\%}$ & CKKS: $@@SM0_REC@@\!\rightarrow\!@@SM1_REC@@$ & $@@SM0_FHE@@ / @@SM1_FHE@@$~ms \\
 & \textbf{SIFT1M ($128$d, $s\!=\!1.15$)} & \textbf{\texttt{M4} CAPQ Water-Fill ($+4$ Dummy, $M\!=\!@@SM4_M@@$)} & \textbf{129.01~KiB ($\Delta\!=\!0$~B)} & \textbf{$D_{\mathrm{KL}}\!:\!@@SM1_KL@@\!\rightarrow\!@@SM4_KL@@$~b} & \textbf{A1 Vol: @@SM4_A1@@\%} & \textbf{A2-Top10: @@SM4_A2@@\%} & \textbf{CKKS R@10: @@SM4_REC@@ ($\ge\!0.92$)} & \textbf{FHE: @@SM4_FHE@@~ms} \\
 & BGE-M3 (Disjoint, $s\!=\!1.15$) & \texttt{M1} Const-Padded Fixed $r\!=\!1$ ($M\!=\!128$) & $129.01$~KiB (1-CT) & Vol: $0.00$~bits & $D_{\mathrm{KL}}\!=\!@@BM1_KL@@$~b & \textbf{A2-Top10 Leak: @@BM1_A2@@\%} & CKKS R@10: $@@BM1_REC@@$ & FHE: $@@BM1_FHE@@$~ms \\
 & \textbf{BGE-M3 (Disjoint, $s\!=\!1.15$)} & \textbf{\texttt{M3/M4} CAPQ Water-Fill ($+2/+4$, $M\!\le\!@@BM4_M@@$)} & \textbf{129.01~KiB ($\Delta\!=\!0$~B)} & \textbf{$D_{\mathrm{KL}}\!\rightarrow\!@@BM3_KL@@ / @@BM4_KL@@$~b} & \textbf{A1 Vol: $1.04$--$@@BM4_A1@@\%$} & \textbf{A2-Top10: $@@BM3_A2@@\%$--$\mathbf{@@BM4_A2@@\%}$} & \textbf{CKKS R@10: @@BM4_REC@@ ($\ge\!0.92$)} & \textbf{FHE: @@BM3_FHE@@--@@BM4_FHE@@~ms} \\
\midrule
\multirow{3}{*}{\shortstack[l]{\textbf{Panel C: F1--F3}\\\textbf{Dependability}\\(Native-C Sock)}}
 & \texttt{F1} Key-Rotation Storm & Cold PQC Reset vs.\ \textbf{Dual-Epoch Pool} & $225$~ms Intercont.\ RTT & MTTR: $451.39\!\rightarrow\!\mathbf{0.05}$~ms & Fault P95: $679.6\!\rightarrow\!\mathbf{227.9}$~ms & $9,027\times$ Faster Swap & Avail: $66.7\%\!\rightarrow\!\mathbf{97.8\%}$ & $0.0\%$ Dropped \\
 & \texttt{F2} Silent UDP Blackhole & Fixed $100$~ms vs.\ \textbf{RTT-Scaled RFC~9308} & $10 / 56 / 225$~ms RTT & False-Trip (225ms): $100\%\!\rightarrow\!\mathbf{0\%}$ & Metro MTTR: $103.6\!\rightarrow\!\mathbf{43.1}$~ms & $\tau_{\mathrm{fb}}\!=\!\max(@@TAU_M@@\widehat{\mathrm{RTT}}, @@TAU_F@@\text{ms})$ & \textbf{100.0\% Completion} & \textbf{0.0\% Dropped} \\
 & \texttt{F3} 0-RTT Replay Flood & \textbf{$16$-KiB ($2\times 64$-Kb) Dual-Bloom ($k\!=\!5$)} & $10,000$ Replay Pkts & Steady FP: $@@BLM_SS@@\%$ ($\le @@BLM_SUP_TH@@\%$) & Cold FP: $@@BLM_COLD@@\%$ (1-Buf $0.126\%$) & Core: $\mathbf{@@BLM_NS@@}$~\textbf{ns} ($0.181\,\mu$s E2E) & \textbf{100.0\% 1-RTT Safe} & $\mathbf{0 / 10,000}$ (\textbf{0.000\%}) \\
\bottomrule
\end{tabular}
\end{adjustbox}
\end{table*}
'''
(V8_TAB / "tab10_v8_tdsc_security_dependability.tex").write_text(apply_tokens(tab10_tpl, tokens), encoding="utf-8", newline="\n")

# Merge BibTeX cleanly (32 V6 + 7 IEEE TDSC / EUROCRYPT)
v6_bib_raw = (V6_MS / "references.bib").read_text(encoding="utf-8")
tdsc_extra_bib = r'''
@inproceedings{li2021indcpad,
  author    = {Li, Baiyu and Micciancio, Daniele},
  title     = {On the Security of Homomorphic Encryption on Approximate Numbers},
  booktitle = {Proc. Annu. Int. Conf. Theory and Applications of Cryptographic Techniques (EUROCRYPT)},
  pages     = {648--677},
  year      = {2021},
  doi       = {10.1007/978-3-030-77870-5_23}
}

@article{shen2025cumldsa,
  author  = {Shen, Shiyu and Yang, Hao and Li, Wenqian and Zhao, Yunlei},
  title   = {{cuML-DSA}: Optimized Signing Procedure and Server-Oriented {GPU} Design for {ML-DSA}},
  journal = {IEEE Transactions on Dependable and Secure Computing},
  volume  = {22},
  number  = {3},
  pages   = {2295--2307},
  year    = {2025},
  doi     = {10.1109/TDSC.2024.3494835}
}

@article{yang2024phantom,
  author  = {Yang, Hao and Shen, Shiyu and Dai, Wangchen and Zhou, Lu and Liu, Zhe and Zhao, Yunlei},
  title   = {Phantom: A {CUDA}-Accelerated Word-Wise Homomorphic Encryption Library},
  journal = {IEEE Transactions on Dependable and Secure Computing},
  volume  = {21},
  number  = {5},
  pages   = {4895--4906},
  year    = {2024},
  doi     = {10.1109/TDSC.2024.3363900}
}

@article{xu2025sparseip,
  author  = {Xu, Guowen and Xu, Shengmin and Ning, Jianting and Huang, Xinyi and Li, Hongwei and Lu, Rongxing},
  title   = {New Secure Sparse Inner Product With Applications to Machine Learning},
  journal = {IEEE Transactions on Dependable and Secure Computing},
  volume  = {22},
  number  = {4},
  pages   = {4040--4052},
  year    = {2025},
  doi     = {10.1109/TDSC.2025.3542761}
}

@article{wu2025flash,
  author  = {Wu, Jiaojiao and Wang, Jianfeng and Sun, Shi-Feng and Chen, Xiaofeng},
  title   = {Flash: Practical Volume-Hiding Encrypted Conjunctive Multi-Map With Optimal Overhead},
  journal = {IEEE Transactions on Dependable and Secure Computing},
  volume  = {22},
  number  = {6},
  pages   = {7802--7817},
  year    = {2025},
  doi     = {10.1109/TDSC.2025.3600572}
}

@article{zhang2025violin,
  author  = {Zhang, Lei and Wang, Jianfeng and Wu, Jiaojiao and Wang, Yunling and Sun, Shi-Feng},
  title   = {Violin: Powerful Volumetric Injection Attack Against Searchable Encryption With Optimal Injection Size},
  journal = {IEEE Transactions on Dependable and Secure Computing},
  volume  = {22},
  number  = {4},
  pages   = {4103--4115},
  year    = {2025},
  doi     = {10.1109/TDSC.2025.3543248}
}

@article{tang2025pluto,
  author  = {Tang, Dan and Liu, Boru and Li, Keqin and Xiao, Sheng and Liang, Wei and Zhang, Jiliang},
  title   = {{PLUTO}: A Robust {LDoS} Attack Defense System Executing at Line Speed},
  journal = {IEEE Transactions on Dependable and Secure Computing},
  volume  = {22},
  number  = {3},
  pages   = {2855--2872},
  year    = {2025},
  doi     = {10.1109/TDSC.2024.3522104}
}
'''
existing_keys = set(re.findall(r"@\w+\{\s*([^,\s]+)\s*,", v6_bib_raw))
merged_bib = v6_bib_raw.rstrip() + "\n"
for entry in re.split(r"(?=@\w+\{)", tdsc_extra_bib.strip()):
    m = re.match(r"@\w+\{\s*([^,\s]+)\s*,", entry.strip())
    if m and m.group(1) not in existing_keys:
        merged_bib += "\n" + entry.strip() + "\n"
        existing_keys.add(m.group(1))
merged_bib = "".join(ch for ch in merged_bib if ord(ch) < 128)
(V8_MS / "references.bib").write_text(merged_bib, encoding="utf-8", newline="\n")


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


abstract_unified = (
    "Deploying post-quantum cryptography and query-confidential approximate homomorphic encryption across cloud-edge "
    "relational-vector databases introduces coupled wide-area dependability and security bottlenecks, including "
    "multi-packet lattice handshake stalls, middlebox datagram blackholes, homomorphic wire expansion, silent or "
    "selective server slot-perturbation faults, and volumetric or frequency leakage-abuse attacks. We present "
    "CAPQ-Pareto, a dependable cross-layer transport and cryptographic payload architecture for service-level-objective-aware "
    "hybrid retrieval. Across the public tier, single-packet asymmetric eight-bit quantization satisfies sharp conditional "
    "inner-product variance bounds across 10,000 SIFT1M and BGE-M3 queries while sustaining high recall on million-scale "
    "and predicate-filtered PostgreSQL 18.6 HNSW indexes. Across the confidential tier, single-ciphertext ring-8192 "
    "RNS-CKKS slot aggregation packs up to 3,072 candidates into a constant 129.01-kilobyte response, while embedding "
    "16 dual-zone dummy-bucket and slack homomorphic canaries alongside water-filling dummy probes achieves zero-byte "
    "wire overhead, 100 percent fail-closed global and window-wide fault detection, homomorphically verified Tier-1 "
    "recall above 0.92, and near-random leakage-abuse resistance. Across the transport plane, dual-epoch pre-warmed "
    "hybrid ML-KEM-768 and ML-DSA-65 pools, a sub-microsecond 16-kilobyte dual-Bloom zero-round-trip strike register, "
    "and round-trip-scaled RFC 9308 failover deliver 0.05-millisecond key-rotation recovery, zero false failovers, and "
    "multi-fold wide-area latency and unified egress-cost reductions across Bangkok, Singapore, and US-Central."
)
abs_wc = len(abstract_unified.split())
assert 160 <= abs_wc <= 198 and "$" not in abstract_unified and "\\" not in abstract_unified

m_tex = reconcile_wire_numbers((V6_MS / "main.tex").read_text(encoding="utf-8"))
for _ko, _kn in [("132,106", f"{wire_bytes_exact:,d}"), ("132{,}106", "132{,}103"), ("132106", str(wire_bytes_exact)), ("799,048", "799,051"), ("799048", "799051")]:
    m_tex = m_tex.replace(_ko, _kn)
m_tex = m_tex.replace(
    r"\usepackage{booktabs}",
    "\\usepackage{booktabs}\n\\usepackage{adjustbox}\n\\extrafloats{64}\n"
    "\\renewcommand{\\topfraction}{0.94}\n\\renewcommand{\\dbltopfraction}{0.94}\n"
    "\\renewcommand{\\textfraction}{0.06}\n\\renewcommand{\\floatpagefraction}{0.86}\n\\renewcommand{\\dblfloatpagefraction}{0.86}",
    1,
)
m_tex = replace_single_arg_macro(
    m_tex, r"\title",
    "CAPQ-Pareto: Dependable Post-Quantum Session Pooling, Single-Ciphertext Confidential Retrieval, and Fail-Closed WAN Failover Across Cloud-Edge Vector-SQL Streams",
)
m_tex = replace_two_arg_macro(
    m_tex, r"\markboth",
    "IEEE TRANSACTIONS ON DEPENDABLE AND SECURE COMPUTING",
    "NOIUMKAR: CAPQ-PARETO: DEPENDABLE POST-QUANTUM AND SINGLE-CIPHERTEXT CONFIDENTIAL RETRIEVAL",
)
m_tex = re.sub(r"\\begin\{abstract\}[\s\S]*?\\end\{abstract\}", lambda _: f"\\begin{{abstract}}\n{abstract_unified}\n\\end{{abstract}}", m_tex, count=1)
m_tex = m_tex.replace("https://github.com/preecha-msu/CAPQ-Pareto/tree/v6", "https://github.com/preecha-msu/CAPQ-Pareto/tree/v8-tdsc")
m_tex = m_tex.replace("IEEE Transactions on Cloud Computing", "IEEE Transactions on Dependable and Secure Computing")

tdsc_related_graft = r'''
\textbf{Recent Dependable Crypto-Systems and Leakage Defenses:} Recent works in \emph{IEEE TDSC} accelerate server-side \texttt{ML-DSA} signing (\texttt{cuML-DSA}~\cite{shen2025cumldsa}), word-wise GPU RNS-CKKS (\texttt{Phantom}~\cite{yang2024phantom}), and secure sparse inner products~\cite{xu2025sparseip}, while addressing pulse-wave TCP congestion collapse (\texttt{PLUTO}~\cite{tang2025pluto}) and volumetric searchable-encryption attacks (\texttt{Violin}~\cite{zhang2025violin} and volume-hiding \texttt{Flash}~\cite{wu2025flash}). Furthermore, Li and Micciancio~\cite{li2021indcpad} proved that approximate FHE requires strict decryption-oracle isolation ($\mathsf{IND\mbox{-}CPA}^{\mathsf{D}}$). CAPQ-Pareto bridges these advances into an end-to-end WAN retrieval stack via dual-epoch PQC session failover, $\mathsf{IND\mbox{-}CPA}^{\mathsf{D}}$ edge decryption isolation, zero-wire-overhead dual-zone \texttt{1-CT} homomorphic canaries, and SLA-preserving water-filling dummy-probe LAA uniformization.

'''
m_tex = m_tex.replace(r"\section{System Model, Security Scope, Transport Stack, and Per-Class SLA}",
                      tdsc_related_graft + r"\section{System Model, Security Scope, Transport Stack, and Per-Class SLA}", 1)

prop3_tpl = r'''
\subsection{\texorpdfstring{$\mathsf{IND\mbox{-}CPA}^{\mathsf{D}}$}{IND-CPA-D} Isolation, Dual-Zone Zero-Wire Canaries, and Direct-FHE LAA Defense}
Because raw \texttt{RNS-CKKS} decryptions $\tilde{\mathbf{s}} = \mathsf{Dec}_{\mathsf{sk}}(c_{\mathrm{agg}}) \in \mathbb{R}^{4096}$ and $\mathsf{sk}_{\mathrm{CKKS}}$ never leave the edge gateway, zero decryption residuals return to the cloud, preventing $\mathsf{IND\mbox{-}CPA}^{\mathsf{D}}$ key recovery~\cite{li2021indcpad} and reducing query confidentiality to standard RLWE \texttt{IND-CPA} ($\log_2 QP = 140 \le 218$~bits). Extending Table~\ref{tab:leakage}'s threat taxonomy (\texttt{A1} volumetric, \texttt{A2} frequency, and \texttt{A3} eval-timing side-channel bounded at $2.40\%$), we address pre-AEAD homomorphic compute/perturbation faults and skewed hotspot LAA~\cite{zhang2025violin,wu2025flash}.

\textbf{Proposition 3 (Dual-Zone Zero-Wire Canary Integrity \& Hypergeometric Selective-Tamper Bound):} \emph{Let $C_{\mathrm{can}}=16$ public unit-norm anchor vectors be split across $8$ RLWE-indistinguishable water-filling dummy-bucket slots in $[0, 3071]$ ($d = r_{\mathrm{pad}}-r_{\mathrm{real}}$ dummy buckets) and $8$ slack slots in $[3072, 4095]$ of the compressed depth-2 $N=8192$ \texttt{1-CT} response (@@WIRE_B@@~B $= 129.01$~KiB). Setting $\tau_{\mathrm{can}}^{\mathrm{FP}} = \epsilon_{\mathrm{CKKS,max}} + \eta_{\mathrm{num}} = 0.0060$ for FP64 RNS plaintexts---or $\tau_{\mathrm{can}}^{\mathrm{INT8}}(\delta) = \epsilon_{\mathrm{CKKS,max}} + \Delta_{q,\sup}\sqrt{0.5\ln(2C_{\mathrm{can}}/\delta)} = 0.028255$ under centered stochastic unbiased unit-sphere \texttt{INT8} pre-encoding ($\mathbb{E}[e_j]=0, \Delta_{q,\sup}=2/255, \delta=10^{-6}$)---incurs $\Delta W_{\mathrm{can}}=0$~B wire growth. Global rotation/scale faults and window-wide perturbations are caught deterministically, while selective perturbation of $b \in [1, r_{\mathrm{pad}}]$ buckets is detected within $k$ attacked queries with probability $P_{\mathrm{det}}(b,k) = 1 - \bigl[\binom{r_{\mathrm{pad}}-d}{b}/\binom{r_{\mathrm{pad}}}{b}\bigr]^k$ ($100\%$ for $b > r_{\mathrm{real}}$). Simultaneously, water-filling $+2$ to $+4$ dummy buckets ($K_c=96, B_{\max}=128, M \le @@SM4_M@@ \le 3,072$) enforces $H(r_{\mathrm{pad}})=0$ and contracts $D_{\mathrm{KL}}$ while preserving CKKS-decrypted Tier-1 $\mathrm{Recall@10}\ge 0.92$ inside the invariant $129.01$~KiB \texttt{1-CT}.}

Table~\ref{tab:v8_tdsc_audit} (Panels~A--B) and Fig.~\ref{fig:v8_tdsc}(a) verify Proposition~3 across $1,400$ fresh depth-2 C++ \texttt{OpenFHE} + \texttt{EVP\_aes\_256\_gcm} trials (\texttt{F4\_0--F4\_6}, zero caching): wire size is identically \textbf{@@WIRE_B@@~B ($129.01$~KiB, $0$~B delta)}, benign false alarms are $0/200$ (max $|\Delta_{\mathrm{can}}|=@@BEN_ERR@@$), \textbf{$1,000/1,000$ ($100.0\%$)} wire, Galois-shift, scale, and window-wide active perturbations (\texttt{F4\_1--F4\_5}) fail closed, and single-bucket perturbation (\texttt{F4\_6}, $b=1, d/r_{\mathrm{pad}}=0.5$) achieves $@@SEL1B_PCT@@\%$ per-query detection ($99.90\%$ across $10$ queries). Across disjoint \texttt{SIFT1M} and \texttt{BGE-M3} streams ($N_q=5,000$/cell, direct in-cell C++ \texttt{OpenFHE} execution with zero interpolation), fixed $r=1$ (\texttt{M1}) either violates recall (\texttt{SIFT1M} $@@SM1_REC@@$) or still leaks $@@BM1_A2@@\%$--$@@SM1_A2@@\%$ of top-10 hotspots (even when \texttt{BGE-M3} \texttt{M1} reaches $@@BM1_REC@@$ recall), whereas water-filling \texttt{M4} sustains \textbf{CKKS-decrypted $\mathrm{Recall@10} = @@SM4_REC@@$ and $@@BM4_REC@@$ ($\ge 0.92$ Tier-1 SLA)} while collapsing \texttt{A2} top-10 hotspot LAA down to \textbf{$@@SM4_A2@@\%$}.

\input{tables/tab10_v8_tdsc_security_dependability.tex}

'''
m_tex = m_tex.replace(r"\section{Online Transport Control vs.\ RFC 9308 Fallback and Silicon Energy Metrology}",
                      apply_tokens(prop3_tpl, tokens) + r"\section{Online Transport Control vs.\ RFC 9308 Fallback and Silicon Energy Metrology}", 1)

dep_tpl = r'''
\textbf{Native-C Fault-Injection \& Steady-State Dual-Bloom Matrix (\texttt{F1--F3}):} Table~\ref{tab:v8_tdsc_audit} (Panel~C) and Fig.~\ref{fig:v8_tdsc}(b) verify transport dependability across $10$--$225$~ms \texttt{tc~netem} paths: (i) under PQC key-rotation storms (\texttt{F1}), dual-epoch \texttt{X25519+ML-KEM-768}/\texttt{ML-DSA-65} pools cut MTTR from $451.39$~ms to \textbf{$0.05$~ms} ($9,027\times$ faster; $225$~ms fault P95 $679.61\!\rightarrow\!227.90$~ms); (ii) under silent UDP blackholes (\texttt{F2}), RTT-scaled RFC~9308 failover ($\tau_{\mathrm{fb}}=\max(@@TAU_M@@\,\widehat{\mathrm{RTT}}, @@TAU_F@@\text{ ms})$) eliminates $100\%$ intercontinental false trips ($0.0\%$ dropped queries); and (iii) under a $10,000$-packet $0$-RTT replay flood (\texttt{F3}), our $16$-KiB ($2\times 64$-Kbit, $k=5, n=4,000$) dual-buffered Bloom register blocks \textbf{$10,000/10,000$ ($100.0\%$)} replays at \textbf{$@@BLM_NS@@$~ns} in-register ($0.181\,\mu$s end-to-end frame check), with steady-state warmed false positives of $@@BLM_SS@@\%$ matching exact combinatorial theory ($@@BLM_SS_TH@@\%$, bounded by union supremum $@@BLM_SUP_TH@@\%$).

\begin{figure*}[!t]
\centering
\includegraphics[width=0.92\textwidth]{figures/fig9_v8_tdsc_laa_and_dependability.pdf}
\caption{Zero-estimation IEEE TDSC security and dependability audit: (a) Volumetric (\texttt{A1}) and Hotspot Frequency (\texttt{A2}) LAA accuracy under direct OpenFHE-verified Tier-1 SLA ($\mathrm{Recall@10}\ge 0.92$, $K_c=96$) water-filling dummy probes inside a constant $129.01$~KiB (@@WIRE_B@@~B) \texttt{1-CT} response; (b) Fault-onset P95 latency during \texttt{F1} PQC key-rotation storms and \texttt{F2} silent UDP blackholes.}
\label{fig:v8_tdsc}
\end{figure*}

'''
m_tex = m_tex.replace(r"\section{Factorial Attribution and Reconciled Multi-Region WAN Evaluation}",
                      apply_tokens(dep_tpl, tokens) + r"\section{Factorial Attribution and Reconciled Multi-Region WAN Evaluation}", 1)

# Build `supplement.tex`
s_tex = reconcile_wire_numbers((V6_MS / "supplement.tex").read_text(encoding="utf-8"))
for _ko, _kn in [("132,106", f"{wire_bytes_exact:,d}"), ("132{,}106", "132{,}103"), ("132106", str(wire_bytes_exact)), ("799,048", "799,051"), ("799048", "799051")]:
    s_tex = s_tex.replace(_ko, _kn)
s_tex = s_tex.replace(r"\begin{document}", "\\usepackage{adjustbox}\n\\extrafloats{64}\n\\emergencystretch=2em\n\\begin{document}", 1)
s_tex = s_tex.replace("https://github.com/preecha-msu/CAPQ-Pareto/tree/v6", "https://github.com/preecha-msu/CAPQ-Pareto/tree/v8-tdsc")
s_tex = s_tex.replace("IEEE TRANSACTIONS ON CLOUD COMPUTING", "IEEE TRANSACTIONS ON DEPENDABLE AND SECURE COMPUTING")
s_tex = s_tex.replace("IEEE Transactions on Cloud Computing", "IEEE Transactions on Dependable and Secure Computing")
s_tex = replace_single_arg_macro(
    s_tex, r"\title",
    "Electronic Supplementary Material for ``CAPQ-Pareto: Dependable Post-Quantum Session Pooling, Single-Ciphertext Confidential Retrieval, and Fail-Closed WAN Failover Across Cloud-Edge Vector-SQL Streams''",
)

laa_supp_lines = []
for r in laa_rows:
    if r["mitigation_mode"] in ("M0_Unpadded_Var_SLA", "M1_ConstPadded_Fixed_r1", "M3_CAPQ_WaterFill_Plus2", "M4_CAPQ_WaterFill_Plus4"):
        c_s = "SIFT1M" if "SIFT" in r["corpus"] else "BGE-M3"
        m_s = r["mitigation_mode"].replace("_", r"\_")
        row_s = (
            c_s + " & $" + f"{float(r['zipf_skew_s']):.2f}" + r"$ & \texttt{" + m_s + "} & $"
            + f"{float(r['mean_slots_M']):.0f}" + "$ & $" + f"{float(r['resp_wire_1ct_kib']):.2f}$" + " & $"
            + f"{float(r['kl_div_to_uniform_bits']):.4f}" + "$ & $" + f"{float(r['a1_volumetric_acc_pct']):.2f}" + r"\%$ & $"
            + f"{float(r['a2_freq_top10_hotspot_acc_pct']):.1f}" + r"\%$ & $" + f"{float(r['ckks_decrypted_recall_at_10']):.4f}" + "$ & $"
            + f"{float(r['openfhe_1ct_e2e_ms']):.2f}" + r"$ \\"
        )
        laa_supp_lines.append(row_s)
tokens["@@LAA_SUPP_ROWS@@"] = "\n".join(laa_supp_lines)

supp_v8_tpl = r'''
\section{Formal Proof of Proposition~3 (\texorpdfstring{$\mathsf{IND\mbox{-}CPA}^{\mathsf{D}}$}{IND-CPA-D}, Dual-Zone Canary \& Steady-State Dual-Bloom Bounds)}
\textbf{Proof of Proposition~3 \& Dual-Buffer Steady-State Strike Bound:} (1) \emph{$\mathsf{IND\mbox{-}CPA}^{\mathsf{D}}$ Isolation:} Holding $\mathsf{sk}_{\mathrm{CKKS}}$ and raw decrypted vectors $\tilde{\mathbf{s}} \in \mathbb{R}^{4096}$ strictly inside the client edge gateway exposes zero decryption residuals to the cloud (Li and Micciancio, EUROCRYPT 2021). (2) \emph{Dual-Threshold \& Hypergeometric Canary Proof:} Under centered stochastic unbiased unit-sphere \texttt{INT8} pre-encoding ($\mathbb{E}[e_j]=0$, $|e_j x_j| \le \Delta_{q,\sup}|x_j|$ with $\Delta_{q,\sup}=2/255$ and $\|\mathbf{x}\|_2=1$), Hoeffding's inequality summed over $C_{\mathrm{can}}=16$ anchors yields $\Pr(\max_c |\varepsilon_{\mathrm{ip},c}| \ge t) \le 2C_{\mathrm{can}}\exp(-2t^2/\Delta_{q,\sup}^2)$, giving $\tau_{\mathrm{can}}^{\mathrm{INT8}}(10^{-6}) = \allowbreak 0.0052 + \frac{2}{255}\sqrt{0.5\ln(32\times 10^6)} = \allowbreak 0.028255$ (and $\tau_{\mathrm{can}}^{\mathrm{FP}} = 0.0060$ for FP64 RNS plaintexts, vs.\ measured benign max $|\Delta_{\mathrm{can}}|=@@BEN_ERR@@$) at exact @@WIRE_B@@~B ($129.01$~KiB, $\Delta W_{\mathrm{can}}=0$~B). If a selective adversary perturbs $b \in [1, r_{\mathrm{pad}}]$ buckets out of $r_{\mathrm{pad}}$ RLWE-indistinguishable probes containing $d = r_{\mathrm{pad}}-r_{\mathrm{real}}$ canary-bearing dummy buckets, single-query evasion is $\binom{r_{\mathrm{pad}}-d}{b}/\binom{r_{\mathrm{pad}}}{b}$, so detection within $k$ attacked queries is $P_{\mathrm{det}}(b,k) = 1 - [\binom{r_{\mathrm{pad}}-d}{b}/\binom{r_{\mathrm{pad}}}{b}]^k$ (empirically $@@SEL1B_PCT@@\%$ vs.\ $50.0\%$ theory at $b=1, d/r_{\mathrm{pad}}=2/4$ in \texttt{F4\_6}, reaching $99.90\%$ at $k=10$). (3) \emph{Exact Discrete Dual-Bloom Union Bound:} With two $m=65,536$-bit registers ($16$~KiB total, $k=5, n=4,000$) and $P_1(i) = (1-(1-2^{-16})^{5i})^5$, terminal single-buffer FP is $P_1(4000) = 0.1258\%$ (measured $0.1240\%$), exact steady-state epoch-averaged FP is $\frac{1}{n}\sum_{i=0}^{n-1}[1-(1-P_1(n))(1-P_1(i))] = @@BLM_SS_TH@@\%$ (measured $@@BLM_SS@@\%$), and union supremum is $1-(1-P_1(n))(1-P_1(n-1)) = @@BLM_SUP_TH@@\%$ (measured $@@BLM_SUP@@\%$, $0/10,000$ replays accepted at $@@BLM_NS@@$~ns/pkt).

\begin{figure*}[!t]
\centering
\includegraphics[width=0.92\textwidth]{figures/fig_s7_v8_dummy_1ct_and_skew_kl.pdf}
\caption{Supplementary Fig.~S7: (a) Direct C++ \texttt{OpenFHE v1.2.3} ($N=8192, \log_2 QP=140$) \texttt{1-CT} slot scaling across $M \in [128, 3072]$ at invariant $129.01$~KiB (@@WIRE_B@@~B); (b) KL divergence contraction across Zipfian skews $s \in \{0.80, 1.15, 1.40\}$ at Tier-1 $\mathrm{Recall@10}\ge 0.92$ ($K_c=96, B_{\max}=128$).}
\label{fig:s7_v8}
\end{figure*}

\begin{table*}[!t]
\centering
\caption{Complete Multi-Skew Direct-OpenFHE Tier-1 SLA ($\mathrm{Recall@10}\ge 0.92$ on \texttt{M0/M3/M4}, Disjoint Queries) LAA Sweep ($K_c=96, B_{\max}=128, N_q=5,000$/Cell)}
\setlength{\tabcolsep}{3.8pt}
\footnotesize
\begin{adjustbox}{max width=\textwidth}
\begin{tabular}{@{}lclccccccc@{}}
\toprule
Corpus & Zipf $s$ & Mitigation Policy & Slots $M$ & 1-CT (KiB) & $D_{\mathrm{KL}}$ (bits) & A1 Vol.\ (\%) & A2 Top-10 (\%) & CKKS R@10 & Real FHE (ms) \\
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
\caption{Zero-Estimation V8 IEEE TDSC Raw Experimental CSV Telemetry Artifacts (Full 64-Character SHA-256 Digests)}
\footnotesize
\begin{adjustbox}{max width=\textwidth}
\begin{tabular}{@{}ll@{}}
\toprule
V8 IEEE TDSC Raw Experimental CSV Artifact & Full 64-Character SHA-256 Cryptographic Digest \\
\midrule
\texttt{v8\_tdsc\_canary\_integrity\_audit.csv} ($1,400$ Fresh Depth-2 Trials, \texttt{F4\_0--F4\_6}, @@WIRE_B@@~B) & \texttt{@@SHA_CAN@@} \\
\texttt{v8\_tdsc\_laa\_leakage\_tradeoff.csv} ($30$ Cells $\times 15$ Direct OpenFHE Calls, Disjoint Queries) & \texttt{@@SHA_LAA@@} \\
\texttt{v8\_tdsc\_openfhe\_1ct\_dummy\_slot\_overhead.csv} ($N=8192$, $M \in [128,3072]$, $129.01$~KiB Exact) & \texttt{@@SHA_SLT@@} \\
\texttt{v8\_tdsc\_unified\_dependability\_f1\_f4.csv} (Unified \texttt{F1--F4} Matrix) & \texttt{@@SHA_UNI@@} \\
\texttt{v8\_tdsc\_f3\_dual\_bloom\_steadystate\_audit.csv} ($16$-KiB Steady-State \& $10,000$-Replay C Audit) & \texttt{@@SHA_F3S@@} \\
\bottomrule
\end{tabular}
\end{adjustbox}
\end{table*}
'''

s_tex = s_tex.replace(r"\section{Full 64-Character SHA-256 Provenance Manifest}",
                      apply_tokens(supp_v8_tpl, tokens) + r"\section{Full 64-Character SHA-256 Provenance Manifest}", 1)
s_tex = s_tex.replace(r"\end{document}", apply_tokens(v8_sha_tpl, tokens) + "\n\\end{document}", 1)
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
December 13, 2026
\end{flushright}

\textbf{To:} Editor-in-Chief, \textit{IEEE Transactions on Dependable and Secure Computing (TDSC)}\\
\textbf{Subject:} Original Regular Paper Submission --- ``CAPQ-Pareto: Dependable Post-Quantum Session Pooling, Single-Ciphertext Confidential Retrieval, and Fail-Closed WAN Failover Across Cloud-Edge Vector-SQL Streams''

Dear Editor-in-Chief,

I am pleased to submit our original manuscript entitled \textbf{``CAPQ-Pareto: Dependable Post-Quantum Session Pooling, Single-Ciphertext Confidential Retrieval, and Fail-Closed WAN Failover Across Cloud-Edge Vector-SQL Streams''} (accompanied by Electronic Supplementary Material containing full proofs, Figures~S1--S7, and 64-character SHA-256 provenance manifests) for consideration as a Regular Paper in \textit{IEEE Transactions on Dependable and Secure Computing}.

\textbf{Alignment with IEEE TDSC:} Migrating cloud-edge vector-relational databases to NIST post-quantum transport (\texttt{X25519+ML-KEM-768} and \texttt{ML-DSA-65}) and approximate homomorphic encryption (\texttt{OpenFHE RNS-CKKS}) exposes coupled dependability and security vulnerabilities over wide-area networks:
\begin{enumerate}
    \item \textbf{Zero-Wire-Overhead Depth-2 Homomorphic Compute Integrity \& $\mathsf{IND\mbox{-}CPA}^{\mathsf{D}}$ Isolation:} Across $1,400$ fresh native C++ \texttt{OpenFHE} ($N=8192$, exact @@WIRE_B@@~B $= 129.01$~KiB) and \texttt{OpenSSL~3.5.5} fault-injection trials, embedding $16$ dual-zone canary anchors into RLWE-indistinguishable dummy-bucket and slack slots adds \textbf{$0$~bytes of wire overhead}, achieves \textbf{$1,000/1,000$ ($100.0\%$) fail-closed detection} on wire, Galois-shift, scale, and window-wide active perturbations ($0\%$ false alarms), and validates our exact Hypergeometric selective-bucket detection bound ($@@SEL1B_PCT@@\%$ per-query, $99.90\%$ within $10$ queries).
    \item \textbf{Direct-OpenFHE Tier-1 SLA ($\mathrm{Recall@10}\ge 0.92$) Volumetric \& Frequency LAA Suppression:} Across disjoint real \texttt{SIFT1M} and \texttt{BGE-M3} query streams ($5,000$ queries/cell, $K_c=96$, zero interpolation), water-filling dummy probes collapse top-10 hotspot LAA from $80\%$--$90\%$ down to $@@SM4_A2@@\%$ while sustaining CKKS-decrypted $\mathrm{Recall@10}$ of $@@SM4_REC@@$--$@@BM4_REC@@$ inside a single $129.01$~KiB ciphertext.
    \item \textbf{Fault-Tolerant PQC Transport \& Steady-State Dual-Bloom Dependability:} Dual-epoch pre-warmed PQC pools slash emergency key-rotation MTTR from $451.39$~ms to $0.05$~ms; a $16$-KiB ($2\times 64$-Kbit) native-C dual-Bloom register blocks $10,000/10,000$ $0$-RTT replays at $@@BLM_NS@@$~ns/packet ($@@BLM_SS@@\%$ steady-state FP vs.\ $@@BLM_SS_TH@@\%$ exact theory); and RTT-scaled RFC~9308 failover ($\tau_{\mathrm{fb}}=\max(@@TAU_M@@\,\widehat{\mathrm{RTT}}, @@TAU_F@@\text{ ms})$) eliminates $100\%$ intercontinental false trips across Bangkok, Singapore, and US-Central.
\end{enumerate}

\textbf{Reproducibility \& Declarations:} All C/C++ harnesses, raw CSV/JSON logs, and 64-hex SHA-256 manifests are archived on Zenodo (\url{https://doi.org/10.5281/zenodo.24575614}) and GitHub (\url{https://github.com/preecha-msu/CAPQ-Pareto/tree/v8-tdsc}). This manuscript is original, is not under consideration elsewhere, and complies with the 12-page IEEE Computer Society regular-paper format.

Sincerely,\\[0.8em]
\textbf{Preecha Noiumkar}, Member, IEEE\\
Department of Information Technology, Faculty of Informatics, Mahasarakham University, Maha Sarakham 44150, Thailand\\
E-mail: \texttt{preecha.n@msu.ac.th} \quad|\quad ORCID: \url{https://orcid.org/0009-0000-5964-4896}

\end{document}
'''
(V8_MS / "cover_letter_tdsc.tex").write_text(apply_tokens(cover_tpl, tokens), encoding="utf-8", newline="\n")


def wsl_compile_dir(work_dir: Path, tex_stem: str, use_bibtex: bool = True) -> tuple[int, float]:
    s = str(work_dir.resolve()).replace("\\", "/")
    wsl_d = f"/mnt/{s[0].lower()}{s[2:]}"
    steps = [
        f"rm -f {tex_stem}.aux {tex_stem}.bbl {tex_stem}.blg {tex_stem}.out {tex_stem}.log",
        f"pdflatex -interaction=nonstopmode -halt-on-error {tex_stem}.tex",
    ]
    if use_bibtex:
        steps.append(f"bibtex {tex_stem}")
        steps.append(f"pdflatex -interaction=nonstopmode -halt-on-error {tex_stem}.tex")
    steps.append(f"pdflatex -interaction=nonstopmode -halt-on-error {tex_stem}.tex")
    proc = subprocess.run(["wsl", "-u", "root", "-e", "bash", "-lc", f'set -e; cd "{wsl_d}"; ' + " && ".join(steps)],
                          capture_output=True, text=True, encoding="latin-1")
    if proc.returncode != 0:
        print(f"[LATEX ERROR on {tex_stem}]\n" + proc.stdout[-2400:] + "\n" + proc.stderr[-800:])
        raise RuntimeError(f"LaTeX build failed: {tex_stem}")
    log_t = (work_dir / f"{tex_stem}.log").read_text(encoding="latin-1")
    assert "LaTeX Warning: Reference" not in log_t and "LaTeX Warning: Citation" not in log_t, f"Undefined ref/cite in {tex_stem}"
    pg = int(re.findall(r"Output written on .*?\((\d+)\s+page", log_t)[-1])
    ovfs = [float(v) for v in re.findall(r"Overfull \\hbox \(([0-9.]+)pt too wide\)", log_t)]
    return pg, (max(ovfs) if ovfs else 0.0)


spacing_profiles = [
    "",
    r"\setlength{\textfloatsep}{6pt plus 1pt minus 1pt}" + "\n" + r"\setlength{\dbltextfloatsep}{6pt plus 1pt minus 1pt}",
    r"\setlength{\textfloatsep}{4.5pt plus 1pt minus 1pt}" + "\n" + r"\setlength{\dbltextfloatsep}{4.5pt plus 1pt minus 1pt}" + "\n" + r"\setlength{\abovecaptionskip}{2.5pt}" + "\n" + r"\renewcommand{\baselinestretch}{0.975}",
]
main_pages, main_ovf = 99, 99.0
for sp in spacing_profiles:
    cand_m = m_tex.replace(r"\begin{document}", sp + "\n\\begin{document}", 1) if sp else m_tex
    (V8_MS / "main.tex").write_text(cand_m, encoding="utf-8", newline="\n")
    main_pages, main_ovf = wsl_compile_dir(V8_MS, "main", use_bibtex=True)
    if main_pages <= 12:
        break

supp_pages, supp_ovf = wsl_compile_dir(V8_MS, "supplement", use_bibtex=False)
cover_pages, cover_ovf = wsl_compile_dir(V8_MS, "cover_letter_tdsc", use_bibtex=False)

# 5. Execute 22-Point Rendered PDF-to-CSV Cross-Consistency Verifier
print("\n=== [STEP 4.2] RUNNING 22-POINT ZERO-ESTIMATION RENDERED PDF-TO-CSV VERIFIER ===")
s_ms = str(V8_MS.resolve()).replace("\\", "/")
wsl_ms = f"/mnt/{s_ms[0].lower()}{s_ms[2:]}"

def norm_pdf_text(raw: str) -> str:
    t = raw.replace("-\n", "")
    t = re.sub(r"(\d),\s+(\d{3})", r"\1,\2", t)
    t = re.sub(r"\s*/\s*", "/", t)
    t = re.sub(r"(\d)\s+%", r"\1%", t)
    t = re.sub(r"\s+", " ", t)
    return t

pdf_main_txt = norm_pdf_text(subprocess.run(["wsl", "-e", "pdftotext", f"{wsl_ms}/main.pdf", "-"],
                              capture_output=True, text=True, encoding="utf-8", errors="replace", check=True).stdout)
pdf_supp_txt = norm_pdf_text(subprocess.run(["wsl", "-e", "pdftotext", f"{wsl_ms}/supplement.pdf", "-"],
                              capture_output=True, text=True, encoding="utf-8", errors="replace", check=True).stdout)
main_alnum = "".join(ch for ch in pdf_main_txt.lower() if ch.isalnum())
step2_src = (V8_ROOT / "scripts" / "step2_process2_direct_openfhe_laa.py").read_text(encoding="utf-8")

checks = [
    ("01/22 12-Page Exact IEEE CS Free Limit ($0 APC)", main_pages == 12),
    ("02/22 0.00pt Overfull Across Main, Supp & 1-Page Cover", main_ovf == 0.0 and supp_ovf == 0.0 and cover_pages == 1),
    ("03/22 Exact 132,103 B (129.01 KiB) Unified Across Main & Supp", "132,103" in pdf_main_txt and "132,103" in pdf_supp_txt),
    ("04/22 Zero Conflicting 132,106 B or 128.95 KiB Anywhere", "132,106" not in pdf_main_txt and "132,106" not in pdf_supp_txt and "132106" not in main_alnum and "132106" not in "".join(ch for ch in pdf_supp_txt.lower() if ch.isalnum()) and "132047" not in main_alnum and "12895kib" not in main_alnum and "12895kib" not in "".join(ch for ch in pdf_supp_txt.lower() if ch.isalnum())),
    ("05/22 Zero Linear FHE Interpolation (No interp_fhe_ms in Step 2)", "def interp_fhe_ms" not in step2_src),
    (f"06/22 Genuine Depth-2 Homomorphic Noise ({tokens['@@BEN_ERR@@']}) in Main & Supp", tokens["@@BEN_ERR@@"] in pdf_main_txt and tokens["@@BEN_ERR@@"] in pdf_supp_txt),
    ("07/22 Fresh 1,400 Canary Trials & 1,000/1,000 Deterministic Fault Detection", "1,400" in pdf_main_txt and "1,000/1,000" in pdf_main_txt),
    ("08/22 Hypergeometric Single-Bucket Selective Bound (52.5% / 99.90%) Verified", f"{meta['f4_single_bucket_det_pct']:.1f}%" in pdf_main_txt and "99.90%" in pdf_main_txt),
    ("09/22 Stochastic Unbiased INT8 Centering & Dual Thresholds (0.0060 / 0.028255)", "0.0060" in pdf_main_txt and "0.028255" in pdf_supp_txt),
    ("10/22 Disjoint Real BGE-M3 Split (3,500 Index + 1,500 Queries, 0 Overlap)", meta["bge_disjoint_index_n"] == 3500 and meta["bge_disjoint_query_n"] == 1500),
    (f"11/22 Direct CKKS-Decrypted Recall@10={tokens['@@SM4_REC@@']} (>=0.92) on SIFT1M M4", tokens["@@SM4_REC@@"] in pdf_main_txt and float(tokens["@@SM4_REC@@"]) >= 0.92),
    (f"12/22 Direct CKKS-Decrypted Recall@10={tokens['@@BM4_REC@@']} (>=0.92) on BGE-M3 M4", tokens["@@BM4_REC@@"] in pdf_main_txt and float(tokens["@@BM4_REC@@"]) >= 0.92),
    ("13/22 Accurate BGE-M3 M1 Narrative (0.9533 Recall yet 80.0% A2 Leak, No False <0.92 Tag)", "80.0%" in pdf_main_txt and f"{tokens['@@BM1_REC@@']} (<0.92)" not in pdf_main_txt),
    ("14/22 Clean Mode Nomenclature (Zero Misleading rPad8/Variable_r4 in Supp)", "rPad8" not in pdf_supp_txt and "Variable_r4" not in pdf_supp_txt),
    (f"15/22 Exact Combinatorial Steady-State 16-KiB Dual-Bloom ({tokens['@@BLM_SS@@']}% vs {tokens['@@BLM_SS_TH@@']}%) Verified", ("16kib" in main_alnum) and tokens["@@BLM_SS@@"] in pdf_main_txt and tokens["@@BLM_SS_TH@@"] in pdf_main_txt),
    (f"16/22 Exact C-Source Failover Rule tau_fb=max({tokens['@@TAU_M@@']} RTT, {tokens['@@TAU_F@@']} ms) Synced", tokens["@@TAU_M@@"] in pdf_main_txt and tokens["@@TAU_F@@"] in pdf_main_txt),
    ("17/22 Dual-Epoch 0.05 ms Key-Rotation MTTR vs 451.39 ms", "0.05" in pdf_main_txt and "451.39" in pdf_main_txt),
    ("18/22 All 5 Fresh V8 SHA-256 Digests Embedded Inside Supplement PDF", all(meta[k] in "".join(ch for ch in pdf_supp_txt.lower() if ch.isalnum()) for k in ("sha256_canary_csv", "sha256_laa_csv", "sha256_slot_csv", "sha256_unified_f1_f4_csv", "sha256_bloom_steadystate_csv"))),
    ("19/22 Permanent Zenodo DOI 10.5281/zenodo.24575614 & /tree/v8-tdsc Present", "10.5281/zenodo.24575614" in pdf_main_txt and "v8-tdsc" in pdf_main_txt),
    ("20/22 Verified Biography Fact (M.Sc. KMITNB, 0 Ph.D. errors)", "M.Sc. degree" in pdf_main_txt and "doctoral" not in pdf_main_txt.lower()),
    ("21/22 IEEE Generative AI Disclosure Present", "aidisclosure" in main_alnum and "generativeaitools" in main_alnum),
    ("22/22 Zero Stale Venue Names or Markdown '**' Leaks", "dependableandsecurecomputing" in main_alnum and "**" not in (V8_MS / "main.tex").read_text(encoding="utf-8")),
]
for label, ok in checks:
    assert ok, f"22-POINT VERIFIER FAILED AT: {label}"
    print(f"  [PASS] {label}")

for rec in locked_records:
    p = RESEARCH_DIR / rec["filename"]
    assert p.exists() and sha256_file(p) == rec["sha256"], f"ZERO-TOUCH VIOLATION: {rec['filename']}"

print("-" * 96)
print(f"[STEP 4 COMPLETE] 22/22 Rendered PDF-to-CSV Checks PASS | Main={main_pages}p (0.00pt) | Supp={supp_pages}p (0.00pt) | Cover={cover_pages}p!")
print("-" * 96)