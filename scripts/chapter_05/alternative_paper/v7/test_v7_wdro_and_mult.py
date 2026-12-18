#!/usr/bin/env python3
"""V7 mathematical regression tests for W1-DRO dual equality and multiplicative residuals."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
V5_SCRIPTS = HERE.parent / "v5"
sys.path.insert(0, str(V5_SCRIPTS))
sys.path.insert(0, str(HERE))

import v7_common as v7  # noqa: E402
from swap_risk_milp import compute_ex_ante_penalty, optimize_swap_risk  # noqa: E402


def _schedule(rng: np.random.Generator, horizon: int, zones: int, k: int) -> np.ndarray:
    sched = np.zeros((horizon, zones), dtype=bool)
    current = rng.choice(zones, size=k, replace=False)
    sched[0, current] = True
    for t in range(1, horizon):
        if rng.random() < 0.65:
            add = rng.choice(np.setdiff1d(np.arange(zones), current), size=1)[0]
            drop = rng.choice(current, size=1)[0]
            current = np.array([z for z in current if z != drop] + [add])
        sched[t, current] = True
    return sched


class TestV7WdroAndMultiplicative(unittest.TestCase):
    def test_01_exact_w1_dual_reformulation(self) -> None:
        rng = np.random.default_rng(20261218)
        m_scen, horizon, zones = 11, 7, 9
        res = rng.normal(loc=-0.4, scale=1.0, size=(m_scen, horizon, zones))
        # Include a zero-sigma coordinate where deviations must vanish under finite c_t.
        res[:, :, 0] = 0.0
        sched = _schedule(rng, horizon, zones, k=3)
        lam, beta = 0.73, 0.25
        rho = beta / (1.0 - beta)
        tilde_lam = lam * (1.0 - beta)

        joint = compute_ex_ante_penalty(sched, res, beta=0.0)
        diag = compute_ex_ante_penalty(sched, res, beta=1.0)
        direct = lam * compute_ex_ante_penalty(sched, res, beta)
        reformulated = tilde_lam * v7.wdro_dual_bound(sched, res, rho)
        self.assertAlmostEqual(direct, reformulated, places=12)
        self.assertAlmostEqual(reformulated, tilde_lam * (joint + rho * diag), places=12)

        # Shift residuals so ALL scenarios at hour t=4 have inactive empirical hinge,
        # then verify the exact single-atom transport sequence Q_delta achieves the dual bound!
        diff_t = sched[4].astype(np.float64) - sched[3].astype(np.float64)
        e_t = rng.normal(loc=0.0, scale=0.3, size=(m_scen, zones))
        e_t[:, 0] = 0.0
        # Ensure -(e_t @ diff_t) < -5.0 on every scenario so SAA_t == 0 initially.
        for s in range(m_scen):
            margin = float(-(e_t[s] @ diff_t))
            if margin > -5.0:
                nz_idx = np.flatnonzero(diff_t)
                for idx in nz_idx:
                    if idx != 0:
                        e_t[s, idx] += (margin + 6.0) * np.sign(diff_t[idx]) / len(nz_idx)
        sigma = np.mean(np.abs(e_t), axis=0)
        self.assertEqual(sigma[0], 0.0)
        lipschitz = float((sigma * np.abs(diff_t)).sum())
        self.assertGreater(lipschitz, 0.0)

        saa = float(np.maximum(0.0, -(e_t @ diff_t)).mean())
        self.assertEqual(saa, 0.0)
        dual_val = saa + rho * lipschitz

        d_star = np.zeros(zones, dtype=np.float64)
        active = sigma > 0
        d_star[active] = -sigma[active] * np.sign(diff_t[active])
        self.assertAlmostEqual(float(np.max(np.abs(d_star[active]) / sigma[active])), 1.0, places=12)
        self.assertEqual(d_star[0], 0.0)

        prev_exp = -1.0
        for delta in (1e-2, 1e-4, 1e-6):
            self.assertLessEqual(delta, 1.0 / m_scen)
            moved_point = e_t[0] + (rho / delta) * d_star
            transport_cost = delta * float(np.max(np.abs(moved_point[active] - e_t[0, active]) / sigma[active]))
            self.assertAlmostEqual(transport_cost, rho, places=10)
            q_exp = (
                (1.0 / m_scen - delta) * max(0.0, float(-(e_t[0] @ diff_t)))
                + delta * max(0.0, float(-(moved_point @ diff_t)))
                + float(np.maximum(0.0, -(e_t[1:] @ diff_t)).sum()) / m_scen
            )
            self.assertLessEqual(q_exp, dual_val + 1e-12)
            self.assertGreaterEqual(q_exp, prev_exp - 1e-12)
            prev_exp = q_exp
        self.assertLess(abs(dual_val - prev_exp), 1e-3)

    def test_02_exact_multiplicative_shock_cancellation(self) -> None:
        rng = np.random.default_rng(7)
        yhat = rng.uniform(1.0, 50.0, size=(24, 263))
        for m in (0.8, 1.3):
            y = m * yhat
            add = v7.make_residual(y, yhat, "e_add")
            m1 = v7.make_residual(y, yhat, "e_mult_m1")
            m2 = v7.make_residual(y, yhat, "e_mult_m2")
            self.assertGreater(np.max(np.abs(add)), 1.0)
            self.assertLess(np.max(np.abs(m1)), 1e-12)
            self.assertLess(np.max(np.abs(m2)), 1e-12)

    def test_03_m2_sign_equivalence(self) -> None:
        rng = np.random.default_rng(11)
        yhat = rng.uniform(1.0, 100.0, size=(24, 40))
        # Noisy positive actuals (not noiseless proportional) to test exact M2 sign identity
        y = rng.uniform(1.0, 100.0, size=(24, 40))
        m_hat = v7.compute_m_hat(y, yhat)
        self.assertTrue(np.all(m_hat > 0.1))
        diff = rng.choice([-1.0, 0.0, 1.0], size=(24, 40), p=[0.25, 0.5, 0.25])
        res_m2 = v7.make_residual(y, yhat, "e_mult_m2")
        for t in range(24):
            lhs = float((y[t] * diff[t]).sum())
            rhs = float(((yhat[t] + res_m2[t]) * diff[t]).sum())
            self.assertEqual(np.sign(lhs), np.sign(rhs))
            self.assertAlmostEqual(lhs, rhs * float(m_hat[t]), places=9)

    def test_04_scale_invariance_of_optimizer(self) -> None:
        rng = np.random.default_rng(2026)
        m_scen, horizon, zones, k, cap, budget = 5, 6, 12, 3, 1, 3
        w = rng.uniform(5.0, 20.0, size=(horizon, zones))
        y_hist = rng.uniform(5.0, 20.0, size=(m_scen, horizon, zones))
        yhat_hist = rng.uniform(5.0, 20.0, size=(m_scen, horizon, zones))
        init = np.zeros(zones, dtype=bool)
        init[np.argsort(-w[0], kind="stable")[:k]] = True
        alpha = 3.7

        for variant in v7.VARIANTS:
            res_v = np.stack([v7.make_residual(y_hist[s], yhat_hist[s], variant) for s in range(m_scen)])
            res_v_scaled = np.stack(
                [v7.make_residual(alpha * y_hist[s], alpha * yhat_hist[s], variant) for s in range(m_scen)]
            )
            _, sched = optimize_swap_risk(
                w, res_v, k, cap, budget, init,
                lam=0.65, beta=0.25, time_limit=20.0, mip_rel_gap=0.0,
                lex_churn_eps=1e-6, active_top_n=None,
            )
            self.assertIsNotNone(sched, msg=f"{variant} returned no schedule")
            _, sched2 = optimize_swap_risk(
                alpha * w, res_v_scaled, k, cap, budget, init,
                lam=0.65, beta=0.25, time_limit=20.0, mip_rel_gap=0.0,
                lex_churn_eps=1e-6, active_top_n=None,
            )
            self.assertIsNotNone(sched2, msg=f"{variant} scaled returned no schedule")
            self.assertTrue(np.array_equal(sched, sched2), msg=f"{variant} not scale invariant")


if __name__ == "__main__":
    unittest.main()
