# Independent Cryptographic Proof Audit Report (`V13`)

- **Target Claims:** Theorem 1 (2-DOF Dual-Scalar Coupled-Noise Bound & PIT/Sklar Fréchet–Hoeffding Analysis) and Eq. (6) Multi-Query / Multi-Epoch Hybrid Reduction ($G_0 \to G_3$).
- **Empirical Ciphertext Check (`v13_openfhe_scalar_invariance.cpp` with `OpenFHE` CKKS-RNS, `RingDim=16384`, `HEStd_128_classic`):**
  - Serialized ciphertext sizes across $\alpha \in \{0.85, 1.00, 1.15\}$: `[787827, 787827, 787827]` bytes (identical across scalars: `True`).
  - Maximum CKKS scalar-product absolute error: `4.040e-13` (`<< \tau_{\mathrm{hyb}} = 1.5\times 10^{-4}`).

## Key Distinction & Limitations Identified
1. **Computational Hiding ($G_0$) vs. Zero Mutual Information ($G_3$):** In game $G_0$, ephemeral scalars $(\alpha_{t,1}, \alpha_{t,2})$ are computationally hidden under RLWE IND-CPA rather than information-theoretically independent of ciphertexts in $G_0$. Zero mutual information $I(\boldsymbol{\alpha}_{1:Q}; \mathcal{O}_{1:Q}^{(G_3)}) = 0$ holds after the $3Q$ RLWE sub-hybrids replace ciphertexts with $\mathsf{Enc}_{\mathsf{pk}}(\mathbf{0})$ **provided** three side-channel closure conditions hold: (S1) fixed serialized ciphertext/packet lengths independent of $\alpha$, (S2) transport/MAC/epoch rejection before CKKS decryption/score exposure, and (S3) constant-rate silent pacing with zero retry/timing feedback correlated with verification outcome.
2. **Observed Limitations:** Without constant-rate pacing (S3 violated), inter-query arrival timing or retry bursts can leak state/feedback; sub-threshold perturbations below $\tau_{\mathrm{hyb}}$ remain inside the noise tolerance envelope.
