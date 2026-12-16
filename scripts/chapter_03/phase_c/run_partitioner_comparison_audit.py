#!/usr/bin/env python3
"""Run controlled paired comparison against Spark engine-level partitioners (WP-R2).

Compares five join strategies on the 10M Zipf(2.0) benchmark workload under identical
2 executors x 2 cores x 1,500 MiB cluster conditions (8 paired randomized blocks):
  1. A_SMJ_HASH_DEFAULT   : Standard Catalyst SortMergeJoin (default HashPartitioning(200))
  2. H_HASH_PREPARTITION  : Explicit repartition(200, PU, DO) on both join inputs
  3. R_RANGE_PARTITIONER  : Spark RangePartitioner via repartitionByRange(200, PU, DO) on both inputs
  4. C_AQE_SKEW           : Adaptive Query Execution (coalesce + skewJoin=true)
  5. D_SALTING_S8         : Selective Salting (S=8 on P95 hot pickup keys + dimension replication)
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sys
import time
from pathlib import Path

import duckdb
import pandas as pd
from pyspark.sql import functions as F

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from scripts.chapter_03.benchmark_engine import (  # noqa: E402
    SparkMetricsCollector,
    configure_environment,
    create_benchmark_spark_session,
    dataset_manifest_fingerprint,
    verify_distributed_executors,
    verify_join_with_duckdb,
)

ARMS = {
    "A_SMJ_HASH_DEFAULT": {"aqe": False, "coalesce": False, "skew": False, "mode": "default"},
    "H_HASH_PREPARTITION": {"aqe": False, "coalesce": False, "skew": False, "mode": "hash_repart"},
    "R_RANGE_PARTITIONER": {"aqe": False, "coalesce": False, "skew": False, "mode": "range_repart"},
    "C_AQE_SKEW": {"aqe": True, "coalesce": True, "skew": True, "mode": "default"},
    "D_SALTING_S8": {"aqe": False, "coalesce": False, "skew": False, "mode": "salt"},
}


def clear_group(sc) -> None:
    for key in ("spark.jobGroup.id", "spark.job.description", "spark.job.interruptOnCancel"):
        sc.setLocalProperty(key, None)


def set_arm(spark, arm: str, partitions: int, factor: int, threshold_mb: int) -> dict[str, str]:
    cfg = ARMS[arm]
    values = {
        "spark.sql.adaptive.enabled": str(cfg["aqe"]).lower(),
        "spark.sql.adaptive.coalescePartitions.enabled": str(cfg["coalesce"]).lower(),
        "spark.sql.adaptive.skewJoin.enabled": str(cfg["skew"]).lower(),
        "spark.sql.adaptive.skewJoin.skewedPartitionFactor": str(factor),
        "spark.sql.adaptive.skewJoin.skewedPartitionThresholdInBytes": str(threshold_mb * 1024 * 1024),
        "spark.sql.adaptive.autoBroadcastJoinThreshold": "-1",
        "spark.sql.autoBroadcastJoinThreshold": "-1",
        "spark.sql.shuffle.partitions": str(partitions),
    }
    for k, v in values.items():
        spark.conf.set(k, v)
    return {k: spark.conf.get(k) for k in values}


def build_join(trips, dimension, hotspots: list[int], arm: str, partitions: int):
    mode = ARMS[arm]["mode"]
    if mode == "default":
        return trips.hint("merge").join(
            dimension.hint("merge"), ["PULocationID", "DOLocationID"], "inner"
        )
    if mode == "hash_repart":
        return (
            trips.repartition(partitions, "PULocationID", "DOLocationID")
            .hint("merge")
            .join(
                dimension.repartition(partitions, "PULocationID", "DOLocationID").hint("merge"),
                ["PULocationID", "DOLocationID"],
                "inner",
            )
        )
    if mode == "range_repart":
        return (
            trips.repartitionByRange(partitions, "PULocationID", "DOLocationID")
            .hint("merge")
            .join(
                dimension.repartitionByRange(partitions, "PULocationID", "DOLocationID").hint("merge"),
                ["PULocationID", "DOLocationID"],
                "inner",
            )
        )
    if mode == "salt":
        trips_salted = trips.withColumn(
            "salt",
            F.when(
                F.col("PULocationID").isin(hotspots),
                F.pmod(F.abs(F.hash("pickup_datetime", "dropoff_datetime", "trip_miles")), F.lit(8)),
            ).otherwise(F.lit(0)),
        )
        salt_array = F.when(
            F.col("PULocationID").isin(hotspots), F.array([F.lit(i) for i in range(8)])
        ).otherwise(F.array([F.lit(0)]))
        dimension_salted = dimension.withColumn("salt", F.explode(salt_array))
        return (
            trips_salted.hint("merge")
            .join(dimension_salted.hint("merge"), ["PULocationID", "DOLocationID", "salt"], "inner")
            .drop("salt")
        )
    raise ValueError(f"Unsupported mode: {mode}")


def materialize(joined):
    return joined.groupBy("PU_Borough", "DO_Borough").agg(
        F.count("*").alias("cnt"),
        F.round(F.sum("trip_miles"), 2).alias("tot_miles"),
        F.round(F.sum("base_passenger_fare"), 2).alias("tot_fare"),
    )


def balanced_orders(seed: int, blocks: int) -> list[list[str]]:
    rng = random.Random(seed)
    base = list(ARMS)
    rng.shuffle(base)
    rotations = [base[i:] + base[:i] for i in range(len(base))]
    rng.shuffle(rotations)
    orders = rotations + [list(rotations[i]) for i in range(blocks - len(rotations))]
    rng.shuffle(orders)
    return orders[:blocks]


def parse_args():
    pilot = ROOT / "data/benchmarks/phase_c/supplement_pilot_20261125_OQ8HCM"
    v3 = ROOT / "data/benchmarks/phase_c/synthetic_v3"
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--fact-path", type=Path, default=pilot / "fact_strong_10m.parquet")
    ap.add_argument("--dim-path", type=Path, default=v3 / "dimension_large.parquet")
    ap.add_argument("--hotspot-path", type=Path, default=pilot / "hotspots_strong_10m.parquet")
    ap.add_argument(
        "--output-dir",
        type=Path,
        default=ROOT / "data/benchmarks/phase_c/partitioner_comparison_audit",
    )
    ap.add_argument("--blocks", type=int, default=8)
    ap.add_argument("--partitions", type=int, default=200)
    ap.add_argument("--skew-factor", type=int, default=2)
    ap.add_argument("--skew-threshold-mb", type=int, default=16)
    ap.add_argument("--order-seed", type=int, default=20261213)
    ap.add_argument("--master", default="spark://spark-master:7077")
    return ap.parse_args()


def main() -> int:
    args = parse_args()
    out_dir = args.output_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    plans_dir = out_dir / "plans"
    plans_dir.mkdir(exist_ok=True)

    hotspots = (
        duckdb.query(
            f"SELECT DISTINCT PULocationID FROM read_parquet('{args.hotspot_path}') ORDER BY 1"
        )
        .df()["PULocationID"]
        .astype(int)
        .tolist()
    )
    fact_fp = dataset_manifest_fingerprint(str(args.fact_path))
    dim_fp = dataset_manifest_fingerprint(str(args.dim_path))

    configure_environment()
    spark = create_benchmark_spark_session(
        app_name="PhaseC_Partitioner_Comparison_Audit_WPR2",
        master_url=args.master,
        shuffle_partitions=args.partitions,
        enable_aqe=False,
        require_standalone=True,
        extra_configs={
            "spark.sql.autoBroadcastJoinThreshold": "-1",
            "spark.sql.adaptive.autoBroadcastJoinThreshold": "-1",
        },
    )
    collector = SparkMetricsCollector(spark)
    executor_evidence = verify_distributed_executors(spark, require_two_workers=True)

    protocol = {
        "protocol_id": "wp_r2_partitioner_comparison_v1",
        "created_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "workload_id": "skew_split_strong_10m_pilot",
        "fact_path": str(args.fact_path),
        "dimension_path": str(args.dim_path),
        "hotspot_path": str(args.hotspot_path),
        "arms": ARMS,
        "blocks": args.blocks,
        "partitions": args.partitions,
        "skew_factor": args.skew_factor,
        "skew_threshold_mb": args.skew_threshold_mb,
        "order_seed": args.order_seed,
        "executor_evidence": executor_evidence,
    }
    (out_dir / "protocol.json").write_text(json.dumps(protocol, indent=2), encoding="utf-8")

    all_runs = []
    try:
        trips = spark.read.parquet(str(args.fact_path))
        dimension = spark.read.parquet(str(args.dim_path))

        # Unmeasured warm-up across every arm
        for arm in ARMS:
            set_arm(spark, arm, args.partitions, args.skew_factor, args.skew_threshold_mb)
            spark.sparkContext.setJobGroup(f"warmup_wpr2_{arm}", f"Warmup {arm}")
            materialize(build_join(trips, dimension, hotspots, arm, args.partitions)).collect()
            clear_group(spark.sparkContext)

        orders = balanced_orders(args.order_seed, args.blocks)
        for block, order in enumerate(orders, 1):
            print(f"Block {block}/{args.blocks}: {' -> '.join(order)}", flush=True)
            for pos, arm in enumerate(order, 1):
                effective = set_arm(spark, arm, args.partitions, args.skew_factor, args.skew_threshold_mb)
                group = f"wpr2_b{block}_{arm}"
                collector.start_run(group, f"WP-R2 block {block} {arm}")
                joined = build_join(trips, dimension, hotspots, arm, args.partitions)
                result = materialize(joined)
                result.collect()
                metrics = collector.end_run(group)
                clear_group(spark.sparkContext)

                plan_text = result._jdf.queryExecution().executedPlan().toString()
                plan_low = plan_text.lower()
                plan_path = plans_dir / f"{arm}_block{block}.txt"
                plan_path.write_text(plan_text, encoding="utf-8")

                row = {
                    **metrics,
                    "workload_id": "skew_split_strong_10m_pilot",
                    "block": block,
                    "order_position": pos,
                    "method": arm,
                    "spark_version": spark.version,
                    "application_id": spark.sparkContext.applicationId,
                    "fact_manifest_sha256": fact_fp,
                    "dimension_manifest_sha256": dim_fp,
                    "executed_plan_path": str(plan_path),
                    "has_range_exchange": "rangepartitioning" in plan_low,
                    "has_hash_exchange": "hashpartitioning" in plan_low,
                    "has_skew_split_marker": bool(
                        re.search(r"sortmergejoin\(skew=true\)|aqeshuffleread[^\n]*skewed", plan_low)
                    ),
                    "has_coalesce_marker": "aqeshuffleread coalesced" in plan_low,
                    "effective_aqe": effective["spark.sql.adaptive.enabled"],
                    "validation_status": "PENDING",
                }
                all_runs.append(row)
                print(
                    f"  {arm}: {metrics.get('wall_clock_duration_s')}s | TSR={metrics.get('task_skew_ratio_max')} | jobs={metrics.get('num_jobs')} | range={row['has_range_exchange']} | hash={row['has_hash_exchange']} | skew={row['has_skew_split_marker']}",
                    flush=True,
                )

        # Independent DuckDB validation once per arm
        audit_frames, validation = [], {}
        for arm in ARMS:
            set_arm(spark, arm, args.partitions, args.skew_factor, args.skew_threshold_mb)
            spark.sparkContext.setJobGroup(f"audit_wpr2_{arm}", f"DuckDB audit {arm}")
            joined = build_join(trips, dimension, hotspots, arm, args.partitions)
            passed, summary, audit = verify_join_with_duckdb(
                joined, str(args.fact_path), str(args.dim_path)
            )
            clear_group(spark.sparkContext)
            validation[arm] = summary["status"]
            audit["method"] = arm
            audit_frames.append(audit)
            print(f"DuckDB {arm}: {summary['status']} ({summary['total_trips_spark']:,}/{summary['total_trips_duck']:,})", flush=True)

        for row in all_runs:
            row["validation_status"] = validation[row["method"]]

        runs_df = pd.DataFrame(all_runs)
        runs_df.to_csv(out_dir / "runs.csv", index=False)
        pd.concat(audit_frames, ignore_index=True).to_csv(out_dir / "duckdb_audit.csv", index=False)

        summary_df = (
            runs_df.groupby("method", as_index=False)
            .agg(
                n_blocks=("block", "nunique"),
                wall_time_median_s=("wall_clock_duration_s", "median"),
                wall_time_min_s=("wall_clock_duration_s", "min"),
                wall_time_max_s=("wall_clock_duration_s", "max"),
                tsr_median=("task_skew_ratio_max", "median"),
                psr_median=("partition_skew_ratio_max", "median"),
                shuffle_read_mib_median=("shuffle_read_bytes", lambda s: float(pd.to_numeric(s).median()) / (1024 * 1024)),
                disk_spill_mib_median=("disk_bytes_spilled", lambda s: float(pd.to_numeric(s).median()) / (1024 * 1024)),
                num_jobs_median=("num_jobs", "median"),
                range_exchange_plans=("has_range_exchange", "sum"),
                hash_exchange_plans=("has_hash_exchange", "sum"),
                skew_split_plans=("has_skew_split_marker", "sum"),
            )
        )
        summary_df.to_csv(out_dir / "summary.csv", index=False)

        if not runs_df["collector_status"].eq("OK").all() or not runs_df["validation_status"].eq("PASS").all():
            raise RuntimeError("At least one collector or DuckDB validation failed.")
        print(f"WP-R2 complete: {len(runs_df)} runs -> {out_dir}")
        return 0
    finally:
        spark.stop()


if __name__ == "__main__":
    raise SystemExit(main())
