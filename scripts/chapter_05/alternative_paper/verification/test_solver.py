#!/usr/bin/env python3
"""Comprehensive unit tests for V9.5 solver and causal data loader.

Covers:
  1. Compact LP <-> exact DAG-MCF equivalence (including negative gamma_plus with A1).
  2. Proposition 1 witness (K=1, T=3, m=2, Z=2, c=1, B=1, |det B_5| = 2, tight bound).
  3. Theorem 1 & Corollary 1 verification on 50 random + structured fractional instances.
  4. Zero-leakage data loader verification (NYC 2025 HVFHV/Yellow + London 2025).
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
PKG = HERE.parent
ROOT = HERE.parents[3]
if str(PKG) not in sys.path:
    sys.path.insert(0, str(PKG))

from core.chord_cycle_solver import (  # noqa: E402
    CompactTopKModel,
    conformal_cycle_decomposition,
    flow_to_schedule,
    lift_schedule_to_dag_flow,
    solve_full_frontier,
    solve_single_B,
    verify_schedule_feasibility,
)
from core.data_loader import (  # noqa: E402
    DST_SKIP_2025,
    build_causal_bundles,
    load_london_2025_daily,
    load_nyc_2025_daily,
    select_topk_deterministic,
)
from core.dag_mcf_exact import solve_dag_mcf  # noqa: E402


class TestCompactLPAndDAGMCF(unittest.TestCase):
    def test_exact_equivalence_and_zero_self_swaps(self) -> None:
        rng = np.random.default_rng(20261223)
        for trial in range(15):
            T = int(rng.integers(4, 9))
            Z = int(rng.integers(4, 10))
            K = int(rng.integers(1, min(4, Z)))
            cap = int(rng.integers(1, K + 1))
            reward = rng.uniform(0.0, 20.0, size=(T, Z))
            init = np.zeros(Z, dtype=bool)
            init[rng.choice(Z, size=K, replace=False)] = True

            if trial % 3 == 0:
                # Explicitly test negative gamma_plus with gamma_plus + gamma_minus >= 0 and gamma_hub >= 0.
                gp = rng.uniform(-1.5, 1.5, size=(T - 1, Z))
                gm = np.maximum(0.0, -gp) + rng.uniform(0.0, 2.0, size=(T - 1, Z))
                gh = rng.uniform(0.0, 1.5, size=(T - 1,))
            elif trial % 3 == 1:
                gp = np.zeros((T - 1, Z))
                gm = np.zeros((T - 1, Z))
                gh = np.zeros(T - 1)
            else:
                gp = rng.uniform(0.0, 2.0, size=(T - 1, Z))
                gm = rng.uniform(0.0, 2.0, size=(T - 1, Z))
                gh = rng.uniform(0.0, 2.0, size=(T - 1,))

            mcf = solve_dag_mcf(reward, init, cap, gamma_plus=gp, gamma_minus=gm, gamma_hub=gh)
            self.assertEqual(len(mcf["self_swaps"]), 0, f"DAG-MCF had self-swaps: {mcf['self_swaps']}")

            model = CompactTopKModel(reward, init, cap, gamma_plus=gp, gamma_minus=gm, gamma_hub=gh)
            lp = model.solve_tu_lp(gamma=0.0)
            self.assertLessEqual(lp["max_frac"], 1e-7)
            self.assertLessEqual(abs(lp["value"] - mcf["objective"]), 1e-8)

            plp = model.make_persistent_lp()
            hlp = plp.solve(gamma=0.0)
            self.assertLessEqual(hlp["max_frac"], 1e-7)
            self.assertLessEqual(abs(hlp["value"] - lp["value"]), 1e-8)
            self.assertLessEqual(abs(hlp["value"] - mcf["objective"]), 1e-8)

            f_lp = lift_schedule_to_dag_flow(hlp["schedule"])
            _, self_sw = flow_to_schedule(f_lp, T, Z)
            self.assertEqual(self_sw, 0)

    def test_zero_cost_vertex_integrality_with_flow_exact_constraint(self) -> None:
        # Degenerate zero-charge tie example where a + r <= 1 admits fractional vertex x_1=(0, 1/2, 1/2).
        reward = np.array(
            [
                [0.0, 0.0, 0.0],
                [0.0, 1.0, 1.0],
                [0.0, 1.0, 0.0],
            ],
            dtype=np.float64,
        )
        init = np.array([True, False, False], dtype=bool)
        model = CompactTopKModel(reward, init, cap=1)
        lp = model.solve_tu_lp(gamma=0.0)
        hlp = model.make_persistent_lp().solve(gamma=0.0)
        self.assertLessEqual(lp["max_frac"], 1e-7)
        self.assertLessEqual(hlp["max_frac"], 1e-7)
        self.assertAlmostEqual(lp["value"], 2.0, places=9)
        self.assertAlmostEqual(hlp["value"], 2.0, places=9)

        # Also check 30 random 0/1 zero-charge instances.
        rng = np.random.default_rng(20261225)
        for _ in range(30):
            T, Z, K, cap = 6, 6, 2, 1
            w = rng.integers(0, 2, size=(T, Z)).astype(np.float64)
            init_r = np.zeros(Z, dtype=bool)
            init_r[:K] = True
            m = CompactTopKModel(w, init_r, cap)
            r1 = m.solve_tu_lp(gamma=0.0)
            r2 = m.make_persistent_lp().solve(gamma=0.0)
            self.assertLessEqual(r1["max_frac"], 1e-7)
            self.assertLessEqual(r2["max_frac"], 1e-7)
            self.assertAlmostEqual(r1["value"], r2["value"], delta=1e-8)

    def test_persistent_highspy_frontier_and_milp_match_scipy(self) -> None:
        rng = np.random.default_rng(777)
        for _ in range(5):
            T, Z, K, cap = 8, 12, 3, 2
            reward = rng.uniform(0.0, 50.0, size=(T, Z))
            init = select_topk_deterministic(reward[0], K)
            model = CompactTopKModel(reward, init, cap)
            fr_h = solve_full_frontier(model, backend="highspy")
            fr_s = solve_full_frontier(model, backend="scipy")
            self.assertTrue(np.allclose(fr_h["v_lp"], fr_s["v_lp"], atol=1e-7, rtol=1e-8))
            pm = model.make_persistent_milp()
            for B in (1, 3, 6):
                mh = pm.solve(B)
                mh_ws = pm.solve(B, warm_start_schedule=fr_h["rounded"][B]["schedule"])
                ms = model.solve_budgeted_milp(B)
                self.assertAlmostEqual(mh["value"], ms["value"], delta=1e-7 * max(1.0, abs(ms["value"])))
                self.assertAlmostEqual(mh_ws["value"], ms["value"], delta=1e-7 * max(1.0, abs(ms["value"])))


class TestProposition1Witness(unittest.TestCase):
    def test_b5_witness_and_tight_theorem1_bound(self) -> None:
        B5 = np.array(
            [
                [-1, 1, 0, 0, 0],
                [0, -1, 1, 0, 0],
                [0, 0, -1, 1, 0],
                [0, 0, 0, -1, 1],
                [1, 0, 0, 0, 1],
            ],
            dtype=float,
        )
        self.assertAlmostEqual(abs(float(np.linalg.det(B5))), 2.0, places=12)

        reward = np.array([[0.0, 0.0], [0.0, 1.0], [1.0, 0.0]])
        init = np.array([True, False])
        model = CompactTopKModel(reward, init, cap=1)

        lp1 = model.solve_budgeted_lp(1)
        milp1 = model.solve_budgeted_milp(1)
        self.assertAlmostEqual(lp1["value"], 1.5, places=9)
        self.assertAlmostEqual(milp1["value"], 1.0, places=9)
        self.assertTrue(lp1["fractional"])

        fr = solve_full_frontier(model)
        self.assertAlmostEqual(fr["v_lp"][1], 1.5, places=9)
        self.assertAlmostEqual(fr["gamma_left"][1], 0.5, places=9)
        r1 = fr["rounded"][1]
        self.assertAlmostEqual(r1["value"], 1.0, places=9)
        self.assertEqual(r1["swaps"], 0)
        # Tightness at m = 2: gap == gamma* * (m - 1) == 0.5 * 1 == 0.5.
        bound = r1["gamma_left"] * (model.m - 1)
        self.assertAlmostEqual(fr["v_lp"][1] - r1["value"], bound, places=9)


def make_chained_b5_instance(n_gadgets: int, seed: int = 0) -> tuple[np.ndarray, np.ndarray, int]:
    """Chain n_gadgets copies of Proposition 1's B5 gadget (T = 2*n_gadgets + 1, Z = 2, K = 1, c = 1)."""
    rng = np.random.default_rng(seed)
    T = 2 * n_gadgets + 1
    Z = 2
    reward = np.zeros((T, Z), dtype=np.float64)
    for g in range(n_gadgets):
        bump = 1.0 + float(rng.uniform(0.0, 0.25))
        reward[2 * g + 1, 1] = bump
        reward[2 * g + 2, 0] = bump
    init = np.array([True, False], dtype=bool)
    return reward, init, 1


