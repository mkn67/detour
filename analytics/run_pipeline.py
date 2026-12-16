#!/usr/bin/env python3
"""WP-AE1 & WP-AE3: Modular DuckDB SQL Star Schema & 9-Month NYC CRZ Descriptive Analytics.

Executes pure SQL staging, dimension, fact, and mart models (`analytics/sql/*.sql`)
over NYC HVFHV + Yellow Taxi 2026-01..2026-09 datasets, runs automated Data Quality
tests, and exports multi-month descriptive Manhattan CRZ KPIs.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[1]
SQL_DIR = Path(__file__).resolve().parent / "sql"
DEFAULT_OUTPUT = REPO_ROOT / "data/market_layer/wp_ae1_ae3_analytics"


def _sql_literal(path: Path) -> str:
    return "'" + str(path.resolve()).replace("'", "''") + "'"


def build_spatial_zones_table(
    shapefile_path: Path | None = None,
    boundary_audit_path: Path | None = None,
) -> pd.DataFrame:
    """Reuse EPSG:32618 shapefile area and approx 60th St classification from Ch.3."""
    import geopandas as gpd

    if str(REPO_ROOT / "scripts/chapter_03/spatial_and_viz") not in sys.path:
        sys.path.insert(0, str(REPO_ROOT / "scripts/chapter_03/spatial_and_viz"))
    from build_spatial_gold import classify_zones, validate_boundary_assignments

    shp = shapefile_path or (REPO_ROOT / "data/zones/shp/taxi_zones.shp")
    audit = boundary_audit_path or (REPO_ROOT / "data/zones/manhattan_60th_boundary_audit.csv")
    zones_gdf = gpd.read_file(shp)
    classified = classify_zones(zones_gdf)
    if audit.is_file():
        validate_boundary_assignments(classified, audit)
    cols = ["LocationID", "Borough", "Zone", "analytical_group", "polygon_area_km2", "area_valid"]
    for c in cols:
        if c not in classified.columns:
            classified[c] = "" if c == "Zone" else None
    return pd.DataFrame(classified[cols])


def _execute_sql_models(con: duckdb.DuckDBPyConnection, sql_dir: Path = SQL_DIR) -> None:
    for fname in ("01_stg_trips.sql", "02_dim_zones_and_time.sql", "03_fct_and_mart_crz.sql"):
        sql_text = (sql_dir / fname).read_text(encoding="utf-8")
        con.execute(sql_text)


def run_data_quality_checks(con: duckdb.DuckDBPyConnection) -> list[dict[str, Any]]:
    """Run automated dbt-style schema, funnel monotonicity, and fact-to-mart reconciliation checks."""
    checks: list[dict[str, Any]] = []

    def add_check(name: str, failed_count: int, detail: str) -> None:
        passed = int(failed_count) == 0
        checks.append({"check": name, "passed": passed, "failed_rows": int(failed_count), "detail": detail})

    dup_zones = con.execute(
        "SELECT COUNT(*) FROM (SELECT location_id FROM dim_taxi_zones GROUP BY 1 HAVING COUNT(*) > 1)"
    ).fetchone()[0]
    add_check("unique_dim_taxi_zones_location_id", dup_zones, "Primary key uniqueness on dim_taxi_zones")

    null_dim = con.execute(
        "SELECT COUNT(*) FROM dim_taxi_zones WHERE location_id IS NULL OR analytical_group IS NULL"
    ).fetchone()[0]
    add_check("not_null_dim_taxi_zones", null_dim, "No null location_id or analytical_group")

    bad_funnel = con.execute(
        """
        SELECT COUNT(*) FROM audit_cleaning_funnel
        WHERE NOT (n0_raw_rows >= n1_non_null
                   AND n1_non_null >= n2_zones_1_263
                   AND n2_zones_1_263 >= n3_positive_time_dist
                   AND n3_positive_time_dist >= n4_fare_bounds
                   AND n4_fare_bounds >= n5_silver_clean
                   AND n5_silver_clean > 0)
        """
    ).fetchone()[0]
    add_check("cleaning_funnel_monotonicity", bad_funnel, "Sequential C1-C5 filter counts must be monotonically non-increasing and positive")

    bad_fact = con.execute(
        """
        SELECT COUNT(*) FROM fct_zone_month_period_trips
        WHERE year_month IS NULL OR mode IS NULL OR location_id IS NULL
           OR time_period NOT IN ('Daytime', 'Nighttime')
           OR dropoff_trips <= 0 OR avg_speed_mph <= 0 OR avg_speed_mph > 80.0
        """
    ).fetchone()[0]
    add_check("fact_domain_and_speed_bounds", bad_fact, "Fact keys non-null, valid period, positive trips, 0 < speed <= 80 mph")

    recon_diff = con.execute(
        """
        SELECT ABS(
            COALESCE((SELECT SUM(dropoff_trips) FROM fct_zone_month_period_trips), 0)
            - COALESCE((SELECT SUM(dropoff_trips) FROM mart_crz_monthly_kpis), 0)
        )
        """
    ).fetchone()[0]
    add_check("reconciliation_fact_to_mart_trips", int(recon_diff), "Exact trip count reconciliation between fact and CRZ mart")

    bad_mart = con.execute(
        """
        SELECT COUNT(*) FROM mart_crz_monthly_kpis
        WHERE dropoff_trips < 0
           OR (total_valid_area_km2 > 0 AND (trips_per_km2_per_hour IS NULL OR trips_per_km2_per_hour < 0))
           OR weighted_avg_speed_mph <= 0 OR weighted_avg_speed_mph > 80.0
        """
    ).fetchone()[0]
    add_check("mart_normalized_kpi_bounds", bad_mart, "Normalized density >= 0 and speed within (0, 80] mph")

    failures = [c for c in checks if not c["passed"]]
    if failures:
        raise RuntimeError(f"Analytics data quality checks failed: {failures}")
    return checks


def run_analytics_pipeline(
    *,
    hvfhv_files: list[Path] | None = None,
    yellow_files: list[Path] | None = None,
    zones_df: pd.DataFrame | None = None,
    output_dir: Path | None = None,
    threads: int = 4,
    memory_limit: str = "6GB",
) -> dict[str, Any]:
    """Execute SQL models on real or synthetic HVFHV+Yellow parquet files and return summary."""
    t0 = time.perf_counter()
    hv = sorted(hvfhv_files) if hvfhv_files is not None else sorted((REPO_ROOT / "data/raw").glob("fhvhv_tripdata_2026-0[1-9].parquet"))
    yl = sorted(yellow_files) if yellow_files is not None else sorted((REPO_ROOT / "data/raw_yellow").glob("yellow_tripdata_2026-0[1-9].parquet"))
    if not hv or not yl:
        raise FileNotFoundError(f"Missing input parquet files: hvfhv={len(hv)}, yellow={len(yl)}")

    z_df = zones_df if zones_df is not None else build_spatial_zones_table()

    con = duckdb.connect(config={"threads": threads, "memory_limit": memory_limit})
    try:
        hv_expr = ", ".join(_sql_literal(p) for p in hv)
        yl_expr = ", ".join(_sql_literal(p) for p in yl)
        con.register("_zones_src_df", z_df)
        con.execute("CREATE OR REPLACE TABLE src_zones_spatial AS SELECT * FROM _zones_src_df")
        con.execute(
            f"""
            CREATE OR REPLACE VIEW src_raw_hvfhv AS
            SELECT pickup_datetime, dropoff_datetime, PULocationID, DOLocationID,
                   trip_miles, trip_time, base_passenger_fare, cbd_congestion_fee
            FROM read_parquet([{hv_expr}])
            """
        )
        con.execute(
            f"""
            CREATE OR REPLACE VIEW src_raw_yellow AS
            SELECT tpep_pickup_datetime, tpep_dropoff_datetime, PULocationID, DOLocationID,
                   trip_distance, fare_amount, cbd_congestion_fee
            FROM read_parquet([{yl_expr}])
            """
        )

        _execute_sql_models(con)
        dq_checks = run_data_quality_checks(con)

        funnel_df = con.execute("SELECT * FROM audit_cleaning_funnel").df()
        dim_zones_df = con.execute("SELECT * FROM dim_taxi_zones ORDER BY location_id").df()
        fact_df = con.execute("SELECT * FROM fct_zone_month_period_trips ORDER BY year_month, mode, location_id, time_period").df()
        mart_df = con.execute("SELECT * FROM mart_crz_monthly_kpis").df()
    finally:
        con.close()

    # Descriptive summary metrics across 9 months
    mode_totals = (
        funnel_df.groupby("mode")[["n0_raw_rows", "n5_silver_clean", "silver_cbd_positive_rows"]]
        .sum()
        .reset_index()
        .to_dict("records")
    )
    crz_pivot = (
        mart_df.loc[mart_df["analytical_group"].isin(["SOUTH_OF_APPROX_60TH", "NORTH_OF_APPROX_60TH"])]
        .pivot_table(
            index=["mode", "year_month", "time_period"],
            columns="analytical_group",
            values="trips_per_km2_per_hour",
        )
        .reset_index()
    )
    if {"SOUTH_OF_APPROX_60TH", "NORTH_OF_APPROX_60TH"}.issubset(crz_pivot.columns):
        crz_pivot["south_to_north_density_ratio"] = (
            crz_pivot["SOUTH_OF_APPROX_60TH"] / crz_pivot["NORTH_OF_APPROX_60TH"]
        )
        ratio_summary = (
            crz_pivot.groupby(["mode", "time_period"])["south_to_north_density_ratio"]
            .agg(["min", "median", "max"])
            .reset_index()
            .to_dict("records")
        )
    else:
        ratio_summary = []

    report = {
        "pipeline": "WP-AE1_AE3_NYC_Modular_SQL_StarSchema",
        "scope": "NYC TLC HVFHV + Yellow Taxi, 2026-01..2026-09 (post-CRZ descriptive multi-month monitoring; NO causal pre-policy DiD claim)",
        "hvfhv_files": len(hv),
        "yellow_files": len(yl),
        "data_quality_checks": dq_checks,
        "all_dq_checks_passed": all(c["passed"] for c in dq_checks),
        "mode_totals": mode_totals,
        "south_to_north_density_ratios": ratio_summary,
        "mart_rows": int(len(mart_df)),
        "fact_rows": int(len(fact_df)),
        "runtime_seconds": round(time.perf_counter() - t0, 2),
    }

    if output_dir is not None:
        output_dir.mkdir(parents=True, exist_ok=True)
        funnel_df.to_csv(output_dir / "audit_cleaning_funnel.csv", index=False)
        dim_zones_df.to_csv(output_dir / "dim_taxi_zones.csv", index=False)
        fact_df.to_parquet(output_dir / "fct_zone_month_period_trips.parquet", index=False)
        mart_df.to_csv(output_dir / "mart_crz_monthly_kpis.csv", index=False)
        (output_dir / "wp_ae1_ae3_analytics_report.json").write_text(json.dumps(report, indent=2, default=str) + "\n")

    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--threads", type=int, default=4)
    args = parser.parse_args(argv)
    report = run_analytics_pipeline(output_dir=args.output.resolve(), threads=args.threads)
    print(json.dumps(report, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
