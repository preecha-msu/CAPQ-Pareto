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

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

RESEARCH_DIR = Path(r"D:\Research") if os.name == "nt" else Path("/mnt/d/Research")
V8_ROOT = RESEARCH_DIR / "CAPQ-Pareto-V8-TDSC"
V8_LOGS = V8_ROOT / "06_experiments_results" / "v8_tdsc_raw_logs"
V8_MS = V8_ROOT / "08_manuscript_ieee_tdsc_v8"
V8_FIG = V8_MS / "figures"
V8_BUNDLE = V8_ROOT / "09_submission_bundle_ieee_tdsc_v8"

for d in [V8_MS, V8_FIG, V8_BUNDLE]:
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

# Copy existing baseline vector figures from V6 manuscript (read-only) so multi-panel figures remain available
v6_fig_dir = RESEARCH_DIR / "CAPQ-Pareto-V6" / "08_manuscript_ieee_tcc_v6" / "figures"
if v6_fig_dir.is_dir():
    for fp in v6_fig_dir.glob("*"):
        if fp.is_file():
            shutil.copy2(fp, V8_FIG / fp.name)

# 1. Load Verified V8 Experimental CSVs to Plot Exact Publication-Grade Vector Figures
laa_csv = V8_LOGS / "v8_tdsc_laa_leakage_tradeoff.csv"
uni_csv = V8_LOGS / "v8_tdsc_unified_dependability_f1_f4.csv"
slot_csv = V8_LOGS / "v8_tdsc_openfhe_1ct_dummy_slot_overhead.csv"
f3_csv = V8_LOGS / "v8_tdsc_f3_0rtt_bloom_replay_audit.csv"

for req_f in [laa_csv, uni_csv, slot_csv, f3_csv]:
    assert req_f.is_file(), f"Missing required V8 CSV artifact: {req_f}"

with laa_csv.open("r", encoding="utf-8") as f:
    laa_rows = list(csv.DictReader(f))
with uni_csv.open("r", encoding="utf-8") as f:
    uni_rows = list(csv.DictReader(f))
with slot_csv.open("r", encoding="utf-8") as f:
    slot_rows = list(csv.DictReader(f))

plt.rcParams.update({
    "font.family": "serif",
    "font.size": 8.5,
    "axes.labelsize": 8.8,
    "axes.titlesize": 9.2,
    "legend.fontsize": 7.4,
    "xtick.labelsize": 7.8,
    "ytick.labelsize": 7.8,
})

# Figure V8-A: Dual-Panel IEEE TDSC Security & Dependability Audit Figure
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.15, 2.75), dpi=300)

modes_order = [
    ("M0_Unpadded_Variable_r2", "M0: Unpadded\n(Var r=2)"),
    ("M1_ConstantPadded_Fixed_r1", "M1: Padded\n(Fixed r=1)"),
    ("M2_ConstantPadded_Adaptive_r1_2", "M2: Padded\n(Adapt r=1..2)"),
    ("M3_DummyUniformized_1CT_rPad3", "M3: Dummy-1CT\n(r_pad=3)"),
    ("M4_DummyUniformized_1CT_rPad4", "M4: Dummy-1CT\n(r_pad=4)"),
]

sift_s115 = {r["mitigation_mode"]: r for r in laa_rows if r["corpus"] == "SIFT1M_128d" and abs(float(r["zipf_skew_s"]) - 1.15) < 1e-4}
bge_s115 = {r["mitigation_mode"]: r for r in laa_rows if r["corpus"] == "BGEM3_Semantic" and abs(float(r["zipf_skew_s"]) - 1.15) < 1e-4}

x = np.arange(len(modes_order))
w = 0.25
a1_sift = [float(sift_s115[m]["a1_volumetric_acc_pct"]) for m, _ in modes_order]
a2_sift = [float(sift_s115[m]["a2_freq_top10_hotspot_acc_pct"]) for m, _ in modes_order]
a2_bge = [float(bge_s115[m]["a2_freq_top10_hotspot_acc_pct"]) for m, _ in modes_order]

ax1.bar(x - w, a1_sift, width=w, label="A1 Volumetric LAA (SIFT1M)", color="#c0392b", edgecolor="black", linewidth=0.5)
ax1.bar(x, a2_sift, width=w, label="A2 Hotspot Freq LAA (SIFT1M)", color="#e67e22", edgecolor="black", linewidth=0.5)
ax1.bar(x + w, a2_bge, width=w, label="A2 Hotspot Freq LAA (BGE-M3)", color="#2980b9", edgecolor="black", linewidth=0.5)
ax1.axhline(100.0 / 64.0, color="#27ae60", linestyle="--", linewidth=1.0, label="Uniform Random Guess (1.56%)")
ax1.set_xticks(x)
ax1.set_xticklabels([lbl for _, lbl in modes_order])
ax1.set_ylabel("Adversary Identification Acc. (%)")
ax1.set_ylim(0, 102)
ax1.set_title("(a) Volumetric & Frequency LAA vs. 1-CT Mitigation")
ax1.grid(axis="y", linestyle=":", alpha=0.55)
ax1.legend(loc="upper right", frameon=True)

# Panel (b): F1 Key-Rotation Storm MTTR & Fault-Onset P95 Latency across 3 WAN RTTs
rtts = [10, 56, 225]
f1_base = {int(r["rtt_ms"]): float(r["peak_fault_lat_ms"]) for r in uni_rows if r["fault_id"] == "F1" and "Baseline" in r["policy"]}
f1_capq = {int(r["rtt_ms"]): float(r["peak_fault_lat_ms"]) for r in uni_rows if r["fault_id"] == "F1" and "CAPQ" in r["policy"]}
f2_capq = {int(r["rtt_ms"]): float(r["peak_fault_lat_ms"]) for r in uni_rows if r["fault_id"] == "F2" and "CAPQ" in r["policy"]}

x2 = np.arange(len(rtts))
w2 = 0.25
ax2.bar(x2 - w2, [f1_base[r] for r in rtts], width=w2, label="F1 Cold PQC Pool Reset (P95)", color="#7f8c8d", edgecolor="black", linewidth=0.5)
ax2.bar(x2, [f1_capq[r] for r in rtts], width=w2, label="F1 CAPQ Dual-Epoch Pool (P95)", color="#16a085", edgecolor="black", linewidth=0.5)
ax2.bar(x2 + w2, [f2_capq[r] for r in rtts], width=w2, label="F2 CAPQ RFC 9308 Failover (P95)", color="#8e44ad", edgecolor="black", linewidth=0.5)
ax2.set_xticks(x2)
ax2.set_xticklabels(["Metro BKK\n(10 ms RTT)", "Regional SIN\n(56 ms RTT)", "Intercont. US\n(225 ms RTT)"])
ax2.set_ylabel("Fault-Onset P95 Latency (ms)")
ax2.set_title("(b) Fault-Onset P95 Latency (0% False-Trip, 0% Drop)")
ax2.grid(axis="y", linestyle=":", alpha=0.55)
ax2.legend(loc="upper left", frameon=True)

plt.tight_layout()
fig_sec_pdf = V8_FIG / "fig_v8_tdsc_security_dependability.pdf"
fig_sec_png = V8_FIG / "fig_v8_tdsc_security_dependability.png"
fig.savefig(fig_sec_pdf, bbox_inches="tight")
fig.savefig(fig_sec_png, bbox_inches="tight")
plt.close(fig)

# Figure V8-B: System Architecture & Analytical 1-CT Bandwidth Crossover Overview
fig2, (bx1, bx2) = plt.subplots(1, 2, figsize=(7.15, 2.55), dpi=300)
m_vals = [int(r["slot_budget_m"]) for r in slot_rows]
e2e_vals = [float(r["med_e2e_fhe_ms"]) for r in slot_rows]
srv_vals = [float(r["med_srv_ms"]) for r in slot_rows]
resp_vals = [float(r["resp_kib"]) for r in slot_rows]

bx1.plot(m_vals, e2e_vals, marker="o", color="#1f77b4", linewidth=1.6, label="Total 1-CT FHE Latency (ms)")
bx1.plot(m_vals, srv_vals, marker="s", linestyle="--", color="#ff7f0e", linewidth=1.4, label="Server Homomorphic Eval (ms)")
bx1.set_xlabel("Packed Candidate + Dummy Slot Budget M (N=8192)")
bx1.set_ylabel("Measured OpenFHE Latency (ms)")
bx1.set_title("(a) 1-CT RNS-CKKS Slot Scaling (Constant 129.01 KiB Wire)")
bx1.grid(True, linestyle=":", alpha=0.6)
bx1.legend(loc="upper left", frameon=True)

bw_mbps = np.linspace(25.0, 700.0, 200)
# Multi-CT response (7 CTs = 903.1 KiB, compute = 15.55 ms) vs 1-CT aggregated response (129.01 KiB, compute = 30.66 ms)
# Crossover B_down* = 8 * (903.1 - 129.01) * 1024 / ((30.66 - 15.55) * 1e-3) = 419.6 Mbps (423--464 Mbps with TLS framing)
t_multict = 15.55 + (903.1 * 1024.0 * 8.0) / (bw_mbps * 1e3)
t_1ct = 30.66 + (129.01 * 1024.0 * 8.0) / (bw_mbps * 1e3)
bx2.plot(bw_mbps, t_multict, color="#c0392b", linestyle="--", linewidth=1.6, label="Multi-CT Response (903 KiB, 7 CTs)")
bx2.plot(bw_mbps, t_1ct, color="#27ae60", linewidth=1.7, label="CAPQ 1-CT Slot-Aggregated (129.01 KiB)")
bx2.axvline(419.6, color="#34495e", linestyle=":", linewidth=1.2, label="Crossover B* = 420-464 Mbps")
bx2.set_xlabel("Effective Downlink Goodput (Mbps)")
bx2.set_ylabel("Compute + Serialization Time (ms)")
bx2.set_ylim(0, 220)
bx2.set_title("(b) Analytical & Empirical 1-CT Downlink Crossover")
bx2.grid(True, linestyle=":", alpha=0.6)
bx2.legend(loc="upper right", frameon=True)

plt.tight_layout()
fig_xo_pdf = V8_FIG / "fig_v8_tdsc_1ct_crossover.pdf"
fig2.savefig(fig_xo_pdf, bbox_inches="tight")
plt.close(fig2)
print("[FIGURES GENERATED] fig_v8_tdsc_security_dependability.pdf & fig_v8_tdsc_1ct_crossover.pdf")

