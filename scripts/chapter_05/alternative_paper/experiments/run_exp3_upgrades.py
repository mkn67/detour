#!/usr/bin/env python3
"""Experiment 3 Upgrades (C3): Rolling MPC Horizon Curve, ML 2x3 Matrix, and London Horizon Curve.

Implements three targeted upgrades addressing major scientific critiques:
  - Part 4A: Rolling receding-horizon MPC (H in {2, 4, 6} hours) on NYC Q3/2025 & Q3/2026
    (Same-DOW lag 14, locked 7-point kappa grid from exp3_tuning_lock.json), directly quantifying
    the horizon-value curve (V(H) - V(1)) / (V(24) - V(1)).
  - Part 4B: Full 2x3 TU-preserving policy matrix + MPC (H in {2, 4, 6}) on strictly causal
    HistGBDT-Poisson (L=1 and L=14), tuned strictly on May-June 2025 (N=61) with TU guards
    (kappa + delta >= 0, lam >= 0), evaluated on NYC Q3/2025 and Q3/2026 (N=92).
  - Part 4C: Non-parametric horizon-value curve (Static_24h, Myopic H=1, MPC H=2/4/6, Joint H=24,
    Cap_Oracle) on London Santander Cycles Q3/2025 (Z=810, N=92, lag 14) with 5 kappa quantiles
    locked strictly from June 2025 (all 30 days have 61+ days of prior Apr-May history).

All contrasts use paired circular MBB-7d (R=10,000, plus b in {5, 14}, N=91, 13-week sign-flip)
with explicit Holm-Bonferroni multiplicity control.
"""
from __future__ import annotations

import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from typing import Any

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")

import highspy
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
PKG = HERE.parent
if str(PKG) not in sys.path:
    sys.path.insert(0, str(PKG))

from core.chord_cycle_solver import (  # noqa: E402
    CompactTopKModel,
    schedule_swaps,
    solve_full_frontier,
    verify_schedule_feasibility,
)
from core.data_loader import (  # noqa: E402
    build_causal_bundles,
    load_london_2025_daily,
    load_nyc_2025_daily,
    load_nyc_2026_daily,
    select_topk_deterministic,
)
from core.ml_forecaster import _cache_key, build_ml_bundles, load_or_build_ml_cache  # noqa: E402
from core.stats import DEFAULT_N_BOOT, holm_bonferroni, paired_mbb_sensitivity  # noqa: E402
from experiments.run_exp3_matrix import (  # noqa: E402
    C_VAL,
    FEE_MULT_GRID,
    K_VAL,
    LAM_GRID,
    _fee_grid_for_kappa,
    _make_kappa_grid_from_tuning,
    _net_val,
    joint_schedule,
    myopic_schedule,
)

OUT_DIR = ROOT / "data/benchmarks/alternative_pickup_hotspots/exp3_regularized_matrix"
MPC_HORIZONS = (2, 4, 6)
WORKERS = 4


class _HourWindowSolver:
    """Reusable persistent HiGHS TU-LP for a single rolling MPC hour window."""

    def __init__(self, w_sub: np.ndarray, initial_state: np.ndarray, cap: int, sigma_sub: np.ndarray | None = None) -> None:
        # w_sub has shape (L_win, Z) covering hours [t, min(T, t+H)).
        # Prepend pseudo-hour 0 with zero reward and fixed state `cur = sched[t-1]`.
        # Pass a real K-element initial_state so CompactTopKModel sets cardinality K correctly.
        L_win, Z = w_sub.shape
        w_ext = np.vstack([np.zeros((1, Z), dtype=np.float64), w_sub])
        self.model = CompactTopKModel(w_ext, np.asarray(initial_state, dtype=bool), cap)
        self.plp = self.model.make_persistent_lp()
        self.Z = Z
        self.L_win = L_win
        self._x0_idx = np.arange(Z, dtype=np.int32)
        self._ar_idx = np.arange(self.model.ia, self.model.n_vars, dtype=np.int32)
        self._sig_flat = sigma_sub.ravel().astype(np.float64) if sigma_sub is not None else None
        self._zeros_Z = np.zeros(Z, dtype=np.float64)

    def step(self, cur_state: np.ndarray, fee_hub: float = 0.0, lam_diag: float = 0.0) -> np.ndarray:
        if fee_hub < -1e-12:
            raise ValueError(f"TU guard violated: fee_hub={fee_hub}")
        if lam_diag < -1e-12:
            raise ValueError(f"TU guard violated: lam_diag={lam_diag}")
        lb0 = cur_state.astype(np.float64)
        self.plp.h.changeColsBounds(self.Z, self._x0_idx, lb0, lb0)
        if lam_diag > 0.0 and self._sig_flat is not None:
            new_ar = np.concatenate([lam_diag * self._sig_flat + fee_hub, lam_diag * self._sig_flat])
            self.plp.h.changeColsCost(len(self._ar_idx), self._ar_idx, new_ar)
        else:
            new_a = np.full(self.L_win * self.Z, max(0.0, fee_hub), dtype=np.float64)
            self.plp.h.changeColsCost(len(self.plp._a_idx), self.plp._a_idx, new_a)
            if self._sig_flat is not None:
                r_idx = np.arange(self.model.ir, self.model.n_vars, dtype=np.int32)
                self.plp.h.changeColsCost(len(r_idx), r_idx, np.zeros(len(r_idx), dtype=np.float64))
        status = self.plp.h.run()
        if status != highspy.HighsStatus.kOk or self.plp.h.getModelStatus() != highspy.HighsModelStatus.kOptimal:
            raise RuntimeError(f"MPC persistent LP failed: status={status}")
        sol_x = np.asarray(self.plp.h.getSolution().col_value[: self.model.n_x], dtype=np.float64)
        frac = float(np.max(np.minimum(np.abs(sol_x), np.abs(1.0 - sol_x))))
        if frac > 1e-7:
            raise RuntimeError(f"MPC TU-LP returned fractional vertex: max_frac={frac:.3e}")
        return sol_x[self.Z : 2 * self.Z] >= 0.5


