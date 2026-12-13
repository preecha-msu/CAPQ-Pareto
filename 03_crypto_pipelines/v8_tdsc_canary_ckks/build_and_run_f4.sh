#!/usr/bin/env bash
set -euo pipefail
cd "/mnt/d/Research/CAPQ-Pareto-V8-TDSC/03_crypto_pipelines/v8_tdsc_canary_ckks"
INC_FLAGS=()
for d in /usr/local/include/openfhe /usr/local/include/openfhe/core /usr/local/include/openfhe/pke /usr/local/include/openfhe/binfhe /usr/local/include/openfhe/cereal /usr/local/include; do
    if [ -d "$d" ]; then INC_FLAGS+=("-I$d"); fi
done
export OMP_NUM_THREADS=8
export OMP_WAIT_POLICY=PASSIVE
g++ -std=c++17 -O3 -march=native -fopenmp -include cstdint -Wno-error v8_canary_f4_audit.cpp "${INC_FLAGS[@]}" -L/usr/local/lib -Wl,-rpath,/usr/local/lib -lOPENFHEpke -lOPENFHEcore -lssl -lcrypto -o v8_canary_f4_audit
./v8_canary_f4_audit "/mnt/d/Research/CAPQ-Pareto-V8-TDSC/06_experiments_results/v8_tdsc_raw_logs/v8_tdsc_canary_integrity_audit.csv"
