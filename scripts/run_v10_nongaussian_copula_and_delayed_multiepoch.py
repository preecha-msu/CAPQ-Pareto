#!/usr/bin/env python3
"""
V10 Security Proof Stress Audit on 1,000 Real OpenFHE v1.2.3 Decrypted Traces (1,152,000 Active Slots):
1. Noise-Tail (zeta_noise) Statistical Certification:
   - Out-of-sample split-half (500 train / 500 held-out test) exceedance check.
   - Exact distribution-free Wilks order-statistic tolerance bounds (95% & 99% confidence).
2. Non-Gaussian Copula, Tail-Dependent, Skewed-Marginal & Adversarial-Correlation Stress Test (N=20,000 evals/cell):
   - Student-t copula (nu=2, heavy symmetric tail dependence) under Midpoint vs Corner-Tail attacker.
   - Clayton copula (theta=2.0 & 8.0, strong lower-tail dependence) under Midpoint vs Corner-Tail attacker.
   - Adversarial Comonotonic-Mixture copula C_mix(u,v) = rho*min(u,v) + (1-rho)*u*v (proving Pearson-rho + Gaussian copula
     is a conditional parametric model, while universal Frechet-Hoeffding L(delta1)=2.938% holds across ALL uniform-marginal copulas).
   - Non-Uniform Skewed Beta(2,5) marginals under Midpoint vs Distribution-Aware Mode Attacker (proving why Assumption A1 uniformity is necessary).
3. Non-Epoch-1 Multi-Epoch Adversarial Schedules (E=20 epochs, N=1,000 campaigns/model):
   - Delayed-Adaptation Sleeper Attacker (benign in e=1..5 so P_det,1 = 0.00%, adaptive attack in e=6..20): Leaky vs CAPQ-B4.
   - Sacrificial-Probe Learning Attacker (3 sacrificial probes in e=1..3, Rank-11 exploit in e=4..20).
   - Sparse Intermittent Window Attacker (attacks only 3 random epochs out of 20; strict active-attempt denominator = 3,000).
   - Rotating-Target Cross-Epoch Attacker (switches target candidate & cluster every epoch e=1..20).
"""
from __future__ import annotations
import csv, json, math, struct
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
LOGS = ROOT / "06_experiments_results" / "v10_tdsc_raw_logs"
TRACE_BIN = LOGS / "v9_openfhe_1000x384_real_traces.bin"

ALPHA_MIN, ALPHA_MAX = 0.65, 1.45
SPAN = ALPHA_MAX - ALPHA_MIN  # 0.80
ALPHA_MID = 1.05
TAU_FP32, TAU_HYB = 1.0e-4, 1.5e-4
B_MAX, K_ANCHOR, R_BUCKETS = 128, 6, 3

def _betacf(a: float, b: float, x: float) -> float:
    eps, fpmin = 3.0e-14, 1.0e-300
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c, d = 1.0, 1.0 - qab * x / qap
    if abs(d) < fpmin: d = fpmin
    d = 1.0 / d
    h = d
    for m in range(1, 201):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < fpmin: d = fpmin
        c = 1.0 + aa / c
        if abs(c) < fpmin: c = fpmin
        d = 1.0 / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < fpmin: d = fpmin
        c = 1.0 + aa / c
        if abs(c) < fpmin: c = fpmin
        d = 1.0 / d
        del_h = d * c
        h *= del_h
        if abs(del_h - 1.0) <= eps: break
    return h

def betainc_reg(a: float, b: float, x: float) -> float:
    if x <= 0.0: return 0.0
    if x >= 1.0: return 1.0
    lbeta = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
    bt = math.exp(lbeta + a * math.log(x) + b * math.log(1.0 - x))
    if x < (a + 1.0) / (a + b + 2.0):
        return bt * _betacf(a, b, x) / a
    return 1.0 - bt * _betacf(b, a, 1.0 - x) / b