def mpc_schedule(
    w: np.ndarray,
    sigma: np.ndarray | None,
    initial: np.ndarray,
    cap: int,
    horizon_H: int,
    fee_hub: float = 0.0,
    lam_diag: float = 0.0,
) -> np.ndarray:
    """Rolling receding-horizon MPC schedule solving TU-LP on [t, min(T, t+H))."""
    if horizon_H < 1:
        raise ValueError(f"horizon_H must be >= 1, got {horizon_H}")
    T, Z = w.shape
    sched = np.zeros((T, Z), dtype=bool)
    cur = np.asarray(initial, dtype=bool).copy()
    sched[0] = cur
    for t in range(1, T):
        t_end = min(T, t + horizon_H)
        w_ext = np.vstack([np.zeros((1, Z), dtype=np.float64), w[t:t_end]])
        L_win = t_end - t
        gp = lam_diag * sigma[t:t_end] if (lam_diag > 0.0 and sigma is not None) else None
        gm = gp
        gh = np.full(L_win, max(0.0, fee_hub), dtype=np.float64)
        model = CompactTopKModel(w_ext, cur, cap, gamma_plus=gp, gamma_minus=gm, gamma_hub=gh)
        res = model.make_persistent_lp().solve(gamma=0.0)
        cur = res["schedule"][1].copy()
        sched[t] = cur
    verify_schedule_feasibility(sched, initial, cap)
    return sched


def _mpc_day_multi_kappa(
    w: np.ndarray,
    y: np.ndarray,
    initial: np.ndarray,
    cap: int,
    kappas: list[float],
    horizons: tuple[int, ...] = MPC_HORIZONS,
) -> list[tuple[float, str, float, int, float]]:
    """Fast persistent-LP evaluation of MPC across multiple (horizon, kappa) for one day."""
    T, Z = w.shape
    out: list[tuple[float, str, float, int, float]] = []
    for H in horizons:
        win_solvers = [_HourWindowSolver(w[t : min(T, t + H)], initial, cap) for t in range(1, T)]
        for kappa in kappas:
            sched = np.zeros((T, Z), dtype=bool)
            cur = np.asarray(initial, dtype=bool).copy()
            sched[0] = cur
            for t_idx, ws in enumerate(win_solvers, start=1):
                cur = ws.step(cur, fee_hub=kappa)
                sched[t_idx] = cur
            verify_schedule_feasibility(sched, initial, cap)
            vn, sw, cov = _net_val(sched, y, kappa)
            out.append((float(kappa), f"MPC_H{H}", vn, sw, cov))
        del win_solvers
    return out


# ---------------------------------------------------------------------------
# Part 4A: Same-DOW lag 14 MPC on NYC Q3/2025 & Q3/2026
# ---------------------------------------------------------------------------

def _worker_4a(task: tuple[Any, ...]) -> list[dict[str, Any]]:
    split, svc, kappas, origin, w, y = task
    init = select_topk_deterministic(w[0], K_VAL)
    raw = _mpc_day_multi_kappa(w, y, init, C_VAL, kappas, MPC_HORIZONS)
    return [
        {
            "split": split,
            "service": svc,
            "lag": 14,
            "kappa": kap,
            "origin": origin,
            "policy": pol,
            "v_net_day": vn,
            "v_net_per_hr": vn / 24.0,
            "swaps": sw,
            "cov_pct": cov,
        }
        for kap, pol, vn, sw, cov in raw
    ]