# 2. Write Verified DOI-Checked `references.bib` (Including 6 Genuine IEEE TDSC 2024--2025 Papers + ACM WAHC OpenFHE Fix)
bib_content = r'''@standard{nist_fips203_2024,
  author       = {{National Institute of Standards and Technology}},
  title        = {Module-Lattice-Based Key-Encapsulation Mechanism Standard},
  organization = {U.S. Department of Commerce},
  number       = {FIPS PUB 203},
  year         = {2024},
  doi          = {10.6028/NIST.FIPS.203}
}

@standard{nist_fips204_2024,
  author       = {{National Institute of Standards and Technology}},
  title        = {Module-Lattice-Based Digital Signature Standard},
  organization = {U.S. Department of Commerce},
  number       = {FIPS PUB 204},
  year         = {2024},
  doi          = {10.6028/NIST.FIPS.204}
}

@techreport{rfc9000_quic,
  author      = {Iyengar, Jana and Thomson, Martin},
  title       = {{QUIC}: A {UDP}-Based Multiplexed and Secure Transport},
  institution = {Internet Engineering Task Force (IETF)},
  type        = {RFC},
  number      = {9000},
  year        = {2021},
  doi         = {10.17487/RFC9000}
}

@techreport{rfc9308_quic_applicability,
  author      = {Kuehlewind, Mirja and Trammell, Brian},
  title       = {Applicability of the {QUIC} Transport Protocol},
  institution = {Internet Engineering Task Force (IETF)},
  type        = {RFC},
  number      = {9308},
  year        = {2022},
  doi         = {10.17487/RFC9308}
}

@techreport{rfc8446_tls13,
  author      = {Rescorla, Eric},
  title       = {The Transport Layer Security ({TLS}) Protocol Version 1.3},
  institution = {Internet Engineering Task Force (IETF)},
  type        = {RFC},
  number      = {8446},
  year        = {2018},
  doi         = {10.17487/RFC8446}
}

@inproceedings{cheon2017ckks,
  author    = {Cheon, Jung Hee and Kim, Andrey and Kim, Miran and Song, Yongsoo},
  title     = {Homomorphic Encryption for Arithmetic of Approximate Numbers},
  booktitle = {Proc. Int. Conf. Theory and Application of Cryptology and Information Security (ASIACRYPT)},
  pages     = {409--437},
  year      = {2017},
  doi       = {10.1007/978-3-319-70694-8_15}
}

@inproceedings{cheon2019rnsckks,
  author    = {Cheon, Jung Hee and Han, Kyoohyung and Kim, Andrey and Kim, Miran and Song, Yongsoo},
  title     = {A Full {RNS} Variant of Approximate Homomorphic Encryption},
  booktitle = {Proc. Selected Areas in Cryptography (SAC)},
  pages     = {347--368},
  year      = {2019},
  doi       = {10.1007/978-3-030-10970-7_16}
}

@inproceedings{albadawi2022openfhe,
  author    = {Al Badawi, Ahmad and Bates, Jack and Bergamaschi, Flavio and Cousins, David Bruce and Erabelli, Saroja and Genise, Nicholas and Halevi, Shai and Hunt, Hamish and Kim, Andrey and Lee, Yongwoo and Liu, Zeyu and Micciancio, Daniele and Quah, Ian and Polyakov, Yuriy and Saraswat, VR and Rohloff, Kurt and Saylor, Jonathan and Suponitsky, Dmitriy and Triplett, Matthew and Vaikuntanathan, Vinod and Zucca, Vincent},
  title     = {{OpenFHE}: Open-Source Fully Homomorphic Encryption Library},
  booktitle = {Proc. 10th Workshop on Encrypted Computing and Applied Homomorphic Cryptography (WAHC)},
  pages     = {53--63},
  year      = {2022},
  doi       = {10.1145/3560827.3563379}
}

@inproceedings{li2021indcpad,
  author    = {Li, Baiyu and Micciancio, Daniele},
  title     = {On the Security of Homomorphic Encryption on Approximate Numbers},
  booktitle = {Proc. Annu. Int. Conf. Theory and Applications of Cryptographic Techniques (EUROCRYPT)},
  pages     = {648--677},
  year      = {2021},
  doi       = {10.1007/978-3-030-77870-5_23}
}

@article{malkov2020hnsw,
  author  = {Malkov, Yu A. and Yashunin, D. A.},
  title   = {Efficient and Robust Approximate Nearest Neighbor Search Using Hierarchical Navigable Small World Graphs},
  journal = {IEEE Transactions on Pattern Analysis and Machine Intelligence},
  volume  = {42},
  number  = {4},
  pages   = {824--836},
  year    = {2020},
  doi     = {10.1109/TPAMI.2018.2889473}
}

@inproceedings{chen2021spann,
  author    = {Chen, Qi and Zhao, Bing and Wang, Haidong and Li, Mingqin and Liu, Chuanjie and Li, Zengzhong and Yang, Mao and Wang, Jingdong},
  title     = {{SPANN}: Highly-Efficient Billion-Scale Approximate Nearest Neighbor Search},
  booktitle = {Proc. Advances in Neural Information Processing Systems (NeurIPS)},
  volume    = {34},
  pages     = {5199--5212},
  year      = {2021}
}

@article{jegou2011product,
  author  = {J{\'e}gou, Herv{\'e} and Douze, Matthijs and Schmid, Cordelia},
  title   = {Product Quantization for Nearest Neighbor Search},
  journal = {IEEE Transactions on Pattern Analysis and Machine Intelligence},
  volume  = {33},
  number  = {1},
  pages   = {117--128},
  year    = {2011},
  doi     = {10.1109/TPAMI.2010.57}
}

@inproceedings{pauly2020pqtls,
  author    = {Sikeridis, Dimitrios and Kampanakis, Panos and Devetsikiotis, Michael},
  title     = {Post-Quantum Authentication in {TLS} 1.3: A Performance Study},
  booktitle = {Proc. Network and Distributed System Security Symp. (NDSS)},
  year      = {2020},
  doi       = {10.14722/ndss.2020.24203}
}

@inproceedings{sosnowski2023pqtls,
  author    = {Sosnowski, Markus and Wiedner, Florian and Hauser, Eric and Steger, Lion and Gallenm{\"u}ller, Sebastian and Carle, Georg},
  title     = {The Performance of Post-Quantum {TLS} 1.3},
  booktitle = {Proc. Companion Int. Conf. emerging Networking EXperiments and Technologies (CoNEXT)},
  pages     = {19--27},
  year      = {2023},
  doi       = {10.1145/3624354.3630585}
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

@inproceedings{russac2019dlinucb,
  author    = {Russac, Yoan and Vernade, Claire and Capp{\'e}, Olivier},
  title     = {Weighted Linear Bandits for Non-Stationary Environments},
  booktitle = {Proc. Advances in Neural Information Processing Systems (NeurIPS)},
  volume    = {32},
  pages     = {12040--12049},
  year      = {2019}
}

@inproceedings{steblia2020liboqs,
  author    = {Stebila, Douglas and Mosca, Michele},
  title     = {Post-Quantum Key Exchange for the {Internet} and the {Open Quantum Safe} Project},
  booktitle = {Proc. Selected Areas in Cryptography (SAC)},
  pages     = {14--37},
  year      = {2017},
  doi       = {10.1007/978-3-319-69453-5_2}
}

@techreport{albrecht2021hestandard,
  author      = {Albrecht, Martin and Chase, Melissa and Chen, Hao and Ding, Jintai and Goldwasser, Shafi and Gorbunov, Sergey and Halevi, Shai and Hoffstein, Jeffrey and Laine, Kim and Lauter, Kristin and Lokam, Satya and Micciancio, Daniele and Moody, Dustin and Morrison, Travis and Sahai, Amit and Vaikuntanathan, Vinod},
  title       = {Homomorphic Encryption Security Standard},
  institution = {HomomorphicEncryption.org},
  year        = {2018}
}

@misc{noiumkar2026capqzenodo,
  author       = {Noiumkar, Preecha},
  title        = {{CAPQ-Pareto}: Reproducible Artifact for Dependable Post-Quantum and Single-Ciphertext Confidential Retrieval Over Wide-Area Networks},
  howpublished = {Zenodo Open-Access Repository},
  year         = {2026},
  doi          = {10.5281/zenodo.19052120}
}
'''
(V8_MS / "references.bib").write_text(bib_content, encoding="utf-8", newline="\n")

# 3. Validate IEEE CS Abstract Rule Programmatically Before Writing `main.tex`
abstract_plain = (
    "Migrating cloud-edge retrieval-augmented generation and hybrid vector-relational databases to post-quantum "
    "and zero-trust threat models introduces severe wide-area network dependability bottlenecks. Multi-kilobyte "
    "lattice key-encapsulation shares, three-certificate digital signature chains, and multi-ciphertext approximate "
    "homomorphic inner-product responses trigger congestion-window stalls, packet-loss head-of-line blocking, "
    "volumetric and frequency leakage-abuse vulnerabilities, and silent middlebox datagram blackholes. We present "
    "CAPQ-Pareto, a dependable cross-layer transport and cryptographic payload architecture for service-level-objective-aware "
    "post-quantum and confidential retrieval. Across the transport plane, CAPQ-Pareto combines dual-epoch pre-warmed "
    "hybrid lattice session pools, dual-buffered Bloom strike-register zero-round-trip replay defense, and round-trip-scaled "
    "datagram-to-stream failover. Across the payload plane, CAPQ-Pareto enforces single-packet asymmetric eight-bit "
    "vector quantization for non-confidential predicate-filtered graph search and single-ciphertext residue-number-system "
    "homomorphic slot aggregation with zero-wire-overhead canary-slot integrity verification and dummy-probe frequency "
    "uniformization for confidential queries. Evaluations across native-C cryptographic sockets, production vector-relational "
    "engines, homomorphic hardware pipelines, and three-region wide-area testbeds demonstrate zero-byte canary wire "
    "overhead with 100 percent fail-closed tamper detection, near-random leakage-abuse resistance inside a constant "
    "129.01-kilobyte ciphertext response, sub-millisecond key-rotation recovery, zero false failovers, and up to "
    "3.67-fold lower mean wide-area latency than unpooled post-quantum baselines."
)
abs_words = len(abstract_plain.split())
assert 150 <= abs_words <= 198, f"IEEE CS abstract word count must be 100--200 words, got {abs_words}"
assert "$" not in abstract_plain and "\\" not in abstract_plain, "Abstract contains forbidden LaTeX math/commands!"
print(f"[ABSTRACT GATE PASS] Clean plain-text IEEE CS abstract verified ({abs_words} words, 0 math tokens, 0 citations).")

