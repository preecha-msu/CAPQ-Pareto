#!/usr/bin/env python3
from __future__ import annotations
import ast, csv, ctypes, math, os, time
from pathlib import Path
import numpy as np

os.environ["OMP_WAIT_POLICY"] = "PASSIVE"
os.environ["OMP_NUM_THREADS"] = "8"

LOGS = Path("/mnt/d/Research/CAPQ-Pareto-FutureInternet/06_experiments_results/v10_tdsc_raw_logs")
V6_ROOT = Path("/mnt/d/Research/CAPQ-Pareto-V6")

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

src_s21 = (V6_ROOT / "11_v6_workspace" / "run_step2_1_ckks_v6.py").read_text(encoding="utf-8")
tree21 = ast.parse(src_s21)
ns21 = {"np": np, "Path": Path, "math": math, "WORKLOAD_DIR": V6_ROOT / "01_workloads", "ROOT_DIR": V6_ROOT}
for node in tree21.body:
    if isinstance(node, ast.FunctionDef) and node.name in ("load_genuine_sift_100k_and_500q", "fit_spherical_kmeans", "build_true_spann_buckets"):
        exec(compile(ast.Module(body=[node], type_ignores=[]), "s21", "exec"), ns21)

lib = ctypes.CDLL("/opt/capq_bridge_v6/libcapq_openfhe_v6.so")
lib.capq_v5_init.argtypes = [ctypes.c_uint32, ctypes.c_uint32, ctypes.POINTER(ctypes.c_double), ctypes.POINTER(ctypes.c_double), ctypes.c_char_p, ctypes.c_size_t]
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
lq, lqp = ctypes.c_double(), ctypes.c_double()
err = ctypes.create_string_buffer(512)
assert lib.capq_v5_init(8192, 2, ctypes.byref(lq), ctypes.byref(lqp), err, 512) == 0

raw_b, raw_q, _ = ns21["load_genuine_sift_100k_and_500q"]()
b_all = np.asarray(raw_b[:12288], dtype=np.float64)
b_all /= np.maximum(np.linalg.norm(b_all, axis=1, keepdims=True), 1e-12)
q_500 = np.asarray(raw_q[:500], dtype=np.float64)
q_500 /= np.maximum(np.linalg.norm(q_500, axis=1, keepdims=True), 1e-12)
gt_sim = q_500 @ b_all.T
gt_top10 = [set(np.argsort(-gt_sim[qi])[:10].tolist()) for qi in range(500)]

cent_s = ns21["fit_spherical_kmeans"](b_all, 192, iters=15, seed=42)
sp_ret = ns21["build_true_spann_buckets"](b_all, cent_s, b_max=128, rho_max=5, margin_tau=0.065)
sp_128 = sp_ret[0] if isinstance(sp_ret, tuple) else sp_ret
c_ord  = np.argsort(-(q_500 @ cent_s.T), axis=1)

NQ = 500
pt_recs, ck_recs, e2e_ms, srv_ms, max_errs = np.zeros(NQ), np.zeros(NQ), np.zeros(NQ), np.zeros(NQ), np.zeros(NQ)
resp_kib = 129.01
for qi in range(NQ):
    t0 = time.perf_counter()
    top_r = c_ord[qi, :7]
    dt_rt = (time.perf_counter() - t0) * 1000.0
    c_ids = sp_128[top_r].ravel()
    valid_m = (c_ids >= 0) & (c_ids < 12288)
    c_mat = np.zeros((896, 128), dtype=np.float64)
    c_mat[valid_m] = b_all[c_ids[valid_m]]
    cv = np.unique(c_ids[valid_m])
    pt_recs[qi] = len(set(cv[np.argsort(-(b_all[cv] @ q_500[qi]))[:10]].tolist()) & gt_top10[qi]) / 10.0

    q_c = np.ascontiguousarray(q_500[qi], dtype=np.float64)
    out_c = np.zeros(896, dtype=np.float64)
    rq_u, rs_u = ctypes.c_size_t(), ctypes.c_size_t()
    te, ti, ta, td = ctypes.c_double(), ctypes.c_double(), ctypes.c_double(), ctypes.c_double()
    rc = lib.capq_v5_eval_batch128(
        8192, 1, 896,
        q_c.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
        c_mat.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
        ctypes.byref(rq_u), ctypes.byref(rs_u),
        ctypes.byref(te), ctypes.byref(ti), ctypes.byref(ta), ctypes.byref(td),
        out_c.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
        err, 512,
    )
    assert rc == 0
    resp_kib = rs_u.value / 1024.0
    uniq_m = {}
    for li, gid in enumerate(c_ids):
        gi = int(gid)
        if 0 <= gi < 12288:
            sv = float(out_c[li])
            if gi not in uniq_m or sv > uniq_m[gi]:
                uniq_m[gi] = sv
    ck_top10 = set(k for k, _ in sorted(uniq_m.items(), key=lambda kv: -kv[1])[:10])
    ck_recs[qi] = len(ck_top10 & gt_top10[qi]) / 10.0
    srv_ms[qi] = float(ti.value + ta.value)
    e2e_ms[qi] = dt_rt + float(te.value + ti.value + ta.value + td.value)
    max_errs[qi] = float(np.max(np.abs(out_c - (c_mat @ q_c))))

