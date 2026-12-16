#!/usr/bin/env python3
"""WP-D3 network-aware analytical cost model from retained Spark event logs."""
from __future__ import annotations

import argparse
import json
import math
import statistics
from collections import defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
BANDWIDTH_GBPS = (1.0, 2.5, 10.0)
PARALLELISM = 4


def network_seconds(byte_count: float, bandwidth_gbps: float) -> float:
    """Convert bytes to seconds at a unidirectional Ethernet bandwidth."""
    if byte_count < 0 or bandwidth_gbps <= 0:
        raise ValueError("byte_count must be non-negative and bandwidth_gbps positive")
    return float(byte_count) * 8.0 / (float(bandwidth_gbps) * 1e9)


def smj_network_seconds(
    shuffle_bytes: float,
    max_partition_bytes: float,
    *,
    parallelism: int = PARALLELISM,
    bandwidth_gbps: float,
) -> float:
    """Model shuffle fan-out plus the heaviest partition's network duration."""
    if parallelism < 1:
        raise ValueError("parallelism must be positive")
    per_node_shuffle_fraction = (parallelism - 1) / (parallelism ** 2)
    return network_seconds(
        per_node_shuffle_fraction * shuffle_bytes + max_partition_bytes,
        bandwidth_gbps,
    )


def torrent_broadcast_fanout_factor(parallelism: int) -> float:
    """Pipelined TorrentBroadcast sensitivity factor; startup is O(log2(P))."""
    if parallelism < 1:
        raise ValueError("parallelism must be positive")
    return 1.0 + math.log2(parallelism) / parallelism


def broadcast_network_seconds(
    broadcast_bytes: float,
    *,
    parallelism: int = PARALLELISM,
    bandwidth_gbps: float,
) -> float:
    """Model TorrentBroadcast peer distribution with P-1 peer fan-out."""
    if parallelism < 1:
        raise ValueError("parallelism must be positive")
    return network_seconds(
        broadcast_bytes * torrent_broadcast_fanout_factor(parallelism),
        bandwidth_gbps,
    )


def _task_metrics(event: dict[str, Any]) -> dict[str, Any]:
    return event.get("Task Metrics") or {}


def _shuffle_read(metrics: dict[str, Any]) -> int:
    read = metrics.get("Shuffle Read Metrics") or {}
    return int(read.get("Remote Bytes Read", 0)) + int(read.get("Local Bytes Read", 0))


def _shuffle_write(metrics: dict[str, Any]) -> int:
    write = metrics.get("Shuffle Write Metrics") or {}
    return int(write.get("Shuffle Bytes Written", 0))


def extract_event_metrics(event_log: Path, target_stage: int) -> dict[str, Any]:
    """Extract target-stage CPU, shuffle, partition and spill metrics."""
    task_rows: list[dict[str, Any]] = []
    with event_log.open(encoding="utf-8") as stream:
        for line in stream:
            event = json.loads(line)
            if event.get("Event") != "SparkListenerTaskEnd":
                continue
            if int(event.get("Stage ID", -1)) != target_stage:
                continue
            task_rows.append(event)
    if not task_rows:
        raise ValueError(f"no tasks found for stage {target_stage} in {event_log}")

    metrics = [_task_metrics(row) for row in task_rows]
    read_bytes = [_shuffle_read(row) for row in metrics]
    write_bytes = [_shuffle_write(row) for row in metrics]
    shuffle_read = sum(read_bytes)
    shuffle_write = sum(write_bytes)
    if shuffle_read:
        v_shuffle = shuffle_read
        v_max = max(read_bytes)
    else:
        v_shuffle = shuffle_write
        v_max = max(write_bytes)
    return {
        "target_stage": target_stage,
        "task_count": len(task_rows),
        "executor_cpu_time_ns": sum(int(row.get("Executor CPU Time", 0)) for row in metrics),
        "executor_cpu_time_s": sum(int(row.get("Executor CPU Time", 0)) for row in metrics) / 1e9,
        "v_shuffle_bytes": v_shuffle,
        "v_max_partition_bytes": v_max,
        "shuffle_read_bytes": shuffle_read,
        "shuffle_write_bytes": shuffle_write,
        "memory_bytes_spilled": sum(int(row.get("Memory Bytes Spilled", 0)) for row in metrics),
        "disk_bytes_spilled": sum(int(row.get("Disk Bytes Spilled", 0)) for row in metrics),
    }


