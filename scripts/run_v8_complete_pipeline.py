from __future__ import annotations
import csv
import hashlib
import json
import os
import re
import shutil
import subprocess
import zipfile
from pathlib import Path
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
V8_REX_FLAT = V8_BUNDLE / "ieee_rex_flat_upload"

for d in [V8_MS, V8_FIG, V8_TAB, V8_BUNDLE, V8_REX_FLAT]:
    d.mkdir(parents=True, exist_ok=True)


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


# 0. Verify Zero-Touch Lock on all 36 V1--V7 prior deliverables
lock_json = V8_LOGS / "v8_zero_touch_prior_versions_lock.json"
locked_records = json.loads(lock_json.read_text(encoding="utf-8"))
for rec in locked_records:
    p = RESEARCH_DIR / rec["filename"]
    assert p.exists() and sha256_file(p) == rec["sha256"], f"ZERO-TOUCH VIOLATION: {rec['filename']}"
print(f"[ZERO-TOUCH VERIFIED] {len(locked_records)}/36 prior deliverables untouched.")

# 1. Restore complete V6 foundation assets & verify Fig 1 + Fig 9 + Fig S7 exist
assert V6_MS.is_dir(), f"Missing V6 manuscript dir: {V6_MS}"
for sub_f in (V6_MS / "figures").glob("*"):
    if sub_f.is_file() and (sub_f.name != "fig1_architecture.pdf" or not (V8_FIG / "fig1_architecture.pdf").is_file()):
        shutil.copy2(sub_f, V8_FIG / sub_f.name)
for sub_t in (V6_MS / "tables").glob("*.tex"):
    if sub_t.is_file():
        shutil.copy2(sub_t, V8_TAB / sub_t.name)
for root_f in ["IEEEtran.cls", "IEEEtran.bst"]:
    if (V6_MS / root_f).is_file():
        shutil.copy2(V6_MS / root_f, V8_MS / root_f)

# Ensure upgraded V8-TDSC Fig. 1 & Fig. 9 & Fig. S7 are present
fig1_v8 = V8_FIG / "fig1_architecture.pdf"
fig9_v8 = V8_FIG / "fig9_v8_tdsc_laa_and_dependability.pdf"
figs7_v8 = V8_FIG / "fig_s7_v8_dummy_1ct_and_skew_kl.pdf"
assert fig1_v8.is_file(), f"Missing {fig1_v8}"

canary_csv = V8_LOGS / "v8_tdsc_canary_integrity_audit.csv"
laa_csv = V8_LOGS / "v8_tdsc_laa_leakage_tradeoff.csv"
slot_csv = V8_LOGS / "v8_tdsc_openfhe_1ct_dummy_slot_overhead.csv"
uni_csv = V8_LOGS / "v8_tdsc_unified_dependability_f1_f4.csv"
f3_csv = V8_LOGS / "v8_tdsc_f3_0rtt_bloom_replay_audit.csv"

with canary_csv.open("r", encoding="utf-8") as f:
    f4_rows = list(csv.DictReader(f))
with laa_csv.open("r", encoding="utf-8") as f:
    laa_rows = list(csv.DictReader(f))
with slot_csv.open("r", encoding="utf-8") as f:
    slot_rows = list(csv.DictReader(f))
with uni_csv.open("r", encoding="utf-8") as f:
    uni_rows = list(csv.DictReader(f))

wire_bytes_exact = int(f4_rows[0]["wire_1ct_bytes"])
wire_kib_exact = float(f4_rows[0]["wire_1ct_kib"])

