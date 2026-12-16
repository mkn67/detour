#!/usr/bin/env python3
"""Orchestrate the frozen development/held-out Track 1 v4 grid through Podman."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path


STRATEGIES = [
    "SMJ",
    "AQE-Coalesce",
    "AQE-Skew",
    "Forced-Broadcast",
    "Salting-S8",
    "Partial-Broadcast-Direct",
]


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-root", type=Path, required=True)
    parser.add_argument("--split", choices=("development", "held_out"), default="development")
    parser.add_argument("--iterations", type=int, default=3)
    parser.add_argument("--cell-limit", type=int, help="Run only the first N frozen cells in this split.")
    parser.add_argument("--podman", default="podman")
    args = parser.parse_args()
    if args.iterations < 1:
        parser.error("--iterations must be positive")
    if args.cell_limit is not None and args.cell_limit < 1:
        parser.error("--cell-limit must be positive")

    run_root = args.run_root.resolve()
    input_root = run_root / "inputs"
    manifest_path = input_root / "synthetic_v4_manifest.json"
    if not manifest_path.is_file():
        raise FileNotFoundError(f"Expected frozen input manifest: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest_hash = sha256_file(manifest_path)
    protocol_path = run_root / "track1_v4_protocol.json"
    advisor_lock = run_root / "advisor_frozen.json"
    strategies = STRATEGIES + (["Auto-Advisor"] if args.split == "held_out" else [])
    if args.split == "held_out":
        if not advisor_lock.is_file():
            raise RuntimeError("Held-out cells are locked until advisor_frozen.json exists.")
        lock = json.loads(advisor_lock.read_text(encoding="utf-8"))
        if lock.get("frozen") is not True or lock.get("input_manifest_sha256") != manifest_hash:
            raise RuntimeError("Advisor lock is invalid or does not match the frozen input manifest.")
        if not protocol_path.is_file():
            raise RuntimeError("Development protocol must exist before running held-out cells.")
        prior_protocol = json.loads(protocol_path.read_text(encoding="utf-8"))
        if prior_protocol.get("development_complete") is not True:
            raise RuntimeError("All 12 development cells must complete before held-out cells are unlocked.")
        if args.iterations != prior_protocol.get("iterations_per_strategy"):
            raise RuntimeError("Held-out iteration count must match the frozen development protocol.")
    elif advisor_lock.exists():
        raise RuntimeError("Development grid cannot be relaunched after the Advisor is frozen.")

    protocol = {
        "protocol": "track1_synthetic_v4",
        "run_id": run_root.name,
        "input_manifest_sha256": manifest_hash,
        "split": args.split,
        "iterations_per_strategy": args.iterations,
        "strategies": STRATEGIES,
        "executor_memory": "1500m",
        "executor_cores": 2,
        "spark_cores_max": 4,
        "driver_memory": "1500m",
        "shuffle_partitions": 200,
        "spark_version_expected": "3.5.9",
        "started_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    if protocol_path.exists():
        prior = json.loads(protocol_path.read_text(encoding="utf-8"))
        for key in ("input_manifest_sha256", "strategies", "executor_memory", "executor_cores",
                    "spark_cores_max", "driver_memory", "shuffle_partitions"):
            if prior.get(key) != protocol.get(key):
                raise RuntimeError(f"Frozen protocol mismatch in {key}")
        if args.split == "development" and prior.get("development_complete"):
            raise RuntimeError("Development grid is already marked complete; refusing to rerun.")
        protocol = prior
        if args.split == "held_out" and not protocol.get("held_out_started"):
            protocol["held_out_started"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            protocol["held_out_strategies"] = strategies
            protocol_path.write_text(json.dumps(protocol, indent=2), encoding="utf-8")
    else:
        if args.split != "development":
            raise RuntimeError("The development phase must freeze the protocol first.")
        protocol["frozen_before_results"] = True
        protocol_path.write_text(json.dumps(protocol, indent=2), encoding="utf-8")

    selected = [cell for cell in manifest["cells"] if cell["split"] == args.split]
    if args.cell_limit is not None:
        selected = selected[: args.cell_limit]
    grid_root = run_root / "grid" / args.split
    grid_root.mkdir(parents=True, exist_ok=True)
    telemetry_root = run_root / "telemetry" / args.split
    telemetry_root.mkdir(parents=True, exist_ok=True)
    container_manifest = f"/opt/spark/data/benchmarks/phase_c/{run_root.name}/inputs/synthetic_v4_manifest.json"
    statuses = []

    for cell in selected:
        cell_output = grid_root / cell["cell_id"]
        prior_failed_log = None
        prior_failed_artifacts = []
        if cell_output.exists() and any(cell_output.iterdir()):
            records_file = cell_output / "run_records.jsonl"
            measured_successes = 0
            if records_file.is_file():
                for line in records_file.read_text(encoding="utf-8").splitlines():
                    record = json.loads(line)
                    if (
                        record.get("run_type") == "MEASURED"
                        and record.get("run_status") == "OK"
                        and record.get("validation_status") == "PASS"
                        and record.get("collector_status") == "OK"
                    ):
                        measured_successes += 1
            status_path = grid_root / "grid_status.json"
            previous = json.loads(status_path.read_text(encoding="utf-8")) if status_path.is_file() else []
            cell_exit_code = next(
                (row["exit_code"] for row in previous if row["cell_id"] == cell["cell_id"]),
                None,
            )
            if (
                measured_successes == len(strategies) * args.iterations
                and cell_exit_code == 0
            ):
                print(json.dumps({"cell_id": cell["cell_id"], "status": "already-complete"}), flush=True)
                continue
            contents = list(cell_output.iterdir())
            if (
                cell_exit_code not in (None, 0)
                and {item.name for item in contents}.issubset(
                    {"spark_submit.log", "input_profile.json"}
                )
                and "spark_submit.log" in {item.name for item in contents}
            ):
                attempt_number = 1 + len(
                    list(grid_root.glob(f"{cell['cell_id']}.attempt_*"))
                )
                archive_dir = grid_root / f"{cell['cell_id']}.attempt_{attempt_number:02d}"
                archive_dir.mkdir()
                for artifact in contents:
                    destination = archive_dir / artifact.name
                    artifact.rename(destination)
                    prior_failed_artifacts.append(str(destination))
                prior_failed_log = next(
                    item for item in prior_failed_artifacts if item.endswith("spark_submit.log")
                )
            else:
                raise FileExistsError(
                    f"Cell has incomplete artifacts; refusing to overwrite: {cell_output}"
                )
        cell_output.mkdir(parents=True, exist_ok=True)
        container_output = (
            f"/opt/spark/data/benchmarks/phase_c/{run_root.name}/grid/{args.split}/{cell['cell_id']}"
        )
        command = [
            args.podman,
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
            cell["cell_id"],
            "--output",
            container_output,
            "--iterations",
            str(args.iterations),
            "--strategies",
            *strategies,
        ]
        log_path = cell_output / "spark_submit.log"
        telemetry_path = telemetry_root / f"{cell['cell_id']}.csv"
        sampler_log_path = telemetry_root / f"{cell['cell_id']}.sampler.log"
        stop_path = telemetry_root / f"{cell['cell_id']}.stop"
        if telemetry_path.exists() or stop_path.exists():
            raise FileExistsError(f"Refusing to overwrite telemetry artifacts for {cell['cell_id']}")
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
        sampler_deadline = time.monotonic() + 25
        while time.monotonic() < sampler_deadline:
            if sampler.poll() is not None:
                sampler_log.close()
                raise RuntimeError(f"Host/cgroup sampler exited early for {cell['cell_id']}")
            if telemetry_path.is_file() and len(telemetry_path.read_text(encoding="utf-8").splitlines()) > 1:
                break
            time.sleep(0.25)
        if not telemetry_path.is_file() or len(telemetry_path.read_text(encoding="utf-8").splitlines()) < 2:
            stop_path.touch()
            sampler.wait(timeout=20)
            sampler_log.close()
            raise RuntimeError(f"Host/cgroup sampler did not produce a sample for {cell['cell_id']}")
        with telemetry_path.open(newline="", encoding="utf-8") as telemetry_stream:
            first_sample = next(csv.DictReader(telemetry_stream))
        if not first_sample.get("spark-worker-1_memory_current") or not first_sample.get(
            "spark-worker-2_memory_current"
        ):
            stop_path.touch()
            sampler.wait(timeout=20)
            sampler_log.close()
            raise RuntimeError(
                f"Worker cgroup memory counters are missing for {cell['cell_id']}; benchmark not started."
            )
        started = time.monotonic()
        try:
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
        status = {
            "cell_id": cell["cell_id"],
            "split": args.split,
            "exit_code": completed.returncode,
            "elapsed_seconds": round(time.monotonic() - started, 2),
            "log": str(log_path),
            "cgroup_samples": str(telemetry_path),
            "sampler_log": str(sampler_log_path),
            "prior_failed_log": prior_failed_log,
            "prior_failed_artifacts": prior_failed_artifacts,
        }
        statuses.append(status)
        status_path = grid_root / "grid_status.json"
        previous = json.loads(status_path.read_text(encoding="utf-8")) if status_path.is_file() else []
        statuses_by_cell = {row["cell_id"]: row for row in previous}
        statuses_by_cell[cell["cell_id"]] = status
        status_path.write_text(
            json.dumps(list(statuses_by_cell.values()), indent=2), encoding="utf-8"
        )
        print(json.dumps(status), flush=True)
        if completed.returncode != 0:
            raise SystemExit(
                f"Cell {cell['cell_id']} failed; retained logs and partial outputs at {cell_output}"
            )

    completed_cells = {
        row["cell_id"]
        for row in json.loads((grid_root / "grid_status.json").read_text(encoding="utf-8"))
        if row.get("exit_code") == 0
    } if (grid_root / "grid_status.json").is_file() else set()
    if args.split == "development" and len(selected) == 12 and len(completed_cells) == 12:
        protocol["development_complete"] = True
        protocol["development_cells_completed"] = sorted(completed_cells)
        protocol["development_completed_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        protocol_path.write_text(json.dumps(protocol, indent=2), encoding="utf-8")
    if args.split == "held_out" and len(selected) == 6 and len(completed_cells) == 6:
        protocol["held_out_complete"] = True
        protocol["held_out_cells_completed"] = sorted(completed_cells)
        protocol["held_out_completed_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        protocol_path.write_text(json.dumps(protocol, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