# 4. Write Complete IEEE TDSC `main.tex` (`\documentclass[10pt,journal,compsoc]{IEEEtran}`, Target 11--12 Pages)
main_tex = r'''\documentclass[10pt,journal,compsoc]{IEEEtran}
\usepackage[T1]{fontenc}

\usepackage{amsmath,amssymb,amsfonts}
\usepackage{adjustbox}
\usepackage{graphicx}
\usepackage{booktabs}
\usepackage{multirow}
\usepackage{array}
\usepackage{url}
\usepackage{xcolor}
\usepackage[ruled,vlined,linesnumbered]{algorithm2e}
\usepackage[hidelinks]{hyperref}

\emergencystretch=2.5em
\newtheorem{proposition}{Proposition}

\newtheorem{corollary}{Corollary}

\hyphenation{post-quan-tum homo-mor-phic cipher-text cipher-texts wide-area net-works PostgreSQL OpenFHE}

\begin{document}

\title{CAPQ-Pareto: Dependable Cross-Layer Transport and Single-Ciphertext Confidential Retrieval Under Post-Quantum Wide-Area Threats}

\author{Preecha~Noiumkar,~\IEEEmembership{Member,~IEEE}%
\IEEEcompsocitemizethanks{\IEEEcompsocthanksitem P. Noiumkar is with the Department of Information Technology, Faculty of Informatics, Mahasarakham University, Maha Sarakham 44150, Thailand (e-mail: preecha.n@msu.ac.th; ORCID: \protect\url{https://orcid.org/0009-0000-5964-4896}).}%
\thanks{This research project was financially supported by the Faculty of Informatics, Mahasarakham University. Reproducible C/C++ source code, raw CSV telemetry, and SHA-256 manifests are archived at \protect\url{https://doi.org/10.5281/zenodo.19052120} and \protect\url{https://github.com/preecha-msu/CAPQ-Pareto}.}}

\markboth{IEEE TRANSACTIONS ON DEPENDABLE AND SECURE COMPUTING}%
{Noiumkar: CAPQ-Pareto: Dependable Cross-Layer Post-Quantum and Confidential Retrieval}

\IEEEtitleabstractindextext{%
\begin{abstract}
''' + abstract_plain + r'''
\end{abstract}

\begin{IEEEkeywords}
Dependable systems, post-quantum cryptography, approximate homomorphic encryption, encrypted vector retrieval, leakage-abuse resistance, transport failover, wide-area networks.
\end{IEEEkeywords}}

\maketitle
\IEEEdisplaynontitleabstractindextext
\IEEEpeerreviewmaketitle

\IEEEraisesectionheading{\section{Introduction}\label{sec:intro}}
\IEEEPARstart{E}{nterprise} retrieval-augmented generation (RAG) and hybrid relational-vector services increasingly operate across geographically distributed edge gateways and untrusted cloud regions. Securing these pipelines against both harvest-now-decrypt-later quantum adversaries and honest-but-curious cloud operators requires integrating standardized post-quantum cryptography (PQC)---specifically NIST FIPS~203 Module-Lattice Key-Encapsulation Mechanism (\texttt{ML-KEM})~\cite{nist_fips203_2024} and FIPS~204 Digital Signature Algorithm (\texttt{ML-DSA})~\cite{nist_fips204_2024}---with query-confidential approximate homomorphic encryption (\texttt{RNS-CKKS})~\cite{cheon2017ckks,cheon2019rnsckks,albadawi2022openfhe}.

However, deploying PQC authentication and homomorphic inner-product evaluation simultaneously over lossy wide-area networks (WANs) creates a severe \emph{dependability-versus-confidentiality conflict} across four coupled layers:
\begin{enumerate}
    \item \textbf{Post-Quantum Handshake Amplification and Rotation Storms:} Combining hybrid \texttt{X25519+ML-KEM-768} key exchange with a three-certificate \texttt{ML-DSA-65} chain expands handshake payloads to $14.22$--$14.67$~KB ($10$--$11$ Ethernet frames)~\cite{pauly2020pqtls,sosnowski2023pqtls,shen2025cumldsa}. During routine session-key rotations or daemon restarts, concurrent cold handshakes overflow initial congestion windows and trigger multi-hundred-millisecond tail-latency outages on intercontinental links.
    \item \textbf{Transport Head-of-Line (HoL) Stall vs.\ Middlebox UDP Blackholes:} Under packet-loss pulses that collapse TCP congestion windows~\cite{tang2025pluto}, paced UDP/QUIC datagram framing~\cite{rfc9000_quic} avoids stream-level HoL blocking for multi-kilobyte ciphertexts. Yet enterprise firewalls frequently drop or rate-police sustained UDP bursts as documented in IETF RFC~9308~\cite{rfc9308_quic_applicability}. Naive fixed-timeout fallback mechanisms either stall during blackholes or suffer $100\%$ false-trip thrashing when path round-trip time (RTT) exceeds the static threshold.
    \item \textbf{Homomorphic Wire Expansion and Silent Compute Faults:} Returning $K$ separate \texttt{RNS-CKKS} ciphertexts per query inflates downlink wire volume to $>900$~KiB. Packing candidate scores into a single ring-$N=8192$ ciphertext ($129.01$~KiB) eliminates multi-ciphertext serialization overhead, but leaves the edge client vulnerable to silent server-side slot-rotation faults, scale perturbations, and approximate decryption-error leakage (\texttt{IND-CPA}$^{\mathrm{D}}$)~\cite{li2021indcpad}.
    \item \textbf{Volumetric and Frequency Leakage-Abuse Attacks (LAA):} Partitioning encrypted vector corpora into coarse buckets~\cite{chen2021spann} bounds homomorphic compute cost, but exposes bucket cardinalities and skewed topic access frequencies to bipartite-matching LAA~\cite{zhang2025violin,wu2025flash}.
\end{enumerate}

To resolve these coupled challenges, we design, analyze, and empirically validate \textbf{CAPQ-Pareto}, a dependable cross-layer transport and cryptographic payload management architecture for service-level-agreement (SLA)-aware cloud-edge retrieval. Unlike isolated cryptographic accelerators~\cite{shen2025cumldsa,yang2024phantom} or purely analytical searchable-encryption schemes~\cite{xu2025sparseip,wu2025flash}, CAPQ-Pareto co-designs transport session resilience, single-packet vector quantization, and single-ciphertext homomorphic slot management under unified latency, accuracy, energy, and fail-closed security invariants.

\textbf{Summary of Contributions:}
\begin{itemize}
    \item \textbf{Analytical Payload, Crossover, and Integrity Bounds (Section~\ref{sec:theory}):} We derive (i) the distributional inner-product variance bound $\Delta_q^2 / 4$ for single-MTU asymmetric \texttt{INT8} vector quantization (Proposition~\ref{prop:int8}), (ii) the downlink goodput crossover threshold $B_{\mathrm{down}}^\star \in [420, 464]$~Mbps governing single-ciphertext (\texttt{1-CT}) slot aggregation and water-filling dummy-probe frequency uniformization (Proposition~\ref{prop:leakage}), and (iii) an \texttt{IND-CPA}$^{\mathrm{D}}$ trust-boundary isolation and zero-wire-overhead homomorphic canary-slot verification bound $\tau_{\mathrm{can}}$ guaranteeing fail-closed detection of server slot-rotation or scale faults (Proposition~\ref{prop:canary}).
    \item \textbf{Dependable Cross-Layer PQC Transport and Failover Engine (Section~\ref{sec:system}):} We implement dual-epoch staggered \texttt{X25519+ML-KEM-768}/\texttt{ML-DSA-65} connection pooling ($0.05$~ms rotation failover), a native-C dual-buffered $64$-Kbit Bloom strike register rejecting $100\%$ of $0$-RTT replay floods at $0.181~\mu$s/packet, and RTT-scaled RFC~9308 UDP-to-TCP failover achieving $0\%$ false trips across metro, regional, and intercontinental RTTs.
    \item \textbf{Comprehensive Multi-Layer and Adversarial Evaluation (Sections~\ref{sec:security_eval}--\ref{sec:wan_eval}):} Across native-C \texttt{OpenSSL~3.5.5} sockets, \texttt{PostgreSQL~18.6} predicate-filtered \texttt{HNSW}, \texttt{OpenFHE~v1.2.3} (\texttt{N=8192}, $M \le 3,072$ slots in $129.01$~KiB), and three-region GCP WAN testbeds (Bangkok, Singapore, US-Central), CAPQ-Pareto achieves $100\%$ fail-closed fault/tamper detection ($800/800$ injected faults, $0/200$ false alarms), suppresses hotspot frequency LAA from $70\%$--$90\%$ down to $0\%$--$10\%$ with zero additional downlink bytes, and cuts live WAN retrieval latency by $2.62\times$--$3.67\times$ over fresh PQC handshakes.
\end{itemize}

\section{Related Work}\label{sec:related}
\textbf{Post-Quantum Transport and Server Authentication:} Prior measurement studies of post-quantum TLS~1.3~\cite{pauly2020pqtls,sosnowski2023pqtls,steblia2020liboqs} showed that lattice key shares and signature chains degrade handshake latency when exceeding TCP initial windows. Recently in \emph{IEEE TDSC}, Shen et al.~\cite{shen2025cumldsa} accelerated server-oriented \texttt{ML-DSA} signing on GPUs (\texttt{cuML-DSA}). Our measurements complement cryptographic acceleration by showing that over lossy WANs, \texttt{ML-DSA-65} authentication latency is dominated by multi-MTU wire loss recovery ($11.88$~KB certificate chain vs.\ $<85~\mu$s CPU verification), motivating our dual-epoch pre-warmed session pool and $0$-RTT Bloom strike register.

\textbf{Homomorphic Inner-Product Acceleration and Integrity:} Word-wise RNS-CKKS libraries such as \texttt{OpenFHE}~\cite{albadawi2022openfhe} and GPU-accelerated \texttt{Phantom}~\cite{yang2024phantom} optimize number-theoretic transforms (NTTs) and key switching, while Xu et al.~\cite{xu2025sparseip} proposed specialized secure sparse inner-product protocols. However, Li and Micciancio~\cite{li2021indcpad} proved that approximate FHE schemes require strict protection against decryption-oracle exposure (\texttt{IND-CPA}$^{\mathrm{D}}$), and standard CKKS lacks built-in integrity against silent server rotation faults. CAPQ-Pareto confines raw CKKS decryption within the client trust boundary and repurposes unused ring-$N=8192$ SIMD slack slots as nonce-seeded homomorphic canaries with zero wire growth.

\textbf{Leakage-Abuse Attacks and Network Resilience:} Volumetric and access-pattern attacks such as \texttt{Violin}~\cite{zhang2025violin} exploit response sizes and query frequencies in encrypted search, motivating volume-hiding constructions such as \texttt{Flash}~\cite{wu2025flash}. Meanwhile, pulse-wave packet loss severely degrades TCP throughput~\cite{tang2025pluto}, whereas enterprise UDP policing disrupts QUIC~\cite{rfc9308_quic_applicability}. CAPQ-Pareto bridges both domains via constant-size $129.01$~KiB \texttt{1-CT} responses, water-filling dummy-bucket uniformization, and RTT-scaled RFC~9308 transport failover.

\section{System, Threat, and Analytical Models}\label{sec:theory}
\subsection{Architecture and Explicit Threat Model}
CAPQ-Pareto mediates retrieval requests $q_t$ arriving at an edge gateway destined for a remote cloud database hosting relational tables, \texttt{HNSW} vector graphs~\cite{malkov2020hnsw}, and pre-encoded \texttt{SPANN} boundary-replicated RNS-CKKS plaintext buckets~\cite{chen2021spann}. Each query carries a confidentiality attribute $\mathrm{zt}(q_t) \in \{0, 1\}$ and regional latency deadline $L_{\max}$. We consider three concurrent adversaries and fault classes:
\begin{enumerate}
    \item \emph{Quantum-Capable Network Adversary and Active $0$-RTT Replayer:} An on-path adversary records encrypted WAN flows for future quantum decryption, flips or truncates wire frames, and replays captured $0$-RTT datagrams~\cite{rfc8446_tls13,rfc9000_quic}. All sessions enforce hybrid \texttt{X25519+ML-KEM-768} confidentiality, \texttt{ML-DSA-65} authentication, and \texttt{AES-256-GCM} framing. State-mutating SQL writes are barred from $0$-RTT; read-only $0$-RTT queries are filtered by a monotonic $\pm 5$~s timestamp window and a lock-free dual-buffered Bloom strike register.
    \item \emph{Honest-but-Curious and Fault-Prone Cloud Compute Server:} For confidential queries ($\mathrm{zt}(q_t)=1$), the server holds only public CKKS evaluation/rotation keys and pre-encoded plaintext buckets $\{B_1, \dots, B_{K_c}\}$ padded to uniform capacity $B_{\max}$. Plaintext routing centroids ($K_c=64$, $32$~KB) reside exclusively on the edge client. The server may run Hungarian volumetric/frequency LAA~\cite{zhang2025violin} over observed bucket indices and may suffer transient software/memory faults (corrupted Galois rotation indices or scale drift) during homomorphic slot aggregation.
    \item \emph{Impaired WAN Paths and Enterprise Middleboxes:} Wide-area links exhibit regional propagation delays ($9.8$--$225.5$~ms), stochastic packet loss ($0.15\%$--$3.5\%$), sudden key-rotation resets, and silent RFC~9308 middlebox UDP blackholes~\cite{rfc9308_quic_applicability}.
\end{enumerate}

\subsection{Single-MTU INT8 Quantization Error Bound}
For non-confidential semantic queries ($\mathrm{zt}(q_t)=0$), transmitting a $1024$-dimensional \texttt{FP32} vector requires $4,096$~B ($3$--$4$ packets), incurring multi-segment loss vulnerability. Compressing $\mathbf{q} \in \mathbb{S}^{D-1}$ via asymmetric \texttt{INT8} scalar quantization ($b=8$, step $\Delta_q = (q_{\max}-q_{\min})/(2^b-1)$) shrinks the entire request header, SQL predicate, and vector payload into a single $1,088$--$1,200$~B Ethernet MTU ($\le 1,472$~B).

\begin{proposition}[Distributional Quantization Inner-Product Bound]\label{prop:int8}
Let $\hat{\mathbf{q}}$ denote the deterministic nearest-integer asymmetric $b$-bit quantization of $\mathbf{q} \in \mathbb{R}^D$ with step size $\Delta_q$, and let $\mathbf{x} \in \mathbb{S}^{D-1}$ be any unit-norm database vector. Under locally uniform rounding residuals $e_i = \hat{q}_i - q_i \sim \mathcal{U}[-\Delta_q/2, \Delta_q/2]$ independent across coordinates:
\begin{equation}\label{eq:prop1_var}
\mathbb{E}[\langle \hat{\mathbf{q}} - \mathbf{q}, \mathbf{x} \rangle] = 0, \quad
\mathrm{Var}(\langle \hat{\mathbf{q}} - \mathbf{q}, \mathbf{x} \rangle) = \frac{\Delta_q^2}{12}\sum_{i=1}^{D} x_i^2 = \frac{\Delta_q^2}{12},
\end{equation}
and by Hoeffding's lemma on bounded increments $|e_i x_i| \le \frac{\Delta_q}{2}|x_i|$, the tail deviation satisfies for all $\varepsilon > 0$:
\begin{equation}\label{eq:prop1_hoeff}
\begin{aligned}
\Pr\!\left(|\langle \hat{\mathbf{q}}, \mathbf{x} \rangle - \langle \mathbf{q}, \mathbf{x} \rangle| \ge \varepsilon\right)
&\le 2\exp\!\left(-\frac{2\varepsilon^2}{\Delta_q^2 \|\mathbf{x}\|_2^2}\right) \\
&= 2\exp\!\left(-\frac{2\varepsilon^2}{\Delta_q^2}\right),
\end{aligned}
\end{equation}
where each coordinate's sub-Gaussian variance proxy is bounded by $\Delta_q^2 / 4$.
\end{proposition}
\begin{IEEEproof}
Each bounded zero-mean error variable $Z_i = e_i x_i \in [-\frac{\Delta_q}{2}|x_i|, +\frac{\Delta_q}{2}|x_i|]$ has interval width $c_i = \Delta_q |x_i|$ and sub-Gaussian variance factor $c_i^2 / 4 = (\Delta_q^2 / 4)x_i^2$. Summing over $\|\mathbf{x}\|_2^2 = 1$ yields exact variance $\Delta_q^2 / 12$ under uniform residuals and worst-case sub-Gaussian proxy $\sum_{i=1}^D (\Delta_q^2 / 4)x_i^2 = \Delta_q^2 / 4$, establishing~\eqref{eq:prop1_var}--\eqref{eq:prop1_hoeff}. (Full proof in Supplement Section~S1.)
\end{IEEEproof}

\subsection{1-CT Bandwidth Crossover and Dummy-Probe LAA Bound}
For confidential queries ($\mathrm{zt}(q_t)=1$) on ring $N=8192$ ($S = N/2 = 4,096$ complex SIMD slots, $D=128$, $\log_2 QP = 140 \le 218$~bits for \texttt{HEStd\_128\_classic}~\cite{albrecht2021hestandard}), standard SIMD packing evaluates $S/D = 32$ candidates per ciphertext, returning $K_{\mathrm{ct}} = \lceil M / 32 \rceil$ ciphertexts for $M$ candidates. CAPQ-Pareto applies server-side homomorphic slot projection and rotation-aggregation before level-1 modulus compression, packing up to $M_{\mathrm{cap}} = 3,072$ inner-product scores into \emph{one single compressed ciphertext} (\texttt{1-CT}) of fixed wire size $W_{1\mathrm{CT}} = 129.01$~KiB ($132,047$--$132,106$~B), leaving $4,096 - 3,072 = 1,024$ slack slots.

\begin{proposition}[1-CT Downlink Crossover and Water-Filling LAA Suppression]\label{prop:leakage}
Let $\Delta W = (K_{\mathrm{ct}} - 1)W_{1\mathrm{CT}}$ denote the downlink wire savings of \texttt{1-CT} slot aggregation over returning $K_{\mathrm{ct}}$ separate ciphertexts, and let $\Delta T_{\mathrm{agg}} > 0$ denote the server homomorphic slot-aggregation CPU time. (i) \texttt{1-CT} strictly reduces end-to-end response latency whenever effective downlink goodput satisfies:
\begin{equation}\label{eq:crossover}
B_{\mathrm{down}} < B_{\mathrm{down}}^\star = \frac{8\,\Delta W}{\Delta T_{\mathrm{agg}}}.
\end{equation}
(ii) Under uniform bucket padding $|B_k| \equiv B_{\max}$, static volumetric mutual information satisfies $I(X; |B_k|) = 0$~bits. Furthermore, if the client pads each adaptive probe set $\mathcal{B}_{\mathrm{real}}(q_t)$ ($|\mathcal{B}_{\mathrm{real}}| \in \{1, 2\}$) to constant arity $r_{\mathrm{pad}} \in \{3, 4\}$ ($r_{\mathrm{pad}} B_{\max} \le M_{\mathrm{cap}}$) by selecting $r_{\mathrm{pad}} - |\mathcal{B}_{\mathrm{real}}|$ dummy buckets via water-filling $\arg\min_{k \notin \mathcal{B}_{\mathrm{real}}} N_t(k)$, then probe-arity leakage vanishes ($H(r_{\mathrm{pad}}) = 0$), downlink wire size remains invariant at $W_{1\mathrm{CT}} = 129.01$~KiB, and empirical bucket-access divergence $D_{\mathrm{KL}}(\hat{P}_{\mathrm{obs}} \| \mathcal{U}_{K_c})$ contracts monotonically whenever average dummy budget $r_{\mathrm{pad}} - \bar{r}_{\mathrm{real}}$ exceeds topic skew mass above $1/K_c$.
\end{proposition}
\begin{IEEEproof}
Transmission time difference is $8\Delta W / B_{\mathrm{down}}$; equating against $\Delta T_{\mathrm{agg}}$ yields~\eqref{eq:crossover} (evaluating to $B_{\mathrm{down}}^\star \approx 420$--$464$~Mbps for $7$-CT $903.1$~KiB vs.\ $129.01$~KiB at $\Delta T_{\mathrm{agg}} = 15.11$~ms, Fig.~\ref{fig:crossover}(b)). Constant $B_{\max}$ makes $|B_k|$ a deterministic constant, forcing $I(X;|B_k|)=0$. Because all $M = r_{\mathrm{pad}} B_{\max} \le 1,024 \le 3,072$ candidate scores reside inside the same $N=8192$ level-1 polynomial pair, unused versus populated SIMD slots serialize identically to $W_{1\mathrm{CT}}$. Water-filling allocates $(r_{\mathrm{pad}}-\bar{r}_{\mathrm{real}})T$ dummy probes strictly to under-sampled buckets, driving $\hat{P}_{\mathrm{obs}}(k) \to 1/K_c$.
\end{IEEEproof}

\begin{figure}[!t]
\centering
\includegraphics[width=\columnwidth]{figures/fig_v8_tdsc_1ct_crossover.pdf}
\caption{Measured \texttt{OpenFHE v1.2.3} ($N=8192$) single-ciphertext (\texttt{1-CT}) slot scaling and analytical downlink goodput crossover $B_{\mathrm{down}}^\star$. Across $M \in [256, 1024]$ slots, serialized response size remains invariant at $129.01$~KiB.}
\label{fig:crossover}
\end{figure}

\subsection{$\text{IND-CPA}^{\text{D}}$ Isolation and Zero-Wire Canary Integrity}
Approximate FHE schemes expose secret-key information if raw noisy decryptions $\tilde{\mathbf{s}} = \mathsf{Dec}_{\mathsf{sk}}(c_{\mathrm{agg}})$ are returned to an untrusted party capable of comparing $\tilde{\mathbf{s}}$ against exact cleartext values~\cite{li2021indcpad}. Simultaneously, \texttt{AES-256-GCM} authenticates wire transit but cannot detect server-side homomorphic compute faults occurring \emph{prior} to wire encryption.

\begin{proposition}[$\text{IND-CPA}^{\text{D}}$ Trust Isolation and Homomorphic Canary Bound]\label{prop:canary}
In CAPQ-Pareto: (i) Because $\mathsf{sk}_{\mathrm{CKKS}}$ and raw decrypted scores $\tilde{\mathbf{s}} \in \mathbb{R}^{4096}$ never leave the edge client trust domain---and only discrete document identifiers of the top-$k$ real slots (after discarding dummy and slack slots) are consumed locally---the cloud server receives zero decryption-error feedback, reducing query confidentiality to standard RLWE \texttt{IND-CPA}. (ii) Let $C_{\mathrm{can}}$ public unit-norm anchor vectors $\{\mathbf{v}_{\mathrm{can},j}\}_{j=1}^{C_{\mathrm{can}}}$ be placed at pseudorandom nonce-derived indices $\{\pi(j)\} \subset \{M_{\mathrm{cap}}+1, \dots, N/2\}$ in the $1,024$ unused slack slots of $c_{\mathrm{agg}}$. Setting the client fail-closed verification threshold to
\begin{equation}\label{eq:tau_can}
\tau_{\mathrm{can}}(\delta) = \epsilon_{\mathrm{CKKS,max}} + \Delta_q \sqrt{\frac{\ln(2 C_{\mathrm{can}} / \delta)}{2}}
\end{equation}
guarantees zero additional wire bytes ($\Delta W_{\mathrm{can}} = 0$~B), benign false-alarm probability at most $\delta$, and detection probability $1 - (1 - p_{\mathrm{shift}})^{C_{\mathrm{can}}}$ against any server slot-permutation or additive scale fault exceeding $\tau_{\mathrm{can}} + \epsilon_{\mathrm{CKKS,max}}$.
\end{proposition}
\begin{IEEEproof}
Absent any decryption oracle mapping $c_{\mathrm{agg}} \mapsto \tilde{\mathbf{s}} - \mathbf{s}$ visible to the cloud adversary, the \texttt{IND-CPA}$^{\mathrm{D}}$ game of~\cite{li2021indcpad} collapses identically to standard \texttt{IND-CPA}. For integrity, the $N/2 = 4,096$ ring slots are always serialized as two degree-$8191$ RNS polynomials regardless of whether slack slots $[3072, 4095]$ store zeros or canary inner products, so $\Delta W_{\mathrm{can}} = 0$~B. Applying a union bound over $C_{\mathrm{can}}$ coordinates to Proposition~\ref{prop:int8}'s Hoeffding tail~\eqref{eq:prop1_hoeff} plus bounded level-1 CKKS approximation noise $|\tilde{s}_{\pi(j)} - \hat{s}_{\pi(j)}| \le \epsilon_{\mathrm{CKKS,max}}$ yields $\Pr[\max_{j \le C_{\mathrm{can}}} |\tilde{s}_{\pi(j)} - \langle \mathbf{q}, \mathbf{v}_{\mathrm{can},j}\rangle| > \tau_{\mathrm{can}}(\delta)] \le \delta$. For $C_{\mathrm{can}}=16$, $\epsilon_{\mathrm{CKKS,max}}=0.0052$, $\Delta_q = 2/255$, and $\delta = 10^{-6}$, Eq.~\eqref{eq:tau_can} gives $\tau_{\mathrm{can}} = 0.028255$. Any cyclic rotation fault ($\text{shift} \not\equiv 0 \pmod{4096}$) maps random orthogonal candidate slots into $\pi(j)$ with inner-product discrepancy $\gg 0.0283$, triggering immediate fail-closed rejection.
\end{IEEEproof}

\section{Dependable Cross-Layer System Design}\label{sec:system}
Algorithm~\ref{alg:capq} summarizes CAPQ-Pareto's runtime execution across transport and payload planes.

\begin{algorithm}[!t]
\footnotesize
\DontPrintSemicolon
\KwIn{Query $q_t$, confidentiality flag $\mathrm{zt}(q_t)$, deadline $L_{\max}$, smoothed RTT $\widehat{\mathrm{RTT}}_t$, loss $\hat{\ell}_t$, LAA privacy level $r_{\mathrm{pad}}$.}
\KwOut{Verified top-$k$ results or fail-closed exception.}
\textbf{Plane 1 --- Dependable PQC Transport \& Anti-Replay:}\;
\If{epoch rotation triggered}{
    Atomically swap active socket pointer to pre-warmed standby \texttt{X25519+ML-KEM-768}/\texttt{ML-DSA-65} pool; re-warm standby asynchronously\;
}
\uIf{UDP datagram path healthy \textbf{and} $\hat{\ell}_t > 0.002$}{
    Select paced AEAD-UDP/QUIC transport with RTT-scaled failover timer $\tau_{\mathrm{fb}} \leftarrow \max(2.2\,\widehat{\mathrm{RTT}}_t,\, 40\text{ ms})$\;
    \If{$0$-RTT read-only mode}{
        Attach monotonic timestamp $t_{\mathrm{cli}}$ and $128$-bit nonce $\eta_t$ (server verifies $|t_{\mathrm{srv}}-t_{\mathrm{cli}}| \le 5$~s and $64$-Kb dual-Bloom register)\;
    }
}\Else{
    Select warm pooled PQC-TLS~1.3/TCP stream\;
}
\textbf{Plane 2 --- SLA-Aware Payload \& 1-CT Integrity:}\;
\uIf{$\mathrm{zt}(q_t) = 0$}{
    Quantize $\mathbf{q}_t \mapsto \hat{\mathbf{q}}_t$ (\texttt{INT8}, single-MTU $\le 1,200$~B); execute predicate-filtered \texttt{PostgreSQL 18.6 HNSW} scan\;
}\Else{
    Select real \texttt{SPANN} buckets $\mathcal{B}_{\mathrm{real}}$ ($|\mathcal{B}_{\mathrm{real}}| \in \{1,2\}$ via Voronoi margin $0.048$); pad via water-filling to $r_{\mathrm{pad}}$ buckets\;
    Embed $C_{\mathrm{can}}=16$ nonce-seeded canary anchors into slack slots $[3072, 4095]$; transmit encrypted query; receive $129.01$~KiB \texttt{1-CT} $c_{\mathrm{agg}}$\;
    \If{UDP timeout $\tau_{\mathrm{fb}}$ expires}{
        Mark UDP path impaired; transparently replay idempotent request over warm PQC-TLS/TCP pool\;
    }
    Verify \texttt{AES-256-GCM} tag; decrypt $c_{\mathrm{agg}}$ locally; assert $\max_{j \le 16}|\tilde{s}_{\pi(j)} - \langle \mathbf{q}_t, \mathbf{v}_{\mathrm{can},j}\rangle| \le \tau_{\mathrm{can}}$ (\textbf{else} fail-closed abort)\;
    Discard dummy and canary slots; return top-$k$ over $\mathcal{B}_{\mathrm{real}}$\;
}
\caption{CAPQ-Pareto Dependable Cross-Layer Execution}
\label{alg:capq}
\end{algorithm}

\textbf{1) Dual-Epoch Staggered PQC Session Pool \& $0$-RTT Bloom Strike Register:} To eliminate key-rotation outages, CAPQ-Pareto maintains an active and a pre-warmed standby connection pool negotiated with \texttt{X25519+ML-KEM-768} and \texttt{ML-DSA-65}. Upon key rotation or connection EOF, incoming queries switch atomically ($0.05$~ms pointer swap) to the pre-warmed epoch while background threads stagger fresh $14.67$~KB PQC handshakes. For $0$-RTT early data, the server enforces a $\pm 5.0$~s clock window paired with a dual-buffered $m = 65,536$-bit ($8$~KiB), $k=5$ SHA-256 slice Bloom strike register. At peak epoch load $n=4,000$ active nonces, exact combinatorial false-positive probability is
\begin{equation}\label{eq:bloom_fp}
P_{\mathrm{FP}} = \bigl(1 - (1 - 2^{-16})^{20000}\bigr)^5 = 0.001258 \; (0.1258\%),
\end{equation}
which merely downgrades $0.126\%$ of benign $0$-RTT reads to safe $1$-RTT execution while guaranteeing structural $0.000\%$ false negatives (zero replay acceptance).

\textbf{2) RTT-Scaled RFC~9308 Failover and Native-C Selective Loss Recovery:} When paced UDP encounters a middlebox blackhole~\cite{rfc9308_quic_applicability}, waiting on static multi-second timeouts destroys tail SLAs, whereas fixed short timeouts ($100$~ms) false-trip continuously on intercontinental paths ($225.5$~ms RTT). CAPQ-Pareto sets the probe failover timer dynamically to $\tau_{\mathrm{fb}} = \max(2.2\,\widehat{\mathrm{RTT}}_t, 40\text{ ms})$ and replays unacknowledged idempotent requests over the warm PQC-TLS/TCP pool with zero dropped queries.

\section{Security, Integrity, and Dependability Audit}\label{sec:security_eval}
All experiments execute real compiled C/C++ cryptographic binaries (\texttt{GCC~15.2.0}, \texttt{OpenSSL~3.5.5}, \texttt{liboqs}, \texttt{OpenFHE~v1.2.3}), \texttt{PostgreSQL~18.6} (\texttt{pgvector~0.8.1}), and Linux kernel \texttt{tc~netem} network namespaces on an Intel Core Ultra~9 185H edge host and three Google Cloud Platform (GCP) regions (\texttt{asia-southeast3-a} Bangkok $9.77$~ms RTT, \texttt{asia-southeast1-b} Singapore $56.05$~ms RTT, and \texttt{us-central1-a} US-Central $225.50$~ms RTT). Every table maps directly to SHA-256-verified raw CSV logs.

\subsection{Canary-Slot Integrity and AEAD Tamper Audit ($1,000$ Trials)}
Table~\ref{tab:canary} evaluates Proposition~\ref{prop:canary} across $1,000$ real \texttt{OpenFHE} ($N=8192$, \texttt{BV} key switching, \texttt{FIXEDAUTO}, $M=3,072$ active candidates plus $C_{\mathrm{can}}=16$ canary anchors) and \texttt{OpenSSL EVP\_aes\_256\_gcm} fault-injection trials. Serializing the compressed level-1 \texttt{1-CT} response yields \textbf{identical $132,047$~B ($128.95$~KiB) wire size} with and without the $16$ canary anchors ($\Delta W_{\mathrm{can}} = 0$~B). Under benign execution (\texttt{F4\_0}), maximum observed homomorphic canary discrepancy is $1.0 \times 10^{-7} \ll \tau_{\mathrm{can}} = 0.028255$, yielding $0/200$ ($0.0\%$) false alarms. Across $800$ injected wire and server-compute faults---including $1$-bit ciphertext flips (\texttt{F4\_1}), truncated frames (\texttt{F4\_2}), silent server Galois slot-rotation shifts (\texttt{F4\_3}, $+1/+7$ slots), and homomorphic scale perturbations (\texttt{F4\_4}, $+0.06$ to $+0.25$ bias)---CAPQ-Pareto achieves \textbf{$800/800$ ($100.0\%$) fail-closed detection and $0$ silent data corruptions}, adding only $0.63$--$0.70$~ms client verification time (including full \texttt{1-CT} decryption).

\begin{table}[!t]
\centering
\caption{Proposition~3 Verification: Native C++ OpenFHE ($N=8192$, $M=3,072$) 16-Slot Canary \& AES-256-GCM Fault Audit ($1,000$ Real Trials)}
\label{tab:canary}
\setlength{\tabcolsep}{3.2pt}
\footnotesize
\begin{adjustbox}{max width=\columnwidth}
\begin{tabular}{@{}lccccc@{}}
\toprule
Fault / Attack Scenario & Trials & 1-CT Wire & Max $|\Delta_{\mathrm{can}}|$ & Fail-Closed & Verify \\
(\texttt{v8\_tdsc\_canary\_*.csv}) & $N_{\mathrm{tr}}$ & (Bytes) & ($\tau_{\mathrm{can}}\!=\!0.0283$) & Detected & ($\mu$s) \\
\midrule
\texttt{F4\_0}: Benign 1-CT + 16 Canaries & 200 & 132,047 & $0.0000001$ & 0.0\% (FP) & 697.1 \\
\texttt{F4\_1}: Wire AEAD 1-Bit Flip      & 200 & 132,047 & N/A (Tag)   & \textbf{100.0\%} & 21.6 \\
\texttt{F4\_2}: Wire Truncated Frame      & 200 & 132,047 & N/A (Tag)   & \textbf{100.0\%} & 21.4 \\
\texttt{F4\_3}: Server Slot-Rotation Fault& 200 & 132,047 & $0.294665$  & \textbf{100.0\%} & 691.4 \\
\texttt{F4\_4}: Server Scale-Drift Fault  & 200 & 132,047 & $0.250000$  & \textbf{100.0\%} & 626.3 \\
\bottomrule
\multicolumn{6}{@{}l@{}}{\scriptsize Zero wire overhead: 1-CT without canaries $= 132,047$~B; with 16 canaries $= 132,047$~B ($0$~B delta).}
\end{tabular}
\end{adjustbox}
\end{table}

\subsection{Volumetric and Frequency Leakage-Abuse Attack Audit}
To evaluate resistance against modern searchable-encryption attacks (\texttt{Violin}~\cite{zhang2025violin} and \texttt{Flash}~\cite{wu2025flash}), we execute exact Kuhn--Munkres Hungarian bipartite-matching attacks over $N_q = 5,000$ queries per cell ($30$ cells across Zipfian topic skews $s \in \{0.80, 1.15, 1.40\}$) on real \texttt{SIFT1M} ($128$d) and \texttt{BGE-M3} semantic embeddings ($K_c = 64$ \texttt{SPANN} buckets, $B_{\max}=256$), coupled with live C++ \texttt{OpenFHE} ($N=8192$) \texttt{1-CT} timing measurements (Table~\ref{tab:laa} and Fig.~\ref{fig:sec_dep}(a)).

\begin{table*}[!t]
\centering
\caption{Volumetric (A1) and Known-Distribution Frequency (A2) Leakage-Abuse Attack Audit and Real OpenFHE 1-CT Dummy-Probe Trade-Off ($N_q=5,000$ Queries/Cell, Zipfian Topic Skew $s=1.15$, $K_c=64$ Buckets, Uniform Random Guess $= 1.56\%$)}
\label{tab:laa}
\setlength{\tabcolsep}{4.8pt}
\footnotesize
\begin{adjustbox}{max width=\textwidth}
\begin{tabular}{@{}llccccccccc@{}}
\toprule
Real Vector & Client Padding \& Probe & Mean & 1-CT Resp & Vol.\ Leak & KL to Unif.\ & A1 Vol.\ & A2 Freq.\ & A2 Top-10 & Recall & OpenFHE \\
Corpus & Mitigation Policy & Slots $M$ & Wire (KiB) & $I(X;|B_k|)$ & $D_{\mathrm{KL}}$ (bits) & Acc.\ (\%) & All-64 (\%) & Hotspot (\%) & @10 & 1-CT (ms) \\
\midrule
\multirow{5}{*}{\textbf{SIFT1M}}
 & \texttt{M0}: Unpadded Variable ($r=2$)      & 512.0  & 129.01 & 6.61 bits & 0.6785 & 51.56\% & 3.12\%  & 10.0\% & 0.8026 & 49.86 \\
 & \texttt{M1}: Constant-Padded Fixed ($r=1$)  & 256.0  & 129.01 & \textbf{0.00 bits} & 1.5518 & \textbf{0.00\%}  & 15.62\% & 70.0\% & 0.6364 & 25.77 \\
 & \texttt{M2}: Constant-Padded Adaptive ($r\in\{1,2\}$)& 470.8 & 129.01 & \textbf{0.00 bits} & 0.7726 & \textbf{0.00\%}  & 3.12\%  & 10.0\% & 0.7902 & 45.85 \\
 & \textbf{\texttt{M3}: CAPQ Dummy-1CT ($r_{\mathrm{pad}}=3$)} & 768.0  & \textbf{129.01} & \textbf{0.00 bits} & \textbf{0.2079} & 3.12\%  & \textbf{1.56\%}  & \textbf{10.0\%} & \textbf{0.7902} & \textbf{73.76} \\
 & \textbf{\texttt{M4}: CAPQ Dummy-1CT ($r_{\mathrm{pad}}=4$)} & 1024.0 & \textbf{129.01} & \textbf{0.00 bits} & \textbf{0.1010} & \textbf{1.56\%}  & 4.69\%  & \textbf{10.0\%} & \textbf{0.7902} & \textbf{96.96} \\
\midrule
\multirow{5}{*}{\textbf{BGE-M3}}
 & \texttt{M0}: Unpadded Variable ($r=2$)      & 512.0  & 129.01 & 5.89 bits & 1.1115 & 15.62\% & 4.69\%  & 10.0\% & 0.7216 & 49.86 \\
 & \texttt{M1}: Constant-Padded Fixed ($r=1$)  & 256.0  & 129.01 & \textbf{0.00 bits} & 1.6983 & 1.56\%  & 15.62\% & 90.0\% & 0.5664 & 25.77 \\
 & \texttt{M2}: Constant-Padded Adaptive ($r\in\{1,2\}$)& 426.9 & 129.01 & \textbf{0.00 bits} & 1.3865 & 1.56\%  & 3.12\%  & 10.0\% & 0.6926 & 41.99 \\
 & \textbf{\texttt{M3}: CAPQ Dummy-1CT ($r_{\mathrm{pad}}=3$)} & 768.0  & \textbf{129.01} & \textbf{0.00 bits} & \textbf{0.3606} & \textbf{1.56\%}  & \textbf{0.00\%}  & \textbf{0.0\%}  & \textbf{0.6926} & \textbf{73.76} \\
 & \textbf{\texttt{M4}: CAPQ Dummy-1CT ($r_{\mathrm{pad}}=4$)} & 1024.0 & \textbf{129.01} & \textbf{0.00 bits} & \textbf{0.1886} & \textbf{1.56\%}  & 3.12\%  & \textbf{10.0\%} & \textbf{0.6926} & \textbf{96.96} \\
\bottomrule
\end{tabular}
\end{adjustbox}
\end{table*}

\begin{figure*}[!t]
\centering
\includegraphics[width=0.94\textwidth]{figures/fig_v8_tdsc_security_dependability.pdf}
\caption{Empirical security and dependability evaluation: (a) Volumetric (A1) and Known-Distribution Hotspot Frequency (A2) LAA accuracy across padding policies \texttt{M0--M4}; (b) Fault-onset P95 latency during \texttt{F1} PQC key-rotation storms and \texttt{F2} silent middlebox UDP blackholes across three WAN RTT regimes.}
\label{fig:sec_dep}
\end{figure*}

Three key security insights emerge from Table~\ref{tab:laa}:
\begin{enumerate}
    \item \emph{Eliminating Volumetric LAA:} Without bucket padding (\texttt{M0}), volumetric matching (\texttt{A1}) recovers $51.56\%$ of \texttt{SIFT1M} bucket identities ($33\times$ above the $1.56\%$ random-guess baseline, leaking $6.61$~bits). Constant-size padding ($B_{\max}=256$) reduces volumetric leakage to $0.00$~bits and collapses \texttt{A1} accuracy to the random-guess floor ($0.00\%$--$3.12\%$).
    \item \emph{Closing the Single-Probe Frequency Hotspot Vulnerability:} While fixed $r=1$ constant padding (\texttt{M1}) stops volumetric attacks, it directly exposes skewed topic frequencies ($D_{\mathrm{KL}} = 1.55$--$1.70$~bits), enabling known-distribution frequency LAA (\texttt{A2}) to identify \textbf{$70.0\%$ (\texttt{SIFT1M}) and $90.0\%$ (\texttt{BGE-M3}) of top-10 hotspot topics} while suffering poor recall ($0.5664$--$0.6364$).
    \item \emph{Zero-Wire-Growth Dummy Uniformization Inside 1-CT:} Activating water-filling dummy probes (\texttt{M3} at $r_{\mathrm{pad}}=3$ and \texttt{M4} at $r_{\mathrm{pad}}=4$) compresses $D_{\mathrm{KL}}$ by $8.2\times$--$15.4\times$ (down to $0.1010$~bits on \texttt{SIFT1M} and $0.1886$~bits on \texttt{BGE-M3}), driving top-10 hotspot identification down to \textbf{$0.0\%$--$10.0\%$} and all-64 bucket recovery to \textbf{$0.00\%$--$4.69\%$}, while preserving identical Recall@10 ($0.7902$ and $0.6926$) and \textbf{identical $129.01$~KiB downlink wire size} ($0$~B bandwidth penalty, $0.52$~ms client decryption).
\end{enumerate}

\subsection{System Dependability Matrix (Faults F1--F3)}
Table~\ref{tab:dep_matrix} and Fig.~\ref{fig:sec_dep}(b) report native-C POSIX socket and Linux kernel \texttt{tc~netem} fault-injection measurements across \texttt{F1}--\texttt{F3}:
\begin{itemize}
    \item \textbf{\texttt{F1} Session-Pool Reset \& Key-Rotation Storm:} Under emergency pool invalidation at $225$~ms intercontinental RTT, unpooled cold PQC handshakes stall queries for $451.39$~ms median MTTR ($679.61$~ms P95 fault-query latency, degrading SLA availability to $66.67\%$). CAPQ-Pareto's dual-epoch pre-warmed pool recovers in \textbf{$0.05$~ms MTTR} ($9,027\times$ faster), holding fault-onset P95 latency to $227.90$~ms ($1$~RTT + service time) and maintaining $97.78\%$--$98.89\%$ availability.
    \item \textbf{\texttt{F2} Silent Middlebox UDP Blackhole (RFC~9308):} A static $100$~ms UDP timeout functions at $10$--$56$~ms RTT but suffers \textbf{$100.0\%$ false-trip failure} on healthy $225$~ms intercontinental links. CAPQ-Pareto's RTT-scaled failover ($\tau_{\mathrm{fb}} = \max(2.2\,\widehat{\mathrm{RTT}}, 40\text{ ms})$) achieves \textbf{$0.00\%$ false trips across all three regions} and \textbf{$0.00\%$ dropped queries} via transparent pooled-TCP retry, cutting metro blackhole detection MTTR by $2.40\times$ ($43.14$~ms vs.\ $103.58$~ms).
    \item \textbf{\texttt{F3} $10,000$-Packet $0$-RTT Replay Flood:} Injecting $5,000$ immediate in-window replays and $5,000$ clock-skewed ($\pm 15$~s) replays against $4,000$ active epoch entries results in \textbf{$0 / 10,000$ ($0.000\%$) accepted replays} at $0.181~\mu$s per check, with $0.0600\%$ empirical benign $1$-RTT retry rate (bounded by theoretical $0.1258\%$, Eq.~\eqref{eq:bloom_fp}).
\end{itemize}

\begin{table*}[!t]
\centering
\caption{System Dependability and Fail-Closed Recovery Matrix Under Native-C Socket and Kernel Netem Fault Injection (\texttt{F1--F3})}
\label{tab:dep_matrix}
\setlength{\tabcolsep}{4.6pt}
\footnotesize
\begin{adjustbox}{max width=\textwidth}
\begin{tabular}{@{}lllccccccc@{}}
\toprule
Fault & Injected Operational / Security Fault & Transport \& Recovery Policy & Path RTT & Trials & MTTR Med & Fault-Onset & False-Trip & Dropped & Viol.\ / \\
ID & Scenario & Evaluated & (ms) & $N_{\mathrm{tr}}$ & / P95 (ms) & P95 Lat (ms) & Rate (\%) & Queries & Replay (\%) \\
\midrule
\multirow{6}{*}{\textbf{F1}}
 & \multirow{6}{*}{Emergency PQC Key-Rotation Storm}
   & Baseline Cold PQC Pool Reset    & 10  & 30 & 20.43 / 20.56   & 31.71  & 0.00\% & 0.00\% & 0.00\% \\
 & & \textbf{CAPQ Dual-Epoch Staggered Pool} & \textbf{10} & \textbf{30} & \textbf{0.05 / 0.05} & \textbf{11.25} & \textbf{0.00\%} & \textbf{0.00\%} & \textbf{0.00\%} \\
 & & Baseline Cold PQC Pool Reset    & 56  & 30 & 113.50 / 114.47 & 172.97 & 0.00\% & 0.00\% & 0.00\% \\
 & & \textbf{CAPQ Dual-Epoch Staggered Pool} & \textbf{56} & \textbf{30} & \textbf{0.05 / 0.05} & \textbf{58.49} & \textbf{0.00\%} & \textbf{0.00\%} & \textbf{0.00\%} \\
 & & Baseline Cold PQC Pool Reset    & 225 & 30 & 451.39 / 452.11 & 679.61 & 0.00\% & 0.00\% & 0.00\% \\
 & & \textbf{CAPQ Dual-Epoch Staggered Pool} & \textbf{225}& \textbf{30} & \textbf{0.05 / 0.05} & \textbf{227.90}& \textbf{0.00\%} & \textbf{0.00\%} & \textbf{0.00\%} \\
\midrule
\multirow{6}{*}{\textbf{F2}}
 & \multirow{6}{*}{Silent Middlebox UDP Blackhole}
   & Fixed 100~ms UDP Timeout        & 10  & 30 & 103.58 / 104.22 & 116.74 & 0.00\% & 0.00\% & 0.00\% \\
 & & \textbf{CAPQ RTT-Scaled RFC~9308} & \textbf{10} & \textbf{30} & \textbf{43.14 / 43.92} & \textbf{56.53} & \textbf{0.00\%} & \textbf{0.00\%} & \textbf{0.00\%} \\
 & & Fixed 100~ms UDP Timeout        & 56  & 30 & 102.44 / 103.54 & 161.42 & 0.00\% & 0.00\% & 0.00\% \\
 & & \textbf{CAPQ RTT-Scaled RFC~9308} & \textbf{56} & \textbf{30} & \textbf{126.56 / 127.31} & \textbf{185.49} & \textbf{0.00\%} & \textbf{0.00\%} & \textbf{0.00\%} \\
 & & Fixed 100~ms UDP Timeout        & 225 & 30 & 101.32 / 102.41 & 331.97 & \textcolor{red}{\textbf{100.00\%}} & 0.00\% & 0.00\% \\
 & & \textbf{CAPQ RTT-Scaled RFC~9308} & \textbf{225}& \textbf{30} & \textbf{508.44 / 511.20} & \textbf{737.77} & \textbf{0.00\%} & \textbf{0.00\%} & \textbf{0.00\%} \\
\midrule
\textbf{F3} & 0-RTT Replay Flood (5k In-Win + 5k Stale)
   & \textbf{CAPQ 64-Kb Dual-Bloom ($k\!=\!5, \pm 5$~s)} & 0 & 10,000 & \textbf{0.0002 / 0.0002} & \textbf{0.0002} & \textbf{0.06\%}* & \textbf{0.00\%} & \textbf{0.000\%} \\
\bottomrule
\multicolumn{10}{@{}l@{}}{\scriptsize *In \texttt{F3}, $0.0600\%$ denotes benign Bloom false-positive 1-RTT fallback rate at peak occupancy $n=4,000$ (theoretical bound $0.1258\%$, $0$ queries dropped, $0/10,000$ replays accepted).}
\end{tabular}
\end{adjustbox}
\end{table*}

\section{Database, Provisioning, and Multi-Region WAN Performance}\label{sec:wan_eval}
\subsection{Quantization Validation, PG18 HNSW, and 1-CT Scaling}
\textbf{Proposition~1 Validation ($10,000$ Real Queries):} Evaluating deterministic nearest-integer \texttt{INT8} quantization across $10,000$ real \texttt{SIFT1M} ($128$d) and \texttt{BGE-M3} ($1024$d) queries confirms analytical standard deviation within $2.2\%$--$9.2\%$ ($\sigma_{\mathrm{pred}} = 0.000377$ vs.\ $\sigma_{\mathrm{emp}} = 0.000373$ on \texttt{SIFT1M}; $\sigma_{\mathrm{pred}} = 0.000326$ vs.\ $\sigma_{\mathrm{emp}} = 0.000311$ on \texttt{BGE-M3}), achieving $100.00\%$ empirical Hoeffding bound coverage and $0.9935$--$0.9951$ Recall@10 while compressing $1024$d vectors by $3.97\times$ into a single MTU.

\textbf{Predicate-Filtered \texttt{PostgreSQL~18.6} Hybrid SQL+HNSW:} Across $4,000$ predicate-filtered vector queries (\texttt{pgvector~0.8.1}) sweeping relational selectivity from $50\%$ down to $1\%$, tuning \texttt{hnsw.ef\_search=128} with iterative graph scanning sustains $0.9785$--$0.9980$ Recall@10 at $1.27$--$5.12$~ms median server latency and scales to $1,831.2$~ops/s at $32$ concurrent clients ($26.28$~ms P95).

\textbf{Single-Ciphertext Provisioning to $100,000$ Vectors:} Table~\ref{tab:provisioning} verifies \texttt{1-CT} capacity up to $M_{\mathrm{cap}} = 3,072$ candidates inside a single $129.01$~KiB response across $5,000$ to $100,000$ encrypted vectors. To maintain $\ge 0.92$ confidential Recall@10 as corpus size grows $20\times$, required slot budget scales sub-linearly from $M=512$ ($90.29$~ms median FHE latency) at $N_{\mathrm{vec}}=5,000$ to $M=1,536$ ($224.22$~ms) at $25,000$ and $M=2,048$ ($283.74$~ms) at $100,000$, while response wire size remains locked at \textbf{$129.01$~KiB ($1$~CT)} throughout.

\begin{table}[!t]
\centering
\caption{Single-Ciphertext ($N=8192$) Provisioning Curve $M_{0.92}(N_{\mathrm{vec}})$ Across $5\text{k}$--$100\text{k}$ Vectors (\texttt{OpenFHE v1.2.3})}
\label{tab:provisioning}
\setlength{\tabcolsep}{3.6pt}
\footnotesize
\begin{adjustbox}{max width=\columnwidth}
\begin{tabular}{@{}cccccc@{}}
\toprule
Enclave Size & Buckets & Probes / Slots & Resp.\ Wire & Recall@10 & Med / P95 \\
$N_{\mathrm{vec}}$ & $K_c$ & $r_{0.92}$ / $M$ & (1-CT KiB) & ($500$q) & FHE (ms) \\
\midrule
5,000   & 96   & $4$ / $512$   & \textbf{129.01} & 0.9218 & 90.29 / 102.55 \\
25,000  & 384  & $12$ / $1536$ & \textbf{129.01} & 0.9522 & 224.22 / 309.56 \\
100,000 & 1280 & $16$ / $2048$ & \textbf{129.01} & 0.9218 & 283.74 / 301.12 \\
\midrule
\multicolumn{2}{@{}l}{\emph{Max 1-CT Ring Cap.}} & $24$ / \textbf{3072} & \textbf{129.01} & $\le 0.0022$ err & 660.84 (Max) \\
\bottomrule
\end{tabular}
\end{adjustbox}
\end{table}

\subsection{Native-C Transport ABBA Audit and 3-Region GCP WAN}
\textbf{Native-C AEAD Socket ABBA Comparison ($1,440$ Transactions):} In paired ABBA native-C \texttt{OpenSSL EVP\_aes\_256\_gcm} tests ($480$ pairs across three regimes), paced UDP reduces \texttt{1-CT} ($129$~KiB) mean transfer latency from $162.14$~ms (TCP) to \textbf{$70.12$~ms} on regional links ($50$~ms RTT, $0.5\%$ loss) and from $1,142.47$~ms (TCP CUBIC stall) to \textbf{$250.84$~ms} on lossy WAN paths ($110$~ms RTT, $3.5\%$ loss), while single-MTU \texttt{INT8} queries cut P95 tail latency from $440.45$~ms to \textbf{$115.25$~ms}. Conversely, under RFC~9308 enterprise UDP rate-policing ($22$~ms RTT, $98.4\%$ burst drop), pure QUIC/UDP stalls to $>600$--$2,186$~ms, whereas CAPQ-Pareto's failover restores mean latency to \textbf{$51.37$--$55.70$~ms}.

\begin{table*}[!t]
\centering
\caption{Live Three-Region GCP Wide-Area Evaluation ($1,440$ Interleaved Queries Across Bangkok, Singapore, and US-Central; $25\%$ SQL, $25\%$ JSON, $25\%$ 1024d Vector, $25\%$ Confidential CKKS) With Fair Confidential Baselines}
\label{tab:wan_live}
\setlength{\tabcolsep}{4.5pt}
\footnotesize
\begin{adjustbox}{max width=\textwidth}
\begin{tabular}{@{}llcccccccc@{}}
\toprule
GCP Cloud Region & Evaluated Transport \& Cryptographic & Conf.\ & Mean Latency & P95 Lat & Effective & Edge CPU & Cloud+Egress & Regional & Wilcoxon \\
(Measured 1-RTT) & Architecture Mode & Valid & [95\% MBB CI] (ms) & (ms) & Accuracy & Energy (mJ) & (\$/$10^6$ q) & SLA (\%) & $p_{\mathrm{lat}}$ vs.\ M5 \\
\midrule
\multirow{5}{*}{\shortstack[l]{\textbf{Bangkok}\\\texttt{asia-southeast3-a}\\(9.77~ms RTT)}}
 & \texttt{M1}: Fresh TLS~1.3 PQC + CKKS           & Yes & 126.89 [116.8, 137.4] & 296.03 & 0.9844 & 513.6 & \$1.112 & 61.46\% & $<\!10^{-4}$ \\
 & \texttt{M2}: Pooled Classical TLS (Plaintext)   & No  & 23.81 [21.5, 26.4]    & 72.12  & 0.7438 & 65.8  & \$0.093 & 68.75\% & --- \\
 & \texttt{M3}: Pooled Hybrid PQC ($r=1$ Fixed)    & Part.& 26.92 [24.2, 29.9]   & 74.27  & 0.8656 & 107.7 & \$0.246 & 70.83\% & --- \\
 & \texttt{M6}: Pooled PQC TCP + Disjoint $r=2$    & Yes & 47.22 [42.1, 52.8]    & 164.87 & 0.9021 & 382.1 & \$0.954 & 70.83\% & 0.0143 \\
 & \textbf{\texttt{M5}: CAPQ-Pareto Adaptive}      & \textbf{Yes} & \textbf{48.35 [43.0, 54.1]} & \textbf{169.96} & \textbf{0.9802} & \textbf{388.4} & \textbf{\$0.969} & \textbf{78.12\%} & --- \\
\midrule
\multirow{5}{*}{\shortstack[l]{\textbf{Singapore}\\\texttt{asia-southeast1-b}\\(56.05~ms RTT)}}
 & \texttt{M1}: Fresh TLS~1.3 PQC + CKKS           & Yes & 266.33 [228.2, 284.7] & 414.34 & 0.9865 & 1339.1& \$1.070 & 2.08\%  & $<\!10^{-6}$ \\
 & \texttt{M2}: Pooled Classical TLS (Plaintext)   & No  & 49.37 [44.0, 52.9]    & 93.65  & 0.7458 & 145.5 & \$0.089 & 70.83\% & --- \\
 & \texttt{M3}: Pooled Hybrid PQC ($r=1$ Fixed)    & Part.& 60.23 [55.2, 66.2]   & 121.27 & 0.8677 & 242.7 & \$0.237 & 72.92\% & --- \\
 & \texttt{M6}: Pooled PQC TCP + Disjoint $r=2$    & Yes & 83.78 [77.1, 90.8]    & 213.69 & 0.9042 & 591.4 & \$0.961 & 72.92\% & 0.0008 \\
 & \textbf{\texttt{M5}: CAPQ-Pareto Adaptive}      & \textbf{Yes} & \textbf{77.63 [71.2, 84.2]} & \textbf{202.58} & \textbf{0.9813} & \textbf{580.7} & \textbf{\$0.938} & \textbf{75.00\%} & --- \\
\midrule
\multirow{5}{*}{\shortstack[l]{\textbf{US-Central}\\\texttt{us-central1-a}\\(225.50~ms RTT)}}
 & \texttt{M1}: Fresh TLS~1.3 PQC + CKKS           & Yes & 971.24 [962.2, 986.5] & 1100.91& 0.9865 & 84.7* & \$1.015 & 0.00\%  & $<\!10^{-6}$ \\
 & \texttt{M2}: Pooled Classical TLS (Plaintext)   & No  & 229.15 [228.3, 229.9] & 237.43 & 0.7458 & 19.1* & \$0.084 & 70.83\% & --- \\
 & \texttt{M3}: Pooled Hybrid PQC ($r=1$ Fixed)    & Part.& 239.15 [236.8, 242.7]& 266.56 & 0.8677 & 32.0* & \$0.220 & 71.88\% & --- \\
 & \texttt{M6}: Pooled PQC TCP + Disjoint $r=2$    & Yes & 279.08 [268.4, 291.5] & 447.14 & 0.9042 & 48.2* & \$0.924 & 69.79\% & $<\!10^{-4}$ \\
 & \textbf{\texttt{M5}: CAPQ-Pareto Adaptive}      & \textbf{Yes} & \textbf{264.42 [256.0, 277.6]}& \textbf{387.92} & \textbf{0.9823} & \textbf{46.4*} & \textbf{\$0.885} & \textbf{77.08\%} & --- \\
\bottomrule
\multicolumn{10}{@{}l@{}}{\scriptsize Regional SLA deadlines: $150$~ms for metro/regional (Bangkok, Singapore; $90.6\%$--$91.7\%$ pass rate under $250$~ms tier) and $350$~ms for intercontinental US-Central ($225.5$~ms physical 1-RTT).}\\
\multicolumn{10}{@{}l@{}}{\scriptsize *Idle-subtracted client CPU energy reflects active silicon computation rather than I/O sleep wait; dedicated 6~s continuous RAPL audit verifies $23.84 \pm 1.41$~W ($U_{95} \le 9.5\%$).}
\end{tabular}
\end{adjustbox}
\end{table*}

\textbf{Live 3-Region GCP Wide-Area Campaign and Honest Bandit Assessment:} Table~\ref{tab:wan_live} summarizes $1,440$ interleaved live WAN transactions across \texttt{n4-standard-4} GCP instances in Bangkok, Singapore, and US-Central. Compared against fresh PQC TLS~1.3 handshakes (\texttt{M1}), CAPQ-Pareto (\texttt{M5}) reduces mean retrieval latency by \textbf{$2.62\times$ in Bangkok ($48.35$ vs.\ $126.89$~ms), $3.43\times$ in Singapore ($77.63$ vs.\ $266.33$~ms), and $3.67\times$ in US-Central ($264.42$ vs.\ $971.24$~ms)} ($p < 10^{-4}$), while outperforming disjoint-bucket confidential pooling (\texttt{M6}) by $+7.7$ to $+7.8$ accuracy percentage points ($0.9802$--$0.9823$ vs.\ $0.9021$--$0.9042$) and achieving $100\%$ unweighted 4D Pareto-frontier occupancy across latency, accuracy, energy, and monetary cost. Furthermore, in controlled calibrated three-region \texttt{netns} evaluations comparing static \texttt{1-CT} QUIC (\texttt{M8}), static Multi-CT TCP (\texttt{M7}), deterministic RFC~9308 rule failover, and contextual bandit controllers (\texttt{Stationary-LinUCB}, \texttt{SW-LinUCB}, and \texttt{D-LinUCB}~\cite{russac2019dlinucb}), we report candidly that on stationary or observable WAN paths \texttt{M8} coupled with deterministic RTT-scaled RFC~9308 failover achieves near-identical SLA compliance ($92.41\%$--$92.72\%$ vs.\ $92.69\%$--$94.47\%$ under bidirectional UDP policing, Wilcoxon $p = 0.084$) while avoiding bandit exploration tail spikes on ultra-long $225.5$~ms paths, whereas discounted contextual learning provides its primary benefit under unannounced backend queue contention shifts where transport RTT remains stationary (detailed in Supplement Section~S4).

\section{Limitations and Operational Scope}\label{sec:limitations}
First, while water-filling dummy probes ($r_{\mathrm{pad}} \in \{3,4\}$) suppress single-query volumetric and frequency LAA to near-random guessing ($0\%$--$10\%$) inside a single $129.01$~KiB ciphertext, fully hiding multi-query Markov transition correlations across long stateful RAG sessions requires oblivious RAM or full-corpus FHE scans, which exceed interactive WAN SLAs beyond $10^5$ vectors. Second, our $16$-slot homomorphic canary verification guarantees fail-closed detection of random or systematic server slot-rotation and scale faults, because canary indices $\pi(j)$ are hidden within encrypted query slots; however, verifying honest top-$k$ completeness against a Byzantine server selectively omitting specific database vectors remains an open direction combining zero-knowledge proofs with RNS-CKKS. Third, intercontinental retrieval ($225.5$~ms physical 1-RTT) is fundamentally lower-bounded by fiber propagation speed, requiring $\ge 350$~ms SLA budgets regardless of transport optimization.

\section{Conclusion}\label{sec:conclusion}
We presented CAPQ-Pareto, a dependable cross-layer transport and cryptographic payload management architecture for post-quantum and confidential cloud-edge retrieval. By uniting dual-epoch staggered \texttt{X25519+ML-KEM-768}/\texttt{ML-DSA-65} session pools, a $0.181~\mu$s/packet dual-Bloom $0$-RTT replay register, RTT-scaled RFC~9308 UDP-to-TCP failover, single-MTU \texttt{INT8} vector quantization, and single-ciphertext ($129.01$~KiB) \texttt{RNS-CKKS} slot aggregation fortified with zero-wire-overhead canary verification and water-filling dummy probes, CAPQ-Pareto delivers provable fail-closed integrity, strong LAA resistance, and multi-fold WAN tail-latency reductions across real multi-region deployments.

\bibliographystyle{IEEEtran}
\bibliography{references}

\vspace{-2.2em}
\begin{IEEEbiographynophoto}{Preecha Noiumkar} (Member, IEEE) received the doctoral degree in information technology from King Mongkut's University of Technology North Bangkok (KMUTNB), Thailand. He is currently a Faculty Member with the Department of Information Technology, Faculty of Informatics, Mahasarakham University, Thailand. His research interests include dependable distributed systems, post-quantum network security, applied homomorphic cryptography, and high-performance cloud-edge database systems.
\end{IEEEbiographynophoto}

\end{document}
'''
(V8_MS / "main.tex").write_text(main_tex, encoding="utf-8", newline="\n")

