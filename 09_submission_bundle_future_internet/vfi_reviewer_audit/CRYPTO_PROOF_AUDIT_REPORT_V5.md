# Six-Point Machine-Verified Cryptographic Proof-to-Code Audit (`Theorem 1` & `Eq. (6)`, `V5`)

**Attribution Disclosure:** Author-packaged deterministic source-and-artifact verification
over frozen commit `b21ec9cb5b` (structured for 60-second external cryptographer reproduction).

## Inspected Source Modules
- `scripts/run_v9_casb_1000trials.cpp` (`39677` B, `sha256 = 1b635b33de181af0...`)
- `scripts/run_v10_disjoint_holdout_2000ct_openfhe.cpp` (`13566` B, `sha256 = 03c90916890275a9...`)
- `scripts/run_v10_independent_2000ct_b0_b3_b4_audit.cpp` (`16380` B, `sha256 = c19d7601b831be45...`)
- `scripts/run_v10_e10b_5stack_dos_fairness.c` (`50595` B, `sha256 = 50a8f405779f837f...`)
- `scripts/run_v10_e10d_markov_chaos_25k.c` (`15862` B, `sha256 = 3dee49275f6e0158...`)
- `06_experiments_results/v11_cleanroom_repro/run_v14_p10_isolated_16campaigns.c` (`13230` B, `sha256 = edec8de9d359664b...`)
- `11_blinded_redteam_challenge/independent_redteam_attacker.py` (`4556` B, `sha256 = 250d49aae163f38b...`)

## Verified Six-Point Proof Conditions
1. **Exact `3Q` RLWE Sub-Hybrids (`G_0 -> G_1 -> G_2 -> G_3`):** 3 ciphertexts/query
   `(Enc(q_t), Enc(a1*q_t), Enc(a2*q_t))` -> `3Q * Adv^{IND-CPA}_{RLWE}(lambda)`.
2. **RLWE `IND-CPA` Parameter & `IND-CPA^D` Scope:** `N = 8192`, `log_2(QP) = 140 <= 218`
   bits (`HEStd_128_classic`); client-isolated `sk_CKKS` releases zero decrypted floats.
3. **Key & `HMAC-SHA256` Domain Separation:** `K_anc` (`CAPQ-V10-ANC`, Fisher-Yates
   rejection sampling, `Delta_perm = 0`) disjoint from KEM, `ML-DSA-65`, and AEAD keys.
4. **CSPRNG Scalar Independence (`A1`):** Per-query/per-client `[0.65, 1.45]^2` draws;
   empirical `|rho| <= 0.005`, `C = 16` collusion `I = 0` bits, FP64 step `<= 8.88e-17`.
5. **Observable Wire Transcript (`O_t`):** Constant `132,103 B` 1-CT (`98` frags),
   `0 B` pre-auth reflection (`BAF = 0.0000x`), arrival timing scoped as channel `L2/L4`.
6. **`Leak_fb(Q) = 0` Condition:** Silent local drop under constant-rate emission;
   violating `(A1)+(A4)` via static reuse + `40 us` timing leak raises FAR to `49.50%`.
