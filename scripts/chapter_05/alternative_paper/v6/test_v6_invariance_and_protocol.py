#!/usr/bin/env python3
"""Unit tests for V6 Proposition 2 (scale invariance) and protocol/hysteresis logic."""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[3]
V3_SCRIPTS = HERE.parent / "v3"
V5_SCRIPTS = HERE.parent / "v5"
for p in (HERE, V3_SCRIPTS, V5_SCRIPTS):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import decision_certified  # noqa: E402
from run_v6_frontier_sweep import hysteresis_greedy, optimize_weighted_cost_milp  # noqa: E402
from swap_risk_milp import is_certified, optimize_swap_risk  # noqa: E402


class TestV6ScaleInvarianceAndProtocol(unittest.TestCase):
    def test_proposition2_scale_invariance_vs_const_cost(self) -> None:
        rng = np.random.default_rng(20261217)
        t_horizon, zones, k, cap = 8, 25, 5, 2
        w = rng.uniform(10.0, 50.0, size=(t_horizon, zones))
        res = rng.normal(0.0, 8.0, size=(14, t_horizon, zones))
        init = np.zeros(zones, dtype=bool)
        init[np.argsort(-w[0], kind="stable")[:k]] = True
        budget = decision_certified.churn(decision_certified.greedy(w, k, cap, initial=init))

        alpha = 10.0
        w_scaled = alpha * w
        res_scaled = alpha * res

        # 1. Swap-Risk (beta=0.25) is invariant under positive uniform scaling
        r_sr1, s_sr1 = optimize_swap_risk(w, res, k, cap, budget, init, lam=0.5, beta=0.25, lex_churn_eps=1e-6)
        r_sr2, s_sr2 = optimize_swap_risk(w_scaled, res_scaled, k, cap, budget, init, lam=0.5, beta=0.25, lex_churn_eps=1e-6)
        self.assertTrue(is_certified(r_sr1, s_sr1) and is_certified(r_sr2, s_sr2))
        self.assertTrue(np.array_equal(s_sr1, s_sr2))

        # 2. Pure Diag L1 (beta=1.0) is invariant under positive uniform scaling
        r_dl1, s_dl1 = optimize_swap_risk(w, res, k, cap, budget, init, lam=0.25, beta=1.0, lex_churn_eps=1e-6)
        r_dl2, s_dl2 = optimize_swap_risk(w_scaled, res_scaled, k, cap, budget, init, lam=0.25, beta=1.0, lex_churn_eps=1e-6)
        self.assertTrue(is_certified(r_dl1, s_dl1) and is_certified(r_dl2, s_dl2))
        self.assertTrue(np.array_equal(s_dl1, s_dl2))

        # 3. Proportional ConstCost (kappa * w) is invariant under positive uniform scaling
        r_pr1, s_pr1 = optimize_weighted_cost_milp(w, k, cap, budget, init, 0.08 * w[1:], lex_churn_eps=1e-6)
        r_pr2, s_pr2 = optimize_weighted_cost_milp(w_scaled, k, cap, budget, init, 0.08 * w_scaled[1:], lex_churn_eps=1e-6)
        self.assertTrue(is_certified(r_pr1, s_pr1) and is_certified(r_pr2, s_pr2))
        self.assertTrue(np.array_equal(s_pr1, s_pr2))

        # 4. Fixed-gamma ConstCost is NOT invariant when gamma=30 stays unscaled
        c_mat = np.full((t_horizon - 1, zones), 30.0)
        r_cc1, s_cc1 = optimize_weighted_cost_milp(w, k, cap, budget, init, c_mat, lex_churn_eps=1e-6)
        r_cc2, s_cc2 = optimize_weighted_cost_milp(w_scaled, k, cap, budget, init, c_mat, lex_churn_eps=1e-6)
        self.assertTrue(is_certified(r_cc1, s_cc1) and is_certified(r_cc2, s_cc2))
        self.assertFalse(np.array_equal(s_cc1, s_cc2))
        self.assertGreaterEqual(decision_certified.churn(s_cc2), decision_certified.churn(s_cc1))

    def test_hysteresis_tau_zero_equals_greedy(self) -> None:
        rng = np.random.default_rng(7)
        w = rng.uniform(10.0, 100.0, size=(24, 30))
        init = np.zeros(30, dtype=bool)
        init[np.argsort(-w[0], kind="stable")[:10]] = True
        g = decision_certified.greedy(w, 10, 2, initial=init)
        h0 = hysteresis_greedy(w, 10, 2, init, tau=0.0)
        self.assertTrue(np.array_equal(g, h0))

    def test_protocol_json_valid(self) -> None:
        p = REPO_ROOT / "chapters/05_conclusion_future_work/alternative_paper/v6/protocol_v6_frontier_frozen.json"
        spec = json.loads(p.read_text(encoding="utf-8"))
        self.assertEqual(spec["expected_git_tag"], "v6-frontier-mechanism-frozen")
        self.assertEqual(spec["scientific_status"], "POST_HOC_FRONTIER_AND_MECHANISM_AUDIT")


if __name__ == "__main__":
    unittest.main()
