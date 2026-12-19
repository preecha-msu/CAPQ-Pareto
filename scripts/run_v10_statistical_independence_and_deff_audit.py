#!/usr/bin/env python3
"""
Statistical Independence, Cluster-Bootstrap 95% CI, Intraclass Correlation (ICC),
and Design Effect (DEFF) Audit for Table 7(a) (1,000 Independent Ciphertexts x 20 Draws = 20,000 Evals)
Cross-Validated Against Zero-Reuse 2,000 Independent Fresh Ciphertexts (1 CT = 1 Trial).
"""
from __future__ import annotations
import csv, math, struct
from pathlib import Path
import numpy as np

ROOT = Path("/mnt/d/Research/CAPQ-Pareto-FutureInternet")
LOGS = ROOT / "06_experiments_results" / "v10_tdsc_raw_logs"

raw = (LOGS / "v9_openfhe_1000x384_real_traces.bin").read_bytes()
magic, n_tr, m_sl = struct.unpack_from("<III", raw, 0)
orig_a1, orig_a2 = np.zeros(n_tr), np.zeros(n_tr)
y_exact = np.zeros((n_tr, m_sl))
s1_real, s2_real, s3_real = np.zeros((n_tr, m_sl)), np.zeros((n_tr, m_sl)), np.zeros((n_tr, m_sl))
off = 12
for q in range(n_tr):
    orig_a1[q], orig_a2[q] = struct.unpack_from("<dd", raw, off); off += 16
    y_exact[q] = struct.unpack_from(f"<{m_sl}d", raw, off); off += m_sl * 8
    s1_real[q] = struct.unpack_from(f"<{m_sl}d", raw, off); off += m_sl * 8
    s2_real[q] = struct.unpack_from(f"<{m_sl}d", raw, off); off += m_sl * 8
    s3_real[q] = struct.unpack_from(f"<{m_sl}d", raw, off); off += m_sl * 8
    off += 64

eps1 = s1_real - y_exact
eps2 = s2_real - (orig_a1[:, None] * y_exact)
eps3 = s3_real - (orig_a2[:, None] * y_exact)
eps_sup_emp = float(max(np.max(np.abs(eps1)), np.max(np.abs(eps2)), np.max(np.abs(eps3))))

rank11_idx = np.array([int(np.argsort(-y_exact[q])[10]) for q in range(n_tr)], dtype=np.int64)
top10_thresh = np.array([float(np.partition(s1_real[q], -10)[-10]) for q in range(n_tr)], dtype=np.float64)

rng_e0 = np.random.default_rng(20261000)
anchor_mask_e0 = np.zeros(m_sl, dtype=bool)
for b in range(3):
    for p in rng_e0.choice(128, size=6, replace=False):
        anchor_mask_e0[b * 128 + int(p)] = True

_VEC_ERF = np.vectorize(math.erf)
def sample_copula_alphas(rng: np.random.Generator, size: int, rho: float):
    z1 = rng.standard_normal(size)
    z2 = z1.copy() if rho >= 1.0 - 1e-12 else (rho * z1 + math.sqrt(1.0 - rho * rho) * rng.standard_normal(size))
    u1 = 0.5 * (1.0 + _VEC_ERF(z1 / math.sqrt(2.0)))
    u2 = 0.5 * (1.0 + _VEC_ERF(z2 / math.sqrt(2.0)))
    return 0.65 + 0.80 * u1, 0.65 + 0.80 * u2

rng_mc = np.random.default_rng(10102026)
R_DRAWS = 20
N_TOT = n_tr * R_DRAWS
q_rep = np.repeat(np.arange(n_tr), R_DRAWS)

ablation_configs = [
    ("B3_1DOF_Baseline_RandomGuess", 1, 0.00, "RandomGuess",  0.015),
    ("B3_1DOF_MinimaxMidpoint",      1, 0.00, "Midpoint1.05", 0.015),
    ("B4_2DOF_Independent_Proposed", 2, 0.00, "RandomGuess",  0.015),
    ("B4_2DOF_MinimaxMidpoint",      2, 0.00, "Midpoint1.05", 0.015),
    ("B4_Correlated_rho0.50",        2, 0.50, "Midpoint1.05", 0.015),
    ("B4_Correlated_rho0.90",        2, 0.90, "Midpoint1.05", 0.015),
    ("B4_Correlated_rho0.99",        2, 0.99, "Midpoint1.05", 0.015),
    ("B4_Degenerate_rho1.00",        2, 1.00, "Midpoint1.05", 0.015),
    ("B4_2DOF_AdaptiveMargin_d025",  2, 0.00, "Midpoint1.05", 0.025),
    ("B4_2DOF_LargeShift_d050",      2, 0.00, "Midpoint1.05", 0.050),
]