def _target_stage(record: dict[str, Any]) -> int:
    targets = [
        int(row["stage_id"])
        for row in record.get("task_records", [])
        if row.get("is_target")
    ]
    if len(targets) != 1:
        raise ValueError(f"expected one target stage for {record['cell_id']} {record['strategy']}")
    return targets[0]


def _run_rows(run_root: Path, event_log_root: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for path in sorted(run_root.glob("grid/*/*/run_records.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            record = json.loads(line)
            if record.get("run_type") != "MEASURED" or record.get("run_status") != "OK":
                continue
            event_log = event_log_root / record["application_id"]
            if not event_log.is_file():
                raise FileNotFoundError(event_log)
            metrics = extract_event_metrics(event_log, _target_stage(record))
            strategy = record["strategy"]
            broadcast_bytes = record.get("broadcast_data_size_bytes")
            network = {}
            for bandwidth in BANDWIDTH_GBPS:
                if strategy in ("SMJ", "AQE-Coalesce", "AQE-Skew", "Salting-S8"):
                    network[str(bandwidth)] = smj_network_seconds(
                        metrics["v_shuffle_bytes"],
                        metrics["v_max_partition_bytes"],
                        parallelism=PARALLELISM,
                        bandwidth_gbps=bandwidth,
                    )
                elif strategy == "Forced-Broadcast":
                    if broadcast_bytes is None:
                        raise ValueError(f"missing broadcast size for {record['cell_id']}")
                    network[str(bandwidth)] = broadcast_network_seconds(
                        broadcast_bytes,
                        parallelism=PARALLELISM,
                        bandwidth_gbps=bandwidth,
                    )
                else:
                    network[str(bandwidth)] = None
            rows.append(
                {
                    "cell_id": record["cell_id"],
                    "split": record["split"],
                    "iteration": record["iteration"],
                    "strategy": strategy,
                    "application_id": record["application_id"],
                    "wall_clock_seconds": float(record["wall_clock_seconds"]),
                    "broadcast_data_size_bytes": broadcast_bytes,
                    **metrics,
                    "network_seconds": network,
                }
            )
    return rows


def _summaries(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    grouped: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        for bandwidth in BANDWIDTH_GBPS:
            network = row["network_seconds"][str(bandwidth)]
            if network is not None:
                grouped[(row["strategy"], str(bandwidth))].append(
                    {
                        "wall": row["wall_clock_seconds"],
                        "cpu": row["executor_cpu_time_s"],
                        "network": network,
                    }
                )
    output = []
    for (strategy, bandwidth), values in sorted(grouped.items()):
        output.append(
            {
                "strategy": strategy,
                "bandwidth_gbps": float(bandwidth),
                "n": len(values),
                "median_wall_seconds": statistics.median(row["wall"] for row in values),
                "median_executor_cpu_seconds": statistics.median(row["cpu"] for row in values),
                "median_network_seconds": statistics.median(row["network"] for row in values),
                "median_cpu_plus_network_seconds": statistics.median(
                    row["cpu"] + row["network"] for row in values
                ),
            }
        )
    return output


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-root", type=Path, required=True)
    parser.add_argument("--event-log-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    rows = _run_rows(args.run_root.resolve(), args.event_log_root.resolve())
    report = {
        "protocol": "DETOUR-WP-D3-NETWORK-AWARE",
        "parallelism": PARALLELISM,
        "torrent_broadcast_c_P": torrent_broadcast_fanout_factor(PARALLELISM),
        "bandwidth_gbps": list(BANDWIDTH_GBPS),
        "formula": {
            "smj_aqe_salting": "((P-1)/P^2)*V_shuffle/Bnet + V_max/Bnet",
            "forced_broadcast": "V_broadcast/Bnet*c(P)",
            "c_P": "1 + log2(P)/P (pipelined sensitivity bound; startup is O(log2(P)))",
            "scope": "T_local + T_net is a no-overlap additive sensitivity bound, not a wall-time forecast",
        },
        "runs": rows,
        "summary": _summaries(rows),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"output": str(args.output), "runs": len(rows), "summary_rows": len(report["summary"])}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