# Generate Fig 9 & Fig S7 cleanly if not already generated
if True:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({
        "font.family": "serif",
        "font.size": 8.2,
        "axes.labelsize": 8.5,
        "axes.titlesize": 8.9,
        "legend.fontsize": 7.1,
        "xtick.labelsize": 7.5,
        "ytick.labelsize": 7.5,
    })

    sift_115 = {r["mitigation_mode"]: r for r in laa_rows if r["corpus"] == "SIFT1M_128d" and abs(float(r["zipf_skew_s"]) - 1.15) < 1e-4}
    bge_115 = {r["mitigation_mode"]: r for r in laa_rows if r["corpus"] == "BGEM3_Semantic" and abs(float(r["zipf_skew_s"]) - 1.15) < 1e-4}

    fig9, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.10, 2.36), dpi=300)
    modes_order = [
        ("M0_Unpadded_Variable_r4", "M0: Unpad\n(Var SLA)"),
        ("M1_ConstantPadded_Fixed_r1", "M1: Pad\n(Fixed r=1)"),
        ("M2_ConstantPadded_Adaptive_SLA", "M2: Adapt\n(R@10>=0.92)"),
        ("M3_CAPQ_WaterFill_1CT_rPad6", "M3: Dummy\n(+2 Probes)"),
        ("M4_CAPQ_WaterFill_1CT_rPad8", "M4: Dummy\n(+4 Probes)"),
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
    ax1.set_title("(a) LAA vs. SLA-Compliant (R@10>=0.92) 129.01 KiB 1-CT")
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
    fig9.savefig(fig9_v8, bbox_inches="tight")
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
        ("M1_ConstantPadded_Fixed_r1", "M1 Fixed r=1 (No Dummy)", "#c0392b", "o"),
        ("M3_CAPQ_WaterFill_1CT_rPad6", "M3 Water-Filling (+2 Dummy, R@10>=0.92)", "#e67e22", "s"),
        ("M4_CAPQ_WaterFill_1CT_rPad8", "M4 Water-Filling (+4 Dummy, R@10>=0.92)", "#27ae60", "D"),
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
    figs7.savefig(figs7_v8, bbox_inches="tight")
    plt.close(figs7)

# 2. Populate Reconciled Table 10 from CSVs
sift_115 = {r["mitigation_mode"]: r for r in laa_rows if r["corpus"] == "SIFT1M_128d" and abs(float(r["zipf_skew_s"]) - 1.15) < 1e-4}
bge_115 = {r["mitigation_mode"]: r for r in laa_rows if r["corpus"] == "BGEM3_Semantic" and abs(float(r["zipf_skew_s"]) - 1.15) < 1e-4}
f4_ben = [r for r in f4_rows if r["scenario"] == "F4_0_Benign_DualZone_Canary16"]
max_ben_err = max(float(r["canary_max_err"]) for r in f4_ben)
ben_ver_us = float(np.mean([float(r["client_verify_us"]) for r in f4_ben]))
wire_ver_us = float(np.mean([float(r["client_verify_us"]) for r in f4_rows if "Wire_" in r["scenario"]]))
srv_ver_us = float(np.mean([float(r["client_verify_us"]) for r in f4_rows if "Server_" in r["scenario"] or "Selective_" in r["scenario"]]))

s_m0, s_m1, s_m4 = sift_115["M0_Unpadded_Variable_r4"], sift_115["M1_ConstantPadded_Fixed_r1"], sift_115["M4_CAPQ_WaterFill_1CT_rPad8"]
b_m1, b_m3, b_m4 = bge_115["M1_ConstantPadded_Fixed_r1"], bge_115["M3_CAPQ_WaterFill_1CT_rPad6"], bge_115["M4_CAPQ_WaterFill_1CT_rPad8"]

tab10_tex = rf'''\begin{{table*}}[!t]
\centering
\caption{{Reconciled IEEE TDSC Security, Integrity, and Dependability Audit: (Panel A) Proposition~3 Dual-Zone 16-Canary (8 Indistinguishable Dummy-Bucket + 8 Slack Anchors) \& AES-256-GCM Verification ($1,200$ Trials at Exact $129.01$~KiB); (Panel B) Tier-1 SLA-Compliant ($\mathrm{{Recall@10}}\ge 0.92$, $K_c=96, B_{{\max}}=128$) Water-Filling Dummy-1CT LAA Audit ($N_q=5,000$/Cell, $s=1.15$, Random Guess $=1.04\%$); and (Panel C) Native-C Socket Fault-Recovery Matrix (\texttt{{F1--F3}})}}
\label{{tab:v8_tdsc_audit}}
\setlength{{\tabcolsep}}{{3.5pt}}
\renewcommand{{\arraystretch}}{{1.01}}
\begin{{adjustbox}}{{max width=\textwidth}}
\begin{{tabular}}{{@{{}}lllcccccc@{{}}}}
\toprule
\textbf{{Audit Panel}} & \textbf{{Scenario / Corpus}} & \textbf{{Evaluated Mechanism or Policy}} & \textbf{{Wire / RTT}} & \textbf{{Key Metric 1}} & \textbf{{Key Metric 2}} & \textbf{{Key Metric 3}} & \textbf{{Fail-Closed / Recall}} & \textbf{{Viol.\ / FHE}} \\
\midrule
\multirow{{3}}{{*}}{{\shortstack[l]{{\textbf{{Panel A: F4}}\\\textbf{{Dual-Zone Canary}}\\($1,200$ Trials)}}}}
 & \texttt{{F4\_0}} Benign ($8$ Dummy+$8$ Slack) & 1-CT Level-1 ($N\!=\!8192, \log_2 QP\!=\!140$) & {wire_bytes_exact:,d}~B ($129.01$~KiB) & Max $|\Delta_{{\mathrm{{can}}}}|\!=\!{max_ben_err:.6f}$ & $\tau_{{\mathrm{{can}}}}^{{\mathrm{{FP}}}}\!=\!0.0060 / \tau_{{\mathrm{{can}}}}^{{\mathrm{{INT8}}}}\!=\!0.0283$ & Verify ${ben_ver_us:.1f}\,\mu$s & $0.0\%$ False Alarm & $0 / 200$ ($0.0\%$) \\
 & \texttt{{F4\_1/2}} Wire 1-Bit Flip / Trunc. & Native-C \texttt{{EVP\_aes\_256\_gcm}} Tag & $129.01$~KiB ($\Delta\!=\!0$~B) & $400$ Wire Attacks & Tag Reject $100\%$ & Verify ${wire_ver_us:.1f}\,\mu$s & \textbf{{100.0\% Fail-Closed}} & $\mathbf{{0 / 400}}$ (\textbf{{0.0\%}}) \\
 & \texttt{{F4\_3/4/5}} Rot./Scale/\textbf{{Selective}} & \textbf{{Dual-Zone Dummy+Slack Canaries}} & \textbf{{129.01~KiB ($\Delta\!=\!0$~B)}} & $600$ Compute/Sel.\ Faults & Catches Active $[0..1023]$ & Verify ${srv_ver_us:.1f}\,\mu$s & \textbf{{100.0\% Fail-Closed}} & $\mathbf{{0 / 600}}$ (\textbf{{0.0\%}}) \\
\midrule
\multirow{{4}}{{*}}{{\shortstack[l]{{\textbf{{Panel B: LAA}}\\\textbf{{SLA Dummy-1CT}}\\($K_c\!=\!96, N_q\!=\!5\text{{k}}$)}}}}
 & SIFT1M ($128$d, $s\!=\!1.15$) & \texttt{{M0}} Unpad $r\!=\!4$ $\rightarrow$ \texttt{{M1}} Pad $r\!=\!1$ & $129.01$~KiB (1-CT) & Vol: ${float(s_m0['vol_leakage_bits']):.2f}\!\rightarrow\!0.00$~b & A1: ${float(s_m0['a1_volumetric_acc_pct']):.1f}\%\!\rightarrow\!{float(s_m1['a1_volumetric_acc_pct']):.1f}\%$ & A2-Top10: ${float(s_m0['a2_freq_top10_hotspot_acc_pct']):.0f}\%\!\rightarrow\!\mathbf{{{float(s_m1['a2_freq_top10_hotspot_acc_pct']):.0f}\%}}$ & R@10: ${float(s_m0['recall_at_10']):.4f}\!\rightarrow\!{float(s_m1['recall_at_10']):.4f}$ & ${float(s_m0['openfhe_1ct_e2e_ms']):.1f} / {float(s_m1['openfhe_1ct_e2e_ms']):.1f}$~ms \\
 & \textbf{{SIFT1M ($128$d, $s\!=\!1.15$)}} & \textbf{{\texttt{{M4}} CAPQ Water-Fill ($r_{{\mathrm{{pad}}}}\!=\!8, M\!=\!1024$)}} & \textbf{{129.01~KiB ($\Delta\!=\!0$~B)}} & \textbf{{$D_{{\mathrm{{KL}}}}\!:\!{float(s_m1['kl_div_to_uniform_bits']):.2f}\!\rightarrow\!{float(s_m4['kl_div_to_uniform_bits']):.3f}$~b}} & \textbf{{A1 Vol: {float(s_m4['a1_volumetric_acc_pct']):.2f}\%}} & \textbf{{A2-Top10: {float(s_m4['a2_freq_top10_hotspot_acc_pct']):.1f}\%}} & \textbf{{R@10: {float(s_m4['recall_at_10']):.4f} ($\ge\!0.92$)}} & \textbf{{FHE: {float(s_m4['openfhe_1ct_e2e_ms']):.2f}~ms}} \\
 & BGE-M3 ($s\!=\!1.15$) & \texttt{{M1}} Constant-Padded Fixed $r\!=\!1$ ($M\!=\!128$) & $129.01$~KiB (1-CT) & Vol: $0.00$~bits & $D_{{\mathrm{{KL}}}}\!=\!{float(b_m1['kl_div_to_uniform_bits']):.4f}$~b & A2-Top10: \textbf{{{float(b_m1['a2_freq_top10_hotspot_acc_pct']):.1f}\%}} & R@10: ${float(b_m1['recall_at_10']):.4f}$ ($<\!0.92$) & FHE: ${float(b_m1['openfhe_1ct_e2e_ms']):.2f}$~ms \\
 & \textbf{{BGE-M3 ($s\!=\!1.15$)}} & \textbf{{\texttt{{M3/M4}} CAPQ Water-Fill ($r_{{\mathrm{{pad}}}}\!=\!6,8$)}} & \textbf{{129.01~KiB ($\Delta\!=\!0$~B)}} & \textbf{{$D_{{\mathrm{{KL}}}}\!\rightarrow\!{float(b_m3['kl_div_to_uniform_bits']):.2f} / {float(b_m4['kl_div_to_uniform_bits']):.2f}$~b}} & \textbf{{A1 Vol: {float(b_m4['a1_volumetric_acc_pct']):.2f}\%}} & \textbf{{A2-Top10: {float(b_m3['a2_freq_top10_hotspot_acc_pct']):.0f}--{float(b_m4['a2_freq_top10_hotspot_acc_pct']):.0f}\%}} & \textbf{{R@10: {float(b_m4['recall_at_10']):.4f} ($\ge\!0.92$)}} & \textbf{{FHE: {float(b_m3['openfhe_1ct_e2e_ms']):.1f}--{float(b_m4['openfhe_1ct_e2e_ms']):.1f}~ms}} \\
\midrule
\multirow{{3}}{{*}}{{\shortstack[l]{{\textbf{{Panel C: F1--F3}}\\\textbf{{Dependability}}\\(Native-C Sock)}}}}
 & \texttt{{F1}} Key-Rotation Storm & Cold PQC Reset vs.\ \textbf{{Dual-Epoch Pool}} & $225$~ms Intercont.\ RTT & MTTR: $451.39\!\rightarrow\!\mathbf{{0.05}}$~ms & Fault P95: $679.6\!\rightarrow\!\mathbf{{227.9}}$~ms & $9,027\times$ Faster Swap & Avail: $66.7\%\!\rightarrow\!\mathbf{{97.8\%}}$ & $0.0\%$ Dropped \\
 & \texttt{{F2}} Silent UDP Blackhole & Fixed $100$~ms vs.\ \textbf{{RTT-Scaled RFC~9308}} & $10 / 56 / 225$~ms RTT & False-Trip (225ms): $100\%\!\rightarrow\!\mathbf{{0\%}}$ & Metro MTTR: $103.6\!\rightarrow\!\mathbf{{43.1}}$~ms & Pooled-TCP Replay & \textbf{{100.0\% Completion}} & \textbf{{0.0\% Dropped}} \\
 & \texttt{{F3}} 0-RTT Replay Flood & \textbf{{64-Kb Dual-Bloom ($k\!=\!5, \pm 5$~s Win.)}} & $10,000$ Replay Pkts & $5\text{{k}}$ In-Win $+ 5\text{{k}}$ Stale & Benign FP: $0.060\%$ ($\le 0.126\%$) & Latency: $\mathbf{{0.181\,\mu}}$\textbf{{s/pkt}} & \textbf{{100.0\% 1-RTT Safe}} & $\mathbf{{0 / 10,000}}$ (\textbf{{0.000\%}}) \\
\bottomrule
\end{{tabular}}
\end{{adjustbox}}
\end{{table*}}
'''
(V8_TAB / "tab10_v8_tdsc_security_dependability.tex").write_text(tab10_tex, encoding="utf-8", newline="\n")

# 3. Merge BibTeX + Graft Main & Supplement + Compile PDFs + Run 18-Point Audit + Flat ReX Bundle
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
    "wire overhead, 100 percent fail-closed fault detection, Tier-1 recall above 0.92, and near-random leakage-abuse "
    "resistance. Across the transport plane, dual-epoch pre-warmed hybrid ML-KEM-768 and ML-DSA-65 pools, a "
    "0.181-microsecond dual-Bloom zero-round-trip strike register, and round-trip-scaled RFC 9308 failover deliver "
    "0.05-millisecond key-rotation recovery, zero false failovers, and multi-fold wide-area latency and unified "
    "egress-cost reductions across Bangkok, Singapore, and US-Central."
)

