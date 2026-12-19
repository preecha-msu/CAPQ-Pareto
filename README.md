# CAPQ-Pareto: Cross-Layer Post-Quantum WAN Transport, Verifiable Single-Ciphertext Aggregation, and Leakage-Aware Multi-Probe Routing for Edge-Cloud Retrieval

**Target Journal:** *Future Internet* (MDPI) — **Submission Release Package `CAPQ-Pareto-FutureInternet-v1`**

---

## 1. Overview & Architectural Contributions

**CAPQ-Pareto** is a cross-layer edge-cloud confidential retrieval and post-quantum wide-area network (WAN) architecture spanning three tightly coupled planes:

1. **Dependable Post-Quantum Datagram Transport (`CAPQ-UDP`):** Combines dual-epoch hybrid `X25519 + ML-KEM-768` session pooling, 16-KiB dual-Bloom 0-RTT replay filtering (`8.7 ns` check), AIMD micro-pacing (Jain's fairness $J = 0.9050\text{--}0.9608$ alongside TCP Cubic), and RTT-scaled RFC 9308 TCP failover—cutting 36 ms / 2%-loss WAN warm 1-CT P99 latency to **37.49 ms** (vs. **109.31 ms** for native-C hybrid-PQC RFC 9000 QUIC and **73.81 ms** for PQC-TLS 1.3 TCP) under the evaluated implementation and network configuration.
2. **Verifiable Single-Ciphertext (`1-CT`) Homomorphic Aggregation (`CAPQ-DualScalar B4`):** Packs `RNS-CKKS` responses $7.05\times$ into **132,103 B** (`129.01 KiB`, analytical downlink crossover $B^* = 426.16\text{ Mbps}$) paired with `ML-DSA-65` owner-signed FP32 cluster anchors ($k = 6$, `293.50 KiB`) and $\tau_{\mathrm{hyb}} = 1.5 \times 10^{-4}$, achieving `0.00%` (`0/2,000`) benign false rejections, `99.90%` (`999/1,000`) blinded zero-reuse red-team Rank-11 detection, and `99.58%` (`1,420/1,426`; 10k campaign-cluster bootstrap 95% CI `[99.30, 99.86]%`, exact Clopper-Pearson 95% CI `[99.09, 99.85]%`) unseen-seed near-margin chaos detection.
3. **Leakage-Aware Multi-Probe Routing:** Deterministic water-filling dummy probes attenuate single-epoch hotspot identification under an explicitly defined passive bucket-ID observer model from `58.0%` to `8.8%` (`SIFT1M`) and `31.2%` to `8.0%` (`BGE-M3`) within the same `1-CT` slot budget.

---

## 2. Repository Structure (`CAPQ-Pareto-FutureInternet-v1`)

- `08_manuscript_future_internet/` — Modular MDPI *Future Internet* LaTeX sources (`main.tex`, `supplement.tex`, `Definitions/mdpi_fi.cls`, vector `figures/`, and `tables_mdpi/`).
- `09_submission_bundle_future_internet/FINAL_FUTURE_INTERNET_SUBMISSION/` — Compiled review-ready PDFs (`CAPQ-Pareto-Main-FutureInternet-MDPI.pdf`, `CAPQ-Pareto-Supplement-FutureInternet-MDPI.pdf`), self-contained LaTeX archive (`CAPQ-Pareto-Source-FutureInternet-MDPI.zip`), `PROVENANCE_MANIFEST_CAPQ-Pareto-FutureInternet-v1.json`, and 64-hex `SHA256SUMS_FUTURE_INTERNET.txt`.
- `06_experiments_results/` — Immutable raw CSV/JSON measurement artifacts verified against `SHA256SUMS_FUTURE_INTERNET.txt`.
- `VERSION_MANIFEST.md` — Four-stage artifact lineage and locked-hardware zero-estimation policy.

---

## 3. Clean-Room Verification & Zero-Estimation Provenance

All empirical metrics strictly adhere to the **Zero Estimation / 100% Real Execution** policy on a locked hardware baseline. Every raw CSV/JSON measurement artifact remains **100% bit-identical** to frozen measurement commit `b21ec9cb5b` (zero post-freeze raw measurement modifications).

    sha256sum -c 09_submission_bundle_future_internet/SHA256SUMS_FUTURE_INTERNET.txt
    python3 09_submission_bundle_future_internet/vfi_reviewer_audit/verify_final_readiness.py