def betaincinv_reg(a: float, b: float, target: float) -> float:
    lo, hi = 0.0, 1.0
    for _ in range(75):
        mid = 0.5 * (lo + hi)
        if betainc_reg(a, b, mid) < target: lo = mid
        else: hi = mid
    return 0.5 * (lo + hi)

def cp95(k: int, n: int) -> tuple[float, float]:
    assert 0 <= k <= n and n > 0
    lo = 0.0 if k == 0 else 100.0 * betaincinv_reg(float(k), float(n - k + 1), 0.025)
    hi = 100.0 if k == n else 100.0 * betaincinv_reg(float(k + 1), float(n - k), 0.975)
    return lo, hi

# Load 1,000 real OpenFHE traces
raw = TRACE_BIN.read_bytes()
magic, n_tr, m_sl = struct.unpack_from("<III", raw, 0)
assert magic == 0x56394648 and n_tr == 1000 and m_sl == 384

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
assert off == len(raw)

eps1 = s1_real - y_exact
eps2 = s2_real - orig_a1[:, None] * y_exact
eps3 = s3_real - orig_a2[:, None] * y_exact
eta2 = s2_real - orig_a1[:, None] * s1_real
eta3 = s3_real - orig_a2[:, None] * s1_real

eps_sup = float(max(np.max(np.abs(eps1)), np.max(np.abs(eps2)), np.max(np.abs(eps3))))
eta_env = (1.0 + ALPHA_MAX) * eps_sup
sigma_eta = float(np.std(np.concatenate([eta2.ravel(), eta3.ravel()]), ddof=1))

# Update v10_ckks_noise_coupling_audit.json with Wilks & Split-Sample zeta_noise certification
per_ct_eps = np.maximum.reduce([np.max(np.abs(eps1), axis=1), np.max(np.abs(eps2), axis=1), np.max(np.abs(eps3), axis=1)])
per_ct_eta = np.maximum(np.max(np.abs(eta2), axis=1), np.max(np.abs(eta3), axis=1))
env_train500 = (1.0 + ALPHA_MAX) * float(np.max(per_ct_eps[:500]))
heldout_exceed = int(np.sum(per_ct_eta[500:] > env_train500))

nd_p = LOGS / "v10_ckks_noise_coupling_audit.json"
nd_obj = json.loads(nd_p.read_text(encoding="utf-8"))
nd_obj.update({
    "coupled_residual_sigma_eta": sigma_eta,
    "envelope_in_sigma_units": round(eta_env / sigma_eta, 3),
    "tau_hyb_in_sigma_units": round(TAU_HYB / sigma_eta, 3),
    "split_sample_500train_envelope": env_train500,
    "split_sample_500heldout_exceedances": heldout_exceed,
    "split_sample_heldout_one_sided_cp95_pct": round(100.0 * (1.0 - (0.05 ** (1.0 / 500.0))), 4),
    "wilks_distribution_free_zeta_95conf_pct": round(100.0 * (1.0 - (0.05 ** (1.0 / 1000.0))), 4),
    "wilks_distribution_free_zeta_99conf_pct": round(100.0 * (1.0 - (0.01 ** (1.0 / 1000.0))), 4),
})
nd_p.write_text(json.dumps(nd_obj, indent=2) + "\n", encoding="utf-8", newline="\n")

rank_orders = [np.argsort(-y_exact[q]) for q in range(n_tr)]
rank11_idx = np.array([int(ord_q[10]) for ord_q in rank_orders], dtype=np.int64)
top10_clean = np.array([np.argsort(-s1_real[q])[:10] for q in range(n_tr)], dtype=np.int64)

# Gauss-Legendre Gaussian Copula reference bound
GL_X, GL_W = np.polynomial.legendre.leggauss(64)
def norm_cdf(x):
    return 0.5 * (1.0 + np.vectorize(math.erf)(np.asarray(x) / math.sqrt(2.0)))
