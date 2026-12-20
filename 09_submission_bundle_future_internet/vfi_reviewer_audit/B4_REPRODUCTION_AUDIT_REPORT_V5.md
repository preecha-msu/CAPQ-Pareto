# Zero-Trust B4 Reproduction & P9 Raw-Log Audit Report (`CAPQ-Pareto-FutureInternet-V5`)

1. **2,000 Fresh Hold-Out CTs (`92f95621b88497bd`):** `0/2,000` exceedances (`FRR = 0.00%`,
   two-sided 95% CI `[0.00%, 0.18%]`, one-sided `zeta_noise,95% <= 0.150%`).
2. **Primary-Only Rank-11 Hijack (`592125eee0343f69`):** `2,000/2,000` (`100.00%`) detected.
3. **3-Slice Minimax Co-Tampering (`290e837d926f5722`):** `B4` `11/20,000` (`FAR = 0.055%`,
   `ASR = 0.050%`) vs. `B3` `487/20,000` (`FAR = 2.435%`, `44.3x` reduction; `< 0.086%` bound).
4. **Coupled-Noise Correlation Ablation:** `0.055%` (`rho=0.50`), `0.115%` (`rho=0.90`),
   `0.380%` (`rho=0.99`), `2.555%` (`rho=1.00` 1-DOF collapse).
5. **Blinded Red-Team & Tie-Zone Boundary (`534917a399fbabe1`):** `1,000/1,000` SHA-256
   commitments verified; `RT1` `99.90%` detected; `RT2/RT4` tie-zone ASR `1.50%` / `2.50%`.
6. **P9 Markov-Chaos Denominator (`50bbf1dbae84992b`):** `25,008` total events =
   `24,241/24,241` (`100.00%`) legitimate queries + `767/767` (`100.00%`) tamper detections.