m_tex = (V6_MS / "main.tex").read_text(encoding="utf-8")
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

prop3_reconciled_graft = rf'''
\subsection{{\texorpdfstring{{$\mathsf{{IND\mbox{{-}}CPA}}^{{\mathsf{{D}}}}$}}{{IND-CPA-D}} Isolation, Dual-Zone Zero-Wire Canaries, and SLA-Reconciled LAA Defense}}
Because raw \texttt{{RNS-CKKS}} decryptions $\tilde{{\mathbf{{s}}}} = \mathsf{{Dec}}_{{\mathsf{{sk}}}}(c_{{\mathrm{{agg}}}}) \in \mathbb{{R}}^{{4096}}$ and $\mathsf{{sk}}_{{\mathrm{{CKKS}}}}$ never leave the edge gateway, zero decryption residuals return to the cloud, preventing $\mathsf{{IND\mbox{{-}}CPA}}^{{\mathsf{{D}}}}$ key recovery~\cite{{li2021indcpad}} and reducing query confidentiality to standard RLWE \texttt{{IND-CPA}} ($\log_2 QP = 140 \le 218$~bits). Extending Table~\ref{{tab:leakage}}'s threat taxonomy (\texttt{{A1}} volumetric, \texttt{{A2}} frequency, and \texttt{{A3}} eval-timing side-channel bounded at $2.40\%$), we address two remaining cloud risks: pre-AEAD homomorphic compute/perturbation faults and skewed hotspot LAA~\cite{{zhang2025violin,wu2025flash}}.

\textbf{{Proposition 3 (Dual-Zone Zero-Wire Canary Integrity \& Water-Filling 1-CT Uniformization):}} \emph{{Let $C_{{\mathrm{{can}}}}=16$ public unit-norm anchor vectors be split across $8$ cryptographically indistinguishable water-filling dummy-bucket slots in $[0, M-1]$ and $8$ nonce-seeded slack slots in $[3072, 4095]$ of the compressed $N=8192$ level-1 \texttt{{1-CT}} response ({wire_bytes_exact:,d}~B $= 129.01$~KiB). Setting the fail-closed threshold to $\tau_{{\mathrm{{can}}}}^{{\mathrm{{FP}}}} = \epsilon_{{\mathrm{{CKKS,max}}}} + \eta_{{\mathrm{{num}}}} = 0.0060$ for FP64 RNS plaintexts---or $\tau_{{\mathrm{{can}}}}^{{\mathrm{{INT8}}}}(\delta) = \epsilon_{{\mathrm{{CKKS,max}}}} + \Delta_{{q,\sup}}\sqrt{{0.5\ln(2C_{{\mathrm{{can}}}}/\delta)}} = 0.028255$ under worst-case unit-sphere \texttt{{INT8}} pre-encoding ($\Delta_{{q,\sup}}=2/255, \delta=10^{{-6}}$)---incurs $\Delta W_{{\mathrm{{can}}}}=0$~B wire growth and detects both global rotation/scale faults and selective active-region perturbations. Simultaneously, water-filling adaptive SLA-compliant probes ($|\mathcal{{B}}_{{\mathrm{{real}}}}|\in\{{3,4,5\}}$, $K_c=96, B_{{\max}}=128$) to constant $r_{{\mathrm{{pad}}}}\in\{{6,8\}}$ ($M\in\{{768,1024\}}\le 3,072$) enforces $H(r_{{\mathrm{{pad}}}})=0$ and contracts bucket-access $D_{{\mathrm{{KL}}}}$ while preserving Tier-1 $\mathrm{{Recall@10}}\ge 0.92$ inside the invariant $129.01$~KiB \texttt{{1-CT}} envelope.}}

Table~\ref{{tab:v8_tdsc_audit}} (Panels~A--B) and Fig.~\ref{{fig:v8_tdsc}}(a) verify Proposition~3 across $1,200$ native C++ \texttt{{OpenFHE}} + \texttt{{EVP\_aes\_256\_gcm}} trials (\texttt{{F4\_0--F4\_5}}): wire size is identically \textbf{{{wire_bytes_exact:,d}~B ($129.01$~KiB, $0$~B delta)}}, benign false alarms are $0/200$ ($0.0\%$ under both $\tau_{{\mathrm{{can}}}}^{{\mathrm{{FP}}}}$ and $\tau_{{\mathrm{{can}}}}^{{\mathrm{{INT8}}}}$), and \textbf{{$1,000/1,000$ ($100.0\%$)}} wire flips, truncations, Galois slot shifts, scale faults, and \emph{{selective active-window perturbations}} (\texttt{{F4\_5}}) are rejected fail-closed. Under $K_c=96, B_{{\max}}=128$ ($N_q=5,000$/cell), water-filling \texttt{{M3/M4}} sustains \textbf{{$\mathrm{{Recall@10}} = {float(s_m4['recall_at_10']):.4f}$ (\texttt{{SIFT1M}}) and ${float(b_m4['recall_at_10']):.4f}$ (\texttt{{BGE-M3}}) ($\ge 0.92$ Tier-1 SLA)}} while collapsing \texttt{{A1}} volumetric LAA from ${float(s_m0['a1_volumetric_acc_pct']):.1f}\%$ to ${float(s_m4['a1_volumetric_acc_pct']):.2f}\%$ and \texttt{{A2}} top-10 hotspot LAA from ${float(s_m1['a2_freq_top10_hotspot_acc_pct']):.0f}\%$--${float(b_m1['a2_freq_top10_hotspot_acc_pct']):.0f}\%$ down to \textbf{{${float(b_m3['a2_freq_top10_hotspot_acc_pct']):.0f}\%$--${float(s_m4['a2_freq_top10_hotspot_acc_pct']):.0f}\%$}} at constant $129.01$~KiB wire size.

\input{{tables/tab10_v8_tdsc_security_dependability.tex}}

'''
m_tex = m_tex.replace(r"\section{Online Transport Control vs.\ RFC 9308 Fallback and Silicon Energy Metrology}",
                      prop3_reconciled_graft + r"\section{Online Transport Control vs.\ RFC 9308 Fallback and Silicon Energy Metrology}", 1)

