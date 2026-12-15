#!/usr/bin/env bash
set -euo pipefail
cd /mnt/d/Research/CAPQ-Pareto-V9-TDSC/scripts
OUT="/mnt/d/Research/CAPQ-Pareto-V9-TDSC/06_experiments_results/v9_tdsc_raw_logs"

killall -q run_v9_transport_and_soak 2>/dev/null || true

# Always ensure fresh ephemeral certs exist in /tmp across WSL2 session resets
openssl req -x509 -newkey mldsa65 -keyout /tmp/v9_pqc_key.pem -out /tmp/v9_pqc_cert.pem -days 2 -nodes -subj "/CN=capq-pqc.local" 2>/dev/null
openssl req -x509 -newkey ec -pkeyopt ec_paramgen_curve:prime256v1 -keyout /tmp/v9_quic_key.pem -out /tmp/v9_quic_cert.pem -days 2 -nodes -subj "/CN=localhost" 2>/dev/null

gcc -O3 -std=c17 -pthread run_v9_transport_and_soak.c -lssl -lcrypto -lm -o /tmp/run_v9_transport_and_soak

cleanup_tc() {
    tc qdisc del dev lo root 2>/dev/null || true
}
trap cleanup_tc EXIT
cleanup_tc

run_3stack_profile() {
    local lbl="$1"
    local rtt_ms="$2"
    local half_delay="$3"
    local loss_spec="$4"
    local append_fl="$5"

    cleanup_tc
    if [ "$half_delay" != "0ms" ] || [ "$loss_spec" != "none" ]; then
        tc qdisc add dev lo root handle 1: prio bands 3
        if [ "$loss_spec" = "none" ]; then
            tc qdisc add dev lo parent 1:3 handle 30: netem delay "$half_delay" limit 10000
        else
            tc qdisc add dev lo parent 1:3 handle 30: netem delay "$half_delay" $loss_spec limit 10000
        fi
        for prt in 49511 49512 49513; do
            tc filter add dev lo protocol ip parent 1:0 prio 1 u32 match ip dport $prt 0xffff flowid 1:3
            tc filter add dev lo protocol ip parent 1:0 prio 1 u32 match ip sport $prt 0xffff flowid 1:3
        done
    fi

    /tmp/run_v9_transport_and_soak --server 49511 49512 60 &
    SRV_PID=$!
    sleep 0.35

    /tmp/run_v9_transport_and_soak --client 127.0.0.1 49511 49512 "$rtt_ms" "$lbl" "$OUT/v9_transport_quic_vs_udp_framing.csv" "$append_fl"
    kill "$SRV_PID" 2>/dev/null || true
    wait "$SRV_PID" 2>/dev/null || true

    python3 run_v9_aioquic_bench.py --client 127.0.0.1 49513 "$lbl" "$OUT/v9_transport_quic_vs_udp_framing.csv"
    cleanup_tc
}

echo "[E9-B FIX] Benchmarking all 3 live transport stacks across Clean, Metro-Lossy, and WAN-BurstLoss..."
run_3stack_profile "Clean_Local_0ms_0pct"         "1.0"  "0ms"  "none"           "0"
run_3stack_profile "Metro_10ms_0.5pctLoss"        "10.0" "5ms"  "loss 0.5%"      "1"
run_3stack_profile "WAN_36ms_2.0pctBurstLoss"     "36.0" "18ms" "loss 2.0% 25%"  "1"