def run_part_4a(t0: float) -> tuple[pd.DataFrame, pd.DataFrame]:
    print("\n=== PART 4A: Rolling MPC (H=2,4,6) on NYC Same-DOW lag-14 (Q3/2025 & Q3/2026) ===", flush=True)
    lock = json.loads((OUT_DIR / "exp3_tuning_lock.json").read_text())
    k_grids = {s: [float(x) for x in v] for s, v in lock["kappa_grids"].items()}

    tasks: list[tuple[Any, ...]] = []
    for split, yr, s0, s1 in (
        ("Q3_2025", 2025, "2025-07-01", "2025-10-01"),
        ("Q3_2026", 2026, "2026-07-01", "2026-10-01"),
    ):
        for svc in ("HVFHV", "Yellow"):
            daily = load_nyc_2025_daily(svc) if yr == 2025 else load_nyc_2026_daily(svc)
            ev = [d for d in sorted(daily) if pd.Timestamp(s0) <= d < pd.Timestamp(s1)]
            assert len(ev) == 92
            bundles = build_causal_bundles(daily, ev, lag_days=14, m_window=28)
            for b in bundles:
                tasks.append((split, svc, k_grids[svc], b["origin"], b["w"], b["y"]))

    rows: list[dict[str, Any]] = []
    with ProcessPoolExecutor(max_workers=WORKERS) as ex:
        futs = [ex.submit(_worker_4a, t) for t in tasks]
        done = 0
        for f in as_completed(futs):
            rows.extend(f.result())
            done += 1
            if done % 100 == 0 or done == len(tasks):
                print(f"  [4A {done:3d}/{len(tasks)} | {time.perf_counter()-t0:5.1f}s]", flush=True)

    mpc_df = pd.DataFrame(rows)
    # Merge with existing exp3_daily_results.csv (Myopic_Plugin, Joint_Plugin, Static_24h, Cap_Oracle)
    base_df = pd.read_csv(OUT_DIR / "exp3_daily_results.csv")
    base_sub = base_df[
        (base_df["split"].isin(["Q3_2025", "Q3_2026"]))
        & (base_df["lag"] == 14)
        & (base_df["policy"].isin(["Static_24h", "Myopic_Plugin", "Joint_Plugin", "Cap_Oracle"]))
    ][mpc_df.columns]
    merged = pd.concat([base_sub, mpc_df], ignore_index=True)

    # Summarize horizon curve
    sum_rows: list[dict[str, Any]] = []
    c_rows: list[dict[str, Any]] = []
    for (split, svc, kappa), gp in merged.groupby(["split", "service", "kappa"], sort=True):
        piv = gp.pivot(index="origin", columns="policy", values="v_net_per_hr").sort_index()
        sw_piv = gp.pivot(index="origin", columns="policy", values="swaps").sort_index()
        v1 = float(piv["Myopic_Plugin"].mean())
        v24 = float(piv["Joint_Plugin"].mean())
        gap24 = v24 - v1
        for pol in ["Static_24h", "Myopic_Plugin", "MPC_H2", "MPC_H4", "MPC_H6", "Joint_Plugin", "Cap_Oracle"]:
            if pol not in piv.columns:
                continue
            vp = float(piv[pol].mean())
            frac_24 = 100.0 * (vp - v1) / gap24 if abs(gap24) > 1e-6 else float("nan")
            sum_rows.append(
                {
                    "split": split,
                    "service": svc,
                    "forecaster": "same_dow_lag14",
                    "lag": 14,
                    "kappa": float(kappa),
                    "policy": pol,
                    "mean_v_net_per_hr": vp,
                    "mean_swaps_per_day": float(sw_piv[pol].mean()),
                    "gain_vs_myo": vp - v1,
                    "pct_of_24h_gain": frac_24,
                }
            )
        for pa, pb, fam_tag in (
            ("MPC_H2", "Myopic_Plugin", "4A_MPC_vs_Myo"),
            ("MPC_H4", "Myopic_Plugin", "4A_MPC_vs_Myo"),
            ("MPC_H6", "Myopic_Plugin", "4A_MPC_vs_Myo"),
            ("Joint_Plugin", "MPC_H2", "4A_Jnt_vs_MPC"),
            ("Joint_Plugin", "MPC_H4", "4A_Jnt_vs_MPC"),
            ("Joint_Plugin", "MPC_H6", "4A_Jnt_vs_MPC"),
            ("Joint_Plugin", "Myopic_Plugin", "4A_Jnt_vs_Myo"),
        ):
            if pa in piv.columns and pb in piv.columns:
                r = paired_mbb_sensitivity(piv[pa].to_numpy(), piv[pb].to_numpy(), n_boot=DEFAULT_N_BOOT)
                c_rows.append(
                    {
                        "split": split,
                        "service": svc,
                        "forecaster": "same_dow_lag14",
                        "lag": 14,
                        "kappa": float(kappa),
                        "contrast": f"{pa} - {pb}",
                        "diff_per_hr": r["mean_diff"],
                        "ci_lo": r["ci_lo"],
                        "ci_hi": r["ci_hi"],
                        "p_two_sided": r["p_two_sided"],
                        "p_b5": r["p_b5"],
                        "p_b14": r["p_b14"],
                        "p_n91": r["p_n91"],
                        "p_signflip13": r["p_signflip13"],
                        "holm_family": f"{fam_tag}_{split}",
                    }
                )
    sum_df = pd.DataFrame(sum_rows)
    c_df = pd.DataFrame(c_rows)
    sum_df.to_csv(OUT_DIR / "exp3_upgrades_mpc_samedow.csv", index=False)
    return sum_df, c_df


# ---------------------------------------------------------------------------
# Part 4B: Full 2x3 TU-preserving Matrix + MPC on Causal HistGBDT-Poisson (L=1, 14)
# ---------------------------------------------------------------------------