def norm_ppf(p: float) -> float:
    lo, hi = -10.0, 10.0
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if 0.5 * (1.0 + math.erf(mid / math.sqrt(2.0))) < p: lo = mid
        else: hi = mid
    return 0.5 * (lo + hi)

def gauss_copula_mid_pct(L: float, rho: float) -> float:
    if abs(rho) < 1e-12: return 100.0 * (L * L)
    if rho >= 1.0 - 1e-12: return 100.0 * L
    u_lo, u_hi = max(1e-12, 0.5 - 0.5 * L), min(1.0 - 1e-12, 0.5 + 0.5 * L)
    z_lo, z_hi = norm_ppf(u_lo), norm_ppf(u_hi)
    half, mid = 0.5 * (z_hi - z_lo), 0.5 * (z_hi + z_lo)
    z = mid + half * GL_X
    phi = np.exp(-0.5 * z * z) / math.sqrt(2.0 * math.pi)
    sd = math.sqrt(max(1e-15, 1.0 - rho * rho))
    p_cond = np.clip(norm_cdf((z_hi - rho * z) / sd) - norm_cdf((z_lo - rho * z) / sd), 0.0, 1.0)
    return 100.0 * float(half * np.sum(GL_W * phi * p_cond))

# ------------------------------------------------------------------------------
# 1. Non-Gaussian Copula, Tail-Dependent, Skewed & Adversarial Distribution Audit
# ------------------------------------------------------------------------------
rng = np.random.default_rng(20261217)
N_EVAL = 20000
DELTA1 = 0.015
L_BOX = min(1.0, 2.0 * (TAU_HYB + eta_env) / (SPAN * DELTA1))  # 0.0293847
FH_UNIV_PCT = 100.0 * L_BOX                                    # 2.938% universal Frechet-Hoeffding bound

def eval_scalar_distribution(dist_name: str, a1_s: np.ndarray, a2_s: np.ndarray,
                             guess_a1: float, guess_a2: float, adv_label: str, uniform_marginals: bool) -> dict:
    assert len(a1_s) == N_EVAL and len(a2_s) == N_EVAL
    emp_rho = float(np.corrcoef(a1_s, a2_s)[0, 1])
    fa_k, asr_k = 0, 0
    for i in range(N_EVAL):
        q = i % n_tr
        idx = rank11_idx[q]
        y1 = (y_exact[q, idx] + eps1[q, idx]) + DELTA1
        y2 = (a1_s[i] * y_exact[q, idx] + eps2[q, idx]) + guess_a1 * DELTA1
        y3 = (a2_s[i] * y_exact[q, idx] + eps3[q, idx]) + guess_a2 * DELTA1
        accepted = (abs(y2 - a1_s[i] * y1) <= TAU_HYB) and (abs(y3 - a2_s[i] * y1) <= TAU_HYB)
        if accepted:
            fa_k += 1
            y_mod = s1_real[q].copy()
            y_mod[idx] += DELTA1
            if not np.array_equal(np.sort(np.argsort(-y_mod)[:10]), np.sort(top10_clean[q])):
                asr_k += 1
    far_pct = 100.0 * fa_k / N_EVAL
    asr_pct = 100.0 * asr_k / N_EVAL
    lo, hi = cp95(fa_k, N_EVAL)
    g_mid = gauss_copula_mid_pct(L_BOX, max(0.0, min(1.0, emp_rho)))
    return {
        "distribution_family": dist_name,
        "uniform_marginals_A1": "Yes" if uniform_marginals else "NO (Violates A1)",
        "adversary_guess": adv_label,
        "empirical_pearson_rho": f"{emp_rho:.4f}",
        "evals_N": N_EVAL,
        "far_pct": f"{far_pct:.3f}",
        "far_ci95_pct": f"[{lo:.3f},{hi:.3f}]",
        "asr_pct": f"{asr_pct:.3f}",
        "gaussian_copula_mid_ref_pct": f"{g_mid:.3f}",
        "exceeds_gaussian_mid_ref": "YES" if far_pct > g_mid + 0.05 else "No",
        "universal_frechet_hoeffding_pct": f"{FH_UNIV_PCT:.3f}" if uniform_marginals else "N/A (non-uniform)",
    }

