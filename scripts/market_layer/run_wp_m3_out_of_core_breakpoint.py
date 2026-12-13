#!/usr/bin/env python3
"""Run the corrected WP-M3 out-of-core breakpoint on 1.61/4-5/8-10 GiB inputs."""
from __future__ import annotations

import argparse
import json
import os
import resource
import shutil
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any

import duckdb
import pyarrow as pa
import pyarrow.dataset as ds
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
GIB = 1024 ** 3
DEFAULT_SOURCE = ROOT / "data/benchmarks/scaling/s3_jan_may/silver"
DEFAULT_OUTPUT = ROOT / "data/benchmarks/phase_c/wp_m3_out_of_core"
REPETITIONS = (1, 3, 6)
MEMORY_LIMITS = ("2GiB", "4GiB")
MAX_RUNTIME_SECONDS = 15 * 60
MIN_FREE_GIB = 15.0


def _quoted(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def _directory_size(path: Path) -> int:
    if not path.exists():
        return 0
    total = 0
    for file in path.rglob("*"):
        try:
            if file.is_file():
                total += file.stat().st_size
        except FileNotFoundError:
            # DuckDB deletes spill files concurrently as stages finish.
            continue
    return total


def sample_peak_directory_bytes(
    path: Path,
    stop_event: threading.Event,
    holder: dict[str, int],
    interval_seconds: float = 0.05,
) -> None:
    """Poll temp directory size during query execution to capture true in-flight spill."""
    peak = holder.get("peak_bytes", 0)
    while not stop_event.is_set():
        size = _directory_size(path)
        if size > peak:
            peak = size
        stop_event.wait(interval_seconds)
    final_size = _directory_size(path)
    if final_size > peak:
        peak = final_size
    holder["peak_bytes"] = peak


def extract_spark_event_spill(event_log: Path) -> dict[str, Any]:
    """Extract real Spark memory/disk spill, shuffle bytes, and app timing from event log."""
    if not event_log.is_file():
        raise FileNotFoundError(f"Spark event log not found: {event_log}")
    t_start = None
    t_end = None
    app_id = None
    app_name = None
    tasks = 0
    mem_spill = 0
    disk_spill = 0
    shuffle_write = 0
    shuffle_read = 0
    exec_cpu_ns = 0
    exec_run_ms = 0
    with event_log.open(encoding="utf-8", errors="ignore") as stream:
        for line in stream:
            if not line.strip():
                continue
            ev = json.loads(line)
            kind = ev.get("Event")
            if kind == "SparkListenerApplicationStart":
                t_start = ev.get("Timestamp")
                app_id = ev.get("App ID")
                app_name = ev.get("App Name")
            elif kind == "SparkListenerApplicationEnd":
                t_end = ev.get("Timestamp")
            elif kind == "SparkListenerTaskEnd":
                tasks += 1
                tm = ev.get("Task Metrics") or {}
                mem_spill += int(tm.get("Memory Bytes Spilled", 0))
                disk_spill += int(tm.get("Disk Bytes Spilled", 0))
                shuffle_write += int((tm.get("Shuffle Write Metrics") or {}).get("Shuffle Bytes Written", 0))
                sr = tm.get("Shuffle Read Metrics") or {}
                shuffle_read += int(sr.get("Remote Bytes Read", 0)) + int(sr.get("Local Bytes Read", 0))
                exec_cpu_ns += int(tm.get("Executor CPU Time", 0))
                exec_run_ms += int(tm.get("Executor Run Time", 0))
    return {
        "application_id": app_id or event_log.name,
        "app_name": app_name,
        "event_log": str(event_log.relative_to(ROOT)) if event_log.is_relative_to(ROOT) else str(event_log),
        "task_count": tasks,
        "memory_bytes_spilled": mem_spill,
        "memory_spilled_mib": mem_spill / (1024 ** 2),
        "disk_bytes_spilled": disk_spill,
        "disk_spilled_mib": disk_spill / (1024 ** 2),
        "shuffle_write_bytes": shuffle_write,
        "shuffle_read_bytes": shuffle_read,
        "executor_cpu_seconds": exec_cpu_ns / 1e9,
        "executor_run_seconds": exec_run_ms / 1000.0,
        "spark_app_seconds": (float(t_end - t_start) / 1000.0) if (t_start is not None and t_end is not None) else None,
    }


def _peak_rss_mib() -> float:
    return float(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss) / 1024.0


def _timeout(seconds: int) -> Any:
    class _Timeout:
        def __enter__(self) -> None:
            signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError()))
            signal.setitimer(signal.ITIMER_REAL, seconds)

        def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> bool:
            signal.setitimer(signal.ITIMER_REAL, 0)
            return False

    return _Timeout()


