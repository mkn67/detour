#!/usr/bin/env bash
set -euo pipefail

pin_pid1() {
  local container="$1"
  local cpus="$2"
  podman exec "$container" taskset -pc "$cpus" 1
}

pin_pid1 spark-worker-1 "0-3"
pin_pid1 spark-worker-2 "4-7"
pin_pid1 spark-master "8,9"
pin_pid1 spark-driver "10,11"
pin_pid1 airflow-standalone "12,13"

printf '%s\n' "Pinned container PID 1 affinity:"
for container in spark-worker-1 spark-worker-2 spark-master spark-driver airflow-standalone; do
  printf '%s ' "$container"
  podman exec "$container" taskset -pc 1
  podman exec "$container" bash -lc \
    'grep "^Cpus_allowed_list" /proc/1/status; grep -E "^(nr_throttled|throttled_usec)" /sys/fs/cgroup/cpu.stat'
done