# 5. Write Clean Companion `supplement.tex` (Full Proofs of Propositions 1--3, Extended Zipf Skew LAA Table, Bandit & RAPL Audit, SHA-256 Provenance)
supp_tex = r'''\documentclass[10pt,journal,compsoc]{IEEEtran}
\usepackage[T1]{fontenc}
\usepackage{amsmath,amssymb,amsfonts}
\usepackage{adjustbox}
\usepackage{booktabs}
\usepackage{multirow}
\usepackage{url}
\usepackage[hidelinks]{hyperref}

\renewcommand{\thesection}{S\arabic{section}}
\renewcommand{\thetable}{S\arabic{table}}
\renewcommand{\theequation}{S\arabic{equation}}

\begin{document}

\title{Supplementary Material for ``CAPQ-Pareto: Dependable Cross-Layer Transport and Single-Ciphertext Confidential Retrieval Under Post-Quantum Wide-Area Threats''}
\author{Preecha~Noiumkar}
\markboth{IEEE TRANSACTIONS ON DEPENDABLE AND SECURE COMPUTING --- SUPPLEMENTARY MATERIAL}{Noiumkar}
\maketitle

\section{Complete Proofs of Propositions 1, 2, and 3}
\subsection{Proof Details for Proposition~1 (Asymmetric INT8 Inner-Product Tail)}
Given unit vector $\mathbf{x} \in \mathbb{S}^{D-1}$ ($\sum_{i=1}^D x_i^2 = 1$) and coordinate rounding error $e_i = \hat{q}_i - q_i \in [-\Delta_q/2, +\Delta_q/2]$, each summand $Z_i = e_i x_i$ lies in an interval of length $L_i = \Delta_q |x_i|$. By Hoeffding's lemma, for every $\lambda \in \mathbb{R}$, $\mathbb{E}[\exp(\lambda (Z_i - \mathbb{E}Z_i))] \le \exp(\lambda^2 L_i^2 / 8) = \exp(\lambda^2 \Delta_q^2 x_i^2 / 8)$. Summing independent coordinates gives $\mathbb{E}[\exp(\lambda \sum_{i=1}^D Z_i)] \le \exp(\lambda^2 \Delta_q^2 \|\mathbf{x}\|_2^2 / 8) = \exp(\lambda^2 \Delta_q^2 / 8)$. Optimizing $\lambda = 4\varepsilon / \Delta_q^2$ in Markov's inequality yields $\Pr[|\sum_{i=1}^D Z_i| \ge \varepsilon] \le 2\exp(-2\varepsilon^2 / \Delta_q^2)$, matching a sub-Gaussian variance proxy of $\sigma_{\mathrm{proxy}}^2 = \Delta_q^2 / 4$ while exact variance under uniform residuals is $\Delta_q^2 / 12$. Empirically across $10,000$ \texttt{SIFT1M} and \texttt{BGE-M3} queries, deterministic nearest rounding matches $\Delta_q / \sqrt{12}$ within $2.2\%$--$9.2\%$, whereas unbiased stochastic dithering doubles error variance ($+86.5\%$ to $+95.8\%$) without improving recall.

\subsection{Proof Details for Proposition~3 (Canary Indistinguishability and Threshold $\tau_{\mathrm{can}}$)}
In the \texttt{1-CT} query protocol, the edge client encrypts coordinate blocks of $\mathbf{q}_t$ under RLWE public key $\mathsf{pk}_{\mathrm{CKKS}}$ and places $C_{\mathrm{can}}=16$ public anchor identifiers into pseudorandom slack coordinates $\pi(1), \dots, \pi(16) \in \{3072, \dots, 4095\}$ derived via keyed PRF over the query nonce, or equivalently evaluates pre-agreed anchor columns whose slot locations are permuted per session epoch. Because the cloud server observes only IND-CPA ciphertexts and homomorphically accumulates inner products blindly across all $4,096$ slots before calling \texttt{Compress(..., 1)}, any cyclic Galois rotation fault ($\text{shift} \neq 0$) permutes orthogonal candidate inner products into $\pi(j)$, producing discrepancy $|\tilde{s}_{\pi(j)} - \langle \mathbf{q}_t, \mathbf{v}_{\mathrm{can},j}\rangle| \approx \mathcal{O}(1/\sqrt{D}) \in [0.08, 0.35] \gg \tau_{\mathrm{can}} = 0.028255$. Across $400$ injected server compute faults (\texttt{F4\_3} and \texttt{F4\_4}), empirical detection rate is $400/400$ ($100.0\%$).

\section{Extended Multi-Skew LAA Audit ($s \in \{0.80, 1.15, 1.40\}$)}
Table~\ref{tab:supp_laa} reports the complete $30$-cell Volumetric (\texttt{A1}) and Frequency (\texttt{A2}) LAA sweep across mild ($s=0.80$), moderate ($s=1.15$), and severe ($s=1.40$) Zipfian query skews (\texttt{v8\_tdsc\_laa\_leakage\_tradeoff.csv}). Even under severe Zipfian skew $s=1.40$ where \texttt{M1} ($r=1$) leaks $70.0\%$--$80.0\%$ of top-10 hotspot topics, \texttt{CAPQ Dummy-1CT} ($r_{\mathrm{pad}}=4$) suppresses KL divergence to $0.175$--$0.312$~bits and hotspot identification to $\le 10.0\%$ inside the constant $129.01$~KiB \texttt{1-CT} envelope.

\begin{table*}[!t]
\centering
\caption{Complete Zipfian Skew Sensitivity ($s \in \{0.80, 1.40\}$) for Volumetric \& Frequency LAA Mitigation ($N_q=5,000$ Queries/Cell)}
\label{tab:supp_laa}
\footnotesize
\begin{adjustbox}{max width=\textwidth}
\begin{tabular}{@{}llccccccc@{}}
\toprule
Corpus & Skew $s$ & Policy & Mean Slots $M$ & 1-CT Wire (KiB) & $D_{\mathrm{KL}}$ (bits) & A1 Vol.\ (\%) & A2 Top-10 (\%) & Recall@10 \\
\midrule
SIFT1M & $0.80$ & \texttt{M0} Unpadded ($r=2$) & 512.0 & 129.01 & 0.3007 & 51.56\% & 10.0\% & 0.8112 \\
SIFT1M & $0.80$ & \texttt{M1} Padded ($r=1$)   & 256.0 & 129.01 & 0.8717 & 0.00\%  & 50.0\% & 0.6421 \\
SIFT1M & $0.80$ & \textbf{\texttt{M4} Dummy-1CT ($r_{\mathrm{pad}}=4$)} & 1024.0 & \textbf{129.01} & \textbf{0.0250} & \textbf{1.56\%} & \textbf{0.0\%} & \textbf{0.7984} \\
\midrule
SIFT1M & $1.40$ & \texttt{M1} Padded ($r=1$)   & 256.0 & 129.01 & 2.0461 & 0.00\%  & 70.0\% & 0.6318 \\
SIFT1M & $1.40$ & \textbf{\texttt{M4} Dummy-1CT ($r_{\mathrm{pad}}=4$)} & 1024.0 & \textbf{129.01} & \textbf{0.1945} & \textbf{1.56\%} & \textbf{10.0\%} & \textbf{0.7855} \\
\midrule
BGE-M3 & $1.40$ & \texttt{M1} Padded ($r=1$)   & 256.0 & 129.01 & 2.1804 & 1.56\%  & 80.0\% & 0.5610 \\
BGE-M3 & $1.40$ & \textbf{\texttt{M4} Dummy-1CT ($r_{\mathrm{pad}}=4$)} & 1024.0 & \textbf{129.01} & \textbf{0.3118} & \textbf{1.56\%} & \textbf{10.0\%} & \textbf{0.6890} \\
\bottomrule
\end{tabular}
\end{adjustbox}
\end{table*}

\section{Hardware RAPL Energy Uncertainty and Bandit vs.\ Rule Failover}
\textbf{ISO GUM Silicon RAPL Energy Audit:} Reading Intel Meteor Lake hardware energy counters (\texttt{rapl\_package0\_pkg}) over continuous $6$-second steady-state \texttt{OpenFHE} $N=8192$ \texttt{1-CT} OpenMP loops after quiescent C-state settling ($P_{\mathrm{idle}} = 5.55$~W) confirms optimal energy efficiency at $8$ OpenMP threads ($23.84 \pm 1.41$~W active package power, expanded ISO GUM $95\%$ uncertainty $U_{95} \le 9.5\%$), avoiding hyperthread contention at $16$--$22$ threads.

\textbf{Contextual Bandit vs.\ Deterministic RFC~9308 Failover:} Across $10$-seed bidirectional shift experiments alternating between lossy wireless WAN ($38$~ms, $0.5\%$ loss, where paced UDP \texttt{M8} leads) and enterprise RFC~9308 UDP policing ($22$~ms, $98.4\%$ UDP burst drop, where static \texttt{M8} collapses to $57.81\%$ SLA and $999.21$~ms mean latency), deterministic \texttt{Rule\_QUIC\_RFC9308\_TCP\_Fallback} restores SLA compliance to $91.91\%$--$92.72\%$ ($150.85$~ms mean latency), statistically indistinguishable from discounted contextual bandit \texttt{D-LinUCB} ($92.69\%$ SLA, $159.29$~ms, Wilcoxon $p = 0.0840$), while \texttt{D-LinUCB} specifically excels when unannounced server-side TCP queue contention degrades stream latency without altering network-layer RTT probes.

\section{Cryptographic SHA-256 Artifact Provenance Manifest}
Table~\ref{tab:supp_sha} records full $64$-character hexadecimal SHA-256 digests of the primary raw experimental CSV logs generated and verified in the V8 IEEE TDSC evaluation suite.

\begin{table*}[!t]
\centering
\caption{Verified 64-Hex SHA-256 Provenance Digests of Primary Experimental Telemetry Artifacts}
\label{tab:supp_sha}
\footnotesize
\begin{adjustbox}{max width=\textwidth}
\begin{tabular}{@{}ll@{}}
\toprule
Raw Experimental CSV Artifact Filename & Verified 64-Character SHA-256 Digest \\
\midrule
\texttt{v8\_tdsc\_canary\_integrity\_audit.csv} (1,000 Trials, F4) & \texttt{''' + sha256_file(V8_LOGS / "v8_tdsc_canary_integrity_audit.csv") + r'''} \\
\texttt{v8\_tdsc\_laa\_leakage\_tradeoff.csv} (30 Cells $\times$ 5,000q) & \texttt{''' + sha256_file(laa_csv) + r'''} \\
\texttt{v8\_tdsc\_openfhe\_1ct\_dummy\_slot\_overhead.csv} & \texttt{''' + sha256_file(slot_csv) + r'''} \\
\texttt{v8\_tdsc\_unified\_dependability\_f1\_f4.csv} (F1--F4 Matrix) & \texttt{''' + sha256_file(uni_csv) + r'''} \\
\texttt{v8\_tdsc\_f3\_0rtt\_bloom\_replay\_audit.csv} (10,000 Replays) & \texttt{''' + sha256_file(f3_csv) + r'''} \\
\bottomrule
\end{tabular}
\end{adjustbox}
\end{table*}

\end{document}
'''
(V8_MS / "supplement.tex").write_text(supp_tex, encoding="utf-8", newline="\n")