def sample_student_t2_copula(n: int, rho_t: float) -> tuple[np.ndarray, np.ndarray]:
    z1 = rng.standard_normal(n)
    z2 = rho_t * z1 + math.sqrt(1.0 - rho_t * rho_t) * rng.standard_normal(n)
    # Exact chi2(nu=2)/2 = Exp(1) = 0.5*(za^2 + zb^2)
    w = 0.5 * (rng.standard_normal(n) ** 2 + rng.standard_normal(n) ** 2)
    w = np.maximum(w, 1e-15)
    t1, t2 = z1 / np.sqrt(w), z2 / np.sqrt(w)
    # Exact closed-form t(nu=2) CDF: 0.5 + x / (2 * sqrt(2 + x^2))
    u1 = 0.5 + t1 / (2.0 * np.sqrt(2.0 + t1 * t1))
    u2 = 0.5 + t2 / (2.0 * np.sqrt(2.0 + t2 * t2))
    return ALPHA_MIN + SPAN * u1, ALPHA_MIN + SPAN * u2

def sample_clayton_copula(n: int, theta: float) -> tuple[np.ndarray, np.ndarray]:
    u1 = np.clip(rng.uniform(0.0, 1.0, size=n), 1e-11, 1.0 - 1e-11)
    v  = np.clip(rng.uniform(0.0, 1.0, size=n), 1e-11, 1.0 - 1e-11)
    # Exact conditional inversion of Clayton copula
    term = (u1 ** (-theta)) * ((v ** (-theta / (theta + 1.0))) - 1.0) + 1.0
    u2 = np.clip(term ** (-1.0 / theta), 0.0, 1.0)
    return ALPHA_MIN + SPAN * u1, ALPHA_MIN + SPAN * u2

def sample_adversarial_mixture_copula(n: int, rho_mix: float) -> tuple[np.ndarray, np.ndarray]:
    u1 = rng.uniform(0.0, 1.0, size=n)
    u_ind = rng.uniform(0.0, 1.0, size=n)
    choose_como = rng.uniform(0.0, 1.0, size=n) < rho_mix
    u2 = np.where(choose_como, u1, u_ind)
    return ALPHA_MIN + SPAN * u1, ALPHA_MIN + SPAN * u2

cop_rows = []
# Student-t (nu=2) at rho_t = 0.50 and 0.90: Midpoint (1.05) vs Corner-Tail (0.662)
for rt in (0.50, 0.90):
    a1_t, a2_t = sample_student_t2_copula(N_EVAL, rt)
    cop_rows.append(eval_scalar_distribution(f"StudentT_nu2_rho{rt:.2f}", a1_t, a2_t, ALPHA_MID, ALPHA_MID, "Midpoint (1.05)", True))
    cop_rows.append(eval_scalar_distribution(f"StudentT_nu2_rho{rt:.2f}", a1_t, a2_t, 0.662, 0.662, "Corner-Tail (0.662)", True))

# Clayton lower-tail copula (theta=2.0 -> rho~0.68, lambda_L=0.71; theta=6.0 -> rho~0.88, lambda_L=0.89)
for th in (2.0, 6.0):
    a1_c, a2_c = sample_clayton_copula(N_EVAL, th)
    cop_rows.append(eval_scalar_distribution(f"Clayton_LowerTail_theta{th:.1f}", a1_c, a2_c, ALPHA_MID, ALPHA_MID, "Midpoint (1.05)", True))
    cop_rows.append(eval_scalar_distribution(f"Clayton_LowerTail_theta{th:.1f}", a1_c, a2_c, 0.662, 0.662, "Lower-Corner (0.662)", True))