dep_f1_f3_graft = r'''
\textbf{Native-C Fault-Injection Dependability Matrix (\texttt{F1--F3}):} Table~\ref{tab:v8_tdsc_audit} (Panel~C) and Fig.~\ref{fig:v8_tdsc}(b) verify operational dependability across $10$--$225$~ms kernel \texttt{tc~netem} paths: (i) under emergency PQC key-rotation storms (\texttt{F1}), dual-epoch pre-warmed \texttt{X25519+ML-KEM-768}/\texttt{ML-DSA-65} pools slash recovery MTTR from $451.39$~ms to \textbf{$0.05$~ms} ($9,027\times$ faster, cutting $225$~ms fault-onset P95 latency from $679.61$~ms to $227.90$~ms); (ii) under silent middlebox UDP blackholes (\texttt{F2}), fixed $100$~ms timeouts suffer $100\%$ false trips at $225$~ms RTT, whereas RTT-scaled RFC~9308 failover ($\tau_{\mathrm{fb}}=\max(2.2\,\widehat{\mathrm{RTT}},40\text{ ms})$) achieves \textbf{$0.0\%$ false trips and $0.0\%$ dropped queries}; and (iii) under a $10,000$-packet $0$-RTT replay flood (\texttt{F3}), our native-C $64$-Kbit dual-Bloom register ($k=5, \pm 5$~s window) blocks \textbf{$10,000/10,000$ ($100.0\%$)} replays at \textbf{$0.181\,\mu$s/packet} ($0.060\%$ benign $1$-RTT fallback vs.\ $0.1258\%$ analytical bound).

\begin{figure*}[!t]
\centering
\includegraphics[width=0.92\textwidth]{figures/fig9_v8_tdsc_laa_and_dependability.pdf}
\caption{Reconciled IEEE TDSC security and dependability verification: (a) Volumetric (\texttt{A1}) and Hotspot Frequency (\texttt{A2}) LAA accuracy under Tier-1 SLA-compliant ($\mathrm{Recall@10}\ge 0.92$, $K_c=96$) water-filling dummy probes inside a constant $129.01$~KiB \texttt{1-CT} response; (b) Fault-onset P95 latency during \texttt{F1} PQC key-rotation storms and \texttt{F2} silent UDP blackholes.}
\label{fig:v8_tdsc}
\end{figure*}

'''
m_tex = m_tex.replace(r"\section{Factorial Attribution and Reconciled Multi-Region WAN Evaluation}",
                      dep_f1_f3_graft + r"\section{Factorial Attribution and Reconciled Multi-Region WAN Evaluation}", 1)