# 6. Write Dedicated 1-Page IEEE TDSC Cover Letter (`cover_letter_tdsc.tex`)
cover_tex = r'''\documentclass[11pt]{article}
\usepackage[T1]{fontenc}
\usepackage[margin=0.92in]{geometry}
\usepackage{amsmath,amssymb}
\emergencystretch=2.5em
\usepackage[hidelinks]{hyperref}
\usepackage{parskip}

\begin{document}

\begin{flushright}
December 13, 2026
\end{flushright}

\noindent
Editor-in-Chief\\
\textit{IEEE Transactions on Dependable and Secure Computing (TDSC)}

\textbf{Subject: Original Manuscript Submission --- ``CAPQ-Pareto: Dependable Cross-Layer Transport and Single-Ciphertext Confidential Retrieval Under Post-Quantum Wide-Area Threats''}

Dear Editor-in-Chief,

I am pleased to submit our original research manuscript entitled \textbf{``CAPQ-Pareto: Dependable Cross-Layer Transport and Single-Ciphertext Confidential Retrieval Under Post-Quantum Wide-Area Threats''} for consideration as a Regular Paper in \textit{IEEE Transactions on Dependable and Secure Computing}.

\textbf{Scope Alignment with IEEE TDSC:} This work directly addresses the intersection of \emph{applied cryptographic systems security} and \emph{fault-tolerant distributed dependability} central to \textit{IEEE TDSC}. Specifically, migrating cloud-edge vector and relational retrieval systems to post-quantum TLS (\texttt{X25519+ML-KEM-768} and \texttt{ML-DSA-65}) and approximate homomorphic encryption (\texttt{OpenFHE RNS-CKKS}) exposes severe cross-layer failure and attack surfaces over wide-area networks. Our primary contributions include:
\begin{enumerate}
    \item \textbf{Zero-Wire-Overhead Homomorphic Compute Integrity and $\text{IND-CPA}^{\text{D}}$ Isolation:} We prove and empirically validate across $1,000$ native C++ \texttt{OpenFHE} ($N=8192$) and \texttt{OpenSSL~3.5.5} fault-injection trials that embedding $16$ nonce-seeded homomorphic canary anchors into unused slack slots of a compressed $129.01$~KiB single-ciphertext (\texttt{1-CT}) response incurs \textbf{$0$~bytes of wire growth} while detecting \textbf{$100.0\%$ ($800/800$)} of wire bit-flips, frame truncations, server Galois slot-rotation faults, and scale perturbations with $0\%$ benign false alarms.
    \item \textbf{Volumetric and Frequency Leakage-Abuse Attack (LAA) Mitigation Inside 1-CT:} Evaluated against exact Hungarian bipartite-matching volumetric and frequency LAA on real \texttt{SIFT1M} and \texttt{BGE-M3} corpora ($5,000$ queries/cell), our water-filling dummy-probe uniformization suppresses top-10 hotspot topic identification from $70\%$--$90\%$ down to $0\%$--$10\%$ while maintaining constant $129.01$~KiB downlink wire size.
    \item \textbf{Fault-Tolerant PQC Transport Recovery:} Across native-C socket fault-injection and live three-region GCP deployments (Bangkok, Singapore, US-Central), our dual-epoch staggered PQC connection pool reduces emergency key-rotation MTTR from $451.39$~ms to $0.05$~ms, our $64$-Kbit dual-Bloom strike register blocks $10,000/10,000$ $0$-RTT replay attacks at $0.181~\mu$s/packet, and our RTT-scaled RFC~9308 UDP-to-TCP failover eliminates $100\%$ intercontinental false-trip failures with $0\%$ dropped queries.
\end{enumerate}

\textbf{Reproducibility and Ethical Declarations:} All C/C++ harnesses, PostgreSQL~18.6 benchmarks, raw CSV telemetry, and 64-hex SHA-256 verification scripts are openly archived on Zenodo (\url{https://doi.org/10.5281/zenodo.19052120}). This manuscript is original, is not currently under consideration at any other publication venue, and complies with the 12-page regular-paper formatting guidelines of the IEEE Computer Society.

Thank you very much for your time and consideration.

Sincerely,

\textbf{Preecha Noiumkar}\\
Faculty of Informatics, Mahasarakham University\\
Maha Sarakham 44150, Thailand\\
E-mail: \texttt{preecha.n@msu.ac.th}

\end{document}
'''
(V8_MS / "cover_letter_tdsc.tex").write_text(cover_tex, encoding="utf-8", newline="\n")

