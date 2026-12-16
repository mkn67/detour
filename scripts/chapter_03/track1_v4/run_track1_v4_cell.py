#!/usr/bin/env python3
"""Run one frozen Track 1 v4 synthetic cell on the Spark Standalone cluster."""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd
from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from scripts.chapter_03.benchmark_engine import (
    SparkMetricsCollector,
    create_benchmark_spark_session,
    join_aqe_coalesce,
    join_aqe_skew,
    join_baseline_smj,
    join_broadcast_reference,
    join_partial_broadcast_direct,
    join_salting,
    verify_distributed_executors,
)
from scripts.chapter_03.track1_v4.track1_parquet_profiler import profile_inputs


ALL_STRATEGIES = (
    "SMJ",
    "AQE-Coalesce",
    "AQE-Skew",
    "Forced-Broadcast",
    "Salting-S8",
    "Partial-Broadcast-Direct",
    "Auto-Advisor",
)


def joined_result(
    strategy: str,
    spark: SparkSession,
    trips: DataFrame,
    dimension: DataFrame,
    hotspots: list[int],
) -> DataFrame:
    if strategy == "SMJ":
        return join_baseline_smj(spark, trips, dimension)
    if strategy == "AQE-Coalesce":
        return join_aqe_coalesce(spark, trips, dimension)
    if strategy == "AQE-Skew":
        return join_aqe_skew(spark, trips, dimension)
    if strategy == "Forced-Broadcast":
        return join_broadcast_reference(spark, trips, dimension)
    if strategy == "Salting-S8":
        return join_salting(spark, trips, dimension, hotspots, num_salts=8)
    if strategy == "Partial-Broadcast-Direct":
        return join_partial_broadcast_direct(spark, trips, dimension, hotspots)
    raise ValueError(f"Unknown strategy: {strategy}")


def aggregate_join(joined: DataFrame) -> DataFrame:
    return joined.groupBy("PU_Borough", "DO_Borough").agg(
        F.count("*").alias("trip_count"),
        F.sum(F.length("dim_payload")).alias("payload_bytes"),
        F.round(F.sum("trip_miles"), 2).alias("total_miles"),
        F.round(F.sum("base_passenger_fare"), 2).alias("total_fare"),
    )


def duckdb_expected(fact_path: Path, dimension_path: Path) -> pd.DataFrame:
    fact = fact_path.as_posix().replace("'", "''")
    dimension = dimension_path.as_posix().replace("'", "''")
    return duckdb.query(
        f"""
        SELECT d.PU_Borough, d.DO_Borough,
               COUNT(*) AS trip_count,
               SUM(octet_length(d.dim_payload)) AS payload_bytes,
               ROUND(SUM(t.trip_miles), 2) AS total_miles,
               ROUND(SUM(t.base_passenger_fare), 2) AS total_fare
        FROM read_parquet('{fact}') AS t
        INNER JOIN read_parquet('{dimension}') AS d
          ON t.PULocationID = d.PULocationID
         AND t.DOLocationID = d.DOLocationID
        GROUP BY d.PU_Borough, d.DO_Borough
        ORDER BY d.PU_Borough, d.DO_Borough
        """
    ).df()


def rows_match(actual: list[Any], expected: pd.DataFrame) -> bool:
    actual_by_key = {
        (row["PU_Borough"], row["DO_Borough"]): row.asDict()
        for row in actual
    }
    if len(actual_by_key) != len(expected):
        return False
    for row in expected.to_dict(orient="records"):
        key = (row["PU_Borough"], row["DO_Borough"])
        got = actual_by_key.get(key)
        if got is None:
            return False
        if int(got["trip_count"]) != int(row["trip_count"]):
            return False
        if int(got["payload_bytes"]) != int(row["payload_bytes"]):
            return False
        if abs(float(got["total_miles"]) - float(row["total_miles"])) > 0.05:
            return False
        if abs(float(got["total_fare"]) - float(row["total_fare"])) > 0.05:
            return False
    return True


def fetch_json(url: str) -> Any:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(url, timeout=8) as response:
        return json.loads(response.read().decode("utf-8"))


def fetch_sql_execution_entries(ui_url: str, app_id: str) -> list[dict[str, Any]]:
    return fetch_json(
        f"{ui_url}/api/v1/applications/{app_id}/sql?offset=0&length=1000"
    )


