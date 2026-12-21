#!/usr/bin/env python3
"""Unit tests for the V8 exact DAG-MCF and LP/MILP diagnostic."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, linprog, milp

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run_v8_mcf_and_lp_audit as g1


class V8MCFTests(unittest.TestCase):
    def test_no_self_swaps_and_match_highs_over_random_directional_instances(self):
        rng = np.random.default_rng(4012026)
        checked = 0
        for K, cap in ((1, 1), (2, 1), (2, 2), (3, 1), (3, 2)):
            Z, T = 6, 5
            reward = rng.uniform(0.0, 20.0, size=(T, Z))
            initial = np.zeros(Z, dtype=bool)
            initial[rng.choice(Z, K, replace=False)] = True
            # Directional arc charges include a negative add charge, while each
            # add/remove round trip remains nonnegative as required by Proposition 2.
            gp = rng.uniform(-0.15, 0.25, size=(T - 1, Z))
            gm = rng.uniform(0.2, 0.7, size=(T - 1, Z))
            gm = np.maximum(gm, -gp + 0.05)
            gh = rng.uniform(0.0, 0.15, size=T - 1)
            dag = g1.solve_dag_mcf(reward, initial, cap, gp, gm, gh)
            mip = g1.solve_highs_milp(reward, initial, cap, gp, gm, gh, None, time_limit=30.0, lexicographic=True)
            self.assertEqual([], dag["self_swaps"], msg=f"self-swap in K={K}, c={cap}")
            self.assertLessEqual(abs(dag["objective"] - mip["objective"]), 1e-8)
            self.assertEqual(int(dag["swaps"].sum()), int(mip["swaps"].sum()))
            lp = g1.solve_lp(reward, initial, cap, gp, gm, gh, None)
            self.assertLessEqual(abs(lp["objective"] - mip["objective"]), 1e-8)
            checked += 1
        self.assertEqual(5, checked)

    def test_bsw_counterexample_values_and_subdeterminant(self):
        A = np.array([
            [1, 0, -1, 0], [-1, 0, -1, 0], [-1, 1, 0, -1], [1, -1, 0, -1],
            [0, 0, 1, 1], [1, 0, 0, 0], [0, 1, 0, 0], [-1, 0, 0, 0],
            [0, -1, 0, 0], [0, 0, -1, 0], [0, 0, 0, -1],
        ], dtype=float)
        b = np.array([0, 0, 0, 0, 1, 1, 1, 0, 0, 0, 0], dtype=float)
        c = np.array([1, -1, 0, 0], dtype=float)
        lp = linprog(-c, A_ub=A, b_ub=b, bounds=[(0, 1)] * 4, method="highs")
        self.assertTrue(lp.success, lp.message)
        v_lp = 1.0 - float(lp.fun)
        ip = milp(-c, integrality=np.array([1, 1, 0, 0]), bounds=Bounds(np.zeros(4), np.ones(4)),
                  constraints=LinearConstraint(A, -np.inf, b), options={"mip_rel_gap": 0.0})
        self.assertEqual(0, ip.status, ip.message)
        self.assertLessEqual(float(ip.mip_gap), 1e-8)
        v_ip = 1.0 - float(ip.fun)
        det = int(round(abs(np.linalg.det(A[:4, :]))))
        self.assertAlmostEqual(1.5, v_lp, places=8)
        self.assertAlmostEqual(1.0, v_ip, places=8)
        self.assertAlmostEqual(0.5, v_lp - v_ip, places=8)
        self.assertEqual(4, det)
        # Verify the 5x5 witness B_5 directly inside DAG-MCF + B_sw (row 5 is BUDGET).
        B5 = np.array([
            [-1,  1,  0,  0,  0],
            [ 0, -1,  1,  0,  0],
            [ 0,  0, -1,  1,  0],
            [ 0,  0,  0, -1,  1],
            [ 1,  0,  0,  0,  1],
        ], dtype=float)
        det_b5 = int(round(np.linalg.det(B5)))
        self.assertEqual(2, det_b5)
        # Verify same fractional LP / IP gap in the actual DAG-MCF + B_sw=1 formulation.
        reward = np.array([[0.0, 0.0], [0.0, 1.0], [1.0, 0.0]])
        init = np.array([True, False])
        lp_mcf = g1.solve_lp(reward, init, 1, np.zeros((2, 2)), np.zeros((2, 2)), np.zeros(2), b_sw=1)
        ip_mcf = g1.solve_highs_milp(reward, init, 1, np.zeros((2, 2)), np.zeros((2, 2)), np.zeros(2), b_sw=1)
        self.assertAlmostEqual(1.5, lp_mcf["objective"], places=8)
        self.assertAlmostEqual(1.0, ip_mcf["objective"], places=8)
        print(f"B_sw counterexample: V^LP={v_lp:.8g}, V^IP={v_ip:.8g}, gap={v_lp-v_ip:.8g}, |det A'|={det}, det(B_5)={det_b5}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
