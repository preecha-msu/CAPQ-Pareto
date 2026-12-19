#!/usr/bin/env bash
set -euo pipefail
cd /mnt/d/Research/CAPQ-Pareto-FutureInternet/scripts
OUT="/mnt/d/Research/CAPQ-Pareto-FutureInternet/06_experiments_results/v10_tdsc_raw_logs"

killall -9 run_v10_e10b_5stack_dos_fairness 2>/dev/null || true

openssl req -x509 -newkey mldsa65 -keyout /tmp/v10_pqc_key.pem -out /tmp/v10_pqc_cert.pem -days 2 -nodes -subj "/CN=capq-v10-pqc.local" 2>/dev/null
openssl req -x509 -newkey ed25519 -keyout /tmp/v10_cls_key.pem -out /tmp/v10_cls_cert.pem -days 2 -nodes -subj "/CN=capq-v10-cls.local" 2>/dev/null

gcc -O3 -std=c17 -pthread run_v10_e10b_5stack_dos_fairness.c -lssl -lcrypto -lm -o /tmp/run_v10_e10b_5stack_dos_fairness

cleanup_tc() {
    tc qdisc del dev lo root 2>/dev/null || true
}
trap cleanup_tc EXIT
cleanup_tc

apply_port_netem() {
    local half_delay="$1"
    local loss_spec="$2"
    cleanup_tc
    if [ "$half_delay" != "0ms" ] || [ "$loss_spec" != "none" ]; then
        tc qdisc add dev lo root handle 1: prio bands 3
        if [ "$loss_spec" = "none" ]; then
            tc qdisc add dev lo parent 1:3 handle 30: netem delay "$half_delay" limit 20000
        else
            tc qdisc add dev lo parent 1:3 handle 30: netem delay "$half_delay" $loss_spec limit 20000
        fi
        tc filter add dev lo protocol ip parent 1:0 prio 1 u32 match ip dport 49664 0xff00 flowid 1:3
        tc filter add dev lo protocol ip parent 1:0 prio 1 u32 match ip sport 49664 0xff00 flowid 1:3
    fi
}

CSV_5S="$OUT/v10_controlled_5stack_transport.csv"

echo "[E10-B1] Profile 1/3: Clean_Local_0ms_0pct..."
apply_port_netem "0ms" "none"
timeout --kill-after=3s 60s /tmp/run_v10_e10b_5stack_dos_fairness --5stack "Clean_Local_0ms_0pct" 0.0 "$CSV_5S"

echo "[E10-B2] Profile 2/3: Metro_10ms_0.5pctLoss..."
apply_port_netem "5ms" "loss 0.25%"
timeout --kill-after=3s 90s /tmp/run_v10_e10b_5stack_dos_fairness --5stack "Metro_10ms_0.5pctLoss" 10.0 "$CSV_5S" --append

echo "[E10-B3] Profile 3/3: WAN_36ms_2.0pctBurstLoss..."
apply_port_netem "18ms" "loss 1.0% 25%"
timeout --kill-after=3s 150s /tmp/run_v10_e10b_5stack_dos_fairness --5stack "WAN_36ms_2.0pctBurstLoss" 36.0 "$CSV_5S" --append

echo "[E10-B4] Running 60,000-Packet UDP Flood Anti-Amplification DoS & 50Mbps Bottleneck TCP Cubic Fairness..."
cleanup_tc
tc qdisc add dev lo root handle 1: prio bands 3
tc qdisc add dev lo parent 1:3 handle 30: tbf rate 50mbit burst 128kbit latency 60ms
tc qdisc add dev lo parent 30:1 handle 31: netem delay 5ms limit 10000
for prt in 49830 49831; do
    tc filter add dev lo protocol ip parent 1:0 prio 1 u32 match ip dport $prt 0xffff flowid 1:3
    tc filter add dev lo protocol ip parent 1:0 prio 1 u32 match ip sport $prt 0xffff flowid 1:3
done
timeout --kill-after=3s 60s /tmp/run_v10_e10b_5stack_dos_fairness --dos-fairness "$OUT/v10_udp_dos_and_fairness.csv"
cleanup_tc
echo "[E10-B ALL DONE]"
