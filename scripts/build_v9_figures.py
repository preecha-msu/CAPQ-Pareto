import csv
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from pathlib import Path

LOGS = Path(r"D:\Research\CAPQ-Pareto-V9-TDSC\06_experiments_results\v9_tdsc_raw_logs")
OUT_PDF = Path(r"D:\Research\CAPQ-Pareto-V9-TDSC\08_manuscript_ieee_tdsc_v9\figures\fig_v9_casb_and_dependability.pdf")
if not LOGS.exists():
    LOGS = Path("/mnt/d/Research/CAPQ-Pareto-V9-TDSC/06_experiments_results/v9_tdsc_raw_logs")
    OUT_PDF = Path("/mnt/d/Research/CAPQ-Pareto-V9-TDSC/08_manuscript_ieee_tdsc_v9/figures/fig_v9_casb_and_dependability.pdf")

plt.rcParams.update({
    "font.family": "serif",
    "font.size": 8.2,
    "axes.titlesize": 8.8,
    "axes.labelsize": 8.2,
    "legend.fontsize": 6.6,
    "xtick.labelsize": 7.5,
    "ytick.labelsize": 7.5,
    "pdf.fonttype": 42,
    "ps.fonttype": 42,
})

fig, axes = plt.subplots(1, 3, figsize=(10.6, 3.05), constrained_layout=True)

ax = axes[0]
c2 = list(csv.DictReader((LOGS / "v9_casb2_adaptive_learning_curves.csv").open(encoding="utf-8")))
series_cfg = [
    ("LeakyNACK_StaticAlpha_CoTamper_s2",        "Leaky-NACK + Static $\\alpha$ ($s=2$)", "#c0392b", "o", "--"),
    ("LeakyNACK_AnchorInference_s64",            "Leaky-NACK Anchor Probe ($s=64$)",     "#e67e22", "s", "--"),
    ("CAPQ_B0_Silent_AnchorInference_s64",       "CAPQ B0 Silent ($s=64$)",              "#2980b9", "^", "-"),
    ("CAPQ_B3_Silent_Ephemeral1DOF_CoTamper_s2", "CAPQ B3 Silent 1-DOF ($s=2$)",         "#8e44ad", "d", "-"),
    ("CAPQ_B4_Silent_Ephemeral2DOF_CoTamper_s2", "CAPQ B4 Silent 2-DOF ($s=2$)",         "#1e8449", "*", "-"),
]
for key, lbl, col, mk, ls in series_cfg:
    pts = sorted([r for r in c2 if r["adaptive_scenario"] == key], key=lambda x: int(x["query_budget_Q"]))
    xs = [int(r["query_budget_Q"]) for r in pts]
    ys = [float(r["emp_asr_pct"]) for r in pts]
    lo = [float(r["cp95_lo_pct"]) for r in pts]
    hi = [float(r["cp95_hi_pct"]) for r in pts]
    ax.plot(xs, ys, label=lbl, color=col, marker=mk, linestyle=ls, linewidth=1.4, markersize=4.0)
    ax.fill_between(xs, lo, hi, color=col, alpha=0.10)
ax.set_xscale("log")
ax.set_xlabel("Adversary Query Budget $Q$ (log scale)")
ax.set_ylabel("Attack Success Rate, ASR (%)")
ax.set_title("(a) CASB-2 Adaptive Learning ($N=1,000$)")
ax.set_ylim(-3, 106)
ax.grid(True, linestyle=":", alpha=0.5)
ax.legend(loc="center right", framealpha=0.92)

ax2 = axes[1]
pr = [r for r in csv.DictReader((LOGS / "v9_param_optimality_k_and_alpha.csv").open(encoding="utf-8")) if r["sweep_type"] == "AnchorCount_k"]
ks = [int(r["k_anchors"]) for r in pr]
dets = [float(r["emp_det_s64_1000_pct"]) for r in pr]
margs = [float(r["marginal_det_gain_per_100kib"]) for r in pr]

l1 = ax2.plot(ks, dets, color="#1f618d", marker="o", linewidth=1.6, label="Emp. Det. $s=64$ (%)")
vline = ax2.axvline(6, color="#1e8449", linestyle="--", linewidth=1.2, label="Selected Knee $k=6$ (288.6 KiB)")
ax2.set_xlabel("Signed Anchors per Cluster $k$")
ax2.set_ylabel("Multi-Bucket $s=64$ Detection (%)", color="#1f618d")
ax2.set_ylim(58, 103)
ax2.grid(True, linestyle=":", alpha=0.5)