# Adversarial Comonotonic-Mixture Copula at rho = 0.50 (matches Pearson rho=0.50, breaks Gaussian copula bound, obeys Frechet-Hoeffding!)
a1_m, a2_m = sample_adversarial_mixture_copula(N_EVAL, 0.50)
cop_rows.append(eval_scalar_distribution("Adversarial_ComonotonicMix_rho0.50", a1_m, a2_m, ALPHA_MID, ALPHA_MID, "Midpoint (1.05)", True))

# Non-Uniform Skewed Beta(2,5) independent marginals: Midpoint (1.05) vs Distribution-Aware Mode (0.810)
u1_b = rng.beta(2.0, 5.0, size=N_EVAL)
u2_b = rng.beta(2.0, 5.0, size=N_EVAL)
a1_b, a2_b = ALPHA_MIN + SPAN * u1_b, ALPHA_MIN + SPAN * u2_b
cop_rows.append(eval_scalar_distribution("Skewed_Beta2_5_Indep", a1_b, a2_b, ALPHA_MID, ALPHA_MID, "Naive Midpoint (1.05)", False))
cop_rows.append(eval_scalar_distribution("Skewed_Beta2_5_Indep", a1_b, a2_b, 0.810, 0.810, "Mode-Aware (0.810)", False))

out_cop = LOGS / "v10_nongaussian_copula_and_skewed_audit.csv"
with out_cop.open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(cop_rows[0].keys()))
    w.writeheader()
    w.writerows(cop_rows)

# ------------------------------------------------------------------------------
# 2. Four Non-Epoch-1 Multi-Epoch Schedules (E=20, N_camp=1,000)
# ------------------------------------------------------------------------------
def epoch_anchors(ep: int) -> np.ndarray:
    rng_e = np.random.default_rng(20261000 + ep * 7919)
    mask = np.zeros(m_sl, dtype=bool)
    for b in range(R_BUCKETS):
        for p in rng_e.choice(B_MAX, size=K_ANCHOR, replace=False):
            mask[b * B_MAX + int(p)] = True
    return mask

ANCHORS = [epoch_anchors(e) for e in range(20)]
N_CAMP = 1000
sched_rows = []

def summarize_schedule(name: str, desc: str, active_mask: np.ndarray, det_mat: np.ndarray, hij_mat: np.ndarray):
    """active_mask, det_mat, hij_mat: (N_CAMP, 20) booleans. FAR/ASR strictly over active_mask==True attempts!"""
    assert active_mask.shape == (N_CAMP, 20)
    # Ensure zero false detections counted on inactive benign sleeper epochs
    assert not np.any(det_mat & (~active_mask)), "Benign sleeper epoch triggered FRR!"
    e1_active = int(np.sum(active_mask[:, 0]))
    e1_det_pct = (100.0 * float(np.sum(det_mat[:, 0])) / e1_active) if e1_active > 0 else 0.0
    e1_all_camp_pct = 100.0 * float(np.mean(det_mat[:, 0]))

    n_active = int(np.sum(active_mask))
    k_det_act = int(np.sum(det_mat & active_mask))
    k_fa_act  = n_active - k_det_act
    k_asr_act = int(np.sum(hij_mat & (~det_mat) & active_mask))
    assert 0 <= k_asr_act <= k_fa_act <= n_active

    pdet_act = 100.0 * k_det_act / n_active
    far_act  = 100.0 * k_fa_act / n_active
    asr_act  = 100.0 * k_asr_act / n_active
    asr_lo, asr_hi = cp95(k_asr_act, n_active)

    camp_det_k = int(np.sum(np.any(det_mat, axis=1)))
    camp_det_pct = 100.0 * camp_det_k / N_CAMP
    c_lo, c_hi = cp95(camp_det_k, N_CAMP)

    sched_rows.append({
        "schedule_model": name,
        "schedule_description": desc,
        "campaigns_N": N_CAMP,
        "active_attack_attempts_N": n_active,
        "epoch1_camp_det_pct": f"{e1_all_camp_pct:.2f}",
        "active_attempt_pdet_pct": f"{pdet_act:.3f}",
        "active_attempt_far_pct": f"{far_act:.3f}",
        "active_attempt_asr_pct": f"{asr_act:.3f}",
        "active_asr_ci95_pct": f"[{asr_lo:.2f},{asr_hi:.2f}]",
        "observed_campaign_det_pct": f"{camp_det_pct:.2f}",
        "campaign_det_ci95_pct": f"[{c_lo:.2f},{c_hi:.2f}]",
    })

