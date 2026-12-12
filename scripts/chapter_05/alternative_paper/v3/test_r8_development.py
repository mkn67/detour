import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from r8_development import (
    FORECAST_LAGS,
    _policy_scenario_sets,
    _scale_fit_calibrate,
    available_history,
    build_r8_forecast,
)


class TestR8Development(unittest.TestCase):
    def test_forecast_uses_only_allowed_same_weekday_labels(self):
        origin = pd.Timestamp("2026-02-10")
        zone_ids = (1, 2, 3)
        cubes = {}
        for day_index in range(50):
            day = pd.Timestamp("2026-01-01") + pd.Timedelta(days=day_index)
            cubes[day] = np.full((24, len(zone_ids)), day_index, dtype=float)

        forecast, source_days = build_r8_forecast(origin, cubes, zone_ids)
        expected_indices = [
            (origin - pd.Timedelta(days=lag) - pd.Timestamp("2026-01-01")).days
            for lag in FORECAST_LAGS
        ]
        self.assertEqual(source_days, tuple(origin - pd.Timedelta(days=x) for x in FORECAST_LAGS))
        self.assertTrue(all(day + pd.Timedelta(days=8) <= origin for day in source_days))
        np.testing.assert_array_equal(
            forecast, np.full((24, 3), np.mean(expected_indices), dtype=float)
        )

        poisoned = {day: values.copy() for day, values in cubes.items()}
        for day in (
            origin,
            origin - pd.Timedelta(days=7),
            origin + pd.Timedelta(days=1),
        ):
            poisoned[day][:] = -999_999
        changed, changed_sources = build_r8_forecast(origin, poisoned, zone_ids)
        np.testing.assert_array_equal(changed, forecast)
        self.assertEqual(changed_sources, source_days)

    def test_missing_eligible_source_fails_without_zero_filling(self):
        origin = pd.Timestamp("2026-05-01")
        zone_ids = (1, 2)
        source_days = [origin - pd.Timedelta(days=lag) for lag in FORECAST_LAGS]
        cubes = {day: np.ones((24, 2)) for day in source_days}
        del cubes[source_days[2]]
        with self.assertRaisesRegex(ValueError, "missing complete source day"):
            build_r8_forecast(origin, cubes, zone_ids)

    def test_residual_history_excludes_labels_not_yet_available(self):
        first = pd.Timestamp("2026-01-01")
        origin = first + pd.Timedelta(days=48)
        residuals = {
            first + pd.Timedelta(days=i): np.full((24, 3), i, dtype=float)
            for i in range(49)
        }
        selected = available_history(origin, residuals)
        self.assertIsNotNone(selected)
        chosen_days, history = selected
        self.assertEqual(len(chosen_days), 28)
        self.assertTrue(
            all(day + pd.Timedelta(days=8) <= origin for day in chosen_days)
        )

        poisoned = {day: values.copy() for day, values in residuals.items()}
        for day in list(poisoned):
            if day + pd.Timedelta(days=8) > origin:
                poisoned[day][:] = -1_000_000
        selected_after = available_history(origin, poisoned)
        self.assertEqual(selected_after[0], chosen_days)
        np.testing.assert_array_equal(selected_after[1], history)

        forecast = np.arange(24 * 3, dtype=float).reshape(24, 3)
        before, _ = _policy_scenario_sets(forecast, history, 8, 20261129)
        after, _ = _policy_scenario_sets(
            forecast, selected_after[1], 8, 20261129
        )
        for regime in before:
            np.testing.assert_array_equal(before[regime], after[regime])

    def test_scale_adjustment_uses_fit_center_and_calibration_scale(self):
        fit = np.arange(21 * 24 * 2, dtype=float).reshape(21, 24, 2)
        calibration = 3 * fit[:7] + 4
        adjusted, ratio = _scale_fit_calibrate(fit, calibration)
        fit_mean = fit.mean(axis=0)
        fit_scale = np.sqrt(np.mean((fit - fit_mean) ** 2))
        calibration_mean = calibration.mean(axis=0)
        calibration_scale = np.sqrt(
            np.mean((calibration - calibration_mean) ** 2)
        )
        self.assertAlmostEqual(ratio, calibration_scale / fit_scale)
        np.testing.assert_allclose(
            adjusted, fit_mean[None, ...] + ratio * (fit - fit_mean[None, ...])
        )
        with self.assertRaisesRegex(ValueError, "zero fit scale"):
            _scale_fit_calibrate(np.ones((21, 24, 2)), calibration)


if __name__ == "__main__":
    unittest.main()
