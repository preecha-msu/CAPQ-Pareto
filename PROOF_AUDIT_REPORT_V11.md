# Independent Cryptographic Proof Audit Report (V11 — CAPQ-Pareto)

## 1. Scope & Assumptions Audited
- **Target Claims:** Theorem 1 (2-DOF CAPQ-DualScalar B4 coupled-noise & copula bounds), Proposition 2 (anchor/rank robustness & tie-zone regime), and Eq. (6) four-game hybrid reduction (G0 -> G1 -> G2 -> G3).
- **Adversary Model:** PPT semi-malicious worker / network adversary without secret RLWE key or anchor-selection PRF key, selecting adaptive perturbation vectors prior to observing post-verification secret state.

## 2. Key/Domain Separation & Zero-Bias Sampling (G0 -> G1)
- Anchor-selection PRF uses an independent 256-bit key separated from transport/KEM/signing keys and domain-separated tags (CAPQ-V10-ANC || epoch || bucket || idx).
- Subset sampling uses partial Fisher-Yates with rejection sampling on multiples of (B_max - j) so subset/permutation bias is zero.

## 3. Post-Verification Causality, Side Channels & DPI (G1 -> G2)
- Client-side B4 verification executes after all response fragments of query t are received and reassembled; hence in-query timing, fragment counts, packet sizes, and NACKs are causally independent of the verification bit.
- Under constant-rate silent fail-closed pacing (A4), reject verdicts do not emit explicit error frames, reset associations, or modulate subsequent inter-query intervals, closing observable feedback leakage within the modeled transcript.

## 4. 3Q RLWE IND-CPA Hybrids & Frechet-Hoeffding Marginal Conditions (G2 -> G3)
- Each query carries 3 RLWE ciphertexts, yielding 3Q = 3,000 ciphertext hybrids for Q = 1,000 without circular-security assumptions.
- Frechet-Hoeffding copula bounds require uniform marginals on [0,1]; for non-uniform marginals with peak density f_max, the density-scaled bound applies.
