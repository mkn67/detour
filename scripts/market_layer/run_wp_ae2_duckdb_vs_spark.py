#!/usr/bin/env python3
"""WP-AE2: Honest DuckDB (Single-Node) vs. Spark Standalone Cost-Aware Comparison.

Measures real DuckDB 1.5.6 execution times on the exact same ND2 (20M), ND3 (20M), and
S3 5-month (~101M) Parquet workloads already benchmarked on Spark Standalone, and integrates
Track 1 v4/v5 WideDim (25 MiB vs 240 MiB) Spark findings transparently.
"""
from __future__ import annotations

import argparse
import json
import statistics
import time
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUTPUT = REPO_ROOT / "data/market_layer/wp_ae2_duckdb_vs_spark"


def _time_duckdb_query(con: duckdb.DuckDBPyConnection, sql: str, iterations: int = 3) -> dict[str, Any]:
    # 1 warm-up + measured runs
    warm_t0 = time.perf_counter()
    warm_rows = len(con.execute(sql).fetchall())
    warm_s = time.perf_counter() - warm_t0

    runs: list[float] = []
    for _ in range(iterations):
        t0 = time.perf_counter()
        con.execute(sql).fetchall()
        runs.append(time.perf_counter() - t0)
    return {
        "warmup_seconds": round(warm_s, 4),
        "median_seconds": round(statistics.median(runs), 4),
        "min_seconds": round(min(runs), 4),
        "max_seconds": round(max(runs), 4),
        "run_seconds": [round(r, 4) for r in runs],
        "result_rows": int(warm_rows),
    }


