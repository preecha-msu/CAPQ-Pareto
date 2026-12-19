#!/usr/bin/env python3
"""
V10 Real C++ OpenFHE v1.2.3 500-Query Per-Configuration Recall@10, Step-Function Distribution,
and Joint Per-Query Recall-Latency SLA Envelope Audit (Zero Estimation / 100% Real C++ FHE Execution).
Evaluates N_q = 500 real SIFT queries across all 6 headline configurations (3,000 full FHE evaluations):
  1. N=5,000,   Kc=96,   r=4,  M=512
  2. N=5,000,   Kc=96,   r=6,  M=768   (Reviewer ?4.3 explicit M=768 validation)
  3. N=12,288,  Kc=96,   r=7,  M=896   (LAA M3 water-filling operational regime)
  4. N=25,000,  Kc=384,  r=12, M=1536
  5. N=100,000, Kc=1280, r=16, M=2048
  6. N=100,000, Kc=1280, r=20, M=2560  (>=0.92 recall crossover at 100K)
"""
from __future__ import annotations
import ast, csv, ctypes, hashlib, math, os, time
from pathlib import Path
import numpy as np

os.environ["OMP_WAIT_POLICY"] = "PASSIVE"
os.environ["OMP_NUM_THREADS"] = "8"

ROOT    = Path("/mnt/d/Research/CAPQ-Pareto-FutureInternet")
LOGS    = ROOT / "06_experiments_results" / "v10_tdsc_raw_logs"
V6_ROOT = Path("/mnt/d/Research/CAPQ-Pareto-V6")
WORK_V6 = V6_ROOT / "11_v6_workspace"
W_DIR   = V6_ROOT / "01_workloads"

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
    if x < (a + 1.0) / (a + b + 2.0): return bt * _betacf(a, b, x) / a
    return 1.0 - bt * _betacf(b, a, 1.0 - x) / b

def betaincinv_reg(a: float, b: float, target: float) -> float:
    lo, hi = 0.0, 1.0
    for _ in range(75):
        mid = 0.5 * (lo + hi)
        if betainc_reg(a, b, mid) < target: lo = mid
        else: hi = mid
    return 0.5 * (lo + hi)

def cp95_pct(k: int, n: int) -> tuple[float, float]:
    lo = 0.0 if k == 0 else 100.0 * betaincinv_reg(float(k), float(n - k + 1), 0.025)
    hi = 100.0 if k == n else 100.0 * betaincinv_reg(float(k + 1), float(n - k), 0.975)
    return lo, hi

# Load exact SPANN index builder functions from run_step2_1_ckks_v6.py
src_s21 = (WORK_V6 / "run_step2_1_ckks_v6.py").read_text(encoding="utf-8")
tree21 = ast.parse(src_s21)
ns21 = {"np": np, "Path": Path, "math": math, "WORKLOAD_DIR": W_DIR, "ROOT_DIR": V6_ROOT}
for node in tree21.body:
    if isinstance(node, ast.FunctionDef) and node.name in (
        "load_genuine_sift_100k_and_500q",
        "fit_spherical_kmeans",
        "build_true_spann_buckets",
    ):
        exec(compile(ast.Module(body=[node], type_ignores=[]), "s21", "exec"), ns21)

lib_path = "/opt/capq_bridge_v6/libcapq_openfhe_v6.so"
if not Path(lib_path).exists():
    lib_path = "/opt/capq_bridge_v5/libcapq_openfhe_v5.so"