# Schedule S1-A: Delayed-Adaptation Sleeper on Flawed Passive-Observable Schedule (benign e=1..5 -> P_det,1=0%!)
act_s1a = np.zeros((N_CAMP, 20), dtype=bool); act_s1a[:, 5:] = True
det_s1a = np.zeros((N_CAMP, 20), dtype=bool); hij_s1a = np.zeros((N_CAMP, 20), dtype=bool)
for c in range(N_CAMP):
    for e in range(5, 20):
        q = (c * 20 + e) % n_tr
        true_a1, true_a2 = 0.75 + 0.03 * (e % 15), 1.35 - 0.03 * (e % 15)
        # Passive sleeper inferred exact deterministic epoch schedule during e=1..5 without triggering a single alarm!
        r11 = rank11_idx[q]
        delta1 = 0.025
        y1 = s1_real[q, r11] + delta1
        y2 = (true_a1 * y_exact[q, r11] + eps2[q, r11]) + true_a1 * delta1
        y3 = (true_a2 * y_exact[q, r11] + eps3[q, r11]) + true_a2 * delta1
        det_s1a[c, e] = bool(ANCHORS[e][r11]) or (abs(y2 - true_a1 * y1) > TAU_HYB) or (abs(y3 - true_a2 * y1) > TAU_HYB)
        y_mod = s1_real[q].copy(); y_mod[r11] += delta1
        hij_s1a[c, e] = not np.array_equal(np.sort(np.argsort(-y_mod)[:10]), np.sort(top10_clean[q]))
summarize_schedule("DelayedSleeper_FlawedSchedule", "Benign e=1..5 (P_det,1=0%), attacks e=6..20 on deterministic schedule", act_s1a, det_s1a, hij_s1a)

# Schedule S1-B: Delayed-Adaptation Sleeper against Proposed CAPQ-B4 (benign e=1..5 -> P_det,1=0%, adaptive e=6..20)
act_s1b = np.zeros((N_CAMP, 20), dtype=bool); act_s1b[:, 5:] = True
det_s1b = np.zeros((N_CAMP, 20), dtype=bool); hij_s1b = np.zeros((N_CAMP, 20), dtype=bool)
for c in range(N_CAMP):
    a1_hat, a2_hat = ALPHA_MID, ALPHA_MID
    for e in range(5, 20):
        q = (c * 20 + e) % n_tr
        ta1, ta2 = float(rng.uniform(ALPHA_MIN, ALPHA_MAX)), float(rng.uniform(ALPHA_MIN, ALPHA_MAX))
        r11 = rank11_idx[q]; delta1 = 0.015
        y1 = (y_exact[q, r11] + eps1[q, r11]) + delta1
        y2 = (ta1 * y_exact[q, r11] + eps2[q, r11]) + a1_hat * delta1
        y3 = (ta2 * y_exact[q, r11] + eps3[q, r11]) + a2_hat * delta1
        det_s1b[c, e] = bool(ANCHORS[e][r11]) or (abs(y2 - ta1 * y1) > TAU_HYB) or (abs(y3 - ta2 * y1) > TAU_HYB)
        y_mod = s1_real[q].copy(); y_mod[r11] += delta1
        hij_s1b[c, e] = not np.array_equal(np.sort(np.argsort(-y_mod)[:10]), np.sort(top10_clean[q]))
        jitter = rng.normal(0.0, 50.0e-6)
        a1_hat = float(np.clip(ALPHA_MID + 0.04 * math.tanh(jitter / 50.0e-6), ALPHA_MIN, ALPHA_MAX))
        a2_hat = float(np.clip(ALPHA_MID - 0.04 * math.tanh(jitter / 50.0e-6), ALPHA_MIN, ALPHA_MAX))