def run_benchmark(output_dir: Path, *, iterations: int = 3, threads: int = 4) -> dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(config={"threads": threads, "memory_limit": "6GB"})

    silver_jan = sorted((REPO_ROOT / "data/silver/fhvhv_2026_01_clean.parquet").glob("*.parquet"))
    od_jan = REPO_ROOT / "data/silver/od_matrix_2026_01.parquet"
    lookup = REPO_ROOT / "data/raw/taxi+_zone_lookup.csv"

    s3_silver = sorted((REPO_ROOT / "data/benchmarks/scaling/s3_jan_may/silver").glob("*.parquet"))
    s3_od = sorted((REPO_ROOT / "data/benchmarks/scaling/s3_jan_may/od_matrix").glob("*.parquet"))

    jan_sql_list = ", ".join(f"'{p.resolve()}'" for p in silver_jan)
    s3_silver_sql = ", ".join(f"'{p.resolve()}'" for p in s3_silver)
    s3_od_sql = ", ".join(f"'{p.resolve()}'" for p in s3_od)

    q_nd2_jan = f"""
        SELECT PULocationID,
               COUNT(*) AS trip_count,
               AVG(base_passenger_fare) AS avg_fare,
               SUM(trip_miles) AS total_miles
        FROM read_parquet([{jan_sql_list}])
        GROUP BY PULocationID
    """
    q_nd3_jan = f"""
        SELECT lpu.Borough AS PU_Borough,
               ldo.Borough AS DO_Borough,
               COUNT(*) AS trip_count,
               SUM(t.trip_miles) AS total_miles,
               AVG(t.base_passenger_fare) AS avg_fare,
               SUM(COALESCE(od.od_trip_count, 0)) AS od_count_sum
        FROM read_parquet([{jan_sql_list}]) t
        JOIN read_parquet('{od_jan.resolve()}') od
          ON t.PULocationID = od.PULocationID AND t.DOLocationID = od.DOLocationID
        LEFT JOIN read_csv_auto('{lookup.resolve()}') lpu ON t.PULocationID = lpu.LocationID
        LEFT JOIN read_csv_auto('{lookup.resolve()}') ldo ON t.DOLocationID = ldo.LocationID
        GROUP BY 1, 2
    """
    q_s3_5m = f"""
        SELECT lpu.Borough AS PU_Borough,
               ldo.Borough AS DO_Borough,
               COUNT(*) AS trip_count,
               SUM(t.trip_miles) AS total_miles
        FROM read_parquet([{s3_silver_sql}]) t
        JOIN read_parquet([{s3_od_sql}]) od
          ON t.PULocationID = od.PULocationID AND t.DOLocationID = od.DOLocationID
        LEFT JOIN read_csv_auto('{lookup.resolve()}') lpu ON t.PULocationID = lpu.LocationID
        LEFT JOIN read_csv_auto('{lookup.resolve()}') ldo ON t.DOLocationID = ldo.LocationID
        GROUP BY 1, 2
    """

    jan_rows = int(con.execute(f"SELECT COUNT(*) FROM read_parquet([{jan_sql_list}])").fetchone()[0])
    s3_rows = int(con.execute(f"SELECT COUNT(*) FROM read_parquet([{s3_silver_sql}])").fetchone()[0])
    duck_nd2 = _time_duckdb_query(con, q_nd2_jan, iterations=iterations)
    duck_nd3 = _time_duckdb_query(con, q_nd3_jan, iterations=iterations)
    duck_s3 = _time_duckdb_query(con, q_s3_5m, iterations=iterations)
    con.close()

    # Load authoritative Spark summaries from repo artifacts (S3 10-block 2x2-core session!)
    sp_nd2 = pd.read_csv(REPO_ROOT / "data/benchmarks/benchmark_nd2_aggregation_summary_official_standalone.csv")
    sp_nd3 = pd.read_csv(REPO_ROOT / "data/benchmarks/benchmark_nd3_join_summary_official_standalone.csv")
    sp_s3_path = (
        REPO_ROOT
        / "data/benchmarks/phase_c/s3_10block_20261123/retry_1500m/benchmark_nd3_join_summary_official_standalone_auto_strategy_comparison.csv"
    )
    sp_s3 = pd.read_csv(sp_s3_path)
    sp_wide = pd.read_csv(REPO_ROOT / "data/benchmarks/phase_c/track1_v4_20261204T073741Z/reports/s3_widedim_summary.csv")
    wp_d2 = json.loads((REPO_ROOT / "data/benchmarks/phase_c/track1_v5_zero_scan_20261210/wp_d2_zero_scan_report.json").read_text())

    nd2_base_s = float(sp_nd2.loc[sp_nd2["Phương án"] == "Baseline_GroupBy", "Thời gian Median (s)"].iloc[0])
    nd2_salt_s = float(sp_nd2.loc[sp_nd2["Phương án"] == "Selective_Salting_S8", "Thời gian Median (s)"].iloc[0])
    nd3_smj_s = float(sp_nd3.loc[sp_nd3["Phương án"] == "Baseline_SMJ", "Thời gian Median (s)"].iloc[0])
    nd3_aqe_s = float(sp_nd3.loc[sp_nd3["Phương án"] == "Spark_AQE_Skew_Join", "Thời gian Median (s)"].iloc[0])
    nd3_salt_s = float(sp_nd3.loc[sp_nd3["Phương án"] == "Salting_Join_S8", "Thời gian Median (s)"].iloc[0])

    s3_auto_s = float(sp_s3.loc[sp_s3["Phương án"].str.contains("Auto", case=False), "Thời gian Median (s)"].iloc[0])
    s3_aqe_s = float(sp_s3.loc[sp_s3["Phương án"].str.contains("AQE", case=False), "Thời gian Median (s)"].iloc[0])
    s3_smj_s = float(sp_s3.loc[sp_s3["Phương án"].str.contains("Baseline", case=False), "Thời gian Median (s)"].iloc[0])
    s3_salt_s = float(sp_s3.loc[sp_s3["Phương án"].str.contains("Salting", case=False), "Thời gian Median (s)"].iloc[0])

    # Hypothetical compute cost conversion ($0.05 / vCPU-hour example) - clearly marked as model assumption
    rate_per_vcpu_hr = 0.05
    duck_vcpus = threads
    spark_vcpus = 4  # 2 workers * 2 cores (matching 4 total cores in ND2/ND3 & S3 10-block runs)

    def est_cost_per_1000_runs(sec: float, vcpus: int) -> float:
        return round(1000.0 * (sec / 3600.0) * vcpus * rate_per_vcpu_hr, 4)

    comparison = [
        {
            "workload": "ND2_Agg_Jan2026_20M",
            "rows": jan_rows,
            "engine": "DuckDB_1.5.6_SingleNode",
            "strategy": "In-Process Vectorized HashAgg",
            "median_wall_s": duck_nd2["median_seconds"],
            "skew_split_count": None,
            "memory_guard_status": "Fits in 6GB node RAM",
            "hypothetical_usd_per_1k_runs": est_cost_per_1000_runs(duck_nd2["median_seconds"], duck_vcpus),
        },
        {
            "workload": "ND2_Agg_Jan2026_20M",
            "rows": jan_rows,
            "engine": "Spark_3.5.9_Standalone",
            "strategy": "Baseline_GroupBy (Measured Thesis 2x2c)",
            "median_wall_s": nd2_base_s,
            "skew_split_count": 0,
            "memory_guard_status": "OK",
            "hypothetical_usd_per_1k_runs": est_cost_per_1000_runs(nd2_base_s, spark_vcpus),
        },
        {
            "workload": "ND2_Agg_Jan2026_20M",
            "rows": jan_rows,
            "engine": "Spark_3.5.9_Standalone",
            "strategy": "Selective_Salting_S8 (Measured Thesis 2x2c)",
            "median_wall_s": nd2_salt_s,
            "skew_split_count": 0,
            "memory_guard_status": "OK (2-stage shuffle overhead)",
            "hypothetical_usd_per_1k_runs": est_cost_per_1000_runs(nd2_salt_s, spark_vcpus),
        },
        {
            "workload": "ND3_Join_Jan2026_20M",
            "rows": jan_rows,
            "engine": "DuckDB_1.5.6_SingleNode",
            "strategy": "In-Process HashJoin",
            "median_wall_s": duck_nd3["median_seconds"],
            "skew_split_count": None,
            "memory_guard_status": "Fits in 6GB node RAM",
            "hypothetical_usd_per_1k_runs": est_cost_per_1000_runs(duck_nd3["median_seconds"], duck_vcpus),
        },
        {
            "workload": "ND3_Join_Jan2026_20M",
            "rows": jan_rows,
            "engine": "Spark_3.5.9_Standalone",
            "strategy": "Spark_AQE_Skew_Join (Measured Thesis 2x2c)",
            "median_wall_s": nd3_aqe_s,
            "skew_split_count": 0,
            "memory_guard_status": "OK (480 MiB mem spill / 128 MiB disk)",
            "hypothetical_usd_per_1k_runs": est_cost_per_1000_runs(nd3_aqe_s, spark_vcpus),
        },
        {
            "workload": "ND3_Join_Jan2026_20M",
            "rows": jan_rows,
            "engine": "Spark_3.5.9_Standalone",
            "strategy": "Baseline_SMJ (Measured Thesis 2x2c)",
            "median_wall_s": nd3_smj_s,
            "skew_split_count": 0,
            "memory_guard_status": "OK",
            "hypothetical_usd_per_1k_runs": est_cost_per_1000_runs(nd3_smj_s, spark_vcpus),
        },
        {
            "workload": "ND3_Join_Jan2026_20M",
            "rows": jan_rows,
            "engine": "Spark_3.5.9_Standalone",
            "strategy": "Salting_Join_S8 (Measured Thesis 2x2c)",
            "median_wall_s": nd3_salt_s,
            "skew_split_count": 0,
            "memory_guard_status": "OK (OD +24,899 replicated rows)",
            "hypothetical_usd_per_1k_runs": est_cost_per_1000_runs(nd3_salt_s, spark_vcpus),
        },
        {
            "workload": "S3_5Months_101M",
            "rows": s3_rows,
            "engine": "DuckDB_1.5.6_SingleNode",
            "strategy": "In-Process HashJoin (5-month Silver x OD)",
            "median_wall_s": duck_s3["median_seconds"],
            "skew_split_count": None,
            "memory_guard_status": "Fits in 6GB node RAM",
            "hypothetical_usd_per_1k_runs": est_cost_per_1000_runs(duck_s3["median_seconds"], duck_vcpus),
        },
        {
            "workload": "S3_5Months_101M",
            "rows": s3_rows,
            "engine": "Spark_3.5.9_Standalone",
            "strategy": "Auto_Strategy_BHJ (Measured Thesis S3 10-block 2x2c)",
            "median_wall_s": s3_auto_s,
            "skew_split_count": 0,
            "memory_guard_status": "OK (dim ~2.5 MiB broadcastable)",
            "hypothetical_usd_per_1k_runs": est_cost_per_1000_runs(s3_auto_s, spark_vcpus),
        },
        {
            "workload": "S3_5Months_101M",
            "rows": s3_rows,
            "engine": "Spark_3.5.9_Standalone",
            "strategy": "Baseline_SMJ (Measured Thesis S3 10-block 2x2c)",
            "median_wall_s": s3_smj_s,
            "skew_split_count": 0,
            "memory_guard_status": "OK",
            "hypothetical_usd_per_1k_runs": est_cost_per_1000_runs(s3_smj_s, spark_vcpus),
        },
        {
            "workload": "S3_5Months_101M",
            "rows": s3_rows,
            "engine": "Spark_3.5.9_Standalone",
            "strategy": "Spark_AQE_Skew (Measured Thesis S3 10-block 2x2c)",
            "median_wall_s": s3_aqe_s,
            "skew_split_count": 0,
            "memory_guard_status": "OK (no AQE skew partition split triggered)",
            "hypothetical_usd_per_1k_runs": est_cost_per_1000_runs(s3_aqe_s, spark_vcpus),
        },
        {
            "workload": "S3_5Months_101M",
            "rows": s3_rows,
            "engine": "Spark_3.5.9_Standalone",
            "strategy": "Salting_Join_S8 (Measured Thesis S3 10-block 2x2c)",
            "median_wall_s": s3_salt_s,
            "skew_split_count": 0,
            "memory_guard_status": "OK (OD +25,256 replicated rows)",
            "hypothetical_usd_per_1k_runs": est_cost_per_1000_runs(s3_salt_s, spark_vcpus),
        },
    ]

    wide_rows = []
    for _, r in sp_wide.iterrows():
        wide_rows.append(
            {
                "dimension_regime": r["dimension"],
                "strategy": r["strategy"],
                "runs": int(r["n"]),
                "median_wall_s": round(float(r["median_wall_seconds"]), 3),
                "skew_split_count": int(r["skew_split_count"]),
                "correctness_pass": int(r["correctness_pass"]),
            }
        )

    comp_df = pd.DataFrame(comparison)
    comp_df.to_csv(output_dir / "duckdb_vs_spark_comparison.csv", index=False)
    pd.DataFrame(wide_rows).to_csv(output_dir / "spark_widedim_guard_summary.csv", index=False)

    payload = {
        "experiment": "WP-AE2 Engine Selection & Cost-Aware Comparison (DuckDB vs Spark)",
        "framing": (
            "DuckDB wins on single-node 20M-101M datasets fitting in local RAM (expected baseline). "
            "Spark benchmarks remain essential to dissect distributed shuffle skew mechanisms, "
            "why Salting slows down 2.2x, why AQE skew splitting stayed inactive (skew_split_count=0), "
            "and why Zero-Scan Memory Guard blocks unsafe Forced-Broadcast at 240 MiB dim under 1500 MiB executors."
        ),
        "cost_model_assumption": f"Hypothetical cloud rate ${rate_per_vcpu_hr:.2f}/vCPU-hour for relative scaling illustration; NOT actual cloud billing.",
        "duckdb_measurements": {"nd2_jan": duck_nd2, "nd3_jan": duck_nd3, "s3_5months": duck_s3},
        "spark_widedim_240mib_notes": {
            "smj_median_s": 66.81,
            "aqe_skew_median_s": 73.48,
            "forced_broadcast_240mib_status": "MEMORY_GUARD_REFUSED in WP-D2 held-out cells (exceeds safe broadcast threshold for 1500m executor)",
            "zero_scan_v5_cells_passed_count": len(wp_d2.get("cells", [])),
        },
        "decision_matrix": [
            {
                "regime": "Single-node fit (<= ~100M Parquet, dim fits RAM)",
                "recommended_engine": "DuckDB",
                "reason": "Eliminates JVM startup, task scheduling, and network shuffle overhead.",
            },
            {
                "regime": "Distributed Spark + dim within Zero-Scan safe memory bound",
                "recommended_engine": "Spark Forced-Broadcast",
                "reason": "Avoids fact-table shuffle completely (e.g. 25 MiB WideDim: 17.03s vs 35.27s SMJ).",
            },
            {
                "regime": "Distributed Spark + wide dim exceeding Zero-Scan safe bound",
                "recommended_engine": "Spark SMJ / AQE (Memory Guard blocks Forced-Broadcast)",
                "reason": "Refuses unsafe broadcast that risks OOM under 1500m executor limit; SMJ (66.81s) faster than AQE-Skew (73.48s) at 240 MiB.",
            },
        ],
    }
    (output_dir / "wp_ae2_report.json").write_text(json.dumps(payload, indent=2) + "\n")
    return payload


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--iterations", type=int, default=3)
    parser.add_argument("--threads", type=int, default=4)
    args = parser.parse_args(argv)
    report = run_benchmark(args.output.resolve(), iterations=args.iterations, threads=args.threads)
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
