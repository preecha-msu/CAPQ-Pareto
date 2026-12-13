from __future__ import annotations
import struct
from pathlib import Path

"""
Independent Spec-Only Client Spot-Check Verifier (100% Exact Match to Section 6.1 Protocol Specification):
  1. Persistent Cache Format: K_c = 96 clusters x k = 6 anchors/cluster x (1-byte uint8 slot_idx + 128 x IEEE-754 float32)
     Exact Size = 96 * 6 * 513 = 295,488 bytes (288.56 KiB).
  2. Query Verification Rule: Given r = 3 probed bucket IDs (b_0, b_1, b_2), FP32 query q in R^128,
     decrypted candidate window scores dec[0..383], and the 8 zero-slack slot values slack[0..7] at {3072 + 128*z},
     flag tampering iff:
         max( max_{i in 0..2, a in 0..5} |dec[128*i + slot_idx(b_i, a)] - <q, anchor_fp32(b_i, a)>|,
              max_{z in 0..7} |slack[z]| ) > 0.0060.
"""

ROOT = Path(__file__).resolve().parents[1]
LOGS = ROOT / "06_experiments_results" / "v8_tdsc_raw_logs"


def verify_from_binary_traces(
    cache_path: Path = LOGS / "v8_tdsc_client_fp32_anchor_cache_288kib.bin",
    trace_path: Path = LOGS / "v8_tdsc_blind_client_spec_traces.bin",
    tau_fp32: float = 0.006000,
) -> tuple[int, int]:
    raw_cache = cache_path.read_bytes()
    assert len(raw_cache) == 96 * 6 * 513, f"Spec violation: expected 295,488 B cache, got {len(raw_cache)} B"

    slot_idx = [[0] * 6 for _ in range(96)]
    anc_fp32 = [[None] * 6 for _ in range(96)]
    off = 0
    for c in range(96):
        for a in range(6):
            slot_idx[c][a] = raw_cache[off]
            off += 1
            anc_fp32[c][a] = struct.unpack_from("<128f", raw_cache, off)
            off += 512

    raw_tr = trace_path.read_bytes()
    n_traces = struct.unpack_from("<I", raw_tr, 0)[0]
    toff = 4
    matches = 0
    for _ in range(n_traces):
        b_ids = struct.unpack_from("<3H", raw_tr, toff); toff += 6
        q_fp32 = struct.unpack_from("<128f", raw_tr, toff); toff += 512
        dec384 = struct.unpack_from("<384d", raw_tr, toff); toff += 3072
        slack8 = struct.unpack_from("<8d", raw_tr, toff); toff += 64
        cpp_flag = raw_tr[toff]; toff += 1

        max_err = max(abs(sv) for sv in slack8)
        for i, bid in enumerate(b_ids):
            for a in range(6):
                cand_pos = 128 * i + slot_idx[bid][a]
                avec = anc_fp32[bid][a]
                ip32 = sum(q_fp32[d] * avec[d] for d in range(128))
                err = abs(dec384[cand_pos] - ip32)
                if err > max_err:
                    max_err = err
        spec_flag = 1 if max_err > tau_fp32 else 0
        if spec_flag == cpp_flag:
            matches += 1
    return matches, n_traces


if __name__ == "__main__":
    m, n = verify_from_binary_traces()
    assert m == n and n >= 350, f"Mismatch: {m}/{n}"
    print(f"[INDEPENDENT SPEC-ONLY CLIENT VERIFIER PASS] {m}/{n} (100.00%) exact verdict parity across 18 anchors + 8 zero-slack slots!")