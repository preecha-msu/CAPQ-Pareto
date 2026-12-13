from __future__ import annotations
import csv
import ctypes
import hashlib
import json
import math
import os
import time
from pathlib import Path
import numpy as np

os.environ["OMP_WAIT_POLICY"] = "PASSIVE"
os.environ["OMP_NUM_THREADS"] = "8"

RESEARCH_DIR = Path("/mnt/d/Research")
V8_ROOT = RESEARCH_DIR / "CAPQ-Pareto-V8-TDSC"
V8_LOGS = V8_ROOT / "06_experiments_results" / "v8_tdsc_raw_logs"


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


# 1. Verify Zero-Touch Lock on all 36 V1--V7 deliverables
locked_records = json.loads((V8_LOGS / "v8_zero_touch_prior_versions_lock.json").read_text(encoding="utf-8"))
for rec in locked_records:
    p = RESEARCH_DIR / rec["filename"]
    assert p.exists() and sha256_file(p) == rec["sha256"], f"ZERO-TOUCH VIOLATION: {rec['filename']}"
print("[STEP 7.0 ZERO-TOUCH VERIFIED] 36/36 prior deliverables untouched.", flush=True)

# 2. Bind C++ OpenFHE Bridge (Exact 132,103 B = 129.01 KiB, 32-lane SIMD step, ZERO interpolation)
lib = ctypes.CDLL("/opt/capq_bridge_v6/libcapq_openfhe_v6.so")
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

err_buf = ctypes.create_string_buffer(512)
lq, lqp = ctypes.c_double(), ctypes.c_double()
assert lib.capq_v5_init(8192, 2, ctypes.byref(lq), ctypes.byref(lqp), err_buf, 512) == 0
WIRE_EXACT = 132103
SIMD_STEP = 32


def run_direct_openfhe_1ct(q_vec: np.ndarray, cand_vecs: np.ndarray) -> tuple[int, float, float, np.ndarray]:
    n_real = cand_vecs.shape[0]
    m_simd = int(math.ceil(max(n_real, SIMD_STEP) / float(SIMD_STEP)) * SIMD_STEP)
    assert m_simd <= 3072
    if m_simd > n_real:
        cand_in = np.ascontiguousarray(np.vstack([cand_vecs, np.zeros((m_simd - n_real, 128), dtype=np.float64)]), dtype=np.float64)
    else:
        cand_in = np.ascontiguousarray(cand_vecs, dtype=np.float64)
    qv = np.ascontiguousarray(q_vec, dtype=np.float64)
    req_b, resp_b = ctypes.c_size_t(), ctypes.c_size_t()
    te, tip, tagg, tdec = ctypes.c_double(), ctypes.c_double(), ctypes.c_double(), ctypes.c_double()
    sc = np.zeros(m_simd, dtype=np.float64)
    rc = lib.capq_v5_eval_batch128(
        8192, 1, m_simd,
        qv.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
        cand_in.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
        ctypes.byref(req_b), ctypes.byref(resp_b),
        ctypes.byref(te), ctypes.byref(tip), ctypes.byref(tagg), ctypes.byref(tdec),
        sc.ctypes.data_as(ctypes.POINTER(ctypes.c_double)), err_buf, 512,
    )
    assert rc == 0 and int(resp_b.value) == WIRE_EXACT
    return int(resp_b.value), (tip.value + tagg.value), (te.value + tip.value + tagg.value + tdec.value), sc[:n_real].copy()


# 3. Strictly Disjoint Real SIFT1M & BGE-M3 Corpora (0 overlap, Index-only SVD)
wroot_v6 = RESEARCH_DIR / "CAPQ-Pareto-V6" / "01_workloads"
sift_mm = np.load(wroot_v6 / "v2_million_scale" / "sift1m_base.npy", mmap_mode="r")
sift_b_raw = np.array(sift_mm[:5000], dtype=np.float64)
sift_q_raw = np.array(sift_mm[900000:902000], dtype=np.float64)
sift_b_hashes = {hashlib.sha256(np.round(v, 5).tobytes()).hexdigest() for v in sift_b_raw}
sift_q_clean = np.array([v for v in sift_q_raw if hashlib.sha256(np.round(v, 5).tobytes()).hexdigest() not in sift_b_hashes], dtype=np.float64)[:1500]

