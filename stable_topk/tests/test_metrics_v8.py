"""Unit tests for canonical V8 metrics, rho_min, sigma-Hysteresis, and inference."""
from __future__ import annotations

import math
import unittest

import numpy as np

from stable_topk import metrics_v8 as m8


class MetricsV8Tests(unittest.TestCase):
    def test_swaps_vs_symdiff_no_factor_of_two_bug(self):
        # T=3, Z=4, K=2:
        # t=0: {0,1}; t=1: {1,2} (1 swap = 1 add + 1 rem, sym_diff = 2); t=2: {1,2} (0 swaps)
        sched = np.array([
            [1, 1, 0, 0],
            [0, 1, 1, 0],
            [0, 1, 1, 0],
        ], dtype=bool)
        y = np.array([
            [10, 10, 1, 1],
            [20, 10, 5, 1],  # t=1 swaps out 0 (20) for 2 (5) -> loss = 15
            [10, 10, 10, 1], # t=2 no swap -> loss = 0
        ], dtype=float)
        c = m8.transition_counts(sched)
        self.assertEqual(c["swaps_per_hour"].tolist(), [1, 0])
        self.assertEqual(c["sym_diff_per_hour"].tolist(), [2, 0])
        self.assertEqual(c["b_sw_total"], 1)
        self.assertEqual(c["sym_diff_total"], 2)

        dm = m8.daily_metrics(sched, y)
        self.assertAlmostEqual(dm["D_d"], 15.0 / 2.0)
        self.assertAlmostEqual(dm["D_active"], 15.0)
        self.assertAlmostEqual(dm["loss_per_swap"], 15.0)
        self.assertEqual(dm["neg_hours"], 1)
        self.assertAlmostEqual(dm["neg_all_pct"], 50.0)
        self.assertAlmostEqual(dm["neg_cond_pct"], 100.0)
        self.assertEqual(dm["is_zero_swap_day"], 0)

    def test_zero_swap_day_and_exact_zero_loss(self):
        sched = np.array([[1, 0], [1, 0], [0, 1]], dtype=bool)
        # t=1: no swap (loss 0); t=2: equal actuals -> exact zero loss (NOT negative)
        y = np.array([[5.0, 1.0], [5.0, 1.0], [7.0, 7.0]])
        dm = m8.daily_metrics(sched, y)
        self.assertEqual(dm["D_d"], 0.0)
        self.assertEqual(dm["D_active"], 0.0)
        self.assertEqual(dm["neg_hours"], 0)
        self.assertEqual(dm["loss_per_swap"], 0.0)

        # Pure zero-swap day
        sched0 = np.array([[1, 0], [1, 0], [1, 0]], dtype=bool)
        dm0 = m8.daily_metrics(sched0, y)
        self.assertEqual(dm0["is_zero_swap_day"], 1)
        self.assertEqual(dm0["D_d"], 0.0)
        self.assertTrue(math.isnan(dm0["D_active"]))
        self.assertTrue(math.isnan(dm0["loss_per_swap"]))
        self.assertTrue(math.isnan(dm0["neg_cond_pct"]))

    def test_topk_tie_break_ascending_zone_id(self):
        scores = np.array([5.0, 10.0, 10.0, 10.0, 1.0])
        sel = m8.select_topk_stable(scores, 2)
        self.assertEqual(np.flatnonzero(sel).tolist(), [1, 2])

    def test_sigma_hysteresis_is_homogeneous_degree_1(self):
        rng = np.random.default_rng(7)
        w = rng.uniform(0, 50, size=(24, 20))
        res = rng.normal(0, 5, size=(28, 24, 20))
        sig = m8.compute_sigma_l1(res)
        init = m8.select_topk_stable(w[0], 5)
        s1 = m8.sigma_hysteresis_greedy(w, sig, 5, 2, init, kappa=0.5)
        for scale in (0.05, 0.2, 5.0):
            s_scaled = m8.sigma_hysteresis_greedy(w * scale, sig * scale, 5, 2, init, kappa=0.5)
            self.assertTrue(np.array_equal(s1, s_scaled), f"failed invariance at scale={scale}")

    def test_rho_min_edge_cases(self):
        # Z_0 = {1}, Z_+ = {0}
        yh = np.array([2.0, 1.0])
        sig = np.array([2.0, 0.0])
        # Atom 0 feasible; atom 1 violates Z_+ by 4 -> d_1 = 4/2 = 2.0 => rho_min = 1.0
        res = np.array([[0.0, 0.0], [-6.0, 0.0]])
        out = m8.compute_rho_min_hour(yh, res, sig)
        self.assertAlmostEqual(out["rho_min"], 1.0)
        # Zero-scale violation -> +inf
        res_bad = np.array([[0.0, 0.0], [0.0, -2.0]])
        out_bad = m8.compute_rho_min_hour(yh, res_bad, sig)
        self.assertTrue(math.isinf(out_bad["rho_min"]))
        # Z_+ empty (all Z_0) and feasible -> rho_min = 0.0
        out_z0 = m8.compute_rho_min_hour(np.array([1.0, 2.0]), np.array([[0.0, -1.0]]), np.array([0.0, 0.0]))
        self.assertEqual(out_z0["rho_min"], 0.0)

    def test_matched_churn_bidirectional_and_holm(self):
        # Example from HOSTILE_REVIEW: +0.7 and -0.7 pass individually, fail pairwise (1.4 > 1.0)
        res = m8.matched_churn_status(25.7, 24.3, 25.0, tol=1.0)
        self.assertFalse(res["matched_confirmatory"])
        res_ok = m8.matched_churn_status(25.4, 24.8, 25.0, tol=1.0)
        self.assertTrue(res_ok["matched_confirmatory"])
        adj = m8.holm_adjust([0.01, 0.04, 0.03, 0.20])
        self.assertAlmostEqual(adj[0], 0.04)
        self.assertAlmostEqual(adj[2], 0.09)
        self.assertAlmostEqual(adj[1], 0.09)
        self.assertAlmostEqual(adj[3], 0.20)


if __name__ == "__main__":
    unittest.main(verbosity=2)
