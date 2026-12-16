#!/usr/bin/env bash
set -euo pipefail
PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd -P)"
cd "$PROJECT_ROOT"
INPUT="$PROJECT_ROOT/data/benchmarks/phase_c/replication_pilot_20261128/manifest.json"
DRIVER_CPUSET="${DRIVER_CPUSET:-}"
RUN_LABEL="${RUN_LABEL:-diagnostic8}"
OUTPUT_BASE="${OUTPUT_BASE:-$PROJECT_ROOT/data/benchmarks/phase_c/same_plan_noise_pilot}"
[[ -f "$INPUT" ]] || { printf 'Missing input manifest: %s\n' "$INPUT" >&2; exit 1; }
curl -fsS --max-time 5 http://127.0.0.1:8080/json/ | python3 -c 'import json,sys; x=json.load(sys.stdin); assert x.get("aliveworkers",0)>=2, "Need two live workers"; assert not x.get("activeapps"), "Spark cluster is busy"; print("Spark preflight: two live workers, no active applications")'
BASE="$OUTPUT_BASE"
mkdir -p "$BASE"
RUN_DIR="$(mktemp -d "$BASE/${RUN_LABEL}_$(date -u +%Y%m%dT%H%M%SZ)_XXXXXX")"
printf 'Diagnostic artifacts: %s\n' "$RUN_DIR"
git rev-parse HEAD > "$RUN_DIR/git_revision.txt"
git status --short > "$RUN_DIR/git_status.txt"
for container in spark-worker-1 spark-worker-2 spark-master spark-driver airflow-standalone; do
  podman exec "$container" taskset -pc 1 > "$RUN_DIR/${container}_affinity.txt"
  podman exec "$container" bash -lc \
    'grep "^Cpus_allowed_list" /proc/1/status; grep -E "^(nr_throttled|throttled_usec)" /sys/fs/cgroup/cpu.stat' \
    > "$RUN_DIR/${container}_cpu_stat.txt"
done
if [[ -n "$DRIVER_CPUSET" ]]; then
  DRIVER_PREFIX="taskset -c $DRIVER_CPUSET"
else
  DRIVER_PREFIX=""
fi
podman exec --env BENCHMARKS_DIR="$RUN_DIR/runtime" --env SPARK_DRIVER_HOST=spark-driver --env SPARK_EXPECTED_VERSION=3.5.9 \
  spark-driver bash -lc "cd '$PROJECT_ROOT' && $DRIVER_PREFIX /opt/spark/bin/spark-submit --master spark://spark-master:7077 --conf spark.driver.host=spark-driver --conf spark.driver.bindAddress=0.0.0.0 scripts/chapter_03/phase_c/run_same_plan_noise_pilot.py --manifest '$INPUT' --output '$RUN_DIR/results' --blocks 8"
printf 'Diagnostic execution complete: %s\n' "$RUN_DIR/results"