bge_npz = np.load(next(wroot_v6.rglob("*bge_m3*5k_200q.npz")))
bge_pool_1024 = np.vstack([np.array(bge_npz["base"], dtype=np.float64), np.array(bge_npz["queries"], dtype=np.float64)])
seen_bge, uniq_rows = set(), []
for row_v in bge_pool_1024:
    sig = hashlib.sha256(np.round(row_v, 6).tobytes()).hexdigest()
    if sig not in seen_bge:
        seen_bge.add(sig)
        uniq_rows.append(row_v)
bge_unique = np.array(uniq_rows, dtype=np.float64)
rng_sp = np.random.default_rng(20260808)
perm_bge = rng_sp.permutation(len(bge_unique))
bge_idx_1024 = bge_unique[perm_bge[:3500]]
bge_qry_1024 = bge_unique[perm_bge[3500:5000]]

bge_mean = np.mean(bge_idx_1024, axis=0, keepdims=True)
_, _, vt_bge = np.linalg.svd(bge_idx_1024 - bge_mean, full_matrices=False)
proj_128 = vt_bge[:128].T
bge_b_128 = (bge_idx_1024 - bge_mean) @ proj_128
bge_q_128 = (bge_qry_1024 - bge_mean) @ proj_128

corpora = {}
for cname, (b_arr, q_arr) in [("SIFT1M_128d", (sift_b_raw, sift_q_clean)), ("BGEM3_Semantic", (bge_b_128, bge_q_128))]:
    b_n = b_arr / np.maximum(np.linalg.norm(b_arr, axis=1, keepdims=True), 1e-12)
    q_n = q_arr / np.maximum(np.linalg.norm(q_arr, axis=1, keepdims=True), 1e-12)
    corpora[cname] = (np.ascontiguousarray(b_n), np.ascontiguousarray(q_n))


