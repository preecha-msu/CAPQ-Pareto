# Independent Cryptographic Proof Audit Report (`V12`)

- **Scope:** Theorem 1 (2-DOF Dual-Scalar Coupled-Noise Bound & PIT/Sklar Fréchet–Hoeffding Analysis) and Eq. (6) Multi-Query / Multi-Epoch Hybrid Reduction ($G_0 \to G_3$).
- **Verification Script:** `scripts/verify_v12_cryptographic_proofs_formal.py`
- **Raw Verification Output:** `06_experiments_results/v10_tdsc_raw_logs/v12_formal_proof_audit.json`

## Audit Findings Across All 6 Reviewer Items (Major 3)
1. **HMAC-SHA256 Anchor PRF $\to$ Uniform Subset Replacement:** Replacing keyed HMAC-SHA256 subset selection with uniform random subsets incurs advantage bounded by $\mathsf{Adv}^{\mathsf{PRF}}_{\mathrm{HMAC}}(E)$ under independent anchor key $K_{\mathrm{anc}}$.
2. **Key & Domain Separation:** Distinct domain-separated keys are derived for anchor selection (`CAPQ-V12-DOMAIN-ANCHOR-PRF`), ephemeral scalar generation (`CAPQ-V12-DOMAIN-SCALAR-GEN`), and PQC epoch keys (`CAPQ-V12-DOMAIN-PQC-EPOCH`), preventing cross-primitive key reuse.
3. **Rejection Sampling & Fisher–Yates Unbiasedness:** Discarding draws $\ge \lfloor 2^{32}/m \rfloor \cdot m$ yields zero modulo bias ($\Delta_{\mathrm{perm}} = 0$), empirically verified over $128{,}000$ accepted draws.
4. **RLWE IND-CPA Hybrid Step Count:** Each of the $Q$ queries carries $3$ RLWE ciphertexts, yielding $3Q$ sequential sub-hybrids per epoch without circular secret-key dependence.
5. **Adversary Observable Transcript:** Adversary view $\mathcal{O}_t = (\mathsf{ct}_t, \tau_t, |\mathsf{req}_t|, |\mathsf{resp}_t|, \mathsf{nack}_t, \mathsf{conn\_state}_t)$ explicitly includes timing, packet/payload sizes, retransmissions/NACKs, and connection state; verification occurs after response reassembly under constant-rate silent fail-closed pacing so server transcripts leak zero scalar verification bits.
6. **Fréchet–Hoeffding Copula & Uniform Marginals:** Probability Integral Transform (PIT) $U_j = F_\alpha(\alpha_{t,j})$ maps continuous scalar marginals to $\mathrm{Uniform}(0,1)$ before applying Sklar's theorem and Fréchet–Hoeffding bounds ($\mu_C(J_1\times J_2)\le \min(\mu(J_1),\mu(J_2))$). When marginals are non-uniform with density bounded by $c\cdot f_{\mathrm{unif}}$, bounds scale by the density factor $c$.
