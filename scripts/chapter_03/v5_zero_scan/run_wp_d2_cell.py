#!/usr/bin/env python3
"""Run one WP-D2 Zero-Scan Metadata Advisor confirmatory cell on Spark Standalone."""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd
from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from scripts.chapter_03.benchmark_engine import (
    create_benchmark_spark_session,
    join_aqe_skew,
    join_baseline_smj,
    join_broadcast_reference,
    verify_distributed_executors,
)
from scripts.chapter_03.v5_zero_scan.zero_scan_metadata_advisor import (
    decide_zero_scan,
    zero_scan_profile,
)


def aggregate_join(joined: DataFrame) -> DataFrame:
    return joined.groupBy("PU_Borough", "DO_Borough").agg(
        F.count("*").alias("trip_count"),
        F.sum(F.length("dim_payload")).alias("payload_bytes"),
        F.round(F.sum("trip_miles"), 2).alias("total_miles"),
        F.round(F.sum("base_passenger_fare"), 2).alias("total_fare"),
    )


def duckdb_expected(fact_path: Path, dimension_path: Path) -> pd.DataFrame:
    fact = fact_path.as_posix().replace("'", "''")
    dim = dimension_path.as_posix().replace("'", "''")
    return duckdb.query(
        f"""
        SELECT d.PU_Borough, d.DO_Borough,
               COUNT(*) AS trip_count,
               SUM(octet_length(d.dim_payload)) AS payload_bytes,
               ROUND(SUM(t.trip_miles), 2) AS total_miles,
               ROUND(SUM(t.base_passenger_fare), 2) AS total_fare
        FROM read_parquet('{fact}') AS t
        INNER JOIN read_parquet('{dim}') AS d
          ON t.PULocationID = d.PULocationID
         AND t.DOLocationID = d.DOLocationID
        GROUP BY d.PU_Borough, d.DO_Borough
        ORDER BY d.PU_Borough, d.DO_Borough
        """
    ).df()


def rows_match(actual: list[Any], expected: pd.DataFrame) -> bool:
    if len(actual) != len(expected):
        return False
    actual_map = {
        (r["PU_Borough"], r["DO_Borough"]): (
            int(r["trip_count"]),
            int(r["payload_bytes"]),
            float(r["total_miles"]),
            float(r["total_fare"]),
        )
        for r in actual
    }
    for _, er in expected.iterrows():
        key = (er["PU_Borough"], er["DO_Borough"])
        if key not in actual_map:
            return False
        tc, pb, tm, tf = actual_map[key]
        if (
            tc != int(er["trip_count"])
            or pb != int(er["payload_bytes"])
            or abs(tm - float(er["total_miles"])) > 0.05
            or abs(tf - float(er["total_fare"])) > 0.05
        ):
            return False
    return True


def run_strategy(
    spark: SparkSession, strategy: str, trips: DataFrame, dim: DataFrame
) -> list[Any]:
    if strategy == "SMJ":
        j = join_baseline_smj(spark, trips, dim)
    elif strategy == "AQE-Skew":
        j = join_aqe_skew(spark, trips, dim)
    elif strategy == "Forced-Broadcast":
        j = join_broadcast_reference(spark, trips, dim)
    else:
        raise ValueError(f"Unsupported strategy: {strategy}")
    return aggregate_join(j).collect()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fact", type=Path, required=True)
    parser.add_argument("--dimension", type=Path, required=True)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--cell-id", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--iterations", type=int, default=3)
    args = parser.parse_args()

    spec = json.loads(args.protocol.read_text(encoding="utf-8"))
    model = spec["dev_calibrated_model"]
    args.output.mkdir(parents=True, exist_ok=True)

    expected_df = duckdb_expected(args.fact, args.dimension)

    spark = create_benchmark_spark_session(
        app_name=f"wp_d2_{args.cell_id}",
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
    try:
        verify_distributed_executors(spark, require_two_workers=True)
        trips = spark.read.parquet(args.fact.as_posix())
        dim = spark.read.parquet(args.dimension.as_posix())
        records: list[dict[str, Any]] = []

        # Run comparator strategies + Zero-Scan-Advisor (1 warm-up + N measured each)
        for strat in ("SMJ", "AQE-Skew", "Forced-Broadcast", "Zero-Scan-Advisor"):
            for it in range(args.iterations + 1):
                run_type = "WARMUP" if it == 0 else "MEASURED"
                t_start = time.perf_counter()
                profile_sec = 0.0
                chosen = strat
                est_jvm = None
                status = "OK"
                val_status = "FAIL"
                err_msg = ""
                try:
                    if strat == "Zero-Scan-Advisor":
                        prof = zero_scan_profile(args.fact, args.dimension)
                        dec = decide_zero_scan(
                            prof,
                            slope=float(model["slope"]),
                            intercept=float(model["intercept"]),
                            effective_safe_limit_bytes=int(model["effective_safe_limit_bytes"]),
                            fallback_strategy=str(model["fallback_safe_strategy"]),
                        )
                        profile_sec = float(prof["profile_wall_seconds"])
                        chosen = str(dec["chosen_strategy"])
                        est_jvm = float(dec["estimated_broadcast_jvm_bytes"])
                        res_rows = run_strategy(spark, chosen, trips, dim)
                    else:
                        res_rows = run_strategy(spark, strat, trips, dim)
                    wall_sec = time.perf_counter() - t_start
                    val_status = "PASS" if rows_match(res_rows, expected_df) else "FAIL"
                except Exception as exc:
                    wall_sec = time.perf_counter() - t_start
                    txt = str(exc)
                    if "Not enough memory to build and broadcast" in txt or "BROADCAST_TIMEOUT" in txt or "OutOfMemoryError" in txt:
                        status = "MEMORY_GUARD_REFUSED"
                    else:
                        status = "ERROR"
                    err_msg = txt[:400]
                records.append(
                    {
                        "cell_id": args.cell_id,
                        "strategy": strat,
                        "chosen_strategy": chosen,
                        "run_type": run_type,
                        "iteration": it,
                        "wall_clock_seconds": round(wall_sec, 6),
                        "profile_wall_seconds": round(profile_sec, 6),
                        "estimated_broadcast_jvm_bytes": est_jvm,
                        "run_status": status,
                        "validation_status": val_status,
                        "error_message": err_msg,
                        "app_id": spark.sparkContext.applicationId,
                    }
                )
                # If Forced-Broadcast hits memory guard on warmup, record 1 measured refusal and stop retrying
                if strat == "Forced-Broadcast" and status == "MEMORY_GUARD_REFUSED" and it >= 1:
                    break

        out_file = args.output / "run_records.jsonl"
        with out_file.open("w", encoding="utf-8") as f:
            for rec in records:
                f.write(json.dumps(rec) + "\n")
    finally:
        spark.stop()


if __name__ == "__main__":
    main()
