"""Regression tests for data contracts and constrained decision policies."""
import sys
import unittest
from pathlib import Path
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
for path in (HERE, HERE / 'legacy_v2'):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from decision import churn, greedy, optimize
from features import FEATURES, build_features
from seasonal_forecasts import forecast_day


class AlternativePaperTests(unittest.TestCase):
    def setUp(self):
        hours = pd.date_range('2026-02-01', '2026-03-10 23:00', freq='h')
        hours = hours[hours != pd.Timestamp('2026-03-08 02:00')]
        self.panel = pd.MultiIndex.from_product([hours, [1, 2]], names=['local_timestamp', 'zone_id']).to_frame(index=False)
        self.panel['snapshot_count'] = np.arange(len(self.panel), dtype=float)

    def test_no_future_features_or_baselines(self):
        origin = pd.Timestamp('2026-03-09')
        altered = self.panel.copy()
        altered.loc[altered.local_timestamp >= origin, 'snapshot_count'] = -10_000
        a, b = build_features(self.panel), build_features(altered)
        pd.testing.assert_frame_equal(a.loc[a.origin == origin, FEATURES].reset_index(drop=True),
                                      b.loc[b.origin == origin, FEATURES].reset_index(drop=True))
        f1 = forecast_day(self.panel.rename(columns={'snapshot_count':'pickup_count'}), origin, [1, 2])
        f2 = forecast_day(altered.rename(columns={'snapshot_count':'pickup_count'}), origin, [1, 2])
        pd.testing.assert_frame_equal(f1, f2)
        joined = a[a.origin == origin].merge(f1, on=['local_timestamp', 'zone_id'])
        for left, right in [('lag_1', 'F0'), ('lag_7', 'F1'), ('weekly_mean', 'F2')]:
            np.testing.assert_allclose(joined[left], joined[right], equal_nan=True)
        gap_row = joined[(joined.local_timestamp.dt.hour == 2) & (joined.zone_id == 1)].iloc[0]
        self.assertTrue(pd.isna(gap_row.F0))

    def test_gap_day_is_not_24h(self):
        with self.assertRaises(ValueError):
            forecast_day(self.panel.rename(columns={'snapshot_count':'pickup_count'}), '2026-03-08', [1, 2])

    def test_matched_budget_and_secondary_churn(self):
        w = np.array([[5, 4, 0], [0, 1, 2], [0, 1, 2]], dtype=float)
        baseline = greedy(w, 2, 1)
        budget = churn(baseline)
        lookahead = greedy(w, 2, 1, budget=budget, initial=baseline[0], lookahead=3)
        result, opt = optimize(w, 2, 1, budget, baseline[0], objective_tolerance=1e-8)
        self.assertEqual(result.status, 0)
        self.assertEqual(result.secondary.status, 0)
        for schedule in (baseline, lookahead, opt):
            np.testing.assert_array_equal(schedule[0], baseline[0])
            self.assertTrue(np.all(schedule.sum(axis=1) == 2))
            self.assertLessEqual(churn(schedule), budget)
            self.assertTrue(np.all(np.logical_and(schedule[1:], ~schedule[:-1]).sum(axis=1) <= 1))
        self.assertGreaterEqual(float((opt*w).sum()) + 1e-8, float((baseline*w).sum()))
    def test_cap_extremes_and_reproducibility(self):
        from evaluate_validation import top_k
        weights = np.array([[8.,7.,1.,0.],[1.,2.,9.,4.],[2.,1.,4.,9.]])
        static = greedy(weights, 2, 0)
        self.assertEqual(churn(static), 0)
        np.testing.assert_array_equal(static[0], static[1])
        unrestricted = greedy(weights, 2, 2)
        hourly = top_k(weights, 2)
        self.assertAlmostEqual(float((weights * unrestricted).sum()), float((weights * hourly).sum()))
        np.testing.assert_array_equal(unrestricted, greedy(weights, 2, 2))

    def test_previous_day_completion_is_respected(self):
        from features_available import build_available_features
        base = self.panel.copy()
        origin = pd.Timestamp('2026-03-09')
        previous = origin - pd.Timedelta(days=1) + pd.Timedelta(hours=23)
        availability = base[['local_timestamp', 'zone_id', 'snapshot_count']].rename(columns={'snapshot_count':'available_count'}).copy()
        mask = (availability.local_timestamp == previous) & (availability.zone_id == 1)
        availability.loc[mask, 'available_count'] = 3
        result = build_available_features(base, availability)
        row = result[(result.local_timestamp == origin + pd.Timedelta(hours=23)) & (result.zone_id == 1)].iloc[0]
        self.assertEqual(row.lag_1, 3)
        gap = result[(result.local_timestamp == origin + pd.Timedelta(hours=2)) & (result.zone_id == 1)].iloc[0]
        self.assertTrue(pd.isna(gap.lag_1))

    def test_missing_availability_is_not_silently_zeroed(self):
        from features_available import build_available_features
        previous = pd.Timestamp('2026-03-08 23:00')
        availability = self.panel[['local_timestamp', 'zone_id', 'snapshot_count']].rename(
            columns={'snapshot_count': 'available_count'}
        )
        availability = availability[~((availability.local_timestamp == previous) & (availability.zone_id == 1))]
        with self.assertRaisesRegex(ValueError, 'availability data is missing'):
            build_available_features(self.panel, availability)

    def test_context_is_unchanged_when_future_counts_change(self):
        from context_ablation import add_context
        origin = pd.Timestamp('2026-03-06')
        availability = self.panel[['local_timestamp', 'zone_id', 'snapshot_count']].rename(
            columns={'snapshot_count': 'available_count'}
        ).copy()
        changed = self.panel.copy()
        changed.loc[changed.local_timestamp >= origin, 'snapshot_count'] += 1000
        changed_available = availability.copy()
        changed_available.loc[changed_available.local_timestamp >= origin, 'available_count'] += 500
        first = add_context(self.panel, availability)
        second = add_context(changed, changed_available)
        pd.testing.assert_frame_equal(
            first[first.origin == origin].reset_index(drop=True),
            second[second.origin == origin].reset_index(drop=True),
        )


class EvaluationTests(unittest.TestCase):
    def test_hourly_top_k_is_upper_bound(self):
        from evaluate_validation import top_k
        y = np.array([[7., 1., 3.], [2., 5., 4.]])
        oracle = top_k(y, 1)
        alternatives = [np.array([[True, False, False], [False, True, False]]),
                        np.array([[False, True, False], [False, False, True]])]
        self.assertEqual((oracle*y).sum(), 12.)
        for schedule in alternatives:
            self.assertGreaterEqual((oracle*y).sum(), (schedule*y).sum())


if __name__ == '__main__':
    unittest.main()