def sql_execution_ids(ui_url: str, app_id: str) -> set[str]:
    try:
        entries = fetch_sql_execution_entries(ui_url, app_id)
    except Exception:
        return set()
    return {str(entry.get("id")) for entry in entries if entry.get("id") is not None}


def broadcast_sql_metrics(
    ui_url: str,
    app_id: str,
    known_execution_ids: set[str],
) -> tuple[int | None, list[dict[str, Any]], str]:
    last_error = "no BroadcastExchange metric in Spark SQL REST response"
    for attempt in range(5):
        try:
            entries = fetch_sql_execution_entries(ui_url, app_id)
            new_ids = [
                str(entry["id"])
                for entry in entries
                if entry.get("id") is not None
                and str(entry["id"]) not in known_execution_ids
            ]
            detail_rows = [
                fetch_json(f"{ui_url}/api/v1/applications/{app_id}/sql/{execution_id}")
                for execution_id in new_ids
            ]
        except Exception as exc:
            last_error = f"{type(exc).__name__}:{exc}"
            if attempt < 4:
                time.sleep(0.25)
                continue
            return None, [], f"NA:{last_error}"

        metrics: list[dict[str, Any]] = []
        for detail in detail_rows:
            for node in detail.get("nodes", []):
                if "BroadcastExchange" not in str(node.get("nodeName", "")):
                    continue
                node_metrics = {
                    str(metric.get("name", "")).lower(): metric.get("value")
                    for metric in node.get("metrics", [])
                }
                metrics.append(
                    {
                        "execution_id": detail.get("id"),
                        "node_name": node.get("nodeName"),
                        "data_size": node_metrics.get("data size"),
                        "output_rows": node_metrics.get("number of output rows"),
                        "time_to_build": node_metrics.get("time to build"),
                        "time_to_collect": node_metrics.get("time to collect"),
                        "time_to_broadcast": node_metrics.get("time to broadcast"),
                    }
                )
        sizes: list[int] = []
        for metric in metrics:
            parsed = parse_byte_metric(metric["data_size"])
            if parsed is not None:
                metric["data_size_bytes"] = parsed
                sizes.append(parsed)
        if sizes:
            return max(sizes), metrics, "OK"
        if metrics:
            last_error = "BroadcastExchange present but data size value missing"
        if attempt < 4:
            time.sleep(0.25)
    return None, metrics, f"NA:{last_error}"


def parse_byte_metric(value: Any) -> int | None:
    if value in (None, "", "Unknown"):
        return None
    match = re.fullmatch(
        r"\s*([\d,]+(?:\.\d+)?)\s*(B|bytes?|KiB|MiB|GiB|TiB)\s*",
        str(value),
        re.IGNORECASE,
    )
    if not match:
        try:
            return int(str(value).replace(",", ""))
        except ValueError:
            return None
    number = float(match.group(1).replace(",", ""))
    unit = match.group(2).lower()
    multiplier = {
        "b": 1,
        "byte": 1,
        "bytes": 1,
        "kib": 1024,
        "mib": 1024**2,
        "gib": 1024**3,
        "tib": 1024**4,
    }[unit]
    return round(number * multiplier)


def plan_flags(plan: str) -> dict[str, Any]:
    skew = bool(
        re.search(r"SortMergeJoin[^\n]*isSkew\s*=\s*true", plan, re.IGNORECASE)
        or re.search(r"SortMergeJoin\s*\(\s*skew\s*=\s*true\s*\)", plan, re.IGNORECASE)
    )
    return {
        "is_final_aqe_plan": bool(re.search(r"isFinalPlan\s*=\s*true", plan, re.IGNORECASE)),
        "sort_merge_join_present": "SortMergeJoin" in plan,
        "broadcast_hash_join_present": "BroadcastHashJoin" in plan,
        "aqe_coalesced": bool(re.search(r"AQEShuffleRead\s+coalesced", plan, re.IGNORECASE)),
        "has_skew_split": skew,
        "skew_marker_present": bool(
            re.search(
                r"AQEShuffleRead[^\n]*\bskewed\b|PartialReducerPartitionSpec",
                plan,
                re.IGNORECASE,
            )
        ),
    }