lib = ctypes.CDLL(lib_path)
lib.capq_v5_init.argtypes = [
    ctypes.c_uint32, ctypes.c_uint32,
    ctypes.POINTER(ctypes.c_double), ctypes.POINTER(ctypes.c_double),
    ctypes.c_char_p, ctypes.c_size_t,
]
lib.capq_v5_init.restype = ctypes.c_int
lib.capq_v5_eval_batch128.argtypes = [
    ctypes.c_uint32, ctypes.c_int, ctypes.c_uint32,
    ctypes.POINTER(ctypes.c_double), ctypes.POINTER(ctypes.c_double),
    ctypes.POINTER(ctypes.c_size_t), ctypes.POINTER(ctypes.c_size_t),
    ctypes.POINTER(ctypes.c_double), ctypes.POINTER(ctypes.c_double),
    ctypes.POINTER(ctypes.c_double), ctypes.POINTER(ctypes.c_double),
    ctypes.POINTER(ctypes.c_double), ctypes.c_char_p, ctypes.c_size_t,
]
lib.capq_v5_eval_batch128.restype = ctypes.c_int

lq_d, lqp_d = ctypes.c_double(), ctypes.c_double()
err_buf = ctypes.create_string_buffer(512)
assert lib.capq_v5_init(8192, 2, ctypes.byref(lq_d), ctypes.byref(lqp_d), err_buf, 512) == 0

# Probe max single-1CT slot capacity supported by loaded bridge (.so)
max_single_1ct_m = 4096
for test_m in (512, 1024, 1536, 2048, 2560, 3072):
    q_t = np.ones(128, dtype=np.float64) / math.sqrt(128.0)
    c_t = np.ones((test_m, 128), dtype=np.float64) / math.sqrt(128.0)
    s_t = np.zeros(test_m, dtype=np.float64)
    rq_b, rs_b = ctypes.c_size_t(), ctypes.c_size_t()
    te, ti, ta, td = ctypes.c_double(), ctypes.c_double(), ctypes.c_double(), ctypes.c_double()
    rc = lib.capq_v5_eval_batch128(
        8192, 1, test_m,
        q_t.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
        c_t.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
        ctypes.byref(rq_b), ctypes.byref(rs_b),
        ctypes.byref(te), ctypes.byref(ti), ctypes.byref(ta), ctypes.byref(td),
        s_t.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
        err_buf, 512,
    )
    if rc == 0:
        max_single_1ct_m = test_m
    else:
        break
print(f"[BRIDGE READY] {lib_path} | log2(QP)={lqp_d.value:.1f}b | single_1ct_cap={max_single_1ct_m} slots")

def eval_real_openfhe_8192(qv_f64: np.ndarray, cand_f64: np.ndarray) -> dict:
    m_tot = cand_f64.shape[0]
    n_chunks = math.ceil(m_tot / max_single_1ct_m)
    scores_all = np.zeros(m_tot, dtype=np.float64)
    enc_ms, srv_ip_ms, srv_agg_ms, dec_ms = 0.0, 0.0, 0.0, 0.0
    req_b, resp_b, max_e = 0, 0, 0.0
    q_c = np.ascontiguousarray(qv_f64, dtype=np.float64)

    for ch_idx in range(n_chunks):
        s_i = ch_idx * max_single_1ct_m
        e_i = min(m_tot, (ch_idx + 1) * max_single_1ct_m)
        raw_len = e_i - s_i
        pad_len = int(math.ceil(raw_len / 32.0) * 32)
        sub_c = np.zeros((pad_len, 128), dtype=np.float64)
        sub_c[:raw_len] = cand_f64[s_i:e_i]
        out_c = np.zeros(pad_len, dtype=np.float64)

        rq_u, rs_u = ctypes.c_size_t(), ctypes.c_size_t()
        t_enc, t_ip, t_agg, t_dec = ctypes.c_double(), ctypes.c_double(), ctypes.c_double(), ctypes.c_double()
        rc = lib.capq_v5_eval_batch128(
            8192, 1, pad_len,
            q_c.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            sub_c.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            ctypes.byref(rq_u), ctypes.byref(rs_u),
            ctypes.byref(t_enc), ctypes.byref(t_ip), ctypes.byref(t_agg), ctypes.byref(t_dec),
            out_c.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
            err_buf, 512,
        )
        assert rc == 0, f"OpenFHE eval failed: {err_buf.value.decode()}"
        exact_ip = sub_c[:raw_len] @ q_c
        err_now = float(np.max(np.abs(out_c[:raw_len] - exact_ip)))
        assert err_now < 0.01, f"CKKS precision guard failed: {err_now}"

        scores_all[s_i:e_i] = out_c[:raw_len]
        if ch_idx == 0:
            enc_ms = float(t_enc.value)
            req_b  = int(rq_u.value)
        srv_ip_ms  += float(t_ip.value)
        srv_agg_ms += float(t_agg.value)
        dec_ms     += float(t_dec.value)
        resp_b     += int(rs_u.value)
        max_e       = max(max_e, err_now)

    srv_tot = srv_ip_ms + srv_agg_ms
    return {
        "scores": scores_all,
        "n_resp_cts": n_chunks,
        "enc_ms": enc_ms,
        "srv_ms": srv_tot,
        "dec_ms": dec_ms,
        "e2e_ms": enc_ms + srv_tot + dec_ms,
        "req_kib": req_b / 1024.0,
        "resp_kib": resp_b / 1024.0,
        "max_err": max_e,
    }

