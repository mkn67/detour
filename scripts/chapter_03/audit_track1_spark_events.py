#!/usr/bin/env python3
"""Verify Track 1 application resources from Spark event logs."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any


EXPECTED_PROPERTIES = {
    "spark.executor.memory": "1500m",
    "spark.executor.cores": "2",
    "spark.cores.max": "4",
    "spark.driver.memory": "1500m",
    "spark.sql.shuffle.partitions": "200",
}


def audit_application(app_id: str, event_log: Path) -> dict[str, Any]:
    environment = None
    executors = []
    for line in event_log.open(encoding="utf-8"):
        event = json.loads(line)
        if event.get("Event") == "SparkListenerEnvironmentUpdate":
            environment = event.get("Spark Properties", {})
        elif event.get("Event") == "SparkListenerExecutorAdded":
            info = event.get("Executor Info", {})
            executors.append(
                {
                    "executor_id": str(event.get("Executor ID")),
                    "host": info.get("Host"),
                    "cores": info.get("Total Cores"),
                    "timestamp": event.get("Timestamp"),
                }
            )
    if environment is None:
        raise ValueError(f"No SparkListenerEnvironmentUpdate event in {event_log}")
    observed_properties = {key: environment.get(key) for key in EXPECTED_PROPERTIES}
    active_hosts = sorted({str(item["host"]) for item in executors if item["host"]})
    unique_executors = {item["executor_id"]: item for item in executors}
    workers = sorted(unique_executors.values(), key=lambda item: item["executor_id"])
    properties_match = observed_properties == EXPECTED_PROPERTIES
    workers_match = (
        len(workers) == 2
        and len(active_hosts) == 2
        and {item["host"] for item in workers} == {"spark-worker-1", "spark-worker-2"}
        and all(item["cores"] == 2 for item in workers)
    )
    return {
        "application_id": app_id,
        "event_log": str(event_log),
        "event_log_bytes": event_log.stat().st_size,
        "spark_version": environment.get("spark.version"),
        "properties_match": properties_match,
        **observed_properties,
        "executors": workers,
        "executor_count": len(workers),
        "executor_hosts": active_hosts,
        "workers_match": workers_match,
        "status": "PASS" if properties_match and workers_match else "FAIL",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-root", type=Path, required=True)
    parser.add_argument(
        "--split",
        choices=("development", "held_out", "broadcast_boundary", "s3_widedim"),
        required=True,
    )
    parser.add_argument(
        "--event-log-dir",
        type=Path,
        default=Path(__file__).resolve().parents[2] / "logs/spark-events",
    )
    args = parser.parse_args()
    run_root = args.run_root.resolve()
    grid_root = run_root / "grid" / args.split
    rows = []
    for context_path in sorted(grid_root.glob("*/cell_context.json")):
        context = json.loads(context_path.read_text(encoding="utf-8"))
        app_id = context["application_id"]
        log_path = args.event_log_dir / app_id
        if not log_path.is_file():
            raise FileNotFoundError(f"Missing event log for {app_id}: {log_path}")
        row = audit_application(app_id, log_path)
        row["cell_id"] = context["cell"]["cell_id"]
        rows.append(row)

    if not rows:
        raise FileNotFoundError(f"No completed cell contexts found under {grid_root}")
    output = run_root / f"event_log_audit_{args.split}.csv"
    fields = [
        "cell_id",
        "application_id",
        "event_log",
        "event_log_bytes",
        "spark_version",
        "spark.executor.memory",
        "spark.executor.cores",
        "spark.cores.max",
        "spark.driver.memory",
        "spark.sql.shuffle.partitions",
        "executor_count",
        "executor_hosts",
        "properties_match",
        "workers_match",
        "status",
        "executors",
    ]
    with output.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {
                    **row,
                    "executor_hosts": json.dumps(row["executor_hosts"]),
                    "executors": json.dumps(row["executors"]),
                }
            )
    print(json.dumps({"applications": len(rows), "pass": sum(r["status"] == "PASS" for r in rows), "output": str(output)}))
    if any(row["status"] != "PASS" for row in rows):
        raise SystemExit("One or more Spark applications did not meet the frozen executor configuration.")


if __name__ == "__main__":
    main()
