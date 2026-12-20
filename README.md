> **Archival Zenodo DOI:** [10.5281/zenodo.25457233](https://doi.org/10.5281/zenodo.25457233)

# CAPQ-Pareto: Cross-Layer Post-Quantum WAN Transport, Verifiable Single-Ciphertext Aggregation, and Leakage-Aware Multi-Probe Routing for Edge-Cloud Retrieval

**Target Journal:** *Future Internet* (MDPI) — **Release Package `CAPQ-Pareto-FutureInternet-V5`**

---

## 1. Overview

**CAPQ-Pareto** is a cross-layer edge-cloud confidential retrieval and post-quantum wide-area network (WAN) architecture integrating three mechanisms:

1. **Post-Quantum Datagram Transport (`CAPQ-UDP`):** Dual-epoch hybrid `X25519 + ML-KEM-768` session pooling, 16-KiB dual-Bloom 0-RTT replay filtering (`8.7 ns` check), AIMD micro-pacing (Jain's fairness `J = 0.9050-0.9608` alongside TCP Cubic), and RTT-scaled RFC 9308 TCP failover—achieving **37.49 ms** warm 1-CT P99 latency over a 36 ms / 2%-loss WAN (vs. **109.31 ms** for hybrid-PQC RFC 9000 QUIC and **73.81 ms** for PQC-TLS 1.3 TCP under the evaluated implementation and network configuration).
2. **Verifiable Single-Ciphertext (`1-CT`) Homomorphic Aggregation (`CAPQ-DualScalar B4`):** Packs `RNS-CKKS` responses `7.05x` into **132,103 B** (`129.01 KiB`, analytical downlink crossover `B* = 426.16 Mbps`) paired with `ML-DSA-65` owner-signed FP32 cluster anchors (`k = 6`, `293.50 KiB`) and `tau_hyb = 1.5e-4`, yielding `0/2,000` (`0.00%`) benign false rejections, `0.055%-0.115%` coupled-noise correlation-ablation FAR across `rho in [0, 0.90]` (`11-23/20,000` slot-draws), `999/1,000` (`99.90%`) blinded zero-reuse red-team Rank-11 detection, and `1,420/1,426` (`99.58%`; 10k campaign-cluster bootstrap 95% CI `[99.30, 99.86]%`, exact Clopper-Pearson 95% CI `[99.09, 99.85]%`) unseen-seed near-margin chaos detection.
3. **Leakage-Aware Multi-Probe Routing:** Deterministic water-filling dummy probes attenuate single-epoch bucket-ID hotspot identification from `58.0%` to `8.8%` (`SIFT1M`) and `31.2%` to `8.0%` (`BGE-M3`) within the same `1-CT` slot budget.

---

## 2. Repository Directory Layout

- `08_manuscript_future_internet/` — MDPI *Future Internet* LaTeX manuscript & supplementary sources (`main.tex`, `supplement.tex`, `Definitions/mdpi_fi.cls`, `figures/`, `tables_mdpi/`).
- `09_submission_bundle_future_internet/FINAL_FUTURE_INTERNET_SUBMISSION/` — Compiled submission PDFs, self-contained LaTeX source archive (`.zip`), JSON provenance manifest, and 64-hex `SHA256SUMS_FUTURE_INTERNET.txt`.
- `06_experiments_results/` — Immutable raw CSV/JSON measurement logs (100% bit-identical to frozen baseline commit `b21ec9cb5b`).
- `10_reproducibility_container/` & `11_blinded_redteam_challenge/` — Clean-room container environment and blinded zero-reuse red-team harness.
- `scripts/` — Automated statistical reanalysis and table recomputation scripts.
- `VERSION_MANIFEST.md` — Four-stage artifact lineage and locked-hardware zero-estimation policy.

---

## 3. Provenance & Integrity Verification

All empirical results follow the **Zero Estimation / 100% Real Execution** policy on a locked hardware baseline with zero post-freeze modifications to raw measurement logs (`b21ec9cb5b`).

    sha256sum -c 09_submission_bundle_future_internet/SHA256SUMS_FUTURE_INTERNET.txt

    python 09_submission_bundle_future_internet/vfi_reviewer_audit/run_v4_full_verification_suite.py
