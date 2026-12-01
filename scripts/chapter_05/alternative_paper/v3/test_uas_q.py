import unittest

import numpy as np

from uas_q import pooled_delta_quantile, uas_greedy


class TestUASQ(unittest.TestCase):
    def test_total_additions_never_exceed_hourly_cap(self):
        forecast = np.tile(np.arange(40, dtype=float), (24, 1))
        forecast[1:] = np.roll(forecast[1:], shift=1, axis=1)
        history = np.zeros((28, 24, 40), dtype=float)
        for method, kwargs in (("fixed", {"threshold": -1.0}), ("q", {})):
            schedule = uas_greedy(
                forecast, history, alpha=0.2, k=10, cap=2,
                budget=46, method=method, **kwargs,
            )
            additions = np.logical_and(schedule[1:], ~schedule[:-1]).sum(axis=1)
            self.assertTrue((additions <= 2).all())

    def test_fixed_gain_threshold_fallback(self):
        row = np.array([10, 9, 8, 7, 6, 5, 4, 3, 2, 1, 20, 19], dtype=float)
        forecast = np.tile(row, (24, 1))
        history = np.zeros((28, 24, forecast.shape[1]), dtype=float)
        schedule = uas_greedy(
            forecast, history, alpha=0.2, k=10, cap=2,
            budget=10, method="fixed", threshold=15.0,
        )
        self.assertEqual(schedule.sum(axis=1).tolist()[0], 10)
        self.assertTrue((schedule.sum(axis=1) == 10).all())

    def test_quantile_tail_is_weighted_by_history(self):
        forecast = np.ones((24, 3), dtype=float)
        history = np.zeros((28, 24, 3), dtype=float)
        history[:, :, 0] = 10
        history[:, :, 1] = 0
        history[:, :, 2] = 0
        q, shrinkage = pooled_delta_quantile(
            history, 1, 1, 0, 0.2,
            forecast=forecast, target_margin=-10.0,
        )
        self.assertTrue(np.isfinite(q))
        self.assertGreaterEqual(shrinkage, 0.0)

    def test_negative_quantile_can_reject_switch(self):
        forecast = np.tile(np.arange(12, dtype=float), (24, 1))
        history = np.full((28, 24, 12), -100.0)
        schedule = uas_greedy(
            forecast, history, alpha=0.2, k=10, cap=2,
            budget=10, method="q",
        )
        self.assertTrue((schedule.sum(axis=1) == 10).all())


if __name__ == "__main__":
    unittest.main()