ax2b = ax2.twinx()
l2 = ax2b.plot(ks, margs, color="#b03a2e", marker="s", linestyle="-.", linewidth=1.3, label="Gain / 100 KiB")
ax2b.set_ylabel("Marginal Gain (% / 100 KiB)", color="#b03a2e")
ax2b.set_ylim(-2, 76)
lines = l1 + [vline] + l2
labels = [l.get_label() for l in lines]
ax2.legend(lines, labels, loc="center right", framealpha=0.92)
ax2.set_title("(b) Anchor Optimality Knee ($N=1,000$)")

ax3 = axes[2]
tr = {(r["net_profile"], r["transport_stack"]): r for r in csv.DictReader((LOGS / "v9_transport_quic_vs_udp_framing.csv").open(encoding="utf-8"))}
cats = ["Metro 10ms\n(Med)", "Metro 10ms\n(P99)", "WAN 36ms\n2% Burst (Med)", "WAN 36ms\n2% Burst (P99)"]
s_tcp  = [float(tr[("Metro_10ms_0.5pctLoss","OpenSSL3.5_HybridPQC_TLS1.3_TCP")]["median_1ct_ms"]),
          float(tr[("Metro_10ms_0.5pctLoss","OpenSSL3.5_HybridPQC_TLS1.3_TCP")]["p99_1ct_ms"]),
          float(tr[("WAN_36ms_2.0pctBurstLoss","OpenSSL3.5_HybridPQC_TLS1.3_TCP")]["median_1ct_ms"]),
          float(tr[("WAN_36ms_2.0pctBurstLoss","OpenSSL3.5_HybridPQC_TLS1.3_TCP")]["p99_1ct_ms"])]
s_quic = [float(tr[("Metro_10ms_0.5pctLoss","IETF_RFC9000_QUIC_aioquic1.2")]["median_1ct_ms"]),
          float(tr[("Metro_10ms_0.5pctLoss","IETF_RFC9000_QUIC_aioquic1.2")]["p99_1ct_ms"]),
          float(tr[("WAN_36ms_2.0pctBurstLoss","IETF_RFC9000_QUIC_aioquic1.2")]["median_1ct_ms"]),
          float(tr[("WAN_36ms_2.0pctBurstLoss","IETF_RFC9000_QUIC_aioquic1.2")]["p99_1ct_ms"])]
s_capq = [float(tr[("Metro_10ms_0.5pctLoss","CAPQ_QUIC_Inspired_PQC_UDP_Framing")]["median_1ct_ms"]),
          float(tr[("Metro_10ms_0.5pctLoss","CAPQ_QUIC_Inspired_PQC_UDP_Framing")]["p99_1ct_ms"]),
          float(tr[("WAN_36ms_2.0pctBurstLoss","CAPQ_QUIC_Inspired_PQC_UDP_Framing")]["median_1ct_ms"]),
          float(tr[("WAN_36ms_2.0pctBurstLoss","CAPQ_QUIC_Inspired_PQC_UDP_Framing")]["p99_1ct_ms"])]

x = np.arange(len(cats))
w = 0.26
ax3.bar(x - w, s_tcp,  width=w, label="OpenSSL 3.5 PQC-TLS TCP", color="#7f8c8d")
ax3.bar(x,     s_quic, width=w, label="RFC 9000 QUIC (aioquic)",  color="#d68910")
ax3.bar(x + w, s_capq, width=w, label="CAPQ PQC-UDP Framing",     color="#1e8449")
ax3.set_xticks(x)
ax3.set_xticklabels(cats, fontsize=6.9)
ax3.set_ylabel("1-CT Transfer Latency (ms)")
ax3.set_title("(c) Live 3-Stack 1-CT Transport (tc netem)")
ax3.grid(True, axis="y", linestyle=":", alpha=0.5)
ax3.legend(loc="upper right", framealpha=0.92)

fig.savefig(OUT_PDF, format="pdf")
print(f"[FIG] Saved {OUT_PDF.name} ({OUT_PDF.stat().st_size:,d} bytes).")