def _tune_ml_combo(task: tuple[Any, ...]) -> dict[str, Any]:
    svc, lag, kappa, med_gamma, bundles = task
    fee_grid = _fee_grid_for_kappa(kappa, med_gamma)
    inits = [select_topk_deterministic(b["w"][0], K_VAL) for b in bundles]
    base_models = [CompactTopKModel(b["w"], init, C_VAL) for b, init in zip(bundles, inits)]
    base_plps = [m.make_persistent_lp() for m in base_models]

    best_fee_m, best_val_m = kappa, -1e30
    for fee in fee_grid:
        mv = float(np.mean([_net_val(myopic_schedule(b["w"], b["sigma"], init, C_VAL, fee_const=fee), b["y"], kappa)[0] for b, init in zip(bundles, inits)]))
        if mv > best_val_m + 1e-12 or (abs(mv - best_val_m) <= 1e-12 and abs(fee - kappa) < abs(best_fee_m - kappa)):
            best_val_m, best_fee_m = mv, fee

    best_lam_m, best_val_lm = 0.0, -1e30
    for lam in LAM_GRID:
        mv = float(np.mean([_net_val(myopic_schedule(b["w"], b["sigma"], init, C_VAL, fee_const=kappa, lam_sigma=lam), b["y"], kappa)[0] for b, init in zip(bundles, inits)]))
        if mv > best_val_lm + 1e-12 or (abs(mv - best_val_lm) <= 1e-12 and lam < best_lam_m):
            best_val_lm, best_lam_m = mv, lam

    best_fee_j, best_val_j = kappa, -1e30
    for fee in fee_grid:
        mv = float(np.mean([_net_val(plp.solve(gamma=fee)["schedule"], b["y"], kappa)[0] for plp, b in zip(base_plps, bundles)]))
        if mv > best_val_j + 1e-12 or (abs(mv - best_val_j) <= 1e-12 and abs(fee - kappa) < abs(best_fee_j - kappa)):
            best_val_j, best_fee_j = mv, fee

    best_lam_j, best_val_lj = 0.0, -1e30
    ar_idx = np.arange(base_models[0].ia, base_models[0].n_vars, dtype=np.int32)
    sig_flats = [b["sigma"][1:, :].ravel() for b in bundles]
    for lam in LAM_GRID:
        vals = []
        for plp, b, sf in zip(base_plps, bundles, sig_flats):
            new_ar = np.concatenate([lam * sf + kappa, lam * sf])
            plp.h.changeColsCost(len(ar_idx), ar_idx, new_ar)
            status = plp.h.run()
            if status != highspy.HighsStatus.kOk:
                raise RuntimeError(f"Persistent HiGHS DiagL1 tune failed: {status}")
            sol_x = np.asarray(plp.h.getSolution().col_value[: base_models[0].n_x], dtype=np.float64)
            frac = float(np.max(np.minimum(np.abs(sol_x), np.abs(1.0 - sol_x))))
            if frac > 1e-7:
                raise RuntimeError(f"TU-LP fractional vertex during ML DiagL1 tune: {frac:.3e}")
            vals.append(_net_val(sol_x.reshape(base_models[0].T, base_models[0].Z) >= 0.5, b["y"], kappa)[0])
        mv = float(np.mean(vals))
        if mv > best_val_lj + 1e-12 or (abs(mv - best_val_lj) <= 1e-12 and lam < best_lam_j):
            best_val_lj, best_lam_j = mv, lam

    del base_plps, base_models
    return {
        "service": svc,
        "lag": int(lag),
        "kappa": float(kappa),
        "delta_myo": float(best_fee_m - kappa),
        "fee_eff_myo": float(best_fee_m),
        "lam_myo": float(best_lam_m),
        "delta_jnt": float(best_fee_j - kappa),
        "fee_eff_jnt": float(best_fee_j),
        "lam_jnt": float(best_lam_j),
        "tuning_mean_v_myo_fee": best_val_m,
        "tuning_mean_v_myo_sig": best_val_lm,
        "tuning_mean_v_jnt_fee": best_val_j,
        "tuning_mean_v_jnt_diag": best_val_lj,
    }


