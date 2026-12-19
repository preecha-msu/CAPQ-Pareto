# Independent Verification & Clean-Room Audit Guide (`CAPQ-Pareto-FutureInternet-V3`)

**Scope Disclosure:** All verification scripts executed inside this repository to date represent *author-conducted clean-room recomputation* on a locked hardware baseline. This standalone 8-step guide enables any external reviewer or independent researcher to perform a zero-trust third-party audit.

## 8-Step Third-Party Verification Checklist
1. **SHA-256 & Frozen Commit Provenance (`b21ec9cb5b`):** Run `run_v3_full_verification_suite.py` to verify all 64-hex SHA-256 digests of raw CSV logs and compiled artifacts.
2. **OCI Clean-Room Build (`10_reproducibility_container/`):** Build the C17/C++20 transport binaries (`OpenSSL 3.5.5`) and `OpenFHE v1.2.3` verifier inside the pinned container.
3. **Zero-Reuse `B4` Verifier Audit:** Re-verify `2,000/2,000` benign (`0.00%` FRR), `2,000/2,000` primary Rank-11 hijack, and cross-ISA transcript `0x7be1c0e6734ab91e`.
4. **Blinded Red-Team & Coupled-Noise Correlation Sweep (`11_blinded_redteam_challenge/`):** Verify `FAR = 0.055%-0.115%` across `rho in [0, 0.90]` (`11-23/20,000` slot-draws) and `999/1,000` (`99.90%`) blinded grey-box minimax detection.
5. **WAN Fault-Injection Benchmark:** Execute the 36 ms / 2%-loss Linux `tc netem` harness comparing `CAPQ-UDP` user-space datagram framing against hybrid-PQC QUIC and PQC-TLS TCP.
6. **Theorem 1 & Eq. (6) Proof-to-Code Inspection:** Audit RLWE IND-CPA hybrid reduction, HMAC-SHA256 domain separation, OS/OpenSSL CSPRNG scalar draws, and `Leak_fb(Q) = 0` silent drop enforcement (Table S23).
7. **Small-Cluster `P10` & Table S13 Raw-Log Recomputation:** Recompute Table S13 Part A (`7/500 = 1.40%`, Exact 95% CI `[0.56%, 2.86%]`) and all 16 `P10` LOCO subsets, Jackknife-`t_15` CI, and Beta-Binomial MLE (Table S25).
8. **Cross-Document Inventory & Tolerance Report:** Confirm unified `CAPQ-Pareto-FutureInternet-V3` headers and exact `Sections S1–S8, Figures S1–S13, Tables S1–S25` parity between Main Manuscript and Supplementary Material.
