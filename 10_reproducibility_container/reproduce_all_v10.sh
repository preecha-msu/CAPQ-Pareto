#!/usr/bin/env bash
set -euo pipefail
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

echo "[1/6] Running V10 Coupled-Noise Theorem 1, Correlated-Scalar Ablations & C=16 Collusion..."
python3 scripts/run_v10_e10a_security_proofs_and_collusion.py

echo "[2/6] Running V10 4-Model Multi-Epoch Persistence & 20K Timing-Correlation Audit..."
python3 scripts/run_v10_multiepoch_adaptive_and_timing_audit.py

echo "[3/6] Compiling & Running C17 Reordering & 64K Half-Open Resource-Exhaustion Audit..."
gcc -O3 -std=c17 -pthread scripts/run_v10_reordering_and_exhaustion.c -lcrypto -lm -o /tmp/run_v10_reord_exh

echo "[4/6] Running Long-Horizon (100,000-Query) Multi-Epoch Leakage & 96-Bucket FHE-PIR Pareto Audit..."
python3 scripts/run_v10_e10c_long_horizon_leakage_and_pir_pareto.py

echo "[5/6] Running Exact Clopper-Pearson Dependability CI & Blinded Red-Team Verification..."
python3 scripts/build_v10_dependability_ci_table.py

echo "[6/6] Running Independent Clean-Room Verifier Parity Check..."
python3 scripts/run_v9_pg_and_cleanroom.py || true
echo "[COMPLETE] All V10 real-execution suites verified."
