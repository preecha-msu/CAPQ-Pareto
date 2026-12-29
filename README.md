# CAPQ-Pareto: Cross-Layer Post-Quantum WAN Transport, Verifiable Single-Ciphertext Aggregation, and Leakage-Aware Multi-Probe Routing for Edge-Cloud Retrieval

**Target Journal:** *Cryptography* (MDPI) — **Submission Release Package `CAPQ-Pareto-Cryptography-V1` (MDPI LaTeX v7.0a)**  
**Zenodo Archival DOI:** [`10.5281/zenodo.25743528`](https://doi.org/10.5281/zenodo.25743528)

---

## 1. Overview & Cryptographic Engineering Contributions

**CAPQ-Pareto** is a cross-layer edge-cloud confidential retrieval and post-quantum wide-area network (WAN) architecture spanning three co-designed mechanisms:

1. **Verifiable Single-Ciphertext (`1-CT`) Homomorphic Aggregation (`CAPQ-DualScalar B4`):** Compresses multi-bucket `RNS-CKKS` responses $7.05\times$ into **132,103 B** (`129.01 KiB`, analytical downlink crossover $B^* = 426.16\text{ Mbps}$) and binds two-degree-of-freedom ephemeral scalar checks to `ML-DSA-65` owner-signed FP32 cluster anchors ($k = 6$, `293.50 KiB`) without independent-noise assumptions—achieving `0/2,000` false rejections, `2,000/2,000` primary-slice Rank-11 hijack detection, `0.055%–0.115%` coupled-noise false acceptance ($\rho \in [0, 0.90]$), `99.90%` (`999/1,000`) blinded red-team detection, and `99.58%` (`1,420/1,426`; 10k campaign-cluster bootstrap 95% CI `[99.30, 99.86]%`) unseen-seed near-margin chaos detection.
2. **Post-Quantum Datagram Protocol Engineering (`CAPQ-UDP`):** Combines dual-epoch hybrid `X25519 + ML-KEM-768` session pooling, 16-KiB dual-Bloom 0-RTT replay filtering, AIMD micro-pacing (Jain's fairness $J = 0.9050\text{--}0.9608$ alongside TCP Cubic), and RTT-scaled RFC 9308 TCP failover—cutting 36 ms / 2%-burst-loss WAN warm 1-CT P99 latency to **37.49 ms** (vs. **109.31 ms** for hybrid-PQC RFC 9000 QUIC and **73.81 ms** for PQC-TLS 1.3 TCP) with `100.00%` legitimate query completion across soak, 25,008-event Markov-chaos, and `16/16` unseen-seed campaigns.
3. **Leakage-Aware Multi-Probe Routing:** Deterministic water-filling dummy bucket probes with rotated epochs reduce passive-observer hotspot accuracy to `8.0%–8.8%` and bound 100,000-query mutual information leakage to `0.081–0.143 bits`.

---

## 2. Repository Structure (`CAPQ-Pareto-Cryptography-V1`)

- `08_manuscript_future_internet/` — Modular MDPI *Cryptography* (`v7.0a`) LaTeX sources (`main.tex`, `supplement.tex`, official `Definitions/`, vector `figures/`, and `tables_mdpi/`).
- `09_submission_bundle_future_internet/FINAL_CRYPTOGRAPHY_SUBMISSION/` — Compiled MDPI `v7.0a` PDFs (`CAPQ-Pareto-Main-Cryptography-MDPI.pdf`, `CAPQ-Pareto-Supplement-Cryptography-MDPI.pdf`) and Susy upload archives (`CAPQ-Pareto-Source-Cryptography-MDPI.zip`, `CAPQ-Pareto-Supplement-Cryptography-MDPI.zip`).
- `06_experiments_results/` — Immutable raw CSV/JSON measurement artifacts verified against `SHA256SUMS_FUTURE_INTERNET.txt`.
- `VERSION_MANIFEST.md` — Multi-stage artifact lineage and locked-hardware zero-estimation policy.

---

## 3. Clean-Room Verification & Zero-Estimation Provenance

All empirical metrics adhere to the **Zero Estimation / Real Execution** policy on a locked hardware baseline. Raw CSV/JSON measurement artifacts remain bit-identical to frozen measurement commit `b21ec9cb5b` (zero post-freeze raw measurement modifications).

```bash
sha256sum -c 09_submission_bundle_future_internet/SHA256SUMS_FUTURE_INTERNET.txt
python3 09_submission_bundle_future_internet/vfi_reviewer_audit/verify_final_readiness.py
```