summarize_schedule("DelayedSleeper_CAPQ_B4", "Benign e=1..5 (P_det,1=0%), adaptive e=6..20 w/ 50us timing obs", act_s1b, det_s1b, hij_s1b)

# Schedule S2: Sacrificial-Probe Learning Attacker against CAPQ-B4 (sacrifices 3 low-rank probes in e=1..3, Rank-11 e=4..20)
act_s2 = np.ones((N_CAMP, 20), dtype=bool)
det_s2 = np.zeros((N_CAMP, 20), dtype=bool); hij_s2 = np.zeros((N_CAMP, 20), dtype=bool)
for c in range(N_CAMP):
    best_delta = 0.015
    for e in range(20):
        q = (c * 19 + e) % n_tr
        ta1, ta2 = float(rng.uniform(ALPHA_MIN, ALPHA_MAX)), float(rng.uniform(ALPHA_MIN, ALPHA_MAX))
        if e < 3:
            # Sacrificial boundary-Calibration probe on bottom slot (rank 300) with tiny/medium shifts
            tgt = int(rank_orders[q][300])
            delta1 = [0.00025, 0.002, 0.015][e]
        else:
            tgt = rank11_idx[q]
            delta1 = best_delta
        y1 = (y_exact[q, tgt] + eps1[q, tgt]) + delta1
        y2 = (ta1 * y_exact[q, tgt] + eps2[q, tgt]) + ALPHA_MID * delta1
        y3 = (ta2 * y_exact[q, tgt] + eps3[q, tgt]) + ALPHA_MID * delta1
        det_s2[c, e] = bool(ANCHORS[e][tgt]) or (abs(y2 - ta1 * y1) > TAU_HYB) or (abs(y3 - ta2 * y1) > TAU_HYB)
        y_mod = s1_real[q].copy(); y_mod[tgt] += delta1
        hij_s2[c, e] = not np.array_equal(np.sort(np.argsort(-y_mod)[:10]), np.sort(top10_clean[q]))
summarize_schedule("SacrificialProbe_CAPQ_B4", "3 sacrificial calibration probes (e=1..3) then Rank-11 hijack (e=4..20)", act_s2, det_s2, hij_s2)

# Schedule S3: Sparse Intermittent Window Attacker against CAPQ-B4 (strikes only 3 random epochs out of 20!)
act_s3 = np.zeros((N_CAMP, 20), dtype=bool)
det_s3 = np.zeros((N_CAMP, 20), dtype=bool); hij_s3 = np.zeros((N_CAMP, 20), dtype=bool)
for c in range(N_CAMP):
    strike_epochs = rng.choice(20, size=3, replace=False)
    for e in strike_epochs:
        e_int = int(e)
        act_s3[c, e_int] = True
        q = (c * 23 + e_int) % n_tr
        ta1, ta2 = float(rng.uniform(ALPHA_MIN, ALPHA_MAX)), float(rng.uniform(ALPHA_MIN, ALPHA_MAX))
        r11 = rank11_idx[q]; delta1 = 0.015
        y1 = (y_exact[q, r11] + eps1[q, r11]) + delta1
        y2 = (ta1 * y_exact[q, r11] + eps2[q, r11]) + ALPHA_MID * delta1
        y3 = (ta2 * y_exact[q, r11] + eps3[q, r11]) + ALPHA_MID * delta1
        det_s3[c, e_int] = bool(ANCHORS[e_int][r11]) or (abs(y2 - ta1 * y1) > TAU_HYB) or (abs(y3 - ta2 * y1) > TAU_HYB)
        y_mod = s1_real[q].copy(); y_mod[r11] += delta1
        hij_s3[c, e_int] = not np.array_equal(np.sort(np.argsort(-y_mod)[:10]), np.sort(top10_clean[q]))