def advisor_decision(profile: dict[str, Any], frozen: dict[str, Any]) -> tuple[str, str]:
    safe_limit = int(frozen["safe_broadcast_limit_bytes"])
    full_model = frozen["full_dimension_model"]
    hot_model = frozen["hot_dimension_model"]
    dimension_jvm = (
        float(full_model["slope"]) * profile["dimension_parquet_bytes"]
        + float(full_model["intercept"])
    )
    hot_dimension_jvm = (
        float(hot_model["slope"])
        * profile["estimated_hot_dimension_parquet_bytes"]
        + float(hot_model["intercept"])
    )
    share = profile["hot_key_row_share"]
    if dimension_jvm <= safe_limit:
        return "Forced-Broadcast", "estimated full dimension is within measured safe JVM limit"
    if (
        profile["sampled_hotspot_pickup_ids"]
        and hot_dimension_jvm <= safe_limit
        and share is not None
        and float(share) >= float(frozen["theta_hot"])
    ):
        return "Partial-Broadcast-Direct", "sampled hot share and hot dimension estimate pass limits"
    return "AQE-Skew", "full broadcast or sampled partial-broadcast gate did not pass"


def write_jsonl(path: Path, record: dict[str, Any]) -> None:
    with path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(record, default=str) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--cell-id", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--iterations", type=int, default=3)
    parser.add_argument("--strategies", nargs="+", choices=ALL_STRATEGIES, default=list(ALL_STRATEGIES))
    args = parser.parse_args()
    if args.iterations < 1:
        parser.error("--iterations must be positive")
    existing_artifacts = (
        [path.name for path in args.output.iterdir() if path.name != "spark_submit.log"]
        if args.output.exists()
        else []
    )
    if existing_artifacts:
        raise FileExistsError(f"Refusing to overwrite non-empty output: {args.output}")
    args.output.mkdir(parents=True, exist_ok=True)

    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    cells = {cell["cell_id"]: cell for cell in manifest["cells"]}
    if args.cell_id not in cells:
        parser.error(f"Cell not found in manifest: {args.cell_id}")
    cell = cells[args.cell_id]
    strategies = tuple(args.strategies)
    root = args.manifest.resolve().parent
    fact_path = root / cell["fact_path"]
    dimension_path = root / cell["dimension_path"]
    hotspots = [int(value) for value in cell["hotspot_pickup_ids"]]
    profile = profile_inputs(fact_path, dimension_path)
    profile_path = args.output / "input_profile.json"
    profile_path.write_text(json.dumps(profile, indent=2), encoding="utf-8")
    expected = duckdb_expected(fact_path, dimension_path)
    frozen_advisor = None
    if "Auto-Advisor" in strategies:
        lock_path = root.parent / "advisor_frozen.json"
        if not lock_path.is_file():
            raise RuntimeError("Auto-Advisor cannot run until the development-frozen rule exists.")
        frozen_advisor = json.loads(lock_path.read_text(encoding="utf-8"))
        if frozen_advisor.get("frozen") is not True:
            raise RuntimeError("Advisor lock is not marked frozen.")
        if cell["split"] != "held_out":
            raise RuntimeError("Auto-Advisor is reserved for held-out cells.")
        manifest_hash = hashlib.sha256(args.manifest.read_bytes()).hexdigest()
        if frozen_advisor.get("input_manifest_sha256") != manifest_hash:
            raise RuntimeError("Advisor lock belongs to a different input manifest.")

    spark = create_benchmark_spark_session(
        app_name=f"Track1-v4-{args.cell_id}",
        master_url="spark://spark-master:7077",
        shuffle_partitions=200,
        enable_aqe=False,
        extra_configs={
            "spark.executor.cores": "2",
            "spark.cores.max": "4",
            "spark.sql.autoBroadcastJoinThreshold": "-1",
        },
        require_standalone=True,
    )
    collector = SparkMetricsCollector(spark)
    worker_evidence = verify_distributed_executors(spark, require_two_workers=True)
    trips = spark.read.parquet(str(fact_path))
    dimension = spark.read.parquet(str(dimension_path))
    input_rows = {"fact": trips.count(), "dimension": dimension.count()}
    if input_rows["fact"] != cell["fact_rows"]:
        raise ValueError(f"Fact row mismatch: expected {cell['fact_rows']}, got {input_rows['fact']}")
    duplicate_groups = (
        dimension.groupBy("PULocationID", "DOLocationID")
        .count()
        .filter(
            F.col("PULocationID").isNull()
            | F.col("DOLocationID").isNull()
            | (F.col("count") > 1)
        )
        .count()
    )
    if duplicate_groups:
        raise ValueError(f"Dimension has {duplicate_groups} null or duplicate key groups")

    randomizer = random.Random(manifest["seed"] + sum(map(ord, args.cell_id)))
    plans_dir = args.output / "plans"
    plans_dir.mkdir()
    records_path = args.output / "run_records.jsonl"
    config = {
        "spark_version": spark.version,
        "master": spark.sparkContext.master,
        "executor_memory": "1500m",
        "executor_cores": 2,
        "spark.cores.max": 4,
        "shuffle_partitions": 200,
        "iterations": args.iterations,
        "worker_evidence": worker_evidence,
    }
    (args.output / "cell_context.json").write_text(
        json.dumps(
            {
                "run_id": manifest.get("run_id", args.output.resolve().parents[2].name),
                "cell": cell,
                "application_id": spark.sparkContext.applicationId,
                "configuration": config,
                "input_rows": input_rows,
                "duplicate_key_groups": duplicate_groups,
                "input_profile": profile,
                "fact_sha256": next(
                    item["sha256"]
                    for item in manifest["facts"].values()
                    if item["path"] == cell["fact_path"]
                ),
                "dimension_sha256": next(
                    item["sha256"]
                    for item in manifest["dimensions"].values()
                    if item["path"] == cell["dimension_path"]
                ),
                "started_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    warmup_order = list(strategies)
    randomizer.shuffle(warmup_order)
    for strategy in warmup_order:
        group_id = f"{args.cell_id}_warmup_{strategy}"
        collector.start_run(group_id, f"{args.cell_id} warm-up {strategy}")
        warmup_started = time.perf_counter()
        chosen_strategy = strategy
        chosen_hotspots = hotspots
        if strategy == "Auto-Advisor":
            if frozen_advisor is None:
                raise RuntimeError("Frozen advisor model is unavailable.")
            chosen_strategy, _ = advisor_decision(profile, frozen_advisor)
            if chosen_strategy == "Partial-Broadcast-Direct":
                chosen_hotspots = profile["sampled_hotspot_pickup_ids"]
        joined = joined_result(chosen_strategy, spark, trips, dimension, chosen_hotspots)
        rows = aggregate_join(joined).collect()
        warmup_metric = collector.end_run(group_id)
        warmup_record = {
            "cell_id": args.cell_id,
            "split": cell["split"],
            "iteration": 0,
            "run_type": "WARMUP",
            "strategy": strategy,
            "chosen_strategy": chosen_strategy,
            "application_id": spark.sparkContext.applicationId,
            "run_status": "OK",
            "validation_status": "PASS" if rows_match(rows, expected) else "FAIL",
            "wall_clock_seconds": round(time.perf_counter() - warmup_started, 4),
            "profile_wall_seconds": profile["profile_wall_seconds"] if strategy == "Auto-Advisor" else 0,
            "end_to_end_wall_seconds": round(
                time.perf_counter() - warmup_started
                + (profile["profile_wall_seconds"] if strategy == "Auto-Advisor" else 0),
                4,
            ),
            "collector_status": warmup_metric.get("collector_status"),
            "broadcast_data_size_bytes": None,
            "broadcast_metrics_status": "NA:warm-up",
            "executor_memory": config["executor_memory"],
            "executor_cores": config["executor_cores"],
            "worker_evidence": worker_evidence,
        }
        write_jsonl(records_path, warmup_record)
        print(json.dumps(warmup_record, default=str), flush=True)
        if warmup_record["validation_status"] != "PASS":
            raise RuntimeError(f"Correctness validation failed for warm-up {group_id}")
        if warmup_record["collector_status"] != "OK":
            raise RuntimeError(f"Spark REST collector did not return OK for warm-up {group_id}")

    for iteration in range(1, args.iterations + 1):
        order = list(strategies)
        randomizer.shuffle(order)
        for strategy in order:
            group_id = f"{args.cell_id}_iter{iteration}_{strategy}"
            before_sql_ids = sql_execution_ids(collector.ui_url, collector.app_id)
            collector.start_run(group_id, f"{args.cell_id} iteration {iteration} {strategy}")
            run_started = time.perf_counter()
            try:
                chosen_strategy = strategy
                chosen_hotspots = hotspots
                decision_reason = None
                if strategy == "Auto-Advisor":
                    if frozen_advisor is None:
                        raise RuntimeError("Frozen advisor model is unavailable.")
                    chosen_strategy, decision_reason = advisor_decision(profile, frozen_advisor)
                    if chosen_strategy == "Partial-Broadcast-Direct":
                        chosen_hotspots = profile["sampled_hotspot_pickup_ids"]
                joined = joined_result(chosen_strategy, spark, trips, dimension, chosen_hotspots)
                result = aggregate_join(joined)
                sql_execution_id = str(result._jdf.queryExecution().id())
                rows = result.collect()
                join_wall_time = time.perf_counter() - run_started
                profile_wall_time = profile["profile_wall_seconds"] if strategy == "Auto-Advisor" else 0
                wall_time = join_wall_time + profile_wall_time
                metric = collector.end_run(group_id)
                plan = result._jdf.queryExecution().executedPlan().toString()
                plan_path = plans_dir / f"iter{iteration}_{strategy}.txt"
                plan_path.write_text(plan, encoding="utf-8")
                broadcast_size, broadcast_metrics, broadcast_status = broadcast_sql_metrics(
                    collector.ui_url, collector.app_id, before_sql_ids
                )
                record = {
                    "cell_id": args.cell_id,
                    "split": cell["split"],
                    "iteration": iteration,
                    "run_type": "MEASURED",
                    "strategy": strategy,
                    "chosen_strategy": chosen_strategy,
                    "advisor_decision_reason": decision_reason,
                    "application_id": spark.sparkContext.applicationId,
                    "run_status": "OK",
                    "validation_status": "PASS" if rows_match(rows, expected) else "FAIL",
                    "wall_clock_seconds": round(wall_time, 4),
                    "join_wall_seconds": round(join_wall_time, 4),
                    "profile_wall_seconds": profile_wall_time,
                    "end_to_end_wall_seconds": round(wall_time, 4),
                    "profile": profile if strategy == "Auto-Advisor" else None,
                    "collector_status": metric.get("collector_status"),
                    "task_skew_ratio": metric.get("task_skew_ratio_max"),
                    "partition_skew_ratio": metric.get("partition_skew_ratio_max"),
                    "shuffle_read_bytes": metric.get("shuffle_read_bytes"),
                    "shuffle_write_bytes": metric.get("shuffle_write_bytes"),
                    "memory_bytes_spilled": metric.get("memory_bytes_spilled"),
                    "disk_bytes_spilled": metric.get("disk_bytes_spilled"),
                    "total_tasks": metric.get("total_tasks"),
                    "task_records": metric.get("stages_detail"),
                    "final_plan_path": str(plan_path),
                    "final_plan_saved": plan_path.is_file(),
                    **plan_flags(plan),
                    "broadcast_data_size_bytes": broadcast_size,
                    "spark_sql_execution_id": sql_execution_id,
                    "broadcast_metrics_status": broadcast_status,
                    "broadcast_exchange_metrics": broadcast_metrics,
                    "executor_memory": config["executor_memory"],
                    "executor_cores": config["executor_cores"],
                    "worker_evidence": worker_evidence,
                }
            except Exception as exc:
                record = {
                    "cell_id": args.cell_id,
                    "split": cell["split"],
                    "iteration": iteration,
                    "strategy": strategy,
                    "application_id": spark.sparkContext.applicationId,
                    "run_status": "FAILED",
                    "validation_status": "NA",
                    "wall_clock_seconds": round(time.perf_counter() - run_started, 4),
                    "collector_status": "NA",
                    "failure_type": type(exc).__name__,
                    "failure_message": str(exc),
                    "broadcast_data_size_bytes": None,
                    "broadcast_metrics_status": "NA:run failed",
                    "final_plan_path": None,
                    "has_skew_split": None,
                    "executor_memory": config["executor_memory"],
                    "executor_cores": config["executor_cores"],
                    "worker_evidence": worker_evidence,
                }
                write_jsonl(records_path, record)
                raise
            write_jsonl(records_path, record)
            print(json.dumps(record, default=str), flush=True)
            if record["validation_status"] != "PASS":
                raise RuntimeError(f"Correctness validation failed for {group_id}")
            if record["collector_status"] != "OK":
                raise RuntimeError(f"Spark REST collector did not return OK for {group_id}")

    spark.stop()


if __name__ == "__main__":
    main()