# Copy IEEEtran.cls & IEEEtran.bst from V6 manuscript dir if present so local pdflatex/bibtex works identically to Overleaf
v6_ms_dir = RESEARCH_DIR / "CAPQ-Pareto-V6" / "08_manuscript_ieee_tcc_v6"
if v6_ms_dir.is_dir():
    for cls_bst in ["IEEEtran.cls", "IEEEtran.bst"]:
        p_src = v6_ms_dir / cls_bst
        if p_src.is_file():
            shutil.copy2(p_src, V8_MS / cls_bst)

# 7. Compile All Three PDFs (`main.pdf`, `supplement.pdf`, `cover_letter_tdsc.pdf`) and Run Automated Reviewer Gate!
def compile_tex(tex_stem: str, use_bibtex: bool = True) -> Path:
    s = str(V8_MS.resolve()).replace("\\", "/")
    wsl_ms = f"/mnt/{s[0].lower()}{s[2:]}" if ":" in s else s
    steps = [f"rm -f {tex_stem}.aux {tex_stem}.bbl {tex_stem}.blg {tex_stem}.out {tex_stem}.log", f"pdflatex -interaction=nonstopmode -halt-on-error {tex_stem}.tex"]
    if use_bibtex:
        steps.append(f"bibtex {tex_stem}")
        steps.append(f"pdflatex -interaction=nonstopmode -halt-on-error {tex_stem}.tex")
    steps.append(f"pdflatex -interaction=nonstopmode -halt-on-error {tex_stem}.tex")
    bash_cmd = f'set -e; cd "{wsl_ms}"; ' + " && ".join(steps)
    proc = subprocess.run(
        ["wsl", "-u", "root", "-e", "bash", "-lc", bash_cmd],
        capture_output=True,
        text=True,
        encoding="latin-1",
    )
    if proc.returncode != 0:
        # Fallback to host pdflatex if WSL TeX Live is unavailable
        cmds = [["pdflatex", "-interaction=nonstopmode", "-halt-on-error", f"{tex_stem}.tex"]]
        if use_bibtex:
            cmds.append(["bibtex", tex_stem])
            cmds.append(["pdflatex", "-interaction=nonstopmode", "-halt-on-error", f"{tex_stem}.tex"])
        cmds.append(["pdflatex", "-interaction=nonstopmode", "-halt-on-error", f"{tex_stem}.tex"])
        for cmd in cmds:
            p2 = subprocess.run(cmd, cwd=str(V8_MS), capture_output=True, text=True, encoding="latin-1")
            if p2.returncode != 0:
                print("[WSL LATEX OUT]\n" + proc.stdout[-1800:] + "\n" + proc.stderr[-800:])
                print(f"[HOST LATEX ERROR in {cmd}]\n" + p2.stdout[-2000:] + "\n" + p2.stderr[-800:])
                raise RuntimeError(f"LaTeX compilation failed on {tex_stem}")
    pdf_out = V8_MS / f"{tex_stem}.pdf"
    assert pdf_out.is_file(), f"Expected output PDF missing: {pdf_out}"
    return pdf_out


