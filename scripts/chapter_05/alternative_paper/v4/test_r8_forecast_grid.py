import unittest
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from r8_forecast_grid import f1_r8_forecast, f2_r8_forecast, f4_r8_forecast


class R8ForecastGridTests(unittest.TestCase):
    def setUp(self):
        self.zone_ids = (1, 2)
        self.origin = pd.Timestamp("2026-05-01")
        first_day = pd.Timestamp("2026-01-01")
        self.daily = {}
        for offset, day in enumerate(pd.date_range(first_day, self.origin + pd.Timedelta(days=5))):
            hours = np.arange(24, dtype=float)[:, None]
            zones = np.arange(2, dtype=float)[None, :]
            self.daily[day] = 20 + offset + hours + 2 * zones

    def test_forecasts_use_only_r8_eligible_dates(self):
        f1, f1_meta = f1_r8_forecast(self.origin, self.daily, self.zone_ids)
        f2, f2_meta = f2_r8_forecast(self.origin, self.daily, self.zone_ids)
        f4, f4_meta = f4_r8_forecast(self.origin, self.daily, self.zone_ids)

        self.assertEqual(f1_meta["source_day"], "2026-04-17")
        self.assertEqual(f2_meta["source_days"], ["2026-04-17", "2026-04-10", "2026-04-03", "2026-03-27"])
        self.assertEqual(f4_meta["availability_cutoff"], "2026-04-23")
        self.assertTrue(all(pd.Timestamp(value) + pd.Timedelta(days=8) <= self.origin
                            for value in f4_meta["training_dates"]))
        self.assertEqual(f1.shape, (24, 2))
        self.assertEqual(f2.shape, (24, 2))
        self.assertEqual(f4.shape, (24, 2))

    def test_future_label_perturbation_does_not_change_forecasts(self):
        baseline = [
            f1_r8_forecast(self.origin, self.daily, self.zone_ids)[0],
            f2_r8_forecast(self.origin, self.daily, self.zone_ids)[0],
            f4_r8_forecast(self.origin, self.daily, self.zone_ids)[0],
        ]
        poisoned = {day: values.copy() for day, values in self.daily.items()}
        for day in poisoned:
            if day >= self.origin - pd.Timedelta(days=7):
                poisoned[day] += 1_000_000

        perturbed = [
            f1_r8_forecast(self.origin, poisoned, self.zone_ids)[0],
            f2_r8_forecast(self.origin, poisoned, self.zone_ids)[0],
            f4_r8_forecast(self.origin, poisoned, self.zone_ids)[0],
        ]
        for expected, actual in zip(baseline, perturbed):
            np.testing.assert_array_equal(expected, actual)

    def test_missing_r8_source_is_na_not_zero_filled(self):
        incomplete = dict(self.daily)
        del incomplete[self.origin - pd.Timedelta(days=21)]
        forecast, metadata = f2_r8_forecast(self.origin, incomplete, self.zone_ids)

        self.assertIsNone(forecast)
        self.assertEqual(metadata["status"], "NA")
        self.assertIn("2026-04-10", metadata["reason"])


if __name__ == "__main__":
    unittest.main()
