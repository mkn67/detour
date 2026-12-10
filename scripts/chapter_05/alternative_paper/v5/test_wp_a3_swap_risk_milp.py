#!/usr/bin/env python3
"""Unit tests for Shrinkage Swap-Risk MILP (WP-A3)."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "v3"))

import decision_certified
from swap_risk_milp import (
    compute_ex_ante_penalty,
    compute_ex_post_downside,
    is_certified,
    optimize_swap_risk,
)


class TestSwapRiskMilp(unittest.TestCase):
    def test_lambda_zero_matches_nominal_milp(self):
        rng = np.random.default_rng(42)
        w = rng.uniform(10.0, 100.0, size=(6, 12))
        res = rng.normal(0.0, 5.0, size=(10, 6, 12))
        init = np.zeros(12, dtype=bool)
        init[np.argsort(-w[0])[:3]] = True
        g = decision_certified.greedy(w, 3, 1, initial=init)
        b = decision_certified.churn(g)

        r_nom, s_nom = decision_certified.optimize(w, 3, 1, b, init)
        r_sr, s_sr = optimize_swap_risk(w, res, 3, 1, b, init, lam=0.0, beta=0.5)
        self.assertTrue(is_certified(r_sr, s_sr))
        self.assertAlmostEqual((w * s_nom).sum(), (w * s_sr).sum(), places=6)
        self.assertEqual(decision_certified.churn(s_nom), decision_certified.churn(s_sr))

    def test_additive_common_shock_cancels_when_beta_zero(self):
        rng = np.random.default_rng(7)
        w = rng.uniform(10.0, 100.0, size=(5, 10))
        # Pure additive common citywide shock mu_{s,t} identical across all zones
        mu = rng.normal(0.0, 20.0, size=(12, 5, 1))
        res = np.broadcast_to(mu, (12, 5, 10)).copy()
        init = np.zeros(10, dtype=bool)
        init[:3] = True
        g = decision_certified.greedy(w, 3, 2, initial=init)
        b = decision_certified.churn(g)
        r_sr, s_sr = optimize_swap_risk(w, res, 3, 2, b, init, lam=1.0, beta=0.0)
        self.assertTrue(is_certified(r_sr, s_sr))
        # Since |In_t| == |Out_t|, pure additive shock must yield zero joint downside penalty
        pen = compute_ex_ante_penalty(s_sr, res, beta=0.0)
        self.assertAlmostEqual(pen, 0.0, places=9)

    def test_objective_matches_independent_recomputation(self):
        rng = np.random.default_rng(123)
        w = rng.uniform(5.0, 50.0, size=(6, 10))
        res = rng.normal(0.0, 8.0, size=(14, 6, 10))
        init = np.zeros(10, dtype=bool)
        init[np.argsort(-w[0])[:3]] = True
        g = decision_certified.greedy(w, 3, 2, initial=init)
        b = decision_certified.churn(g)
        for beta in (0.0, 0.25, 0.5, 1.0):
            r_sr, s_sr = optimize_swap_risk(w, res, 3, 2, b, init, lam=0.75, beta=beta)
            self.assertTrue(is_certified(r_sr, s_sr))
            expected_j1 = float((w * s_sr).sum()) - 0.75 * compute_ex_ante_penalty(s_sr, res, beta)
            self.assertAlmostEqual(-float(r_sr.fun), expected_j1, places=5)

    def test_ex_post_downside_sign(self):
        sched = np.array([[1, 1, 0, 0], [1, 0, 1, 0]], dtype=bool)
        # Zone 2 entered (+1), Zone 1 exited (-1)
        # If e_real[1, 2] = -10, e_real[1, 1] = +5 => xi = -15 => downside = 15
        e_real = np.array([[0, 0, 0, 0], [0, 5.0, -10.0, 0]])
        self.assertAlmostEqual(compute_ex_post_downside(sched, e_real), 15.0)
        # If xi > 0 => downside = 0
        e_pos = np.array([[0, 0, 0, 0], [0, -5.0, 10.0, 0]])
        self.assertAlmostEqual(compute_ex_post_downside(sched, e_pos), 0.0)


if __name__ == "__main__":
    unittest.main()
