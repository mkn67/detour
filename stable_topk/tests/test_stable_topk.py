"""Unit tests for `stable_topk` package (WP-AS4)."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

from stable_topk import (
    SwapRiskOptimizer,
    compute_churn,
    negative_gain_metrics,
    solve_greedy_cap,
    solve_hysteresis_for_target_churn,
    validate_schedule,
)
from stable_topk.cli import main as cli_main


class StableTopKTests(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(42)
        self.forecast = np.maximum(rng.uniform(10.0, 100.0, (8, 25)), 0.1)
        self.residuals = rng.normal(0.0, 5.0, (12, 8, 25))

    def test_optimizer_active_set_and_full_feasibility(self):
        opt_full = SwapRiskOptimizer(
            k=5, cap=1, lam=0.5, beta=0.25, window=12, time_limit_ms=5000.0, active_top_n=None
        ).fit(self.residuals)
        opt_act = SwapRiskOptimizer(
            k=5, cap=1, lam=0.5, beta=0.25, window=12, time_limit_ms=5000.0, active_top_n=15
        ).fit(self.residuals)

        r_full = opt_full.solve(self.forecast)
        r_act = opt_act.solve(self.forecast)
        self.assertTrue(r_full.certified)
        self.assertTrue(r_act.certified)
        self.assertFalse(r_full.fallback_used)
        self.assertTrue(validate_schedule(r_full.schedule, r_full.schedule[0], 5, 1))
        self.assertTrue(validate_schedule(r_act.schedule, r_act.schedule[0], 5, 1))

    def test_timeout_or_uncertified_falls_back_cleanly_to_greedy(self):
        uncertified = SimpleNamespace(status=1, x=None, fun=None, mip_dual_bound=None, mip_gap=None, message="time limit")
        opt = SwapRiskOptimizer(
            k=5, cap=1, lam=0.5, beta=0.25, window=12, time_limit_ms=5000.0, active_top_n=None, fallback_on_timeout=True
        ).fit(self.residuals)
        with patch("stable_topk.solver.milp", return_value=uncertified):
            res = opt.solve(self.forecast)
        expected_greedy = solve_greedy_cap(self.forecast, 5, 1)
        self.assertTrue(res.fallback_used)
        self.assertFalse(res.certified)
        self.assertEqual(res.method_used, "greedy_cap_fallback")
        np.testing.assert_array_equal(res.schedule, expected_greedy)
        self.assertTrue(validate_schedule(res.schedule, expected_greedy[0], 5, 1))

    def test_hysteresis_greedy_matches_or_bounds_target_churn(self):
        base = solve_greedy_cap(self.forecast, 5, 2)
        base_churn = compute_churn(base)
        target = max(1, base_churn // 2)
        h_sched, tau = solve_hysteresis_for_target_churn(self.forecast, 5, 2, target)
        self.assertGreaterEqual(tau, 0.0)
        self.assertLessEqual(compute_churn(h_sched), target)
        self.assertTrue(validate_schedule(h_sched, base[0], 5, 2))

    def test_cli_solve(self):
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            np.save(tdir / "f.npy", self.forecast)
            np.save(tdir / "r.npy", self.residuals)
            out_csv = tdir / "sched.csv"
            rc = cli_main(
                [
                    "solve",
                    "--forecast-npy",
                    str(tdir / "f.npy"),
                    "--residuals-npy",
                    str(tdir / "r.npy"),
                    "--k",
                    "5",
                    "--cap",
                    "1",
                    "--output-csv",
                    str(out_csv),
                ]
            )
            self.assertEqual(rc, 0)
            self.assertTrue(out_csv.is_file())

    def test_negative_gain_metrics_exposes_both_denominators(self):
        # T=4 (3 transition slots); t=1 swaps & loses (-5), t=2 swaps & gains (+10), t=3 no swap
        sched = np.array(
            [
                [True, False, False],
                [False, True, False],
                [True, False, False],
                [True, False, False],
            ]
        )
        actual = np.array(
            [
                [10.0, 10.0, 0.0],
                [20.0, 15.0, 0.0],
                [30.0, 20.0, 0.0],
                [30.0, 20.0, 0.0],
            ]
        )
        ng = negative_gain_metrics(sched, actual)
        self.assertEqual(ng["negative_hours"], 1.0)
        self.assertEqual(ng["transition_hours"], 2.0)
        self.assertEqual(ng["total_slots"], 3.0)
        self.assertAlmostEqual(ng["negative_fraction_given_swap"], 0.5)
        self.assertAlmostEqual(ng["negative_fraction_all_slots"], 1.0 / 3.0)
        self.assertAlmostEqual(ng["negative_swap_pickups"], 5.0)


if __name__ == "__main__":
    unittest.main()
