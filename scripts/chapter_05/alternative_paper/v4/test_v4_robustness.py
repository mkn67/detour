import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

V4_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(V4_DIR))

import run_v4_robustness as runner
import stage_d_runner as stage_d


class V4RobustnessTests(unittest.TestCase):
    def test_daily_history_does_not_load_after_cutoff(self):
        zone_ids = (1, 2)
        dates = pd.date_range("2026-04-01", periods=2, freq="D")
        frame = pd.DataFrame(
            [
                (day, hour, zone, float(day.day + hour + zone))
                for day in dates
                for hour in range(24)
                for zone in zone_ids
            ],
            columns=["origin", "hour", "zone_id", "snapshot_count"],
        )
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "history.parquet"
            frame.to_parquet(path, index=False)
            history = runner.RollingDailyHistory(
                path, "origin", first_date=dates[0], zone_ids=zone_ids
            )
            loaded = history.advance(dates[0])

        self.assertEqual(list(loaded), [dates[0]])
        self.assertNotIn(dates[1], loaded)

    def test_daily_history_combines_manifest_separated_panels(self):
        zone_ids = (1, 2)
        dates = pd.date_range("2026-04-01", periods=2, freq="D")
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            for index, day in enumerate(dates):
                frame = pd.DataFrame(
                    [
                        (day + pd.Timedelta(hours=hour), zone, float(index + hour + zone))
                        for hour in range(24)
                        for zone in zone_ids
                    ],
                    columns=["local_timestamp", "zone_id", "snapshot_count"],
                )
                frame.to_parquet(root / f"panel_{index}.parquet", index=False)
            history = runner.RollingDailyHistory(
                (root / "panel_0.parquet", root / "panel_1.parquet"),
                "local_timestamp",
                first_date=dates[0],
                zone_ids=zone_ids,
            )
            history.advance(dates[0])
            first_dates = list(history.daily)
            complete = history.advance(dates[1])

        self.assertEqual(first_dates, [dates[0]])
        self.assertEqual(set(complete), set(dates))

    def test_policy_metrics_report_core_and_marginal_outcomes(self):
        protocol = stage_d.Protocol(k=1, cap=1, zone_ids=(1, 2), hours=tuple(range(24)))
        initial = np.array([True, False])
        schedule = np.repeat(initial[None, :], 24, axis=0)
        schedule[1:] = [False, True]
        actual = np.zeros((24, 2), dtype=float)
        actual[:, 0] = 100
        actual[:, 1] = 2
        metrics = runner._policy_metrics(
            pd.Timestamp("2026-05-01"),
            "test",
            schedule,
            actual,
            initial,
            1,
            protocol,
            0.1,
            None,
            "NA",
            np.array([True, False]),
        )

        self.assertEqual(metrics["core_zone_count"], 1)
        self.assertLess(metrics["core_coverage"], 1.0)
        self.assertGreater(metrics["marginal_coverage"], 0.0)
        self.assertEqual(metrics["negative_gain_hours"], 1)
        self.assertEqual(metrics["negative_gain_magnitude"], 98.0)

    def test_summary_reports_paired_nominal_minus_greedy(self):
        frame = pd.DataFrame(
            [
                {"origin": "2026-05-01", "policy": "greedy_cap2", "status": "OK",
                 "covered_pickups": 50, "total_pickups": 100, "realized_coverage": 0.5,
                 "core_coverage": 0.6, "marginal_coverage": 0.4, "churn": 4,
                 "constrained_regret_pp": None, "negative_gain_fraction": 0.1,
                 "negative_gain_magnitude": 10, "runtime_seconds": 1.0},
                {"origin": "2026-05-01", "policy": "nominal_milp", "status": "OK",
                 "covered_pickups": 55, "total_pickups": 100, "realized_coverage": 0.55,
                 "core_coverage": 0.65, "marginal_coverage": 0.45, "churn": 4,
                 "constrained_regret_pp": None, "negative_gain_fraction": 0.05,
                 "negative_gain_magnitude": 5, "runtime_seconds": 2.0},
            ]
        )

        summary = runner._summary(frame)

        paired = summary["paired_comparisons"][0]
        self.assertEqual(paired["matched_origins"], 1)
        self.assertAlmostEqual(paired["coverage_delta_pp_mean"], 5.0)
        self.assertEqual(paired["covered_pickups_delta_mean"], 5.0)


if __name__ == "__main__":
    unittest.main()