def _eval_ml_day(task: tuple[Any, ...]) -> list[dict[str, Any]]:
    split, svc, lag, kappas, lock_map, origin, w, y, sig = task
    init = select_topk_deterministic(w[0], K_VAL)
    rows: list[dict[str, Any]] = []

    m_w = CompactTopKModel(w, init, C_VAL)
    plp_w = m_w.make_persistent_lp()
    m_y = CompactTopKModel(y, init, C_VAL)
    plp_y = m_y.make_persistent_lp()

    # MPC across all kappas
    mpc_raw = _mpc_day_multi_kappa(w, y, init, C_VAL, kappas, MPC_HORIZONS)
    mpc_lookup = {(k, p): (vn, sw, cov) for k, p, vn, sw, cov in mpc_raw}

    for kappa in kappas:
        lk = lock_map[float(kappa)]
        fee_myo = max(0.0, float(lk["fee_eff_myo"]))
        lam_myo = max(0.0, float(lk["lam_myo"]))
        fee_jnt = max(0.0, float(lk["fee_eff_jnt"]))
        lam_jnt = max(0.0, float(lk["lam_jnt"]))

        cells = {
            "Static_24h": m_w.static_schedule,
            "Myopic_Plugin": myopic_schedule(w, sig, init, C_VAL, fee_const=kappa, lam_sigma=0.0),
            "Myopic_TunedFee": myopic_schedule(w, sig, init, C_VAL, fee_const=fee_myo, lam_sigma=0.0),
            "Myopic_SigmaBuf": myopic_schedule(w, sig, init, C_VAL, fee_const=kappa, lam_sigma=lam_myo),
            "Joint_Plugin": plp_w.solve(gamma=kappa)["schedule"],
            "Joint_TunedFee": plp_w.solve(gamma=fee_jnt)["schedule"],
            "Joint_DiagL1": joint_schedule(w, sig, init, C_VAL, fee_hub=kappa, lam_diag=lam_jnt),
            "Cap_Oracle": plp_y.solve(gamma=kappa)["schedule"],
        }
        for pol, sched in cells.items():
            vn, sw, cov = _net_val(sched, y, kappa)
            rows.append(
                {
                    "split": split,
                    "service": svc,
                    "forecaster": f"ml_hgbt_lag{lag}",
                    "lag": int(lag),
                    "kappa": float(kappa),
                    "origin": origin,
                    "policy": pol,
                    "v_net_day": vn,
                    "v_net_per_hr": vn / 24.0,
                    "swaps": sw,
                    "cov_pct": cov,
                }
            )
        for H in MPC_HORIZONS:
            pol = f"MPC_H{H}"
            vn, sw, cov = mpc_lookup[(float(kappa), pol)]
            rows.append(
                {
                    "split": split,
                    "service": svc,
                    "forecaster": f"ml_hgbt_lag{lag}",
                    "lag": int(lag),
                    "kappa": float(kappa),
                    "origin": origin,
                    "policy": pol,
                    "v_net_day": vn,
                    "v_net_per_hr": vn / 24.0,
                    "swaps": sw,
                    "cov_pct": cov,
                }
            )
    del plp_w, plp_y, m_w, m_y
    return rows