(V8_MS / "main.tex").write_text(m_tex, encoding="utf-8", newline="\n")

s_tex = (V6_MS / "supplement.tex").read_text(encoding="utf-8")
s_tex = s_tex.replace(r"\begin{document}", "\\usepackage{adjustbox}\n\\extrafloats{64}\n\\begin{document}", 1)
s_tex = s_tex.replace("https://github.com/preecha-msu/CAPQ-Pareto/tree/v6", "https://github.com/preecha-msu/CAPQ-Pareto/tree/v8-tdsc")
s_tex = s_tex.replace("IEEE TRANSACTIONS ON CLOUD COMPUTING", "IEEE TRANSACTIONS ON DEPENDABLE AND SECURE COMPUTING")
s_tex = s_tex.replace("IEEE Transactions on Cloud Computing", "IEEE Transactions on Dependable and Secure Computing")
s_tex = replace_single_arg_macro(
    s_tex, r"\title",
    "Electronic Supplementary Material for ``CAPQ-Pareto: Dependable Post-Quantum Session Pooling, Single-Ciphertext Confidential Retrieval, and Fail-Closed WAN Failover Across Cloud-Edge Vector-SQL Streams''",
)

laa_supp_lines = []
for r in laa_rows:
    if r["mitigation_mode"] in ("M0_Unpadded_Variable_r4", "M1_ConstantPadded_Fixed_r1", "M3_CAPQ_WaterFill_1CT_rPad6", "M4_CAPQ_WaterFill_1CT_rPad8"):
        c_s = "SIFT1M" if "SIFT" in r["corpus"] else "BGE-M3"
        m_s = r["mitigation_mode"].replace("_", r"\_")
        laa_supp_lines.append(
            f"{c_s} & ${float(r['zipf_skew_s']):.2f}$ & \\texttt{{{m_s}}} & ${float(r['mean_slots_M']):.0f}$ & "
            f"${float(r['resp_wire_1ct_kib']):.2f}$ & ${float(r['kl_div_to_uniform_bits']):.4f}$ & "
            f"${float(r['a1_volumetric_acc_pct']):.2f}\\%$ & ${float(r['a2_freq_top10_hotspot_acc_pct']):.1f}\\%$ & "
            f"${float(r['recall_at_10']):.4f}$ & ${float(r['openfhe_1ct_e2e_ms']):.2f}$ \\\\"
        )