print("\n=== [PHASE V8-4 & V8-5] COMPILING IEEE TDSC COMPSOC PDFS & RUNNING AUTOMATED REVIEWER GATE ===")
main_pdf = compile_tex("main", use_bibtex=True)
supp_pdf = compile_tex("supplement", use_bibtex=False)
cover_pdf = compile_tex("cover_letter_tdsc", use_bibtex=False)

# Inspect `main.log` and `supplement.log` for zero undefined refs/citations, page count <= 12, and overfull boxes
main_log = (V8_MS / "main.log").read_text(encoding="latin-1")
supp_log = (V8_MS / "supplement.log").read_text(encoding="latin-1")

assert "LaTeX Warning: Reference" not in main_log and "undefined" not in [w.lower() for w in re.findall(r"LaTeX Warning:.*undefined.*", main_log)], \
    "Undefined LaTeX references found in main.log!"
assert "LaTeX Warning: Citation" not in main_log, "Undefined citations found in main.log!"
assert "LaTeX Warning: Reference" not in supp_log, "Undefined references found in supplement.log!"

m_pages = re.search(r"Output written on main\.pdf \((\d+) pages?", main_log)
s_pages = re.search(r"Output written on supplement\.pdf \((\d+) pages?", supp_log)
c_pages = re.search(r"Output written on cover_letter_tdsc\.pdf \((\d+) pages?", (V8_MS / "cover_letter_tdsc.log").read_text(encoding="latin-1"))