def run_part_4b(t0: float, ml_cache: dict[str, dict[pd.Timestamp, np.ndarray]]) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    print("\n=== PART 4B: Full 2x3 Matrix + MPC on Causal HistGBDT-Poisson (L=1, 14) ===", flush=True)
    kappa_grids: dict[str, list[float]] = {}
    kappa_stats: dict[str, dict[str, float]] = {}
    tune_tasks: list[tuple[Any, ...]] = []
    tuning_bundles_map: dict[tuple[str, int], list[dict[str, Any]]] = {}

    for svc in ("HVFHV", "Yellow"):
        d25 = load_nyc_2025_daily(svc)
        mj = [d for d in sorted(d25) if pd.Timestamp("2025-05-01") <= d < pd.Timestamp("2025-07-01")]
        assert len(mj) == 61
        for lag in (1, 14):
            tb = build_ml_bundles(d25, ml_cache[_cache_key(2025, svc, lag, "ml_hgbt")], mj, lag_days=lag, m_window=28)
            tuning_bundles_map[(svc, lag)] = tb
            k_grid, stats = _make_kappa_grid_from_tuning(tb)
            key = f"{svc}_lag{lag}"
            kappa_grids[key] = k_grid
            kappa_stats[key] = stats
            print(f"  [ML Kappa Grid {key}] {k_grid} (q50={stats['q50']:.1f}, k_static={stats['kappa_static']:.1f})", flush=True)
            for kap in k_grid:
                tune_tasks.append((svc, lag, kap, stats["q50"], tb))

    locked_list: list[dict[str, Any]] = []
    with ProcessPoolExecutor(max_workers=WORKERS) as ex:
        futs = [ex.submit(_tune_ml_combo, t) for t in tune_tasks]
        done = 0
        for f in as_completed(futs):
            locked_list.append(f.result())
            done += 1
            if done % 7 == 0 or done == len(tune_tasks):
                print(f"  [4B Tune {done:2d}/{len(tune_tasks)} | {time.perf_counter()-t0:5.1f}s]", flush=True)

    lock_obj = {"kappa_grids": kappa_grids, "kappa_stats": kappa_stats, "locked_params": sorted(locked_list, key=lambda r: (r["service"], r["lag"], r["kappa"]))}
    (OUT_DIR / "exp3_ml_tuning_lock.json").write_text(json.dumps(lock_obj, indent=2), encoding="utf-8")

    lock_by_sl: dict[tuple[str, int], dict[float, dict[str, Any]]] = {}
    for rec in locked_list:
        lock_by_sl.setdefault((rec["service"], int(rec["lag"])), {})[float(rec["kappa"])] = rec

    eval_tasks: list[tuple[Any, ...]] = []
    for split, yr, s0, s1 in (
        ("Q3_2025", 2025, "2025-07-01", "2025-10-01"),
        ("Q3_2026", 2026, "2026-07-01", "2026-10-01"),
    ):
        for svc in ("HVFHV", "Yellow"):
            daily = load_nyc_2025_daily(svc) if yr == 2025 else load_nyc_2026_daily(svc)
            ev = [d for d in sorted(daily) if pd.Timestamp(s0) <= d < pd.Timestamp(s1)]
            assert len(ev) == 92
            for lag in (1, 14):
                eb = build_ml_bundles(daily, ml_cache[_cache_key(yr, svc, lag, "ml_hgbt")], ev, lag_days=lag, m_window=28)
                k_grid = kappa_grids[f"{svc}_lag{lag}"]
                lmap = lock_by_sl[(svc, lag)]
                for b in eb:
                    eval_tasks.append((split, svc, lag, k_grid, lmap, b["origin"], b["w"], b["y"], b["sigma"]))

    eval_rows: list[dict[str, Any]] = []
    with ProcessPoolExecutor(max_workers=WORKERS) as ex:
        futs = [ex.submit(_eval_ml_day, t) for t in eval_tasks]
        done = 0
        for f in as_completed(futs):
            eval_rows.extend(f.result())
            done += 1
            if done % 100 == 0 or done == len(eval_tasks):
                print(f"  [4B Eval {done:3d}/{len(eval_tasks)} | {time.perf_counter()-t0:5.1f}s]", flush=True)

    df = pd.DataFrame(eval_rows)
    df.to_csv(OUT_DIR / "exp3_upgrades_ml_daily.csv", index=False)

    sum_rows: list[dict[str, Any]] = []
    c_rows: list[dict[str, Any]] = []
    for (split, svc, lag, kappa), gp in df.groupby(["split", "service", "lag", "kappa"], sort=True):
        piv = gp.pivot(index="origin", columns="policy", values="v_net_per_hr").sort_index()
        sw_piv = gp.pivot(index="origin", columns="policy", values="swaps").sort_index()
        cov_piv = gp.pivot(index="origin", columns="policy", values="cov_pct").sort_index()
        v1 = float(piv["Myopic_Plugin"].mean())
        v24 = float(piv["Joint_Plugin"].mean())
        gap24 = v24 - v1
        for pol in piv.columns:
            vp = float(piv[pol].mean())
            sum_rows.append(
                {
                    "split": split,
                    "service": svc,
                    "forecaster": f"ml_hgbt_lag{lag}",
                    "lag": int(lag),
                    "kappa": float(kappa),
                    "policy": pol,
                    "mean_v_net_per_hr": vp,
                    "mean_swaps_per_day": float(sw_piv[pol].mean()),
                    "mean_cov_pct": float(cov_piv[pol].mean()),
                    "gain_vs_myo": vp - v1,
                    "pct_of_24h_gain": 100.0 * (vp - v1) / gap24 if abs(gap24) > 1e-6 else float("nan"),
                }
            )
        for pa, pb, fam_tag in (
            ("Joint_Plugin", "Myopic_Plugin", "4B_JPI_vs_MPI"),
            ("Joint_Plugin", "MPC_H2", "4B_JPI_vs_MPC"),
            ("Joint_Plugin", "MPC_H4", "4B_JPI_vs_MPC"),
            ("Joint_Plugin", "MPC_H6", "4B_JPI_vs_MPC"),
            ("Joint_DiagL1", "Joint_Plugin", "4B_Diag_vs_JPI"),
            ("Joint_DiagL1", "Joint_TunedFee", "4B_Diag_vs_JFee"),
        ):
            r = paired_mbb_sensitivity(piv[pa].to_numpy(), piv[pb].to_numpy(), n_boot=DEFAULT_N_BOOT)
            c_rows.append(
                {
                    "split": split,
                    "service": svc,
                    "forecaster": f"ml_hgbt_lag{lag}",
                    "lag": int(lag),
                    "kappa": float(kappa),
                    "contrast": f"{pa} - {pb}",
                    "diff_per_hr": r["mean_diff"],
                    "ci_lo": r["ci_lo"],
                    "ci_hi": r["ci_hi"],
                    "p_two_sided": r["p_two_sided"],
                    "p_b5": r["p_b5"],
                    "p_b14": r["p_b14"],
                    "p_n91": r["p_n91"],
                    "p_signflip13": r["p_signflip13"],
                    "holm_family": f"{fam_tag}_{split}_lag{lag}",
                }
            )
    sum_df = pd.DataFrame(sum_rows)
    c_df = pd.DataFrame(c_rows)
    sum_df.to_csv(OUT_DIR / "exp3_upgrades_ml_summary.csv", index=False)
    return sum_df, c_df, lock_obj


# ---------------------------------------------------------------------------
# Part 4C: Non-parametric Horizon-Value Curve on London Q3/2025 (Z=810, L=14)
# ---------------------------------------------------------------------------