rng_b = np.random.default_rng(20261218)
b_idx = rng_b.integers(0, NQ, size=(10000, NQ))
ck_lo, ck_hi = np.percentile(np.mean(ck_recs[b_idx], axis=1), [2.5, 97.5])
pt_lo, pt_hi = np.percentile(np.mean(pt_recs[b_idx], axis=1), [2.5, 97.5])

k_j10 = int(np.sum((ck_recs >= 0.999) & (e2e_ms <= 250.0)))
k_j09 = int(np.sum((ck_recs >= 0.899) & (e2e_ms <= 250.0)))
j10_lo, j10_hi = cp95_pct(k_j10, NQ)
j09_lo, j09_hi = cp95_pct(k_j09, NQ)

sum_p = LOGS / "v10_ckks_500q_recall_perquery_and_joint_sla.csv"
rows = [r for r in csv.DictReader(sum_p.open(encoding="utf-8")) if r["config_id"] != "12.3K_Kc192_M896_r7"]
new_r = {
    "config_id": "12.3K_Kc192_M896_r7",
    "enclave_vectors_N": 12288,
    "centroids_Kc": 192,
    "probed_buckets_r": 7,
    "eval_slots_M": 896,
    "queries_Nq": NQ,
    "resp_cts": 1,
    "resp_wire_kib": f"{resp_kib:.2f}",
    "pt_500q_mean_recall10": f"{np.mean(pt_recs):.4f}",
    "pt_500q_ci95": f"[{pt_lo:.4f},{pt_hi:.4f}]",
    "ckks_500q_mean_recall10": f"{np.mean(ck_recs):.4f}",
    "ckks_500q_ci95": f"[{ck_lo:.4f},{ck_hi:.4f}]",
    "ckks_vs_pt_delta": f"{np.mean(ck_recs)-np.mean(pt_recs):+.4f}",
    "perq_10of10_eq100_pct": f"{100*np.mean(ck_recs>=0.999):.1f}",
    "perq_ge9of10_ge090_pct": f"{100*np.mean(ck_recs>=0.899):.1f}",
    "perq_ge8of10_ge080_pct": f"{100*np.mean(ck_recs>=0.799):.1f}",
    "med_srv_fhe_ms": f"{np.median(srv_ms):.2f}",
    "med_fhe_e2e_ms": f"{np.median(e2e_ms):.2f}",
    "p95_fhe_e2e_ms": f"{np.percentile(e2e_ms,95):.2f}",
    "p99_fhe_e2e_ms": f"{np.percentile(e2e_ms,99):.2f}",
    "lat_le250ms_pct": f"{100*np.mean(e2e_ms<=250):.1f}",
    "joint_rec10of10_and_le250ms_pct": f"{100.0*k_j10/NQ:.1f}",
    "joint_rec10of10_ci95": f"[{j10_lo:.1f},{j10_hi:.1f}]",
    "joint_rec9of10_and_le250ms_pct": f"{100.0*k_j09/NQ:.1f}",
    "joint_rec9of10_ci95": f"[{j09_lo:.1f},{j09_hi:.1f}]",
    "joint_rec8of10_and_le250ms_pct": f"{100*np.mean((ck_recs>=0.799)&(e2e_ms<=250)):.1f}",
    "max_ckks_ip_err": f"{np.max(max_errs):.6f}",
}
out_rows = []
for r in rows:
    out_rows.append(r)
    if r["config_id"] == "12.3K_M896_r7":
        out_rows.append(new_r)
with sum_p.open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(out_rows[0].keys()))
    w.writeheader()
    w.writerows(out_rows)
print(f"  [OPENFHE 500q 12.3K Kc=192 rho=5 M=896] PT={new_r['pt_500q_mean_recall10']} | CKKS={new_r['ckks_500q_mean_recall10']} {new_r['ckks_500q_ci95']} | 10/10={new_r['perq_10of10_eq100_pct']}% >=9/10={new_r['perq_ge9of10_ge090_pct']}% | Med={new_r['med_fhe_e2e_ms']}ms P95={new_r['p95_fhe_e2e_ms']}ms | Joint(>=9/10 & <=250ms)={new_r['joint_rec9of10_and_le250ms_pct']}% {new_r['joint_rec9of10_ci95']}%")