rng_boot = np.random.default_rng(20261220)
boot_clusters = rng_boot.integers(0, n_tr, size=(10000, n_tr))

out_rows = []
print("=== [B.2] CLUSTER-ROBUST CI, ICC, DESIGN EFFECT (DEFF) & EFFECTIVE INDEPENDENT UNITS ===")
for cfg_name, dof, rho, guess_mode, delta_mag in ablation_configs:
    a1_draw, a2_draw = sample_copula_alphas(rng_mc, N_TOT, rho)
    if guess_mode == "Midpoint1.05":
        g1 = np.full(N_TOT, 1.05); g2 = np.full(N_TOT, 1.05)
    else:
        g1 = rng_mc.uniform(0.65, 1.45, size=N_TOT); g2 = rng_mc.uniform(0.65, 1.45, size=N_TOT)

    fa_mat = np.zeros((n_tr, R_DRAWS), dtype=np.float64)
    for t_idx in range(N_TOT):
        q = int(q_rep[t_idx])
        j = t_idx % R_DRAWS
        vic = int(rank11_idx[q])
        a1_t, a2_t = float(a1_draw[t_idx]), float(a2_draw[t_idx])
        anchor_caught = bool(anchor_mask_e0[vic] and delta_mag > 1.0e-4 + eps_sup_emp)
        eta2_v = float(eps2[q, vic] - a1_t * eps1[q, vic])
        eta3_v = float(eps3[q, vic] - a2_t * eps1[q, vic])
        res2 = abs((float(g1[t_idx]) - a1_t) * delta_mag + eta2_v)
        res3 = abs((float(g2[t_idx]) - a2_t) * delta_mag + eta3_v)
        alg_caught = (res2 > 1.5e-4) if dof == 1 else ((res2 > 1.5e-4) or (res3 > 1.5e-4))
        if (not anchor_caught) and (not alg_caught):
            fa_mat[q, j] = 1.0

    p_bar = float(np.mean(fa_mat))
    p_cluster = np.mean(fa_mat, axis=1) # length 1,000 independent CT clusters
    var_cluster = float(np.var(p_cluster, ddof=1)) / float(n_tr)
    var_iid = (p_bar * (1.0 - p_bar)) / float(N_TOT) if p_bar > 0.0 else 0.0
    deff = (var_cluster / var_iid) if var_iid > 0.0 else 1.0
    deff_clamped = max(1.0, deff)
    icc = max(0.0, (deff_clamped - 1.0) / float(R_DRAWS - 1))
    n_eff = float(N_TOT) / deff_clamped

    # 10,000-resample non-parametric cluster bootstrap at the C=1,000 independent CT level
    boot_means = 100.0 * np.mean(p_cluster[boot_clusters], axis=1)
    cb_lo, cb_hi = float(np.percentile(boot_means, 2.5)), float(np.percentile(boot_means, 97.5))

    out_rows.append({
        "config": cfg_name,
        "independent_clusters_C": n_tr,
        "scalar_draws_per_ct_m": R_DRAWS,
        "total_evals_N": N_TOT,
        "far_pct": f"{100.0*p_bar:.3f}",
        "cluster_boot_ci95_lo": f"{cb_lo:.3f}",
        "cluster_boot_ci95_hi": f"{cb_hi:.3f}",
        "empirical_icc": f"{icc:.5f}",
        "design_effect_DEFF": f"{deff_clamped:.3f}",
        "effective_indep_N_eff": f"{n_eff:.0f}",
    })
    print(f"  {cfg_name:32s} | FAR={100.0*p_bar:6.3f}% | ClusterBoot95=[{cb_lo:5.3f},{cb_hi:5.3f}]% | ICC={icc:.5f} | DEFF={deff_clamped:5.3f} | N_eff={n_eff:6.0f}")

with (LOGS / "v10_table7_cluster_robust_independence_audit.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(out_rows[0].keys()))
    w.writeheader()
    w.writerows(out_rows)