def _eval_london_day(task: tuple[Any, ...]) -> list[dict[str, Any]]:
    kappas, origin, w, y = task
    init = select_topk_deterministic(w[0], K_VAL)
    rows: list[dict[str, Any]] = []
    m_w = CompactTopKModel(w, init, C_VAL)
    plp_w = m_w.make_persistent_lp()
    m_y = CompactTopKModel(y, init, C_VAL)
    plp_y = m_y.make_persistent_lp()

    mpc_raw = _mpc_day_multi_kappa(w, y, init, C_VAL, kappas, MPC_HORIZONS)
    mpc_lookup = {(k, p): (vn, sw, cov) for k, p, vn, sw, cov in mpc_raw}

    for kappa in kappas:
        cells = {
            "Static_24h": m_w.static_schedule,
            "Myopic_Plugin": myopic_schedule(w, np.zeros_like(w), init, C_VAL, fee_const=kappa, lam_sigma=0.0),
            "Joint_Plugin": plp_w.solve(gamma=kappa)["schedule"],
            "Cap_Oracle": plp_y.solve(gamma=kappa)["schedule"],
        }
        for pol, sched in cells.items():
            vn, sw, cov = _net_val(sched, y, kappa)
            rows.append(
                {
                    "split": "Q3_2025",
                    "service": "London",
                    "forecaster": "same_dow_lag14",
                    "lag": 14,
                    "kappa": float(kappa),
                    "origin": origin,
                    "policy": pol,
                    "v_net_day": vn,
                    "v_net_per_hr": vn / 24.0,
                    "swaps": sw,
                    "cov_pct": cov,
                }
            )
        for H in MPC_HORIZONS:
            pol = f"MPC_H{H}"
            vn, sw, cov = mpc_lookup[(float(kappa), pol)]
            rows.append(
                {
                    "split": "Q3_2025",
                    "service": "London",
                    "forecaster": "same_dow_lag14",
                    "lag": 14,
                    "kappa": float(kappa),
                    "origin": origin,
                    "policy": pol,
                    "v_net_day": vn,
                    "v_net_per_hr": vn / 24.0,
                    "swaps": sw,
                    "cov_pct": cov,
                }
            )
    del plp_w, plp_y, m_w, m_y
    return rows


def run_part_4c(t0: float) -> tuple[pd.DataFrame, pd.DataFrame, list[float]]:
    print("\n=== PART 4C: London Q3/2025 (Z=810) Non-parametric MPC Horizon Curve ===", flush=True)
    ldaily, stations, _ = load_london_2025_daily()
    jun_days = [d for d in sorted(ldaily) if pd.Timestamp("2025-06-01") <= d < pd.Timestamp("2025-07-01")]
    q3_days = [d for d in sorted(ldaily) if pd.Timestamp("2025-07-01") <= d < pd.Timestamp("2025-10-01")]
    assert len(jun_days) == 30 and len(q3_days) == 92

    # Lock 5 causal kappa quantiles [0, q25, q50, q75, q90] strictly from June 2025.
    jun_bundles = build_causal_bundles(ldaily, jun_days, lag_days=14, m_window=28)
    gammas: list[float] = []
    for b in jun_bundles:
        w = b["w"]
        init = select_topk_deterministic(w[0], K_VAL)
        m = CompactTopKModel(w, init, C_VAL)
        fr = solve_full_frontier(m, round_all_B=False, backend="highspy")
        for B in range(1, min(fr["s_max"] + 1, len(fr["gamma_left"]))):
            g = float(fr["gamma_left"][B])
            if np.isfinite(g) and g > 0:
                gammas.append(g)
    q25, q50, q75, q90 = [float(np.percentile(gammas, q)) for q in (25, 50, 75, 90)]
    ld_kappas = [0.0, round(q25, 2), round(q50, 2), round(q75, 2), round(q90, 2)]
    print(f"  [London June-locked kappa grid (Z={len(stations)})] {ld_kappas}", flush=True)

    q3_bundles = build_causal_bundles(ldaily, q3_days, lag_days=14, m_window=28)
    tasks = [(ld_kappas, b["origin"], b["w"], b["y"]) for b in q3_bundles]
    rows: list[dict[str, Any]] = []
    with ProcessPoolExecutor(max_workers=WORKERS) as ex:
        futs = [ex.submit(_eval_london_day, t) for t in tasks]
        done = 0
        for f in as_completed(futs):
            rows.extend(f.result())
            done += 1
            if done % 20 == 0 or done == len(tasks):
                print(f"  [4C London {done:2d}/{len(tasks)} | {time.perf_counter()-t0:5.1f}s]", flush=True)

    df = pd.DataFrame(rows)
    sum_rows: list[dict[str, Any]] = []
    c_rows: list[dict[str, Any]] = []
    for kappa, gp in df.groupby("kappa", sort=True):
        piv = gp.pivot(index="origin", columns="policy", values="v_net_per_hr").sort_index()
        sw_piv = gp.pivot(index="origin", columns="policy", values="swaps").sort_index()
        v1 = float(piv["Myopic_Plugin"].mean())
        v24 = float(piv["Joint_Plugin"].mean())
        gap24 = v24 - v1
        for pol in ["Static_24h", "Myopic_Plugin", "MPC_H2", "MPC_H4", "MPC_H6", "Joint_Plugin", "Cap_Oracle"]:
            vp = float(piv[pol].mean())
            sum_rows.append(
                {
                    "split": "Q3_2025",
                    "service": "London",
                    "forecaster": "same_dow_lag14",
                    "lag": 14,
                    "kappa": float(kappa),
                    "policy": pol,
                    "mean_v_net_per_hr": vp,
                    "mean_swaps_per_day": float(sw_piv[pol].mean()),
                    "gain_vs_myo": vp - v1,
                    "pct_of_24h_gain": 100.0 * (vp - v1) / gap24 if abs(gap24) > 1e-6 else float("nan"),
                }
            )
        for pa, pb, fam_tag in (
            ("MPC_H2", "Myopic_Plugin", "4C_London_MPC_vs_Myo"),
            ("MPC_H4", "Myopic_Plugin", "4C_London_MPC_vs_Myo"),
            ("MPC_H6", "Myopic_Plugin", "4C_London_MPC_vs_Myo"),
            ("Joint_Plugin", "MPC_H2", "4C_London_Jnt_vs_MPC"),
            ("Joint_Plugin", "MPC_H4", "4C_London_Jnt_vs_MPC"),
            ("Joint_Plugin", "MPC_H6", "4C_London_Jnt_vs_MPC"),
            ("Joint_Plugin", "Myopic_Plugin", "4C_London_Jnt_vs_Myo"),
        ):
            r = paired_mbb_sensitivity(piv[pa].to_numpy(), piv[pb].to_numpy(), n_boot=DEFAULT_N_BOOT)
            c_rows.append(
                {
                    "split": "Q3_2025",
                    "service": "London",
                    "forecaster": "same_dow_lag14",
                    "lag": 14,
                    "kappa": float(kappa),
                    "contrast": f"{pa} - {pb}",
                    "diff_per_hr": r["mean_diff"],
                    "ci_lo": r["ci_lo"],
                    "ci_hi": r["ci_hi"],
                    "p_two_sided": r["p_two_sided"],
                    "p_b5": r["p_b5"],
                    "p_b14": r["p_b14"],
                    "p_n91": r["p_n91"],
                    "p_signflip13": r["p_signflip13"],
                    "holm_family": fam_tag,
                }
            )
    sum_df = pd.DataFrame(sum_rows)
    c_df = pd.DataFrame(c_rows)
    sum_df.to_csv(OUT_DIR / "exp3_upgrades_london_mpc.csv", index=False)
    return sum_df, c_df, ld_kappas


