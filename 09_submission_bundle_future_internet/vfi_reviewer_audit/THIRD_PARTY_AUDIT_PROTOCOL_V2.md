# Independent Third-Party Cryptographic & Clean-Room Audit Protocol (`CAPQ-Pareto-FutureInternet-v2`)

This protocol enables an external reviewer or independent researcher (not affiliated with the author) to execute a zero-trust audit of **CAPQ-Pareto** against frozen measurement baseline commit `b21ec9cb5b`.

## Part A: 6-Point External Cryptographic Proof Review Checklist (Theorem 1 & Eq. 6)
1. **RLWE IND-CPA Hybrid Reduction:** Verify replacement of client `RNS-CKKS` query encryption (`HEStd_128_classic`, `log2(QP) = 140 <= 218` bits) with zero encryption under passive cloud adversaries.
2. **HMAC-SHA256 PRF & Domain Separation:** Verify domain-separated key derivation and tag binding across epoch IDs and bucket probe tuples.
3. **CSPRNG Scalar Independence:** Verify fresh `(alpha_1, alpha_2) ~ U[0.65, 1.45]^2` draws via OS/OpenSSL CSPRNG (`delta_fp <= 8.88e-17 << eps_sup = 1.07e-5`) and empirical coupled-noise sensitivity across `rho in [0, 0.90]` (`FAR = 0.055%-0.115%`, Table 8a).
4. **Zero-Feedback Condition (`Leak_fb(Q) = 0`):** Verify silent client drop/failover without oracle rejection bit exposure.
5. **Observable Network Transcript Invariance:** Verify uniform padded `1-CT` payload framing (`132,103 B`) and deterministic water-filling dummy bucket padding under the stated passive observer model.
6. **Proof-to-Code Assumption Alignment:** Confirm cross-ISA deterministic verifier transcript `0x7be1c0e6734ab91e` across `x86_64` and `ARM64` strict/FMA builds.

## Part B: One-Command Clean-Room Artifact & Statistical Reproduction
    sha256sum -c 09_submission_bundle_future_internet/SHA256SUMS_FUTURE_INTERNET.txt
    python3 09_submission_bundle_future_internet/vfi_reviewer_audit/verify_v2_independent_audit_pack.py
