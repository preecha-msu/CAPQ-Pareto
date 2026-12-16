#!/usr/bin/env bash
set -euo pipefail
WORKDIR="${1:-/tmp/capq_v14_final_cleanroom}"
mkdir -p "$WORKDIR"
cd "$WORKDIR"
g++ -O2 -std=c++17 cleanroom_v13_openfhe_fresh_ct.cpp \
  -I/usr/local/include/openfhe -I/usr/local/include/openfhe/pke -I/usr/local/include/openfhe/core -I/usr/local/include/openfhe/binfhe \
  -L/usr/local/lib -lOPENFHEpke -lOPENFHEcore -Wl,-rpath,/usr/local/lib -o cleanroom_v14_openfhe_fresh_ct_o2
./cleanroom_v14_openfhe_fresh_ct_o2

gcc -O2 -Wall -Wextra run_v14_p10_isolated_16campaigns.c -lcrypto -lm -o run_v14_p10_o2
./run_v14_p10_o2
cp v14_p10_isolated_16campaigns_raw.csv v14_p10_o2.csv

gcc -O0 -ffp-contract=off -Wall -Wextra run_v14_p10_isolated_16campaigns.c -lcrypto -lm -o run_v14_p10_o0
./run_v14_p10_o0
cp v14_p10_isolated_16campaigns_raw.csv v14_p10_o0.csv