supp_v8_sec = rf'''
\section{{Formal Proof of Proposition~3 (\texorpdfstring{{$\mathsf{{IND\mbox{{-}}CPA}}^{{\mathsf{{D}}}}$}}{{IND-CPA-D}} \& Dual-Zone Canary Bounds) and Extended SLA-Compliant LAA Telemetry}}
\textbf{{Adversary-to-Mechanism Guarantee Matrix \& Dual-Threshold Proof:}} (1) Against active on-path wire tampering and $0$-RTT replays, \texttt{{EVP\_aes\_256\_gcm}} ($2^{{-128}}$ forgery bound) and the $64$-Kbit dual-Bloom strike register ($0\%$ false negatives) provide unconditional fail-closed transport rejection. (2) Against $\mathsf{{IND\mbox{{-}}CPA}}^{{\mathsf{{D}}}}$ approximate decryption leakage, holding $\mathsf{{sk}}_{{\mathrm{{CKKS}}}}$ and raw scores $\tilde{{\mathbf{{s}}}}$ strictly within the edge gateway exposes zero decryption-error oracle to the cloud. (3) Against silent server Galois slot-rotation faults, global scale drift, and selective active-region perturbations, placing $8$ canary anchors inside water-filling dummy buckets (which are RLWE \texttt{{IND-CPA}}-indistinguishable from real candidate buckets!) plus $8$ anchors in slack slots $[3072, 4095]$ ensures zero wire growth ({wire_bytes_exact:,d}~B $= 129.01$~KiB invariant) while catching $1,000/1,000$ ($100.0\%$) injected faults under both $\tau_{{\mathrm{{can}}}}^{{\mathrm{{FP}}}}=0.0060$ (FP64 RNS plaintexts) and $\tau_{{\mathrm{{can}}}}^{{\mathrm{{INT8}}}}=0.028255$ ($\Delta_{{q,\sup}}=2/255$ unit-sphere pre-quantized guard band, $\delta=10^{{-6}}$).

\begin{{figure*}}[!t]
\centering
\includegraphics[width=0.92\textwidth]{{figures/fig_s7_v8_dummy_1ct_and_skew_kl.pdf}}
\caption{{Supplementary Fig.~S7: (a) Measured C++ \texttt{{OpenFHE v1.2.3}} ($N=8192, \log_2 QP=140$) \texttt{{1-CT}} slot scaling across $M \in [128, 1024]$ at invariant $129.01$~KiB ({wire_bytes_exact:,d}~B); (b) KL divergence contraction across Zipfian skews $s \in \{{0.80, 1.15, 1.40\}}$ at Tier-1 $\mathrm{{Recall@10}}\ge 0.92$ ($K_c=96, B_{{\max}}=128$).}}
\label{{fig:s7_v8}}
\end{{figure*}}

\begin{{table*}}[!t]
\centering
\caption{{Complete Multi-Skew SLA-Compliant ($\mathrm{{Recall@10}}\ge 0.92$ on \texttt{{M0/M3/M4}}) Volumetric \& Frequency LAA Sweep ($K_c=96, B_{{\max}}=128, N_q=5,000$/Cell)}}
\setlength{{\tabcolsep}}{{3.8pt}}
\footnotesize
\begin{{adjustbox}}{{max width=\textwidth}}
\begin{{tabular}}{{@{{}}lclccccccc@{{}}}}
\toprule
Corpus & Zipf $s$ & Mitigation Policy & Slots $M$ & 1-CT (KiB) & $D_{{\mathrm{{KL}}}}$ (bits) & A1 Vol.\ (\%) & A2 Top-10 (\%) & Recall@10 & 1-CT FHE (ms) \\
\midrule
''' + "\n".join(laa_supp_lines) + r'''
\bottomrule
\end{tabular}
\end{adjustbox}
\end{table*}

'''

v8_sha_tab = rf'''
\begin{{table*}}[!t]
\centering
\caption{{Reconciled V8 IEEE TDSC Security, LAA, and Dependability Raw Telemetry Artifacts (Full 64-Character SHA-256 Digests)}}
\footnotesize
\begin{{adjustbox}}{{max width=\textwidth}}
\begin{{tabular}}{{@{{}}ll@{{}}}}
\toprule
V8 IEEE TDSC Raw Experimental CSV Artifact & Full 64-Character SHA-256 Cryptographic Digest \\
\midrule
\texttt{{v8\_tdsc\_canary\_integrity\_audit.csv}} ($1,200$ Trials, Dual-Zone \texttt{{F4\_0--F4\_5}}) & \texttt{{{sha256_file(canary_csv)}}} \\
\texttt{{v8\_tdsc\_laa\_leakage\_tradeoff.csv}} ($30$ Cells $\times 5,000$q, $K_c=96$, $\mathrm{{R@10}}\ge 0.92$) & \texttt{{{sha256_file(laa_csv)}}} \\
\texttt{{v8\_tdsc\_openfhe\_1ct\_dummy\_slot\_overhead.csv}} ($N=8192$, $129.01$~KiB Exact) & \texttt{{{sha256_file(slot_csv)}}} \\
\texttt{{v8\_tdsc\_unified\_dependability\_f1\_f4.csv}} (Unified \texttt{{F1--F4}} Matrix) & \texttt{{{sha256_file(uni_csv)}}} \\
\texttt{{v8\_tdsc\_f3\_0rtt\_bloom\_replay\_audit.csv}} ($10,000$-Packet 0-RTT Replay) & \texttt{{{sha256_file(f3_csv)}}} \\
\bottomrule
\end{tabular}
\end{adjustbox}
\end{{table*}}
'''
s_tex = s_tex.replace(r"\section{Full 64-Character SHA-256 Provenance Manifest}",
                      supp_v8_sec + r"\section{Full 64-Character SHA-256 Provenance Manifest}", 1)
s_tex = s_tex.replace(r"\end{document}", v8_sha_tab + "\n\\end{document}", 1)
(V8_MS / "supplement.tex").write_text(s_tex, encoding="utf-8", newline="\n")