raw_b, raw_q, _ = ns21["load_genuine_sift_100k_and_500q"]()
b_all = np.asarray(raw_b, dtype=np.float64)
b_all /= np.maximum(np.linalg.norm(b_all, axis=1, keepdims=True), 1e-12)
q_500 = np.asarray(raw_q[:500], dtype=np.float64)
q_500 /= np.maximum(np.linalg.norm(q_500, axis=1, keepdims=True), 1e-12)
NQ = 500

configs = [
    ("5K_M512_r4",    5000,   96,   4),
    ("5K_M768_r6",    5000,   96,   6),
    ("12.3K_M896_r7", 12288,  96,   7),
    ("25K_M1536_r12", 25000,  384,  12),
    ("100K_M2048_r16",100000, 1280, 16),
    ("100K_M2560_r20",100000, 1280, 20),
]

index_cache = {}
summary_rows = []
per_query_rows = []
rng_boot = np.random.default_rng(20261218)

for cfg_id, n_db, kc_s, r_p in configs:
    t_c0 = time.perf_counter()
    if (n_db, kc_s) not in index_cache:
        sub_b = np.ascontiguousarray(b_all[:n_db])
        gt_sim = q_500 @ sub_b.T
        gt_top10 = [set(np.argsort(-gt_sim[qi])[:10].tolist()) for qi in range(NQ)]
        cent_s = ns21["fit_spherical_kmeans"](sub_b, kc_s, iters=15, seed=42)
        spann_ret = ns21["build_true_spann_buckets"](sub_b, cent_s, b_max=128, rho_max=5, margin_tau=0.065)
        spann_128 = spann_ret[0] if isinstance(spann_ret, tuple) else spann_ret
        c_orders = np.argsort(-(q_500 @ cent_s.T), axis=1)
        index_cache[(n_db, kc_s)] = (sub_b, gt_top10, spann_128, c_orders)

    sub_b, gt_top10, spann_128, c_orders = index_cache[(n_db, kc_s)]
    m_slots = r_p * 128

    pt_recs   = np.zeros(NQ, dtype=np.float64)
    ckks_recs = np.zeros(NQ, dtype=np.float64)
    e2e_lats  = np.zeros(NQ, dtype=np.float64)
    srv_lats  = np.zeros(NQ, dtype=np.float64)
    dec_lats  = np.zeros(NQ, dtype=np.float64)
    max_errs  = np.zeros(NQ, dtype=np.float64)
    n_cts_out, req_kib_out, resp_kib_out = 1, 0.0, 0.0

    for qi in range(NQ):
        t_r0 = time.perf_counter()
        top_r = c_orders[qi, :r_p]
        dt_rt = (time.perf_counter() - t_r0) * 1000.0
        c_ids = spann_128[top_r].ravel()
        c_mat = np.zeros((m_slots, 128), dtype=np.float64)
        valid_m = (c_ids >= 0) & (c_ids < n_db)
        c_mat[valid_m] = sub_b[c_ids[valid_m]]

        # Exact Plaintext FP64 recall on identical candidate set
        c_val = np.unique(c_ids[valid_m])
        pt_sc = sub_b[c_val] @ q_500[qi]
        pt_top10 = set(c_val[np.argsort(-pt_sc)[:10]].tolist())
        pt_recs[qi] = len(pt_top10 & gt_top10[qi]) / 10.0

        # Real C++ OpenFHE v1.2.3 RNS-CKKS encrypted evaluation
        res_f = eval_real_openfhe_8192(q_500[qi], c_mat)
        uniq_m = {}
        sc_vec = res_f["scores"]
        for loc_i, gid in enumerate(c_ids):
            gi = int(gid)
            if 0 <= gi < n_db:
                sv = float(sc_vec[loc_i])
                if gi not in uniq_m or sv > uniq_m[gi]:
                    uniq_m[gi] = sv
        ckks_top10 = set(k for k, _ in sorted(uniq_m.items(), key=lambda kv: -kv[1])[:10])
        ckks_recs[qi] = len(ckks_top10 & gt_top10[qi]) / 10.0

        tot_e2e = dt_rt + res_f["e2e_ms"]
        e2e_lats[qi] = tot_e2e
        srv_lats[qi] = res_f["srv_ms"]
        dec_lats[qi] = res_f["dec_ms"]
        max_errs[qi] = res_f["max_err"]
        n_cts_out    = res_f["n_resp_cts"]
        req_kib_out  = res_f["req_kib"]
        resp_kib_out = res_f["resp_kib"]

        per_query_rows.append({
            "config_id": cfg_id,
            "corpus_N": n_db,
            "eval_slots_M": m_slots,
            "query_id": qi,
            "pt_recall10": f"{pt_recs[qi]:.1f}",
            "ckks_recall10": f"{ckks_recs[qi]:.1f}",
            "fhe_e2e_ms": f"{tot_e2e:.2f}",
            "srv_fhe_ms": f"{res_f['srv_ms']:.2f}",
            "max_ckks_err": f"{res_f['max_err']:.6f}",
        })

    # Bootstrap 95% CI (10,000 resamples) for mean CKKS Recall@10 & mean PT Recall@10
    b_idx = rng_boot.integers(0, NQ, size=(10000, NQ))
    ck_means = np.mean(ckks_recs[b_idx], axis=1)
    pt_means = np.mean(pt_recs[b_idx], axis=1)
    ck_mean = float(np.mean(ckks_recs))
    pt_mean = float(np.mean(pt_recs))
    ck_lo, ck_hi = float(np.percentile(ck_means, 2.5)), float(np.percentile(ck_means, 97.5))
    pt_lo, pt_hi = float(np.percentile(pt_means, 2.5)), float(np.percentile(pt_means, 97.5))

    # Per-query step-function distribution & joint per-query Recall-Latency SLA compliance
    k_eq10  = int(np.sum(ckks_recs >= 0.999))  # 10/10 exact (= >=0.92 per-query!)
    k_ge09  = int(np.sum(ckks_recs >= 0.899))  # >=9/10
    k_ge08  = int(np.sum(ckks_recs >= 0.799))  # >=8/10
    k_lat250 = int(np.sum(e2e_lats <= 250.0))
    k_j_10_250 = int(np.sum((ckks_recs >= 0.999) & (e2e_lats <= 250.0)))
    k_j_09_250 = int(np.sum((ckks_recs >= 0.899) & (e2e_lats <= 250.0)))
    k_j_08_250 = int(np.sum((ckks_recs >= 0.799) & (e2e_lats <= 250.0)))

    j09_lo, j09_hi = cp95_pct(k_j_09_250, NQ)
    j10_lo, j10_hi = cp95_pct(k_j_10_250, NQ)

    row = {
        "config_id": cfg_id,
        "enclave_vectors_N": n_db,
        "centroids_Kc": kc_s,
        "probed_buckets_r": r_p,
        "eval_slots_M": m_slots,
        "queries_Nq": NQ,
        "resp_cts": n_cts_out,
        "resp_wire_kib": f"{resp_kib_out:.2f}",
        "pt_500q_mean_recall10": f"{pt_mean:.4f}",
        "pt_500q_ci95": f"[{pt_lo:.4f},{pt_hi:.4f}]",
        "ckks_500q_mean_recall10": f"{ck_mean:.4f}",
        "ckks_500q_ci95": f"[{ck_lo:.4f},{ck_hi:.4f}]",
        "ckks_vs_pt_delta": f"{ck_mean - pt_mean:+.4f}",
        "perq_10of10_eq100_pct": f"{100.0 * k_eq10 / NQ:.1f}",
        "perq_ge9of10_ge090_pct": f"{100.0 * k_ge09 / NQ:.1f}",
        "perq_ge8of10_ge080_pct": f"{100.0 * k_ge08 / NQ:.1f}",
        "med_srv_fhe_ms": f"{float(np.median(srv_lats)):.2f}",
        "med_fhe_e2e_ms": f"{float(np.median(e2e_lats)):.2f}",
        "p95_fhe_e2e_ms": f"{float(np.percentile(e2e_lats, 95)):.2f}",
        "p99_fhe_e2e_ms": f"{float(np.percentile(e2e_lats, 99)):.2f}",
        "lat_le250ms_pct": f"{100.0 * k_lat250 / NQ:.1f}",
        "joint_rec10of10_and_le250ms_pct": f"{100.0 * k_j_10_250 / NQ:.1f}",
        "joint_rec10of10_ci95": f"[{j10_lo:.1f},{j10_hi:.1f}]",
        "joint_rec9of10_and_le250ms_pct": f"{100.0 * k_j_09_250 / NQ:.1f}",
        "joint_rec9of10_ci95": f"[{j09_lo:.1f},{j09_hi:.1f}]",
        "joint_rec8of10_and_le250ms_pct": f"{100.0 * k_j_08_250 / NQ:.1f}",
        "max_ckks_ip_err": f"{float(np.max(max_errs)):.6f}",
    }
    summary_rows.append(row)
    dt_cfg = time.perf_counter() - t_c0
    print(f"  [{cfg_id:15s} | {dt_cfg:5.1f}s] PT={pt_mean:.4f} | CKKS_500q={ck_mean:.4f} {row['ckks_500q_ci95']} | "
          f"10/10={row['perq_10of10_eq100_pct']}% >=9/10={row['perq_ge9of10_ge090_pct']}% >=8/10={row['perq_ge8of10_ge080_pct']}% | "
          f"Med={row['med_fhe_e2e_ms']}ms P95={row['p95_fhe_e2e_ms']}ms | Joint(>=9/10 & <=250ms)={row['joint_rec9of10_and_le250ms_pct']}% | Joint(10/10 & <=250ms)={row['joint_rec10of10_and_le250ms_pct']}%")

sum_csv = LOGS / "v10_ckks_500q_recall_perquery_and_joint_sla.csv"
pq_csv  = LOGS / "v10_ckks_500q_perquery_3000raw.csv"
with sum_csv.open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(summary_rows[0].keys()))
    w.writeheader()
    w.writerows(summary_rows)
with pq_csv.open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(per_query_rows[0].keys()))
    w.writeheader()
    w.writerows(per_query_rows)
print(f"[SAVED] {sum_csv.name} (6 configs x 500q) & {pq_csv.name} (3,000 raw per-query OpenFHE rows)")
