#!/usr/bin/env python3
"""Run paired S3 WideDim blocks with fixed resources and host cgroup telemetry."""
from __future__ import annotations

import argparse
import csv
import json
import subprocess
import sys
import time
from pathlib import Path
from typing import Any


STRATEGIES_BY_SIZE = {
    "25mib": [
        "SMJ",
        "AQE-Coalesce",
        "AQE-Skew",
        "Forced-Broadcast",
        "Salting-S8",
        "Partial-Broadcast-Direct",
    ],
    "240mib": [
        "SMJ",
        "AQE-Coalesce",
        "AQE-Skew",
        "Salting-S8",
        "Partial-Broadcast-Direct",
    ],
}


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def run_cell(
    run_root: Path,
    manifest_path: Path,
    cell: dict[str, Any],
    iterations: int,
    podman: str,
) -> dict[str, Any]:
    label = Path(cell["dimension_path"]).stem.removeprefix("nd3_widedim_")
    strategies = STRATEGIES_BY_SIZE[label]
    cell_id = cell["cell_id"]
    output_name = f"{cell_id}_blocks{iterations}"
    output = run_root / "grid/s3_widedim" / output_name
    telemetry_dir = run_root / "telemetry/s3_widedim"
    telemetry = telemetry_dir / f"{output_name}.csv"
    sampler_log_path = telemetry_dir / f"{output_name}.sampler.log"
    stop_path = telemetry_dir / f"{output_name}.stop"
    if output.exists() or telemetry.exists() or stop_path.exists():
        raise FileExistsError(f"Refusing to overwrite S3 block artifacts for {output_name}")
    output.mkdir(parents=True)
    telemetry_dir.mkdir(parents=True, exist_ok=True)

    sampler_log = sampler_log_path.open("w", encoding="utf-8")
    sampler = subprocess.Popen(
        [
            sys.executable,
            str(Path(__file__).with_name("sample_host_cgroup.py")),
            "--output",
            str(telemetry),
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
                raise RuntimeError(f"Host/cgroup sampler exited early for {output_name}")
            if telemetry.is_file() and len(telemetry.read_text().splitlines()) > 1:
                break
            time.sleep(0.25)
        if not telemetry.is_file() or len(telemetry.read_text().splitlines()) < 2:
            raise RuntimeError(f"Host/cgroup sampler produced no samples for {output_name}")
        with telemetry.open(newline="", encoding="utf-8") as stream:
            first = next(csv.DictReader(stream))
        if not first.get("spark-worker-1_memory_current") or not first.get(
            "spark-worker-2_memory_current"
        ):
            raise RuntimeError(f"Worker memory counters are missing for {output_name}")

        container_root = f"/opt/spark/data/benchmarks/phase_c/{run_root.name}"
        container_output = f"{container_root}/grid/s3_widedim/{output_name}"
        container_manifest = (
            f"{container_root}/{manifest_path.relative_to(run_root).as_posix()}"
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
            str(iterations),
            "--strategies",
            *strategies,
        ]
        started = time.monotonic()
        log_path = output / "spark_submit.log"
        with log_path.open("w", encoding="utf-8") as log:
            completed = subprocess.run(
                command,
                stdout=log,
                stderr=subprocess.STDOUT,
                text=True,
                check=False,
            )
    finally:
        stop_path.touch()
        sampler.wait(timeout=20)
        sampler_log.close()

    records = [
        row
        for row in read_jsonl(output / "run_records.jsonl")
        if row.get("run_type") == "MEASURED"
    ]
    expected_count = len(strategies) * iterations
    valid = len(records) == expected_count and all(
        row.get("run_status") == "OK"
        and row.get("validation_status") == "PASS"
        and row.get("collector_status") == "OK"
        for row in records
    )
    result = {
        "cell_id": cell_id,
        "output_id": output_name,
        "application_id": (
            json.loads((output / "cell_context.json").read_text())["application_id"]
            if (output / "cell_context.json").is_file()
            else None
        ),
        "dimension_target_bytes": cell["dimension_target_bytes"],
        "dimension_actual_parquet_bytes": cell["dimension_actual_parquet_bytes"],
        "strategies": strategies,
        "iterations": iterations,
        "measured_runs": len(records),
        "expected_measured_runs": expected_count,
        "collector_and_correctness_pass": valid,
        "exit_code": completed.returncode,
        "elapsed_seconds": round(time.monotonic() - started, 2),
        "log": str(log_path),
        "telemetry": str(telemetry),
        "sampler_log": str(sampler_log_path),
    }
    print(json.dumps(result), flush=True)
    if completed.returncode != 0 or not valid:
        raise RuntimeError(f"S3 block failed; retained evidence at {output}")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-root", type=Path, required=True)
    parser.add_argument("--iterations", type=int, default=8)
    parser.add_argument("--podman", default="podman")
    args = parser.parse_args()
    if args.iterations < 1:
        parser.error("--iterations must be positive")

    run_root = args.run_root.resolve()
    manifest_path = run_root / "s3_widedim/s3_widedim_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("protocol") != "track1_nd3_widedim_s3":
        raise ValueError("Unexpected S3 WideDim manifest protocol")
    if manifest["facts"]["s3_101m"]["rows"] != 101_263_728:
        raise ValueError("S3 fact row count does not match the frozen input")
    if len(manifest["source_od"]["files"]) == 0:
        raise ValueError("S3 OD source inventory is empty")
    results = []
    for cell in manifest["cells"]:
        result = run_cell(
            run_root=run_root,
            manifest_path=manifest_path,
            cell=cell,
            iterations=args.iterations,
            podman=args.podman,
        )
        results.append(result)
        (run_root / "s3_widedim_block_status.json").write_text(
            json.dumps(results, indent=2), encoding="utf-8"
        )


if __name__ == "__main__":
    main()