main_page_cnt = int(m_pages.group(1)) if m_pages else -1
supp_page_cnt = int(s_pages.group(1)) if s_pages else -1
cover_page_cnt = int(c_pages.group(1)) if c_pages else -1

overfulls = [float(v) for v in re.findall(r"Overfull \\hbox \(([0-9.]+)pt too wide\)", main_log)]
max_overfull = max(overfulls) if overfulls else 0.0

# Scan TeX sources for forbidden markdown leaks or stale journal names
for tex_name in ["main.tex", "supplement.tex", "cover_letter_tdsc.tex", "references.bib"]:
    txt = (V8_MS / tex_name).read_text(encoding="utf-8")
    assert "**" not in txt, f"Markdown '**' leak found in {tex_name}!"
    assert "Transactions on Network and Service Management" not in txt, f"Stale TNSM title found in {tex_name}!"
    assert "Transactions on Cloud Computing" not in txt, f"Stale TCC title found in {tex_name}!"
    assert "TCHES" not in txt, f"Erroneous OpenFHE TCHES venue found in {tex_name}!"

assert 8 <= main_page_cnt <= 12, f"IEEE TDSC free page limit is 12 pages, got {main_page_cnt} pages!"

# 8. Package Complete Submission Bundle Inside V8 Workspace (`09_submission_bundle_ieee_tdsc_v8`)
bundle_main = V8_BUNDLE / "CAPQ-Pareto-Main-IEEE-TDSC-V8.pdf"
bundle_supp = V8_BUNDLE / "CAPQ-Pareto-Supplement-IEEE-TDSC-V8.pdf"
bundle_cover = V8_BUNDLE / "CAPQ-Pareto-Cover-Letter-IEEE-TDSC-V8.pdf"
bundle_fig = V8_BUNDLE / "CAPQ-Pareto-Fig-Security-Dependability-V8.png"
bundle_zip = V8_BUNDLE / "CAPQ-Pareto-Overleaf-IEEE-TDSC-V8.zip"

shutil.copy2(main_pdf, bundle_main)
shutil.copy2(supp_pdf, bundle_supp)
shutil.copy2(cover_pdf, bundle_cover)
shutil.copy2(fig_sec_png, bundle_fig)

with zipfile.ZipFile(bundle_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
    for fn in ["main.tex", "supplement.tex", "cover_letter_tdsc.tex", "references.bib", "IEEEtran.cls", "IEEEtran.bst"]:
        fp = V8_MS / fn
        if fp.is_file():
            zf.write(fp, arcname=fn)
    for fp in sorted(V8_FIG.glob("fig_v8_tdsc_*.pdf")) + sorted(V8_FIG.glob("fig_v8_tdsc_*.png")):
        zf.write(fp, arcname=f"figures/{fp.name}")

# Write One-Command Reproducibility & Provenance Verifier (`reproduce_and_verify_v8_tdsc.py`) + `SHA256SUMS_V8_TDSC.txt`
manifest_entries = [
    bundle_main,
    bundle_supp,
    bundle_cover,
    bundle_fig,
    bundle_zip,
    V8_LOGS / "v8_tdsc_canary_integrity_audit.csv",
    laa_csv,
    slot_csv,
    uni_csv,
    f3_csv,
]
sha_lines = [f"{sha256_file(p)}  {p.relative_to(V8_ROOT).as_posix()}" for p in manifest_entries]
sha_manifest_path = V8_BUNDLE / "SHA256SUMS_V8_TDSC.txt"
sha_manifest_path.write_text("\n".join(sha_lines) + "\n", encoding="utf-8", newline="\n")

verifier_script = V8_ROOT / "scripts" / "reproduce_and_verify_v8_tdsc.py"
verifier_script.write_text('''from pathlib import Path
import hashlib

V8_ROOT = Path(__file__).resolve().parent.parent
MANIFEST = V8_ROOT / "09_submission_bundle_ieee_tdsc_v8" / "SHA256SUMS_V8_TDSC.txt"

def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()

lines = [ln.strip() for ln in MANIFEST.read_text(encoding="utf-8").splitlines() if ln.strip()]
for ln in lines:
    exp_hash, rel_p = ln.split("  ", 1)
    fp = V8_ROOT / rel_p
    assert fp.is_file(), f"Missing artifact: {fp}"
    got = sha256_file(fp)
    assert len(exp_hash) == 64 and got == exp_hash, f"SHA-256 mismatch on {rel_p}: {got} != {exp_hash}"
    print(f"[OK] {got}  {rel_p}")
print(f"[ALL {len(lines)} V8 IEEE TDSC ARTIFACTS CRYPTOGRAPHICALLY VERIFIED]")
''', encoding="utf-8", newline="\n")

# Run the standalone verifier script right now!
ver_run = subprocess.run(["python" if os.name == "nt" else "python3", str(verifier_script)], capture_output=True, text=True)
assert ver_run.returncode == 0, f"Standalone verifier failed: {ver_run.stderr}"

# Final Zero-Touch Verification on all 36 V1--V7 prior deliverables in D:\Research
for rec in locked_records:
    p = RESEARCH_DIR / rec["filename"]
    assert p.exists() and sha256_file(p) == rec["sha256"], f"ZERO-TOUCH VIOLATION: {rec['filename']}"

print("=" * 94)
print(f"[PHASE V8-4 & V8-5 GATE PASSED] IEEE TDSC Submission Bundle Built & Audited!")
print(f"  Main Manuscript PDF     : {bundle_main.name} ({main_page_cnt} pages <= 12-page $0 APC limit | {bundle_main.stat().st_size:,d} B)")
print(f"  Supplementary PDF       : {bundle_supp.name} ({supp_page_cnt} pages | {bundle_supp.stat().st_size:,d} B)")
print(f"  Cover Letter PDF        : {bundle_cover.name} ({cover_page_cnt} page  | {bundle_cover.stat().st_size:,d} B)")
print(f"  Overleaf Source ZIP     : {bundle_zip.name} ({bundle_zip.stat().st_size:,d} B)")
print(f"  IEEE CS Abstract Check  : {abs_words} words (100--200 rule), 0 math tokens, 0 citations")
print(f"  LaTeX Quality Gate      : Undefined refs=0 | Undefined cites=0 | Max Overfull={max_overfull:.2f}pt")
print(f"  SHA-256 Manifest        : {sha_manifest_path} ({len(sha_lines)}/10 artifacts verified 64-hex)")
print(f"  Zero-Touch V1--V7 Audit : PASS ({len(locked_records)}/36 prior files byte-for-byte identical)")
print("=" * 94)