def main() -> None:
    t0 = time.perf_counter()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    ml_cache = load_or_build_ml_cache(force_rebuild=False)

    s4a, c4a = run_part_4a(t0)
    s4b, c4b, _ = run_part_4b(t0, ml_cache)
    s4c, c4c, ld_kappas = run_part_4c(t0)

    all_c = pd.concat([c4a, c4b, c4c], ignore_index=True)
    all_c["holm_m"] = 0
    all_c["p_holm"] = np.nan
    for fam, idx in all_c.groupby("holm_family").groups.items():
        idxs = list(idx)
        all_c.loc[idxs, "holm_m"] = len(idxs)
        all_c.loc[idxs, "p_holm"] = holm_bonferroni(all_c.loc[idxs, "p_two_sided"].to_numpy())
    all_c.to_csv(OUT_DIR / "exp3_upgrades_contrasts_mbb7.csv", index=False)

    summary = {
        "total_wall_s": float(time.perf_counter() - t0),
        "london_kappas": ld_kappas,
        "n_boot": DEFAULT_N_BOOT,
        "part_4b_diag_vs_jpi_sig_counts": {
            fam: int((gp["p_holm"] < 0.05).sum())
            for fam, gp in all_c[all_c["contrast"] == "Joint_DiagL1 - Joint_Plugin"].groupby("holm_family")
        },
    }
    (OUT_DIR / "exp3_upgrades_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    print(f"\n[Exp3-Upgrades] DONE in {summary['total_wall_s']:.1f}s")
    print("\n=== HORIZON-VALUE CURVE (% of 24h gain captured at H=2,4,6) — Q3/2025 ===")
    for label, sdf in (("4A Same-DOW lag14", s4a), ("4B HistGBDT lag14", s4b[s4b.lag == 14]), ("4C London lag14", s4c)):
        print(f"\n--- {label} ---")
        sub = sdf[(sdf.split == "Q3_2025") & (sdf.policy.isin(["Myopic_Plugin", "MPC_H2", "MPC_H4", "MPC_H6", "Joint_Plugin"]))]
        for (svc, kap), gp in sub.groupby(["service", "kappa"]):
            m = {r["policy"]: r for _, r in gp.iterrows()}
            gap = m["Joint_Plugin"]["mean_v_net_per_hr"] - m["Myopic_Plugin"]["mean_v_net_per_hr"]
            p2, p4, p6 = m["MPC_H2"]["pct_of_24h_gain"], m["MPC_H4"]["pct_of_24h_gain"], m["MPC_H6"]["pct_of_24h_gain"]
            print(f"  {svc:<7} k={kap:>7.1f} | Jnt-Myo={gap:+7.2f} | H=2:{p2:6.1f}%  H=4:{p4:6.1f}%  H=6:{p6:6.1f}%")

    print("\n=== HISTGBDT DiagL1 - Joint_Plugin (Q3/2025 & Q3/2026) ===")
    diag = all_c[all_c["contrast"] == "Joint_DiagL1 - Joint_Plugin"]
    for fam, gp in diag.groupby("holm_family"):
        best = gp.loc[gp["p_holm"].idxmin()]
        n_sig = int((gp["p_holm"] < 0.05).sum())
        print(f"  {fam:<28s} sig={n_sig}/{len(gp)} | best: {best['service']} k={best['kappa']:.1f} diff={best['diff_per_hr']:+.2f} [{best['ci_lo']:+.2f},{best['ci_hi']:+.2f}] pH={best['p_holm']:.4f}")


if __name__ == "__main__":
    main()