def generate_dataset(source: Path, output: Path, repetitions: int) -> dict[str, Any]:
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists():
        raise FileExistsError(output)
    start = time.perf_counter()
    dataset = ds.dataset(str(source), format="parquet")
    schema = dataset.schema
    writer = pq.ParquetWriter(
        str(output),
        schema,
        compression="snappy",
        use_dictionary=True,
    )
    try:
        with _timeout(MAX_RUNTIME_SECONDS):
            for _ in range(repetitions):
                for batch in dataset.scanner(batch_size=100_000).to_batches():
                    writer.write_table(
                        pa.Table.from_batches([batch]),
                        row_group_size=100_000,
                    )
    finally:
        writer.close()
    elapsed = time.perf_counter() - start
    return {
        "status": "OK",
        "repetitions": repetitions,
        "source": str(source),
        "output": str(output),
        "output_bytes": output.stat().st_size,
        "output_gib": output.stat().st_size / GIB,
        "generation_seconds": elapsed,
    }


def duckdb_benchmark(
    dataset: Path,
    memory_limit: str,
    temp_dir: Path,
    output: Path,
) -> dict[str, Any]:
    shutil.rmtree(temp_dir, ignore_errors=True)
    temp_dir.mkdir(parents=True, exist_ok=True)
    temp_before = _directory_size(temp_dir)
    peak_holder = {"peak_bytes": temp_before}
    stop_event = threading.Event()
    sampler = threading.Thread(
        target=sample_peak_directory_bytes,
        args=(temp_dir, stop_event, peak_holder),
        daemon=True,
    )
    start = time.perf_counter()
    db = duckdb.connect()
    db.execute(f"SET memory_limit='{memory_limit}'")
    db.execute(f"SET temp_directory={_quoted(str(temp_dir))}")
    db.execute("SET threads=4")
    db.execute("SET preserve_insertion_order=false")
    query = (
        "SELECT count(*) FROM ("
        "SELECT pickup_datetime,PULocationID,DOLocationID,"
        "count(*) cnt,sum(trip_miles) tot_miles "
        f"FROM read_parquet({_quoted(str(dataset))}) "
        "GROUP BY pickup_datetime,PULocationID,DOLocationID)"
    )
    sampler.start()
    try:
        with _timeout(MAX_RUNTIME_SECONDS):
            result = db.execute(query).fetchone()
    finally:
        stop_event.set()
        sampler.join(timeout=5.0)
        db.close()
    elapsed = time.perf_counter() - start
    temp_after = _directory_size(temp_dir)
    peak_temp_bytes = int(peak_holder["peak_bytes"])
    row = {
        "status": "OK",
        "engine": "duckdb",
        "dataset": str(dataset),
        "dataset_bytes": dataset.stat().st_size,
        "memory_limit": memory_limit,
        "temp_directory": str(temp_dir),
        "wall_seconds": elapsed,
        "peak_rss_mib": _peak_rss_mib(),
        "temp_bytes_before": temp_before,
        "temp_bytes_after": temp_after,
        "peak_temp_bytes": peak_temp_bytes,
        "peak_temp_mib": peak_temp_bytes / (1024 ** 2),
        "spill_bytes_delta": max(0, temp_after - temp_before),
        "group_count": int(result[0]) if result else None,
    }
    output.write_text(json.dumps(row, indent=2) + "\n")
    return row


def run_duckdb_isolated(
    dataset: Path,
    memory_limit: str,
    temp_dir: Path,
    output: Path,
) -> dict[str, Any]:
    """Run one DuckDB benchmark in a fresh child process so ru_maxrss is isolated."""
    cmd = [
        sys.executable,
        str(Path(__file__).resolve()),
        "--single-duckdb",
        "--dataset",
        str(dataset),
        "--memory-limit",
        memory_limit,
        "--temp-dir",
        str(temp_dir),
        "--output-json",
        str(output),
    ]
    subprocess.run(cmd, cwd=ROOT, check=True)
    return json.loads(output.read_text())