def linear_sum_assignment(cost_matrix: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    cost = np.asarray(cost_matrix, dtype=np.float64)
    n, m = cost.shape
    u = np.zeros(n + 1, dtype=np.float64)
    v = np.zeros(m + 1, dtype=np.float64)
    p = np.zeros(m + 1, dtype=np.int64)
    way = np.zeros(m + 1, dtype=np.int64)
    for i in range(1, n + 1):
        p[0] = i
        j0 = 0
        minv = np.full(m + 1, np.inf, dtype=np.float64)
        used = np.zeros(m + 1, dtype=bool)
        while True:
            used[j0] = True
            i0 = p[j0]
            delta = np.inf
            j1 = 0
            for j in range(1, m + 1):
                if not used[j]:
                    cur = cost[i0 - 1, j - 1] - u[i0] - v[j]
                    if cur < minv[j]:
                        minv[j] = cur
                        way[j] = j0
                    if minv[j] < delta:
                        delta = minv[j]
                        j1 = j
            for j in range(m + 1):
                if used[j]:
                    u[p[j]] += delta
                    v[j] -= delta
                else:
                    minv[j] -= delta
            j0 = j1
            if p[j0] == 0:
                break
        while True:
            j1 = way[j0]
            p[j0] = p[j1]
            j0 = j1
            if j0 == 0:
                break
    ans_col = np.empty(n, dtype=np.int64)
    for j in range(1, m + 1):
        if p[j] > 0:
            ans_col[p[j] - 1] = j - 1
    return np.arange(n, dtype=np.int64), ans_col


def build_balanced_spann_index(data: np.ndarray, kc: int = 96, b_max: int = 128, seed: int = 2026, b_margin: float = 0.038):
    rng = np.random.default_rng(seed)
    n_vec, dim = data.shape
    cent = np.empty((kc, dim), dtype=np.float64)
    cent[0] = data[rng.integers(0, n_vec)]
    for c_i in range(1, kc):
        max_sim = np.max(data @ cent[:c_i].T, axis=1)
        dist2 = np.maximum(1.0 - max_sim, 1e-8) ** 2
        cent[c_i] = data[rng.choice(n_vec, p=dist2 / np.sum(dist2))]

    cap_primary = int(math.ceil(n_vec / kc)) + 20
    primary_buckets = [[] for _ in range(kc)]
    for _ in range(16):
        sim = data @ cent.T
        primary_buckets = [[] for _ in range(kc)]
        for vid in np.argsort(-np.max(sim, axis=1)):
            for cid in np.argsort(-sim[vid]):
                if len(primary_buckets[int(cid)]) < cap_primary:
                    primary_buckets[int(cid)].append(int(vid))
                    break
        for k in range(kc):
            if primary_buckets[k]:
                mv = np.mean(data[primary_buckets[k]], axis=0)
                cent[k] = mv / max(float(np.linalg.norm(mv)), 1e-12)

    sim = data @ cent.T
    unpadded_buckets = [list(b) for b in primary_buckets]
    for vid in range(n_vec):
        row = sim[vid]
        top4 = np.argsort(-row)[:4]
        s_best = float(row[top4[0]])
        for cid in top4[1:]:
            c_int = int(cid)
            if (s_best - float(row[c_int]) <= b_margin) and (vid not in unpadded_buckets[c_int]) and (len(unpadded_buckets[c_int]) < b_max):
                unpadded_buckets[c_int].append(int(vid))
    unpadded_sizes = np.array([len(b) for b in unpadded_buckets], dtype=np.int32)

    padded_ids = np.empty((kc, b_max), dtype=np.int32)
    for k in range(kc):
        prim = list(unpadded_buckets[k])
        if len(prim) < b_max:
            pset = set(prim)
            for vid in np.argsort(-sim[:, k]):
                v_int = int(vid)
                if v_int not in pset:
                    prim.append(v_int)
                    if len(prim) == b_max:
                        break
        padded_ids[k] = np.array(prim[:b_max], dtype=np.int32)
    return cent, unpadded_buckets, padded_ids, unpadded_sizes


def miller_madow_bits(counts: np.ndarray) -> float:
    tot = float(np.sum(counts))
    nz = counts[counts > 0].astype(np.float64)
    if tot <= 0 or len(nz) <= 1:
        return 0.0
    p = nz / tot
    return float(-np.sum(p * np.log2(p))) + (len(nz) - 1.0) / (2.0 * tot * math.log(2.0))


def kl_to_uniform_bits(counts: np.ndarray) -> float:
    kc = len(counts)
    tot = float(np.sum(counts))
    if tot <= 0:
        return 0.0
    p = counts.astype(np.float64) / tot
    nz = p > 0
    return float(np.sum(p[nz] * np.log2(p[nz] * kc)))


print("\n=== [STEP 7.1] RUNNING 30 LAA CELLS UNDER KERCKHOFFS POLICY-AWARE MULTI-PROBE ADVERSARY ===", flush=True)
t0 = time.time()
KC = 96
B_MAX = 128
N_QUERIES = 5000
N_FHE_CALLS_PER_CELL = 15
N_ATTACK_TRIALS = 25  # Average over 25 independent random bucket-ID permutations & Hungarian tie-breaks for low-variance empirical LAA!

modes_clean = [
    "M0_Unpadded_Var_SLA",
    "M1_ConstPadded_Fixed_r1",
    "M2_ConstPadded_Adapt_SLA",
    "M3_CAPQ_WaterFill_Plus2",
    "M4_CAPQ_WaterFill_Plus4",
]
laa_rows = []

for corpus_name, (db, q_pool) in corpora.items():
    bm_val = 0.038 if "SIFT" in corpus_name else 0.085
    cent, unpadded_buckets, padded_ids, unpadded_sizes = build_balanced_spann_index(db, kc=KC, b_max=B_MAX, seed=2026, b_margin=bm_val)

    gt_sim = q_pool @ db.T
    gt_kth = np.partition(gt_sim, -10, axis=1)[:, -10]
    q_csim = q_pool @ cent.T
    q_top_c = np.argsort(-q_csim, axis=1)

    cluster_to_qidx = {k: np.where(q_top_c[:, 0] == k)[0] for k in range(KC)}
    nonempty_c = [k for k in range(KC) if len(cluster_to_qidx[k]) > 0]

    skew_streams = {}
    for zipf_s in [0.80, 1.15, 1.40]:
        rng_s = np.random.default_rng(int(zipf_s * 1000) + 96)
        topic_ord = rng_s.permutation(nonempty_c)
        w_zipf = 1.0 / (np.arange(1, len(topic_ord) + 1, dtype=np.float64) ** zipf_s)
        w_zipf /= np.sum(w_zipf)
        tgt_topics = rng_s.choice(topic_ord, size=N_QUERIES, p=w_zipf)
        aux_topics = rng_s.choice(topic_ord, size=N_QUERIES, p=w_zipf)
        tgt_qidx = np.array([rng_s.choice(cluster_to_qidx[int(c)]) for c in tgt_topics], dtype=np.int32)
        aux_qidx = np.array([rng_s.choice(cluster_to_qidx[int(c)]) for c in aux_topics], dtype=np.int32)
        skew_streams[zipf_s] = (tgt_qidx, aux_qidx)

    r_sla = None
    for r_try in range(4, 21):
        ok_all = True
        for zipf_s, (tgt_qidx, _) in skew_streams.items():
            ru, rp = [], []
            for qi in tgt_qidx[:800]:
                probes = [int(q_top_c[qi, j]) for j in range(r_try)]
                u_ids = np.unique(np.concatenate([np.array(unpadded_buckets[p], dtype=np.int32) for p in probes]))
                p_ids = np.unique(padded_ids[probes].ravel())
                ru.append(int(np.sum(np.sort(db[u_ids] @ q_pool[qi])[-10:] >= float(gt_kth[qi]) - 1e-5)) / 10.0)
                rp.append(int(np.sum(np.sort(db[p_ids] @ q_pool[qi])[-10:] >= float(gt_kth[qi]) - 1e-5)) / 10.0)
            if min(float(np.mean(ru)), float(np.mean(rp))) < 0.935:
                ok_all = False
                break
        if ok_all:
            r_sla = r_try
            break
    assert r_sla is not None
    r_pad_m3 = min(22, r_sla + 2)
    r_pad_m4 = min(24, r_sla + 4)

    def real_probes_for_query(qi: int, mode_name: str) -> list[int]:
        csims = q_csim[qi]
        tord = q_top_c[qi]
        if mode_name == "M0_Unpadded_Var_SLA":
            return [int(tord[j]) for j in range(r_sla)]
        elif mode_name == "M1_ConstPadded_Fixed_r1":
            return [int(tord[0])]
        else:
            margin_edge = float(csims[tord[0]] - csims[tord[r_sla - 1]])
            r_ad = (r_sla - 1) if margin_edge >= 0.165 else (r_sla if margin_edge >= 0.055 else (r_sla + 1))
            return [int(tord[j]) for j in range(r_ad)]

    for zipf_s in [0.80, 1.15, 1.40]:
        rng = np.random.default_rng(int(zipf_s * 1000) + 777)
        tgt_qidx, aux_qidx = skew_streams[zipf_s]
        aux_sizes = unpadded_sizes.astype(np.float64) + rng.normal(0.0, 0.012 * np.mean(unpadded_sizes), size=KC)

        for mode in modes_clean:
            # Kerckhoffs Policy-Aware Adversary: builds auxiliary marginal co-access histogram using the EXACT public routing rule of `mode`!
            aux_freq_policy = np.zeros(KC, dtype=np.float64)
            for qi_a in aux_qidx:
                for bid_a in real_probes_for_query(int(qi_a), mode):
                    aux_freq_policy[bid_a] += 1.0
            aux_freq_policy /= np.maximum(np.sum(aux_freq_policy), 1.0)
            top10_hot_policy = np.argsort(-aux_freq_policy)[:10]

            true_sent_counts = np.zeros(KC, dtype=np.int64)
            true_sent_vols = np.full(KC, float(B_MAX), dtype=np.float64)
            obs_vol_set = set()
            arity_counts = np.zeros(28, dtype=np.int64)
            stream_recalls, ckks_recalls, srv_ms_list, e2e_ms_list = [], [], [], []
            tot_slots = 0
            cli_counts = np.ones(KC, dtype=np.float64)
            fhe_stride = N_QUERIES // N_FHE_CALLS_PER_CELL

            for step_i, qi in enumerate(tgt_qidx):
                real_p = real_probes_for_query(int(qi), mode)
                sent_p = list(real_p)
                if mode in ("M3_CAPQ_WaterFill_Plus2", "M4_CAPQ_WaterFill_Plus4"):
                    r_pad = r_pad_m3 if mode == "M3_CAPQ_WaterFill_Plus2" else r_pad_m4
                    need = r_pad - len(sent_p)
                    if need > 0:
                        cands_d = [k for k in range(KC) if k not in sent_p]
                        wf_sc = np.array([cli_counts[k] + rng.uniform(0.0, 0.20) for k in cands_d])
                        for idx_d in np.argpartition(wf_sc, need - 1)[:need]:
                            sent_p.append(cands_d[int(idx_d)])

                sent_order = list(rng.permutation(sent_p))
                real_set = set(real_p)

                for bid in sent_order:
                    cli_counts[bid] += 1.0
                    true_sent_counts[bid] += 1
                    vol = float(unpadded_sizes[bid]) if mode == "M0_Unpadded_Var_SLA" else float(B_MAX)
                    true_sent_vols[bid] = vol
                    obs_vol_set.add(int(vol))
                    tot_slots += int(vol)

                arity_counts[len(sent_order)] += 1

                if step_i < 1000:
                    c_ids = (np.unique(np.concatenate([np.array(unpadded_buckets[p], dtype=np.int32) for p in real_p]))
                             if mode == "M0_Unpadded_Var_SLA" else np.unique(padded_ids[real_p].ravel()))
                    top10 = np.sort(db[c_ids] @ q_pool[qi])[-10:]
                    stream_recalls.append(int(np.sum(top10 >= float(gt_kth[qi]) - 1e-5)) / 10.0)

                if (step_i % fhe_stride == 0) and (len(e2e_ms_list) < N_FHE_CALLS_PER_CELL):
                    packed_vecs, slot_meta = [], []
                    for bid in sent_order:
                        b_vids = unpadded_buckets[bid] if mode == "M0_Unpadded_Var_SLA" else padded_ids[bid]
                        is_r = (bid in real_set)
                        for vid in b_vids:
                            packed_vecs.append(db[int(vid)])
                            slot_meta.append((is_r, int(vid)))
                    _, s_ms, e_ms, dec_scores = run_direct_openfhe_1ct(q_pool[qi], np.array(packed_vecs, dtype=np.float64))
                    srv_ms_list.append(s_ms)
                    e2e_ms_list.append(e_ms)

                    vid_best_ckks = {}
                    for sl_idx, (is_r, vid) in enumerate(slot_meta):
                        if is_r:
                            sc_val = float(dec_scores[sl_idx])
                            if (vid not in vid_best_ckks) or (sc_val > vid_best_ckks[vid]):
                                vid_best_ckks[vid] = sc_val
                    top10_vids = [kv[0] for kv in sorted(vid_best_ckks.items(), key=lambda x: -x[1])[:10]]
                    ckks_recalls.append(int(np.sum((db[top10_vids] @ q_pool[qi]) >= float(gt_kth[qi]) - 1e-5)) / 10.0)

            # Evaluate A1 & Policy-Aware A2 across 25 independent random bucket-ID permutations for low-variance accuracy!
            a1_trials, a2_all_trials, a2_top10_trials = [], [], []
            true_f = true_sent_counts.astype(np.float64) / np.maximum(np.sum(true_sent_counts), 1.0)
            for att_seed in range(N_ATTACK_TRIALS):
                rng_att = np.random.default_rng(95000 + int(zipf_s * 100) + att_seed)
                perm = rng_att.permutation(KC)
                obs_vols = np.empty(KC, dtype=np.float64)
                obs_f = np.empty(KC, dtype=np.float64)
                for b_true in range(KC):
                    obs_vols[perm[b_true]] = true_sent_vols[b_true]
                    obs_f[perm[b_true]] = true_f[b_true]

                _, col_v = linear_sum_assignment(np.abs(aux_sizes[:, None] - obs_vols[None, :]) + rng_att.uniform(0, 1e-6, (KC, KC)))
                a1_trials.append(float(np.mean([1.0 if col_v[r] == perm[r] else 0.0 for r in range(KC)])) * 100.0)

                _, col_f = linear_sum_assignment(np.abs(aux_freq_policy[:, None] - obs_f[None, :]) + rng_att.uniform(0, 1e-9, (KC, KC)))
                a2_all_trials.append(float(np.mean([1.0 if col_f[r] == perm[r] else 0.0 for r in range(KC)])) * 100.0)
                a2_top10_trials.append(float(np.mean([1.0 if col_f[int(t)] == perm[int(t)] else 0.0 for t in top10_hot_policy])) * 100.0)

            a1_acc = float(np.mean(a1_trials))
            a2_all_acc = float(np.mean(a2_all_trials))
            a2_top10_acc = float(np.mean(a2_top10_trials))

            vol_bits = 0.0 if len(obs_vol_set) <= 1 else miller_madow_bits(
                np.array([np.sum(unpadded_sizes == v) for v in sorted(obs_vol_set)], dtype=np.int64)
            )
            arity_bits = miller_madow_bits(arity_counts)
            kl_bits = kl_to_uniform_bits(true_sent_counts)
            rec_stream = float(np.mean(stream_recalls))
            rec_ckks = float(np.mean(ckks_recalls))
            med_srv = round(float(np.median(srv_ms_list)), 2)
            med_e2e = round(float(np.median(e2e_ms_list)), 2)

            if mode != "M1_ConstPadded_Fixed_r1":
                assert rec_stream >= 0.92 and rec_ckks >= 0.92

            row_out = {
                "corpus": corpus_name,
                "zipf_skew_s": zipf_s,
                "mitigation_mode": mode,
                "queries_Nq": N_QUERIES,
                "buckets_Kc": KC,
                "b_max": B_MAX,
                "mean_slots_M": round(tot_slots / float(N_QUERIES), 1),
                "resp_wire_1ct_bytes": WIRE_EXACT,
                "resp_wire_1ct_kib": round(WIRE_EXACT / 1024.0, 2),
                "vol_leakage_bits": round(vol_bits, 4),
                "arity_leakage_H_r_bits": round(arity_bits, 4),
                "kl_div_to_uniform_bits": round(kl_bits, 5),
                "a1_volumetric_acc_pct": round(a1_acc, 2),
                "a2_freq_all96_acc_pct": round(a2_all_acc, 2),
                "a2_freq_top10_hotspot_acc_pct": round(a2_top10_acc, 2),
                "random_guess_baseline_pct": round(100.0 / KC, 2),
                "recall_at_10": round(rec_stream, 4),
                "ckks_decrypted_recall_at_10": round(rec_ckks, 4),
                "openfhe_1ct_srv_ms": med_srv,
                "openfhe_1ct_e2e_ms": med_e2e,
            }
            laa_rows.append(row_out)
            if abs(zipf_s - 1.15) < 1e-6:
                print(f"  [{corpus_name:14s} s=1.15] {mode:24s} | M={row_out['mean_slots_M']:6.1f} | "
                      f"KL={row_out['kl_div_to_uniform_bits']:6.4f}b | H(r)={row_out['arity_leakage_H_r_bits']:4.2f}b | "
                      f"A1={row_out['a1_volumetric_acc_pct']:5.2f}% | Policy-A2_Top10={row_out['a2_freq_top10_hotspot_acc_pct']:5.1f}% | "
                      f"CKKS_R@10={row_out['ckks_decrypted_recall_at_10']:.4f} | FHE={med_e2e:6.2f}ms", flush=True)

laa_csv = V8_LOGS / "v8_tdsc_laa_leakage_tradeoff.csv"
with laa_csv.open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(laa_rows[0].keys()))
    w.writeheader()
    w.writerows(laa_rows)

for rec in locked_records:
    p = RESEARCH_DIR / rec["filename"]
    assert p.exists() and sha256_file(p) == rec["sha256"], f"ZERO-TOUCH VIOLATION: {rec['filename']}"

print("-" * 96, flush=True)
print(f"[STEP 7 (B3) COMPLETE in {time.time() - t0:.1f}s] Policy-Aware Multi-Probe LAA + 450 Direct C++ OpenFHE Evals Verified!", flush=True)
print(f"  - CSV Artifact : {laa_csv.name}", flush=True)
print(f"  - SHA-256      : {sha256_file(laa_csv)}", flush=True)
print("-" * 96, flush=True)