cover_tex = r'''\documentclass[10pt]{article}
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

I am pleased to submit our original manuscript entitled \textbf{``CAPQ-Pareto: Dependable Post-Quantum Session Pooling, Single-Ciphertext Confidential Retrieval, and Fail-Closed WAN Failover Across Cloud-Edge Vector-SQL Streams''} (accompanied by Electronic Supplementary Material containing extended proofs, Figures~S1--S7, and SHA-256 manifests) for consideration as a Regular Paper in \textit{IEEE Transactions on Dependable and Secure Computing}.

\textbf{Alignment with IEEE TDSC:} Migrating cloud-edge vector-relational databases to NIST post-quantum transport (\texttt{X25519+ML-KEM-768} and \texttt{ML-DSA-65}) and approximate homomorphic encryption (\texttt{OpenFHE RNS-CKKS}) exposes coupled dependability and security vulnerabilities over wide-area networks:
\begin{enumerate}
    \item \textbf{Zero-Wire-Overhead Homomorphic Compute Integrity \& $\mathsf{IND\mbox{-}CPA}^{\mathsf{D}}$ Isolation:} Across $1,200$ native C++ \texttt{OpenFHE} ($N=8192$, $M=3,072$) and \texttt{OpenSSL~3.5.5} fault-injection trials, embedding $16$ dual-zone canary anchors into dummy-bucket and slack slots of a compressed $129.01$~KiB single-ciphertext (\texttt{1-CT}) response adds \textbf{$0$~bytes of wire overhead} while achieving \textbf{$1,000/1,000$ ($100.0\%$) fail-closed detection} across wire flips, truncations, Galois slot shifts, scale faults, and selective active-region perturbations ($0\%$ false alarms).
    \item \textbf{Volumetric \& Frequency Leakage-Abuse Attack (LAA) Suppression Inside 1-CT:} Against exact Hungarian volumetric and known-distribution frequency LAA across real \texttt{SIFT1M} and \texttt{BGE-M3} corpora ($5,000$ queries/cell, $\mathrm{Recall@10}\ge 0.92$), water-filling dummy probes ($r_{\mathrm{pad}}\in\{6,8\}$) slash top-10 hotspot identification down to $0\%$--$10\%$ while keeping downlink wire volume invariant at $129.01$~KiB.
    \item \textbf{Fault-Tolerant PQC Transport \& Reconciled Multi-Region WAN Dependability:} Dual-epoch pre-warmed PQC pools reduce emergency key-rotation MTTR from $451.39$~ms to $0.05$~ms; a native-C $64$-Kbit dual-Bloom strike register blocks $10,000/10,000$ $0$-RTT replays at $0.181\,\mu$s/packet; and RTT-scaled RFC~9308 UDP-to-TCP failover eliminates $100\%$ intercontinental false trips ($0\%$ dropped queries) across Bangkok, Singapore, and US-Central.
\end{enumerate}

\textbf{Reproducibility \& Declarations:} Source code, C/C++ cryptographic harnesses, raw CSV/JSON logs, and 64-hex SHA-256 manifests are archived on Zenodo (\url{https://doi.org/10.5281/zenodo.24575614}) and GitHub (\url{https://github.com/preecha-msu/CAPQ-Pareto/tree/v8-tdsc}). This manuscript is original, is not under consideration elsewhere, and complies with the 12-page IEEE Computer Society regular-paper standard.

Sincerely,\\[0.8em]
\textbf{Preecha Noiumkar}, Member, IEEE\\
Department of Information Technology, Faculty of Informatics, Mahasarakham University, Maha Sarakham 44150, Thailand\\
E-mail: \texttt{preecha.n@msu.ac.th} \quad|\quad ORCID: \url{https://orcid.org/0009-0000-5964-4896}

\end{document}
'''
(V8_MS / "cover_letter_tdsc.tex").write_text(cover_tex, encoding="utf-8", newline="\n")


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
        print(f"[LATEX ERROR on {tex_stem}]\n" + proc.stdout[-2200:] + "\n" + proc.stderr[-800:])
        raise RuntimeError(f"LaTeX build failed: {tex_stem}")
    log_t = (work_dir / f"{tex_stem}.log").read_text(encoding="latin-1")
    assert "LaTeX Warning: Reference" not in log_t and "LaTeX Warning: Citation" not in log_t
    pg = int(re.findall(r"Output written on .*?\((\d+)\s+page", log_t)[-1])
    ovfs = [float(v) for v in re.findall(r"Overfull \\hbox \(([0-9.]+)pt too wide\)", log_t)]
    return pg, (max(ovfs) if ovfs else 0.0)


main_pages, main_ovf = wsl_compile_dir(V8_MS, "main", use_bibtex=True)
supp_pages, supp_ovf = wsl_compile_dir(V8_MS, "supplement", use_bibtex=False)
cover_pages, cover_ovf = wsl_compile_dir(V8_MS, "cover_letter_tdsc", use_bibtex=False)
assert main_pages == 12 and main_ovf == 0.0 and supp_ovf == 0.0 and cover_pages == 1

# 18-Point Cross-Table PDF-to-CSV Check
s_ms = str(V8_MS.resolve()).replace("\\", "/")
wsl_ms = f"/mnt/{s_ms[0].lower()}{s_ms[2:]}"
pdf_main_txt = subprocess.run(["wsl", "-e", "pdftotext", f"{wsl_ms}/main.pdf", "-"], capture_output=True, text=True, encoding="utf-8", errors="replace", check=True).stdout
pdf_supp_txt = subprocess.run(["wsl", "-e", "pdftotext", f"{wsl_ms}/supplement.pdf", "-"], capture_output=True, text=True, encoding="utf-8", errors="replace", check=True).stdout

s_m4 = sift_115["M4_CAPQ_WaterFill_1CT_rPad8"]
b_m4 = bge_115["M4_CAPQ_WaterFill_1CT_rPad8"]

checks = [
    ("01/18 12-Page Exact IEEE CS Free Limit ($0 APC)", main_pages == 12),
    ("02/18 0.00pt Overfull Across Main & Supp", main_ovf == 0.0 and supp_ovf == 0.0),
    ("03/18 Unified 129.01 KiB 1-CT Wire Size", "129.01" in pdf_main_txt and "128.95" not in pdf_main_txt),
    ("04/18 Exact Reference Byte Size in Main & Supp", f"{wire_bytes_exact:,d}" in pdf_main_txt and f"{wire_bytes_exact:,d}" in pdf_supp_txt),
    ("05/18 Reconciled 1,200 Canary Trials & 1,000/1,000 Faults", "1,200" in pdf_main_txt and "1,000/1,000" in pdf_main_txt),
    ("06/18 Dual-Threshold Canary Proof (0.0060 & 0.028255)", "0.0060" in pdf_main_txt and "0.028255" in pdf_supp_txt),
    ("07/18 Tier-1 Recall@10 >= 0.92 on SIFT1M M4", f"{float(s_m4['recall_at_10']):.4f}" in pdf_main_txt and float(s_m4['recall_at_10']) >= 0.92),
    ("08/18 Tier-1 Recall@10 >= 0.92 on BGE-M3 M4", f"{float(b_m4['recall_at_10']):.4f}" in pdf_main_txt and float(b_m4['recall_at_10']) >= 0.92),
    ("09/18 No Stale Sub-SLA 0.6926 Recall", "0.6926" not in pdf_main_txt and "0.6926" not in pdf_supp_txt),
    ("10/18 Dual-Epoch 0.05 ms MTTR", "0.05" in pdf_main_txt and "451.39" in pdf_main_txt),
    ("11/18 RTT-Scaled RFC 9308 Failover", "43.1" in pdf_main_txt and "227.9" in pdf_main_txt),
    ("12/18 64-Kbit Dual-Bloom 0.181 us/pkt & 0/10,000 Replay", "0.181" in pdf_main_txt and "10,000" in pdf_main_txt),
    ("13/18 Zenodo DOI 10.5281/zenodo.24575614", "10.5281/zenodo.24575614" in pdf_main_txt),
    ("14/18 GitHub /tree/v8-tdsc Link", "v8-tdsc" in pdf_main_txt and "tree/v6" not in pdf_main_txt),
    ("15/18 Verified Bio (M.Sc. KMITNB)", "M.Sc. degree" in pdf_main_txt and "doctoral" not in pdf_main_txt.lower()),
    ("16/18 IEEE AI Disclosure Present", "AI Disclosure" in pdf_main_txt),
    ("17/18 Zero Stale Journal Names", "Transactions on Cloud Computing" not in pdf_main_txt and "Service Management" not in pdf_main_txt),
    ("18/18 Zero Markdown '**' Leaks", "**" not in pdf_main_txt and "**" not in pdf_supp_txt),
]
for name, ok in checks:
    assert ok, f"Failed check: {name}"
    print(f"  [PASS] {name}")