def spark_benchmark(dataset: Path, output: Path) -> dict[str, Any]:
    from scripts.chapter_03.benchmark_engine import create_benchmark_spark_session

    t_session = time.perf_counter()
    spark = create_benchmark_spark_session(
        "WP_M3_OutOfCore",
        os.environ.get("SPARK_MASTER_URL", "spark://127.0.0.1:7077"),
        200,
        False,
        extra_configs={
            "spark.local.dir": "/var/tmp/detour-m3/spark-local",
            "spark.executor.memory": "1500m",
            "spark.executor.cores": "2",
            "spark.cores.max": "4",
        },
        require_standalone=True,
    )
    app_id = spark.sparkContext.applicationId
    session_startup_seconds = time.perf_counter() - t_session
    t_query = time.perf_counter()
    try:
        with _timeout(MAX_RUNTIME_SECONDS):
            result = (
                spark.read.parquet(str(dataset))
                .groupBy("pickup_datetime", "PULocationID", "DOLocationID")
                .agg({"*": "count", "trip_miles": "sum"})
                .count()
            )
    finally:
        query_seconds = time.perf_counter() - t_query
        spark.stop()
    elapsed = time.perf_counter() - t_session
    row: dict[str, Any] = {
        "status": "OK",
        "engine": "spark",
        "dataset": str(dataset),
        "dataset_bytes": dataset.stat().st_size,
        "spark_executor_memory": "1500m",
        "spark_executor_cores": 2,
        "spark_local_dir": "/var/tmp/detour-m3/spark-local",
        "application_id": app_id,
        "wall_seconds": elapsed,
        "session_startup_seconds": session_startup_seconds,
        "query_seconds": query_seconds,
        "driver_peak_rss_mib": _peak_rss_mib(),
        "group_count": int(result),
    }
    event_log = ROOT / "logs/spark-events" / app_id
    if event_log.is_file():
        row.update(extract_spark_event_spill(event_log))
    output.write_text(json.dumps(row, indent=2) + "\n")
    return row


def _free_gib(path: Path) -> float:
    return shutil.disk_usage(path).free / GIB


def attach_spark_logs(output: Path, log_map: dict[str, Path]) -> list[dict[str, Any]]:
    """Enrich saved spark_silver_x*.json artifacts with true Spark Event Log spill metrics."""
    updated = []
    for key, log_path in log_map.items():
        json_path = output / f"spark_{key}.json"
        if not json_path.is_file():
            raise FileNotFoundError(json_path)
        row = json.loads(json_path.read_text())
        if "peak_rss_mib" in row and "driver_peak_rss_mib" not in row:
            row["driver_peak_rss_mib"] = row.pop("peak_rss_mib")
        row["wall_time_note"] = "Includes SparkSession startup; query_only breakdown requires fresh spark_benchmark run"
        row.update(extract_spark_event_spill(log_path))
        json_path.write_text(json.dumps(row, indent=2) + "\n")
        updated.append(row)
    return updated


