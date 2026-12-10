#!/usr/bin/env python3
"""WP-A4a: Continuous Multi-Day Rolling Horizon Evaluation (No 00:00 Midnight Reset).

Evaluates Greedy Cap-2, Nominal MILP, and locked Swap-Risk MILP over 92 consecutive
days (2,208 hours) on Stage D2 (post-hoc) without artificial 00:00 resets:
  - Day 0 (2026-07-01): initializes at hour-00 Top-K of F2-R8 (23 transitions).
  - Days 1..91: initializes from the policy's own carried-over 23:00 state of day d-1,
    explicitly constraining and counting the 23:00_{d-1} -> 00:00_d transition (24 transitions/day).
  - Also measures the exact uncounted midnight-reset jumps hidden by daily-reset evaluation.
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path
from typing import Any

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[3]
V3_SCRIPTS = HERE.parent / "v3"
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(V3_SCRIPTS))

import decision_certified
from run_wp_a2_estimand2 import (
    exact_sign_flip_p,
    make_contiguous_blocks,
    mbb_ci,
    negative_gain_hours,
)
from run_wp_a3_swap_risk import (
    PANEL_PATH,
    build_f2_residual_history,
    load_cached_f2,
    load_complete_daily_panel,
)
from swap_risk_milp import is_certified, optimize_swap_risk

WP_A3_SUMMARY = (
    REPO_ROOT
    / "data/benchmarks/alternative_pickup_hotspots/v5/wp_a3_swap_risk_20261210/wp_a3_summary.json"
)
OUTPUT_ROOT = (
    REPO_ROOT
    / "data/benchmarks/alternative_pickup_hotspots/v5/wp_a4_rolling_20261210"
)


def _step_greedy_day(
    weights: np.ndarray, k: int, cap: int, prev_state: np.ndarray | None
) -> tuple[np.ndarray, int, int]:
    """Run one day of continuous Greedy.

    If prev_state is None (day 0), hour 0 is Top-K(weights[0]) and 23 transitions occur.
    If prev_state is given (day >= 1), prepend a dummy hour-(-1) fixed to prev_state so
    hour 00:00 undergoes the exact same Cap-c swap rule (24 transitions, including midnight).
    Returns (schedule_24xZ, total_additions_today, midnight_additions).
    """
    if prev_state is None:
        init = np.zeros(weights.shape[1], dtype=bool)
        init[np.argsort(-weights[0], kind="stable")[:k]] = True
        sched = decision_certified.greedy(weights, k, cap, initial=init)
        return sched, decision_certified.churn(sched), 0
    # 25-step matrix: row 0 is carried-over state (weight unused), rows 1..24 are day's 24 hours
    w_ext = np.vstack([np.zeros((1, weights.shape[1]), dtype=float), weights])
    sched_ext = decision_certified.greedy(w_ext, k, cap, initial=prev_state)
    sched = sched_ext[1:]
    midnight_adds = int(np.logical_and(sched[0], ~prev_state).sum())
    return sched, decision_certified.churn(sched_ext), midnight_adds


def _step_milp_day(
    weights: np.ndarray,
    k: int,
    cap: int,
    budget: int,
    prev_state: np.ndarray | None,
    *,
    residuals: np.ndarray | None = None,
    lam: float = 0.0,
    beta: float = 0.0,
    active_top_n: int | None = None,
) -> tuple[np.ndarray, int, int, bool]:
    """Run one day of continuous Nominal or Swap-Risk MILP carrying over prev_state."""
    if prev_state is None:
        init = np.zeros(weights.shape[1], dtype=bool)
        init[np.argsort(-weights[0], kind="stable")[:k]] = True
        if lam == 0.0:
            r, sched = decision_certified.optimize(
                weights, k, cap, budget, init, time_limit=60, objective_tolerance=1e-7
            )
            cert = is_certified(r, sched)
        else:
            r, sched = optimize_swap_risk(
                weights,
                residuals,
                k,
                cap,
                budget,
                init,
                lam=lam,
                beta=beta,
                time_limit=90.0,
                objective_tolerance=1e-7,
                lex_churn_eps=1e-6,
                active_top_n=active_top_n,
            )
            cert = is_certified(r, sched)
        if not cert or sched is None:
            raise RuntimeError(f"Uncertified rolling day 0 (lam={lam})")
        return sched, decision_certified.churn(sched), 0, cert

    w_ext = np.vstack([np.zeros((1, weights.shape[1]), dtype=float), weights])
    if lam == 0.0:
        r, sched_ext = decision_certified.optimize(
            w_ext, k, cap, budget, prev_state, time_limit=60, objective_tolerance=1e-7
        )
        cert = is_certified(r, sched_ext)
    else:
        # Pad residuals with dummy row 0 so indices 1..24 align with hours 0..23
        res_ext = np.concatenate(
            [np.zeros((residuals.shape[0], 1, residuals.shape[2]), dtype=float), residuals],
            axis=1,
        )
        r, sched_ext = optimize_swap_risk(
            w_ext,
            res_ext,
            k,
            cap,
            budget,
            prev_state,
            lam=lam,
            beta=beta,
            time_limit=90.0,
            objective_tolerance=1e-7,
            lex_churn_eps=1e-6,
            active_top_n=active_top_n,
        )
        cert = is_certified(r, sched_ext)
    if not cert or sched_ext is None:
        raise RuntimeError(f"Uncertified rolling day (lam={lam})")
    sched = sched_ext[1:]
    midnight_adds = int(np.logical_and(sched[0], ~prev_state).sum())
    return sched, decision_certified.churn(sched_ext), midnight_adds, cert


def _neg_gain_ext(sched: np.ndarray, actuals: np.ndarray, prev_state: np.ndarray | None) -> tuple[int, int]:
    if prev_state is None:
        return negative_gain_hours(sched, actuals)
    sched_ext = np.vstack([prev_state[None, :], sched])
    act_ext = np.vstack([np.zeros((1, actuals.shape[1]), dtype=float), actuals])
    return negative_gain_hours(sched_ext, act_ext)


def run_rolling_period(
    dates: list[str],
    f2_map: dict[str, np.ndarray],
    daily_panel: dict[pd.Timestamp, np.ndarray],
    res_map: dict[pd.Timestamp, np.ndarray],
    *,
    k: int,
    cap: int,
    sr_lam: float,
    sr_beta: float,
    sr_win_m: int,
    d2_mode: bool = True,
) -> dict[str, Any]:
    sorted_res_days = sorted(res_map)
    prev_g = prev_n = prev_sr = None
    prev_daily_reset_g = None
    hidden_midnight_jumps = []
    rows = []

    for idx, d in enumerate(dates):
        ts = pd.Timestamp(d)
        w = f2_map[d]
        y = daily_panel[ts]
        tot_d = float(y.sum())
        cutoff = ts - pd.Timedelta(days=8)
        eligible = [s for s in sorted_res_days if s <= cutoff]
        res_m = np.stack([res_map[s] for s in eligible[-sr_win_m:]], axis=0)

        # Measure hidden midnight jumps in legacy daily-reset Greedy Cap-2
        init_reset = np.zeros(w.shape[1], dtype=bool)
        init_reset[np.argsort(-w[0], kind="stable")[:k]] = True
        g_reset = decision_certified.greedy(w, k, cap, initial=init_reset)
        if prev_daily_reset_g is not None:
            hidden_midnight_jumps.append(int(np.logical_and(g_reset[0], ~prev_daily_reset_g).sum()))
        prev_daily_reset_g = g_reset[-1].copy()

        # Continuous rolling Greedy Cap-c
        sg, ch_g, mid_g = _step_greedy_day(w, k, cap, prev_g)
        neg_g, ntr = _neg_gain_ext(sg, y, prev_g)

        # Continuous rolling Nominal MILP (matched daily budget = ch_g)
        sn, ch_n, mid_n, _ = _step_milp_day(w, k, cap, ch_g, prev_n, lam=0.0)
        neg_n, _ = _neg_gain_ext(sn, y, prev_n)

        # Continuous rolling Swap-Risk MILP (matched daily budget = ch_g)
        ssr, ch_sr, mid_sr, _ = _step_milp_day(
            w,
            k,
            cap,
            ch_g,
            prev_sr,
            residuals=res_m,
            lam=sr_lam,
            beta=sr_beta,
            active_top_n=None,
        )
        neg_sr, _ = _neg_gain_ext(ssr, y, prev_sr)

        prev_g = sg[-1].copy()
        prev_n = sn[-1].copy()
        prev_sr = ssr[-1].copy()

        rows.append(
            {
                "origin": d,
                "total_pickups": tot_d,
                "transition_hours": ntr,
                "greedy_pickups": float((y * sg).sum()),
                "nominal_pickups": float((y * sn).sum()),
                "swap_risk_pickups": float((y * ssr).sum()),
                "greedy_churn": ch_g,
                "nominal_churn": ch_n,
                "swap_risk_churn": ch_sr,
                "greedy_midnight_adds": mid_g,
                "nominal_midnight_adds": mid_n,
                "swap_risk_midnight_adds": mid_sr,
                "greedy_neg_hours": neg_g,
                "nominal_neg_hours": neg_n,
                "swap_risk_neg_hours": neg_sr,
            }
        )

    df = pd.DataFrame(rows)
    tot_all = float(df["total_pickups"].sum())
    tot_tr = float(df["transition_hours"].sum())
    tot_d = df["total_pickups"].to_numpy()
    blocks = make_contiguous_blocks(len(df), d2_mode=d2_mode)

    def _pol_summary(prefix: str) -> dict[str, Any]:
        return {
            "pooled_cov_pp": float(df[f"{prefix}_pickups"].sum() / tot_all * 100.0),
            "mean_daily_churn": float(df[f"{prefix}_churn"].mean()),
            "mean_midnight_adds": float(df[f"{prefix}_midnight_adds"].iloc[1:].mean()),
            "neg_gain_pct": float(df[f"{prefix}_neg_hours"].sum() / tot_tr * 100.0),
        }

    def _contrast(a_col: str, b_col: str) -> dict[str, Any]:
        pa = df[a_col].to_numpy()
        pb = df[b_col].to_numpy()
        daily_diff = (pa - pb) / tot_d * 100.0
        blk_eff, blk_w = [], []
        for s, e in blocks:
            wb = float(tot_d[s:e].sum())
            blk_eff.append(float((pa[s:e] - pb[s:e]).sum()) / wb * 100.0)
            blk_w.append(wb)
        ci_lo, ci_hi = mbb_ci(daily_diff, tot_d, block_len=7, replicates=10_000, seed=20261210)
        return {
            "pooled_delta_pp": float((pa - pb).sum() / tot_all * 100.0),
            "mbb95_lo_pp": ci_lo,
            "mbb95_hi_pp": ci_hi,
            "pos_days": int((daily_diff > 0).sum()),
            "pos_blocks": int((np.asarray(blk_eff) > 0).sum()),
            "n_blocks": len(blocks),
            "p_sign_flip_raw": exact_sign_flip_p(np.asarray(blk_eff), np.asarray(blk_w)),
        }

    return {
        "n_days": len(df),
        "total_pickups": tot_all,
        "legacy_daily_reset_hidden_midnight_adds_mean": float(np.mean(hidden_midnight_jumps)),
        "legacy_daily_reset_hidden_midnight_adds_max": int(np.max(hidden_midnight_jumps)),
        "policies": {
            "greedy_cap2_rolling": _pol_summary("greedy"),
            "nominal_milp_rolling": _pol_summary("nominal"),
            "swap_risk_milp_rolling": _pol_summary("swap_risk"),
        },
        "contrasts": {
            "nominal_minus_greedy": _contrast("nominal_pickups", "greedy_pickups"),
            "swap_risk_minus_greedy": _contrast("swap_risk_pickups", "greedy_pickups"),
            "swap_risk_minus_nominal": _contrast("swap_risk_pickups", "nominal_pickups"),
        },
        "daily_df": df,
    }


def main() -> None:
    t0 = time.perf_counter()
    a3 = json.loads(WP_A3_SUMMARY.read_text())
    win = a3["dev_selection"]["selected"]
    print(f"[WP-A4a] Loaded locked Swap-Risk winner from WP-A3: {win}")
    daily_panel = load_complete_daily_panel(PANEL_PATH)
    res_map = build_f2_residual_history(daily_panel)
    dates, f2_map = load_cached_f2("d2")

    out = run_rolling_period(
        dates,
        f2_map,
        daily_panel,
        res_map,
        k=10,
        cap=2,
        sr_lam=float(win["lam"]),
        sr_beta=float(win["beta"]),
        sr_win_m=int(win["window_m"]),
        d2_mode=True,
    )
    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    out["daily_df"].to_csv(OUTPUT_ROOT / "d2_rolling_daily.csv", index=False)
    summary = {k: v for k, v in out.items() if k != "daily_df"}
    summary["locked_swap_risk_params"] = {
        "lam": float(win["lam"]),
        "beta": float(win["beta"]),
        "window_m": int(win["window_m"]),
    }
    summary["runtime_seconds"] = time.perf_counter() - t0
    (OUTPUT_ROOT / "d2_rolling_summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n"
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