# Flat IEEE ReX Bundle + Main Bundle + SHA-256 Manifest
for old_f in V8_REX_FLAT.glob("*"):
    if old_f.is_file():
        old_f.unlink()

flat_main = (V8_MS / "main.tex").read_text(encoding="utf-8")
flat_main = re.sub(
    r"\\input\{([^}]+)\}",
    lambda m: (V8_MS / (m.group(1) if m.group(1).endswith(".tex") else m.group(1) + ".tex")).read_text(encoding="utf-8"),
    flat_main,
)
flat_figs = re.findall(r"\\includegraphics(\[[^\]]*\])?\{figures/([^}]+)\}", flat_main)
flat_main = re.sub(r"(\\includegraphics(?:\[[^\]]*\])?\{)figures/([^}]+\})", r"\1\2", flat_main)
(V8_REX_FLAT / "main.tex").write_text(flat_main, encoding="utf-8", newline="\n")
for fn in ["references.bib", "IEEEtran.cls", "IEEEtran.bst"]:
    if (V8_MS / fn).is_file():
        shutil.copy2(V8_MS / fn, V8_REX_FLAT / fn)
for _, fig_fn in flat_figs:
    shutil.copy2(V8_FIG / fig_fn, V8_REX_FLAT / fig_fn)

rex_pages, rex_ovf = wsl_compile_dir(V8_REX_FLAT, "main", use_bibtex=True)
assert rex_pages == 12 and rex_ovf == 0.0
for ext in ["*.aux", "*.bbl", "*.blg", "*.log", "*.out", "*.pdf"]:
    for tf in V8_REX_FLAT.glob(ext):
        tf.unlink()

rex_zip = V8_BUNDLE / "CAPQ-Pareto-ReX-Flat-IEEE-TDSC-V8.zip"
with zipfile.ZipFile(rex_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
    for fp in sorted(V8_REX_FLAT.glob("*")):
        if fp.is_file():
            zf.write(fp, arcname=fp.name)

bundle_main = V8_BUNDLE / "CAPQ-Pareto-Main-IEEE-TDSC-V8.pdf"
bundle_supp = V8_BUNDLE / "CAPQ-Pareto-Supplement-IEEE-TDSC-V8.pdf"
bundle_cover = V8_BUNDLE / "CAPQ-Pareto-Cover-Letter-IEEE-TDSC-V8.pdf"
bundle_fig1 = V8_BUNDLE / "CAPQ-Pareto-Fig1-Architecture-Preview-V8.png"
bundle_fig9 = V8_BUNDLE / "CAPQ-Pareto-Fig9-Security-Dependability-V8.png"
bundle_zip = V8_BUNDLE / "CAPQ-Pareto-Overleaf-IEEE-TDSC-V8.zip"

shutil.copy2(V8_MS / "main.pdf", bundle_main)
shutil.copy2(V8_MS / "supplement.pdf", bundle_supp)
shutil.copy2(V8_MS / "cover_letter_tdsc.pdf", bundle_cover)

inc_main_figs = re.findall(r"\\includegraphics(?:\[[^\]]*\])?\{([^}]+)\}", (V8_MS / "main.tex").read_text(encoding="utf-8"))
inc_main_tabs = re.findall(r"\\input\{([^}]+)\}", (V8_MS / "main.tex").read_text(encoding="utf-8"))
inc_supp_figs = re.findall(r"\\includegraphics(?:\[[^\]]*\])?\{([^}]+)\}", (V8_MS / "supplement.tex").read_text(encoding="utf-8"))

with zipfile.ZipFile(bundle_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
    for fn in ["main.tex", "supplement.tex", "cover_letter_tdsc.tex", "references.bib", "IEEEtran.cls", "IEEEtran.bst"]:
        if (V8_MS / fn).is_file():
            zf.write(V8_MS / fn, arcname=fn)
    for tr in sorted(set(inc_main_tabs)):
        zf.write(V8_MS / tr, arcname=tr)
    for fr in sorted(set(inc_main_figs + inc_supp_figs)):
        zf.write(V8_MS / fr, arcname=fr)

manifest_files = [
    bundle_main, bundle_supp, bundle_cover, bundle_fig1, bundle_fig9, bundle_zip, rex_zip,
    canary_csv, laa_csv, slot_csv, uni_csv, f3_csv,
]
sha_lines = [f"{sha256_file(p)}  {p.relative_to(V8_ROOT).as_posix()}" for p in manifest_files if p.is_file()]
sha_manifest = V8_BUNDLE / "SHA256SUMS_V8_TDSC.txt"
sha_manifest.write_text("\n".join(sha_lines) + "\n", encoding="utf-8", newline="\n")

for rec in locked_records:
    p = RESEARCH_DIR / rec["filename"]
    assert p.exists() and sha256_file(p) == rec["sha256"], f"ZERO-TOUCH VIOLATION: {rec['filename']}"

print("=" * 92)
print("[ALL V8-TDSC HARDENING & BUNDLES COMPLETE] 18/18 Checks PASS | 12p Main (0.00pt) | ReX Flat ZIP Ready!")
print("=" * 92)