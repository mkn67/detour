#!/usr/bin/env python3
"""Probe the forced-broadcast heap boundary using a fixed 10M-row fact input."""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from scripts.chapter_03.track1_v4.create_track1_synthetic_v4 import write_dimension


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def run_probe(
    *,
    cell: dict[str, Any],
    manifest_path: Path,
    output: Path,
    telemetry_dir: Path,
    run_root: Path,
    podman: str,
) -> dict[str, Any]:
    output.mkdir(parents=True, exist_ok=False)
    telemetry_dir.mkdir(parents=True, exist_ok=True)
    cell_id = cell["cell_id"]
    telemetry_path = telemetry_dir / f"{cell_id}.csv"
    sampler_log_path = telemetry_dir / f"{cell_id}.sampler.log"
    stop_path = telemetry_dir / f"{cell_id}.stop"
    if telemetry_path.exists() or stop_path.exists():
        raise FileExistsError(f"Refusing to overwrite telemetry artifacts for {cell_id}")

    sampler_log = sampler_log_path.open("w", encoding="utf-8")
    sampler = subprocess.Popen(
        [
            sys.executable,
            str(Path(__file__).with_name("sample_host_cgroup.py")),
            "--output",
            str(telemetry_path),
            "--interval",
            "0.5",
            "--duration",
            "86400",
            "--stop-file",
            str(stop_path),
        ],
        stdout=sampler_log,
        stderr=subprocess.STDOUT,
        text=True,
    )
    try:
        deadline = time.monotonic() + 25
        while time.monotonic() < deadline:
            if sampler.poll() is not None:
                raise RuntimeError(f"Host/cgroup sampler exited early for {cell_id}")
            if telemetry_path.is_file() and len(telemetry_path.read_text().splitlines()) > 1:
                break
            time.sleep(0.25)
        if not telemetry_path.is_file() or len(telemetry_path.read_text().splitlines()) < 2:
            raise RuntimeError(f"Host/cgroup sampler produced no sample for {cell_id}")
        import csv

        with telemetry_path.open(newline="", encoding="utf-8") as stream:
            first = next(csv.DictReader(stream))
        if not first.get("spark-worker-1_memory_current") or not first.get(
            "spark-worker-2_memory_current"
        ):
            raise RuntimeError(f"Worker memory counters are missing for {cell_id}")

        container_manifest = (
            f"/opt/spark/data/benchmarks/phase_c/{run_root.name}/"
            f"{manifest_path.relative_to(run_root).as_posix()}"
        )
        container_root = f"/opt/spark/data/benchmarks/phase_c/{run_root.name}"
        container_output = (
            f"{container_root}/grid/broadcast_boundary/{cell_id}"
        )
        command = [
            podman,
            "exec",
            "--env",
            f"BENCHMARKS_DIR={container_output}",
            "spark-driver",
            "/opt/spark/bin/spark-submit",
            "--master",
            "spark://spark-master:7077",
            "--deploy-mode",
            "client",
            "--driver-memory",
            "1500m",
            "--executor-memory",
            "1500m",
            "--executor-cores",
            "2",
            "--conf",
            "spark.cores.max=4",
            "--conf",
            "spark.sql.shuffle.partitions=200",
            "--conf",
            "spark.eventLog.enabled=true",
            "--conf",
            "spark.executorEnv.PYTHONHASHSEED=0",
            "/opt/spark/scripts/chapter_03/track1_v4/run_track1_v4_cell.py",
            "--manifest",
            container_manifest,
            "--cell-id",
            cell_id,
            "--output",
            container_output,
            "--iterations",
            "1",
            "--strategies",
            "Forced-Broadcast",
        ]
        log_path = output / "spark_submit.log"
        started = time.monotonic()
        with log_path.open("w", encoding="utf-8") as log:
            completed = subprocess.run(
                command,
                stdout=log,
                stderr=subprocess.STDOUT,
                text=True,
                check=False,
            )
        elapsed = round(time.monotonic() - started, 2)
    finally:
        stop_path.touch()
        sampler.wait(timeout=20)
        sampler_log.close()

    measured = [
        row for row in read_jsonl(output / "run_records.jsonl")
        if row.get("run_type") == "MEASURED"
    ]
    log_text = log_path.read_text(encoding="utf-8", errors="replace").lower()
    oom_evidence = [
        marker
        for marker in (
            "outofmemoryerror",
            "java heap space",
            "gc overhead limit exceeded",
            "out of memory",
        )
        if marker in log_text
    ]
    if completed.returncode == 137:
        oom_evidence.append("exit_code_137")
    memory_guard_evidence = [
        "Not enough memory to build and broadcast the table"
    ] if "not enough memory to build and broadcast the table" in log_text else []
    if completed.returncode != 0:
        status = (
            "OOM"
            if oom_evidence
            else "SPARK_MEMORY_GUARD"
            if memory_guard_evidence
            else "PROBE_FAILED"
        )
    elif (
        len(measured) == 1
        and measured[0].get("run_status") == "OK"
        and measured[0].get("validation_status") == "PASS"
        and measured[0].get("collector_status") == "OK"
        and measured[0].get("broadcast_metrics_status") == "OK"
        and measured[0].get("broadcast_data_size_bytes") is not None
    ):
        status = "PASS"
    else:
        status = "PROBE_FAILED"
    return {
        "cell_id": cell_id,
        "target_dimension_mib": cell["dimension_target_bytes"] / 1024**2,
        "actual_dimension_parquet_bytes": cell["dimension_actual_parquet_bytes"],
        "application_id": measured[0].get("application_id") if measured else None,
        "status": status,
        "exit_code": completed.returncode,
        "elapsed_seconds": elapsed,
        "broadcast_data_size_bytes": (
            measured[0].get("broadcast_data_size_bytes") if measured else None
        ),
        "broadcast_metrics_status": (
            measured[0].get("broadcast_metrics_status") if measured else "NA"
        ),
        "correctness_status": (
            measured[0].get("validation_status") if measured else "NA"
        ),
        "collector_status": measured[0].get("collector_status") if measured else "NA",
        "worker_evidence": measured[0].get("worker_evidence") if measured else None,
        "oom_evidence": oom_evidence,
        "memory_guard_evidence": memory_guard_evidence,
        "log": str(log_path),
        "telemetry": str(telemetry_path),
        "sampler_log": str(sampler_log_path),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-root", type=Path, required=True)
    parser.add_argument(
        "--target-mib",
        type=int,
        nargs="+",
        default=[60, 120, 240, 360, 480],
    )
    parser.add_argument("--podman", default="podman")
    args = parser.parse_args()
    if not args.target_mib or any(value <= 0 for value in args.target_mib):
        parser.error("--target-mib must contain positive sizes")
    if sorted(set(args.target_mib)) != args.target_mib:
        parser.error("--target-mib sizes must be unique and increasing")

    run_root = args.run_root.resolve()
    protocol = json.loads((run_root / "track1_v4_protocol.json").read_text())
    if protocol.get("development_complete") is not True:
        raise RuntimeError("The complete development grid is required before boundary probing.")
    boundary_path = run_root / "forced_broadcast_boundary.json"
    if boundary_path.exists():
        raise FileExistsError(f"Boundary evidence already exists: {boundary_path}")

    source_manifest_path = run_root / "inputs/synthetic_v4_manifest.json"
    source_manifest = json.loads(source_manifest_path.read_text())
    base_cell = next(
        cell
        for cell in source_manifest["cells"]
        if cell["cell_id"] == "z2_0_60mib_10m"
    )
    fact_host_path = run_root / "inputs" / base_cell["fact_path"]
    hotspot_host_path = run_root / "inputs" / base_cell["hotspot_path"]
    container_root = f"/opt/spark/data/benchmarks/phase_c/{run_root.name}"
    fact_container_path = f"{container_root}/inputs/{fact_host_path.name}"
    hotspot_container_path = f"{container_root}/inputs/{hotspot_host_path.name}"

    inputs_dir = run_root / "boundary_inputs"
    inputs_dir.mkdir(parents=True, exist_ok=False)
    cells = []
    dimensions = {}
    for index, target_mib in enumerate(args.target_mib):
        label = f"{target_mib}mib"
        dimension_path = inputs_dir / f"boundary_dimension_{label}.parquet"
        detail = write_dimension(
            dimension_path,
            target_mib * 1024**2,
            int(source_manifest["seed"]) + 990_000 + index,
        )
        cell_id = f"broadcast_boundary_{label}"
        dimensions[label] = detail
        cells.append(
            {
                "cell_id": cell_id,
                "split": "development",
                "fact_rows": base_cell["fact_rows"],
                "zipf_exponent": base_cell["zipf_exponent"],
                "dimension_target_bytes": target_mib * 1024**2,
                "dimension_actual_parquet_bytes": detail["actual_parquet_bytes"],
                "fact_path": fact_container_path,
                "dimension_path": dimension_path.name,
                "hotspot_path": hotspot_container_path,
                "hotspot_pickup_ids": base_cell["hotspot_pickup_ids"],
            }
        )

    fact_manifest = {
        "boundary_fact": {
            "path": fact_container_path,
            "rows": base_cell["fact_rows"],
            "sha256": sha256_file(fact_host_path),
        }
    }
    manifest = {
        "protocol": "track1_forced_broadcast_boundary",
        "run_id": run_root.name,
        "seed": int(source_manifest["seed"]),
        "facts": fact_manifest,
        "dimensions": {
            label: {"path": detail["path"], "sha256": detail["sha256"]}
            for label, detail in dimensions.items()
        },
        "cells": cells,
        "source_manifest_sha256": sha256_file(source_manifest_path),
        "configuration": {
            "executor_memory": "1500m",
            "executor_cores": 2,
            "spark_cores_max": 4,
            "driver_memory": "1500m",
            "shuffle_partitions": 200,
        },
        "target_dimension_mib": args.target_mib,
        "probe_order_frozen_before_run": True,
    }
    manifest_path = inputs_dir / "broadcast_boundary_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    grid_dir = run_root / "grid/broadcast_boundary"
    telemetry_dir = run_root / "telemetry/broadcast_boundary"
    results = []
    results_path = run_root / "broadcast_boundary_probe_results.json"
    for cell in cells:
        result = run_probe(
            cell=cell,
            manifest_path=manifest_path,
            output=grid_dir / cell["cell_id"],
            telemetry_dir=telemetry_dir,
            run_root=run_root,
            podman=args.podman,
        )
        results.append(result)
        results_path.write_text(json.dumps(results, indent=2), encoding="utf-8")
        print(json.dumps(result), flush=True)
        if result["status"] in {"OOM", "SPARK_MEMORY_GUARD", "PROBE_FAILED"}:
            break

    successful_sizes = [
        int(item["broadcast_data_size_bytes"])
        for item in results
        if item["status"] == "PASS" and item["broadcast_data_size_bytes"] is not None
    ]
    saw_oom = any(item["status"] == "OOM" for item in results)
    all_probes_passed = len(results) == len(cells) and all(
        item["status"] == "PASS" for item in results
    )
    if saw_oom:
        boundary_status = "OOM_BRACKETED"
        limit_interpretation = "largest tested successful BroadcastExchange before first OOM"
    elif any(item["status"] == "SPARK_MEMORY_GUARD" for item in results):
        boundary_status = "MEMORY_GUARD_BRACKETED"
        limit_interpretation = (
            "largest measured successful BroadcastExchange before Spark refused the "
            "larger build for insufficient memory; this is not a JVM OOM threshold"
        )
    elif all_probes_passed:
        boundary_status = "CAPPED_NO_OOM"
        limit_interpretation = "largest successful tested size; no OOM observed within probe range"
    else:
        boundary_status = "PROBE_ERROR"
        limit_interpretation = "incomplete probe; no safe limit can be inferred"

    boundary = {
        "protocol": "track1_forced_broadcast_boundary",
        "run_id": run_root.name,
        "boundary_status": boundary_status,
        "safe_broadcast_limit_bytes": max(successful_sizes) if successful_sizes else None,
        "limit_interpretation": limit_interpretation,
        "probe_order_mib": args.target_mib,
        "results": results,
        "source_manifest_sha256": sha256_file(source_manifest_path),
        "boundary_manifest_sha256": sha256_file(manifest_path),
        "configuration": manifest["configuration"],
        "recorded_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    boundary_path.write_text(json.dumps(boundary, indent=2), encoding="utf-8")
    print(json.dumps(boundary, indent=2))
    if boundary_status == "PROBE_ERROR":
        raise RuntimeError("Broadcast boundary probe ended without a valid measured limit.")


if __name__ == "__main__":
    main()
