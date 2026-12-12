import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from scenario_quality_audit import (
    METHODS,
    generate_scenarios,
    mean_within_hour_group_correlation,
    score_ensemble,
    select_available_history,
)


class ScenarioQualityTests(unittest.TestCase):
    def test_r8_filter_ignores_not_yet_available_residuals(self):
        dates = pd.date_range("2026-03-01", periods=45, freq="D")
        history = pd.DataFrame(
            np.arange(45, dtype=float)[:, None], index=dates, columns=["zone"]
        )
        origin = dates[35] + pd.Timedelta(days=8)
        expected = select_available_history(origin, history, window=28)
        changed = history.copy()
        changed.loc[changed.index + pd.Timedelta(days=8) > origin, "zone"] = 1e12
        actual = select_available_history(origin, changed, window=28)
        pd.testing.assert_frame_equal(expected, actual)
        self.assertEqual(len(expected), 28)
        self.assertTrue(
            (expected.index + pd.Timedelta(days=8) <= origin).all()
        )
        self.assertIsNone(select_available_history(dates[10], history, 28))

    def test_scenario_methods_keep_shape_and_score_finite_inputs(self):
        rng = np.random.default_rng(20261129)
        hours = range(24)
        zones = range(1, 264)
        columns = pd.MultiIndex.from_product(
            [hours, zones], names=["hour", "zone_id"]
        )
        history = pd.DataFrame(
            rng.normal(0, 1, size=(28, len(columns))),
            index=pd.date_range("2026-05-01", periods=28),
            columns=columns,
        )
        prediction = pd.Series(5.0, index=columns)
        actual = np.full((24, 263), 5.0)
        group_indices = [np.arange(group, 263, 6) for group in range(6)]
        for method in METHODS:
            with self.subTest(method=method):
                raw, scenarios, forecast = generate_scenarios(
                    history, prediction, 10, 20261129, method
                )
                self.assertEqual(scenarios.shape, (10, 24, 263))
                self.assertTrue(np.all(scenarios >= 0))
                metrics = score_ensemble(
                    raw,
                    scenarios,
                    forecast,
                    actual,
                    history.to_numpy().reshape(28, 24, 263),
                    group_indices,
                )
                self.assertGreaterEqual(metrics["cell_coverage"], 0)
                self.assertGreaterEqual(
                    metrics["hourly_total_coverage"], 0
                )
                self.assertGreaterEqual(metrics["group_total_coverage"], 0)
                self.assertTrue(np.isfinite(metrics["energy_score_normalized"]))

    def test_eligible_missing_history_fails_instead_of_imputing(self):
        dates = pd.date_range("2026-03-01", periods=35, freq="D")
        history = pd.DataFrame({"zone": np.ones(35)}, index=dates)
        origin = dates[-1] + pd.Timedelta(days=8)
        history.loc[dates[-1], "zone"] = np.nan
        with self.assertRaisesRegex(ValueError, "missing values"):
            select_available_history(origin, history, window=28)

    def test_group_correlation_keeps_pairs_when_other_groups_are_constant(self):
        values = np.array(
            [
                [[9, 0, 0]],
                [[9, 1, 2]],
                [[9, 2, 4]],
                [[9, 3, 6]],
            ],
            dtype=float,
        )
        mean, hours_used, pairs_used = mean_within_hour_group_correlation(values)
        self.assertAlmostEqual(mean, 1.0)
        self.assertEqual(hours_used, 1)
        self.assertEqual(pairs_used, 1)

        missing, missing_hours, missing_pairs = (
            mean_within_hour_group_correlation(np.ones((4, 1, 3)))
        )
        self.assertIsNone(missing)
        self.assertEqual(missing_hours, 0)
        self.assertEqual(missing_pairs, 0)


if __name__ == "__main__":
    unittest.main()
