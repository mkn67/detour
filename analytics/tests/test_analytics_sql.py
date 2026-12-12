"""Unit tests for the modular DuckDB/SQL Star Schema pipeline (`analytics`)."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import pandas as pd

from analytics.run_pipeline import run_analytics_pipeline


class AnalyticsPipelineTests(unittest.TestCase):
    def test_sql_star_schema_cleaning_reconciliation_and_density(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            hv_path = tmp / "hv.parquet"
            yl_path = tmp / "yl.parquet"

            # Valid + dirty rows for HVFHV (3 valid + 1 midnight-crossing Jan 31->Feb 01, 2 dirty)
            pd.DataFrame(
                {
                    "pickup_datetime": pd.to_datetime(
                        [
                            "2026-01-10 08:00:00",
                            "2026-01-10 22:00:00",
                            "2026-01-31 23:50:00",  # midnight crossing: funnel stays 2026-01, dropoff mart -> 2026-02
                            "2026-02-15 10:00:00",
                            "2026-01-10 08:00:00",  # bad zone 999
                            "2026-01-10 08:00:00",  # impossible speed (>80 mph)
                        ]
                    ),
                    "dropoff_datetime": pd.to_datetime(
                        [
                            "2026-01-10 08:30:00",
                            "2026-01-10 22:30:00",
                            "2026-02-01 00:10:00",
                            "2026-02-15 10:30:00",
                            "2026-01-10 08:30:00",
                            "2026-01-10 08:05:00",
                        ]
                    ),
                    "PULocationID": [161, 41, 161, 161, 999, 161],
                    "DOLocationID": [161, 41, 161, 161, 161, 161],
                    "trip_miles": [5.0, 6.0, 3.0, 4.0, 5.0, 20.0],
                    "trip_time": [1800, 1800, 1200, 1800, 1800, 300],
                    "base_passenger_fare": [20.0, 25.0, 16.0, 18.0, 20.0, 25.0],
                    "cbd_congestion_fee": [1.5, 0.0, 1.5, None, 1.5, 1.5],
                }
            ).to_parquet(hv_path, index=False)

            # Valid + dirty rows for Yellow Taxi (2 valid, 1 dirty negative fare)
            pd.DataFrame(
                {
                    "tpep_pickup_datetime": pd.to_datetime(
                        ["2026-01-11 09:00:00", "2026-01-11 23:00:00", "2026-01-11 09:00:00"]
                    ),
                    "tpep_dropoff_datetime": pd.to_datetime(
                        ["2026-01-11 09:30:00", "2026-01-11 23:30:00", "2026-01-11 09:30:00"]
                    ),
                    "PULocationID": [161, 41, 161],
                    "DOLocationID": [161, 41, 161],
                    "trip_distance": [3.0, 4.0, 3.0],
                    "fare_amount": [15.0, 18.0, -5.0],
                    "cbd_congestion_fee": [0.75, 0.0, 0.75],
                }
            ).to_parquet(yl_path, index=False)

            zones_df = pd.DataFrame(
                {
                    "LocationID": [161, 41],
                    "Borough": ["Manhattan", "Manhattan"],
                    "Zone": ["Midtown Center", "Central Harlem"],
                    "analytical_group": ["SOUTH_OF_APPROX_60TH", "NORTH_OF_APPROX_60TH"],
                    "polygon_area_km2": [1.0, 2.0],
                    "area_valid": [True, True],
                }
            )
            out_dir = tmp / "out"
            report = run_analytics_pipeline(
                hvfhv_files=[hv_path],
                yellow_files=[yl_path],
                zones_df=zones_df,
                output_dir=out_dir,
                threads=2,
                memory_limit="1GB",
            )
            self.assertTrue(report["all_dq_checks_passed"])
            totals = {r["mode"]: r for r in report["mode_totals"]}
            self.assertEqual(totals["hvfhv"]["n0_raw_rows"], 6)
            self.assertEqual(totals["hvfhv"]["n5_silver_clean"], 4)
            self.assertEqual(totals["yellow"]["n0_raw_rows"], 3)
            self.assertEqual(totals["yellow"]["n5_silver_clean"], 2)

            funnel = pd.read_csv(out_dir / "audit_cleaning_funnel.csv")
            hv_jan = funnel[(funnel["mode"] == "hvfhv") & (funnel["year_month"] == "2026-01")].iloc[0]
            self.assertEqual(int(hv_jan["n5_silver_clean"]), 3)  # midnight crossing belongs to 2026-01 funnel

            mart = pd.read_csv(out_dir / "mart_crz_monthly_kpis.csv")
            # Jan 2026 HVFHV Daytime South 60th: 1 trip / (1.0 km2 * 31 days * 16 h)
            jan_hv_day_south = mart.loc[
                (mart["mode"] == "hvfhv")
                & (mart["year_month"] == "2026-01")
                & (mart["time_period"] == "Daytime")
                & (mart["analytical_group"] == "SOUTH_OF_APPROX_60TH")
            ].iloc[0]
            self.assertAlmostEqual(float(jan_hv_day_south["trips_per_km2_per_hour"]), 1.0 / (31.0 * 16.0), places=8)
            self.assertAlmostEqual(float(jan_hv_day_south["cbd_fee_positive_share_pct"]), 100.0, places=4)


if __name__ == "__main__":
    unittest.main()