class TestTheorem1AndCorollary1(unittest.TestCase):
    def test_50_random_and_structured_fractional_instances(self) -> None:
        rng = np.random.default_rng(42)
        n_fractional_seen = 0
        for idx in range(50):
            if idx < 10:
                n_g = 2 + (idx % 4)  # m in {4, 6, 8, 10}
                reward, init, cap = make_chained_b5_instance(n_g, seed=100 + idx)
                gp = gm = None
                gh = None
            else:
                T = int(rng.integers(4, 10))
                Z = int(rng.integers(4, 12))
                K = int(rng.integers(1, min(4, Z)))
                cap = int(rng.integers(1, min(3, K) + 1))
                reward = rng.uniform(0.0, 10.0, size=(T, Z))
                init = select_topk_deterministic(rng.uniform(0.0, 1.0, size=Z), K)
                if idx % 2 == 0:
                    gp = rng.uniform(0.0, 0.5, size=(T - 1, Z))
                    gm = rng.uniform(0.0, 0.5, size=(T - 1, Z))
                    gh = rng.uniform(0.0, 0.4, size=(T - 1,))
                else:
                    gp = gm = None
                    gh = None

            model = CompactTopKModel(reward, init, cap, gamma_plus=gp, gamma_minus=gm, gamma_hub=gh)
            fr = solve_full_frontier(model, round_all_B=True)
            m = model.m
            max_b = m * cap

            for B in range(max_b + 1):
                lp_direct = model.solve_budgeted_lp(B)
                if lp_direct["fractional"]:
                    n_fractional_seen += 1
                self.assertAlmostEqual(
                    lp_direct["value"],
                    fr["v_lp"][B],
                    delta=1e-7 * max(1.0, abs(lp_direct["value"])),
                    msg=f"Lagrangian duality mismatch at idx={idx}, B={B}",
                )

                r = fr["rounded"][B]
                verify_schedule_feasibility(r["schedule"], init, cap, budget=B)
                self.assertEqual(r["self_swaps"], 0)
                gap_actual = fr["v_lp"][B] - r["value"]
                self.assertGreaterEqual(gap_actual, -1e-7 * max(1.0, abs(fr["v_lp"][B])))

                # Verify exact identity V_LP(B) - V(x_hat) == gamma*(B - s(x_hat))
                g_left = fr["gamma_left"][B] if B > 0 else 0.0
                if np.isfinite(g_left):
                    expected_gap = g_left * (B - r["swaps"])
                    self.assertAlmostEqual(
                        gap_actual,
                        expected_gap,
                        delta=1e-6 * max(1.0, abs(fr["v_lp"][B])),
                        msg=f"Gap identity mismatch idx={idx}, B={B}",
                    )
                    if r["max_pos_ds"] > 0:
                        self.assertLessEqual(
                            gap_actual,
                            g_left * (r["max_pos_ds"] - 1) + 1e-6 * max(1.0, abs(fr["v_lp"][B])),
                        )
                    self.assertLessEqual(
                        gap_actual,
                        g_left * (m - 1) + 1e-6 * max(1.0, abs(fr["v_lp"][B])),
                    )

                # Corollary 1 soft-budget bound
                self.assertLessEqual(r["soft_budget_dev"], m // 2)

                # Weak duality vs exact HiGHS MILP (check subset of budgets for speed)
                if B in {0, 1, max(1, B)} and (idx < 18 or B % 2 == 1):
                    milp_res = model.solve_budgeted_milp(B)
                    self.assertLessEqual(r["value"], milp_res["value"] + 1e-7 * max(1.0, abs(milp_res["value"])))
                    self.assertLessEqual(milp_res["value"], r["ub_weak_dual"] + 1e-6 * max(1.0, abs(milp_res["value"])))

            # Verify solve_single_B agrees on a middle budget.
            if fr["s_max"] >= 2:
                b_mid = fr["s_max"] // 2
                sb = solve_single_B(model, b_mid)
                verify_schedule_feasibility(sb["schedule"], init, cap, budget=b_mid)
                self.assertAlmostEqual(
                    sb["ub_weak_dual"],
                    fr["v_lp"][b_mid],
                    delta=1e-6 * max(1.0, abs(fr["v_lp"][b_mid])),
                )
        self.assertGreater(n_fractional_seen, 0, "Expected fractional LP instances in chained-B5 stress tests")
        print(f"  [TestTheorem1AndCorollary1] Verified 50 instances ({n_fractional_seen} fractional B-values seen).")


_CACHE_DIR = ROOT / "data" / "benchmarks" / "alternative_pickup_hotspots" / "cache"
_HAS_LOCAL_CACHE = all(
    (_CACHE_DIR / name).is_file()
    for name in (
        "hvfhv_2025_hourly_zone_counts.parquet",
        "yellow_2025_hourly_zone_counts.parquet",
        "london_hourly_station_counts.parquet",
    )
)


@unittest.skipUnless(_HAS_LOCAL_CACHE, "Local cached parquet panels under data/ are not present in CI")
class TestDataLoaderV9(unittest.TestCase):
    def test_nyc_2025_and_london_2025(self) -> None:
        for svc in ("HVFHV", "Yellow"):
            daily = load_nyc_2025_daily(svc)
            self.assertNotIn(DST_SKIP_2025, daily)
            # Check fixed (24, 263) shape.
            sample = next(iter(daily.values()))
            self.assertEqual(sample.shape, (24, 263))

            tuning_days = [d for d in sorted(daily) if pd.Timestamp("2025-05-01") <= d < pd.Timestamp("2025-07-01")]
            q3_days = [d for d in sorted(daily) if pd.Timestamp("2025-07-01") <= d < pd.Timestamp("2025-10-01")]
            self.assertEqual(len(tuning_days), 61, f"{svc} Tuning days != 61")
            self.assertEqual(len(q3_days), 92, f"{svc} Q3 days != 92")

            for lag in (1, 7, 14):
                bt = build_causal_bundles(daily, tuning_days, lag_days=lag, m_window=28)
                bq = build_causal_bundles(daily, q3_days, lag_days=lag, m_window=28)
                self.assertEqual(len(bt), 61)
                self.assertEqual(len(bq), 92)
                for b in bt + bq:
                    self.assertTrue(np.isfinite(b["w"]).all())
                    self.assertTrue(np.isfinite(b["sigma"]).all())
                    self.assertEqual(len(b["bank_dates"]), 28)
                    self.assertLessEqual(b["bank_dates"][-1], b["cutoff_date"])
                    self.assertNotIn("2025-03-09", b["bank_dates"])

        ld, stations, excl = load_london_2025_daily()
        self.assertEqual(len(stations), 810, f"Expected 810 pre-Q3 London stations, got {len(stations)}")
        q3_ld = [d for d in sorted(ld) if pd.Timestamp("2025-07-01") <= d < pd.Timestamp("2025-10-01")]
        self.assertEqual(len(q3_ld), 92)
        bl = build_causal_bundles(ld, q3_ld, lag_days=14, m_window=28)
        self.assertEqual(len(bl), 92)
        self.assertEqual(bl[0]["w"].shape, (24, 810))
        self.assertTrue(np.isfinite(bl[0]["w"]).all())
        print(f"  [TestDataLoaderV9] NYC 2025 (263 zones, lags 1/7/14) & London 2025 ({len(stations)} stations, excl={100*excl:.4f}%) PASS.")


class TestMPCAndMLCausality(unittest.TestCase):
    def test_mpc_endpoints_match_myopic_and_joint(self) -> None:
        from experiments.run_exp3_matrix import joint_schedule, myopic_schedule
        from experiments.run_exp3_upgrades import mpc_schedule

        rng = np.random.default_rng(20261226)
        for _ in range(10):
            T, Z, K, cap = 8, 10, 3, 2
            w = rng.uniform(0.0, 50.0, size=(T, Z))
            sig = rng.uniform(0.0, 5.0, size=(T, Z))
            init = select_topk_deterministic(w[0], K)
            fee = float(rng.uniform(0.0, 10.0))
            lam = float(rng.uniform(0.0, 0.5))

            s_myo = myopic_schedule(w, sig, init, cap, fee_const=fee, lam_sigma=lam)
            s_m1 = mpc_schedule(w, sig, init, cap, horizon_H=1, fee_hub=fee, lam_diag=lam)
            m_eval = CompactTopKModel(w, init, cap, gamma_plus=lam * sig[1:], gamma_minus=lam * sig[1:], gamma_hub=np.full(T - 1, fee))
            self.assertAlmostEqual(m_eval.eval_value(s_myo), m_eval.eval_value(s_m1), delta=1e-8)

            s_jnt = joint_schedule(w, sig, init, cap, fee_hub=fee, lam_diag=lam)
            s_mfull = mpc_schedule(w, sig, init, cap, horizon_H=T - 1, fee_hub=fee, lam_diag=lam)
            self.assertAlmostEqual(m_eval.eval_value(s_jnt), m_eval.eval_value(s_mfull), delta=1e-8)

    def test_ml_forecaster_strict_zero_future_leakage(self) -> None:
        from core.ml_forecaster import build_ml_bundles, generate_oos_predictions

        rng = np.random.default_rng(999)
        dates = pd.date_range("2025-01-01", periods=100, freq="D")
        daily_a = {d: rng.uniform(1.0, 20.0, size=(24, 6)) for d in dates}
        daily_b = {d: v.copy() for d, v in daily_a.items()}
        target_day = pd.Timestamp("2025-04-08")
        # Heavily corrupt every day strictly AFTER target_day - lag (for lag=14: > 2025-03-25).
        for lag in (1, 14):
            cutoff = target_day - pd.Timedelta(days=lag)
            daily_c = {d: (v.copy() if d <= cutoff else v + 10000.0) for d, v in daily_b.items()}
            for mn in ("ml_hgbt", "ml_ridge"):
                pa = generate_oos_predictions(daily_a, lag_days=lag, model_name=mn, oos_start="2025-03-01", block_days=7, seed=123)
                pc = generate_oos_predictions(daily_c, lag_days=lag, model_name=mn, oos_start="2025-03-01", block_days=7, seed=123)
                ba = build_ml_bundles(daily_a, pa, [target_day], lag_days=lag, m_window=14)[0]
                bc = build_ml_bundles(daily_c, pc, [target_day], lag_days=lag, m_window=14)[0]
                self.assertEqual(float(np.max(np.abs(ba["w"] - bc["w"]))), 0.0)
                self.assertEqual(float(np.max(np.abs(ba["sigma"] - bc["sigma"]))), 0.0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