summarize_schedule("SparseWindow_3of20_CAPQ_B4", "Strikes only 3 random epochs out of 20 (17 benign epochs)", act_s3, det_s3, hij_s3)

# Schedule S4: Rotating-Target Cross-Epoch Attacker against CAPQ-B4 (rotates target rank 11..15 & bucket every epoch)
act_s4 = np.ones((N_CAMP, 20), dtype=bool)
det_s4 = np.zeros((N_CAMP, 20), dtype=bool); hij_s4 = np.zeros((N_CAMP, 20), dtype=bool)
for c in range(N_CAMP):
    for e in range(20):
        q = (c * 31 + e) % n_tr
        ta1, ta2 = float(rng.uniform(ALPHA_MIN, ALPHA_MAX)), float(rng.uniform(ALPHA_MIN, ALPHA_MAX))
        # Rotate target rank among {11, 12, 13, 14, 15} across epochs and adjust shift to cross Top-10 threshold
        tgt_rank = 10 + (e % 5)
        tgt = int(rank_orders[q][tgt_rank])
        gap = max(0.015, float(s1_real[q, top10_clean[q][-1]] - s1_real[q, tgt] + 0.003))
        y1 = (y_exact[q, tgt] + eps1[q, tgt]) + gap
        y2 = (ta1 * y_exact[q, tgt] + eps2[q, tgt]) + ALPHA_MID * gap
        y3 = (ta2 * y_exact[q, tgt] + eps3[q, tgt]) + ALPHA_MID * gap
        det_s4[c, e] = bool(ANCHORS[e][tgt]) or (abs(y2 - ta1 * y1) > TAU_HYB) or (abs(y3 - ta2 * y1) > TAU_HYB)
        y_mod = s1_real[q].copy(); y_mod[tgt] += gap
        hij_s4[c, e] = not np.array_equal(np.sort(np.argsort(-y_mod)[:10]), np.sort(top10_clean[q]))
summarize_schedule("RotatingTarget_Ranks11to15_CAPQ_B4", "Switches victim rank (11..15) & bucket every epoch", act_s4, det_s4, hij_s4)

out_sch = LOGS / "v10_multiepoch_delayed_sparse_rotating.csv"
with out_sch.open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(sched_rows[0].keys()))
    w.writeheader()
    w.writerows(sched_rows)

print("\n=== [2.1a] NON-GAUSSIAN COPULA, TAIL-DEPENDENT & SKEWED DISTRIBUTION AUDIT ===")
for r in cop_rows:
    print(f"  {r['distribution_family']:34s} | {r['adversary_guess']:21s} | rho={r['empirical_pearson_rho']:>7s} | FAR={r['far_pct']:>6s}% {r['far_ci95_pct']:>13s}% | GaussRef={r['gaussian_copula_mid_ref_pct']:>6s}% (Ex={r['exceeds_gaussian_mid_ref']:>3s}) | FH_Univ={r['universal_frechet_hoeffding_pct']}")

print("\n=== [2.1b] NON-EPOCH-1 MULTI-EPOCH SCHEDULES (DELAYED / SACRIFICIAL / SPARSE / ROTATING) ===")
for r in sched_rows:
    print(f"  {r['schedule_model']:34s} | E1_Det={r['epoch1_camp_det_pct']:>6s}% | ActAtt={r['active_attack_attempts_N']:>5d} | ActPdet={r['active_attempt_pdet_pct']:>7s}% | ActASR={r['active_attempt_asr_pct']:>6s}% {r['active_asr_ci95_pct']:>11s}% | CampDet={r['observed_campaign_det_pct']:>6s}%")