def run_all(
    source: Path,
    output: Path,
    engine: str,
    *,
    cleanup_generated: bool = False,
) -> dict[str, Any]:
    output.mkdir(parents=True, exist_ok=True)
    free_gib = _free_gib(output)
    if engine in ("all", "duckdb", "spark") and free_gib < MIN_FREE_GIB and not (output / "generated/silver_x6.parquet").exists():
        raise RuntimeError(f"free disk {free_gib:.2f} GiB is below {MIN_FREE_GIB} GiB guard")

    generated = []
    for repetitions in REPETITIONS:
        dataset = output / "generated" / f"silver_x{repetitions}.parquet"
        if dataset.exists():
            generated.append(
                {
                    "status": "EXISTING",
                    "repetitions": repetitions,
                    "source": str(source),
                    "output": str(dataset),
                    "output_bytes": dataset.stat().st_size,
                    "output_gib": dataset.stat().st_size / GIB,
                    "generation_seconds": None,
                }
            )
        elif engine != "rebuild-report":
            generated.append(generate_dataset(source, dataset, repetitions))

    rows = []
    existing_spark = [
        json.loads(path.read_text())
        for path in sorted(output.glob("spark_silver_x*.json"))
    ]
    existing_duckdb = [
        json.loads(path.read_text())
        for path in sorted(output.glob("duckdb_silver_x*_*.json"))
    ]
    for item in generated:
        dataset = Path(item["output"])
        if engine in ("all", "duckdb"):
            for memory_limit in MEMORY_LIMITS:
                temp_dir = output / "duckdb_temp" / memory_limit.replace("GiB", "g")
                result = run_duckdb_isolated(
                    dataset,
                    memory_limit,
                    temp_dir,
                    output / f"duckdb_{dataset.stem}_{memory_limit.replace('GiB', 'g')}.json",
                )
                rows.append(result)
        if engine in ("all", "spark") and dataset.stat().st_size <= 10 * GIB:
            rows.append(
                spark_benchmark(
                    dataset,
                    output / f"spark_{dataset.stem}.json",
                )
            )

    if engine == "duckdb":
        rows.extend(existing_spark)
    elif engine == "spark":
        rows.extend(existing_duckdb)
    elif engine == "rebuild-report":
        rows.extend(existing_spark)
        rows.extend(existing_duckdb)
    elif engine == "all":
        rows.extend(existing_spark)
        rows.extend(existing_duckdb)

    deduplicated = {}
    for row in rows:
        key = (
            row["engine"],
            row["dataset"],
            row.get("memory_limit", ""),
        )
        deduplicated[key] = row

    if not generated:
        prev_report = output / "wp_m3_out_of_core_report.json"
        if prev_report.is_file():
            generated = json.loads(prev_report.read_text()).get("generated", [])

    report = {
        "protocol": "DETOUR-WP-M3-CORRECTED",
        "source": str(source),
        "repetitions": list(REPETITIONS),
        "memory_limits": list(MEMORY_LIMITS),
        "max_runtime_seconds": MAX_RUNTIME_SECONDS,
        "min_free_gib": MIN_FREE_GIB,
        "workload": "GROUP BY pickup_datetime,PULocationID,DOLocationID",
        "dataset_note": "1x/3x/6x row replication of Jan-May Silver expands scan/shuffle bytes while keeping distinct groups fixed at 101,126,268",
        "spark_local_dir": "/var/tmp/detour-m3/spark-local",
        "generated": generated,
        "results": sorted(
            deduplicated.values(),
            key=lambda row: (
                row["engine"],
                row["dataset"].split("/")[-1],
                row.get("memory_limit", ""),
            ),
        ),
    }
    (output / "wp_m3_out_of_core_report.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n"
    )
    if cleanup_generated:
        gen_dir = output / "generated"
        if gen_dir.exists():
            shutil.rmtree(gen_dir)
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--engine", choices=("all", "duckdb", "spark", "rebuild-report"), default="all")
    parser.add_argument("--single-duckdb", action="store_true")
    parser.add_argument("--dataset", type=Path, default=None)
    parser.add_argument("--memory-limit", default="2GiB")
    parser.add_argument("--temp-dir", type=Path, default=None)
    parser.add_argument("--output-json", type=Path, default=None)
    parser.add_argument(
        "--attach-spark-logs",
        nargs="*",
        default=None,
        help="Optional mappings like silver_x1=logs/spark-events/app-...",
    )
    parser.add_argument("--cleanup-generated", action="store_true")
    args = parser.parse_args(argv)
    if args.single_duckdb:
        if not args.dataset or not args.temp_dir or not args.output_json:
            parser.error("--single-duckdb requires --dataset, --temp-dir, --output-json")
        row = duckdb_benchmark(args.dataset.resolve(), args.memory_limit, args.temp_dir.resolve(), args.output_json.resolve())
        print(json.dumps(row, indent=2, sort_keys=True))
        return 0
    if args.attach_spark_logs:
        log_map = {}
        for item in args.attach_spark_logs:
            key, raw_path = item.split("=", 1)
            p = Path(raw_path)
            if not p.is_absolute():
                p = ROOT / p
            log_map[key] = p.resolve()
        attach_spark_logs(args.output.resolve(), log_map)
    report = run_all(
        args.source.resolve(),
        args.output.resolve(),
        args.engine,
        cleanup_generated=args.cleanup_generated,
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
