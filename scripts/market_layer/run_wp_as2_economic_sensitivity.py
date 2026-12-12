#!/usr/bin/env python3
"""WP-AS2: Matched-Churn & Assumption-Dependent Economic Sensitivity Framework.

Compares constrained Top-K policies fairly under identical/matched churn regimes across:
  1. NYC HVFHV Stage D2 (92 days, Jul-Sep 2026)
  2. NYC Yellow Taxi Confirmatory Holdout (92 days, Jul-Sep 2026)

Includes fair baselines:
  - Greedy Cap-1 (low native churn)
  - Greedy Cap-2 (standard baseline)
  - Hysteresis Greedy (Dev-calibrated tau targeting Swap-Risk Dev churn)
  - Hysteresis Greedy (Matched-Day churn <= Swap-Risk daily churn)
  - Nominal MILP (cap=2, budget=Greedy Cap-2)
  - Swap-Risk MILP (lam=0.5, beta=0.25, M=28)

Evaluates assumption-dependent normalized utility:
    U(x; alpha, gamma) = CapturedPickups(x) - alpha * Churn(x) - gamma * NegativeSwapPickups(x)
where alpha = c_swap / v_pickup and gamma = p_bad / v_pickup are scenario assumptions
(NOT measured operational unit costs).
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import multiprocessing as mp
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

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

V5_SCRIPTS = REPO_ROOT / "scripts/chapter_05/alternative_paper/v5"
V4_SCRIPTS = REPO_ROOT / "scripts/chapter_05/alternative_paper/v4"
V3_SCRIPTS = REPO_ROOT / "scripts/chapter_05/alternative_paper/v3"
for p in (V5_SCRIPTS, V4_SCRIPTS, V3_SCRIPTS):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from r8_forecast_grid import f2_r8_forecast  # noqa: E402
from run_wp_a3_swap_risk import (  # noqa: E402
    PANEL_PATH as HVFHV_PANEL_PATH,
    build_f2_residual_history,
    load_cached_f2,
    load_complete_daily_panel,
)
from run_wp_a4_dataset2_yellow import build_yellow_daily_panel  # noqa: E402
from stable_topk import (  # noqa: E402
    SwapRiskOptimizer,
    compute_churn,
    negative_gain_metrics,
    solve_greedy_cap,
    solve_hysteresis_for_target_churn,
)

DEFAULT_OUTPUT = REPO_ROOT / "data/market_layer/wp_as2_economic_sensitivity"
ALPHAS = (0.0, 25.0, 50.0, 100.0, 150.0, 200.0, 300.0, 500.0)
GAMMAS = (0.0, 0.25, 0.5, 1.0, 1.5, 2.0)


def _eval_one_day(task: tuple) -> list[dict[str, Any]]:
    (
        dataset_name,
        origin_str,
        f2,
        actual,
        res_hist,
        dev_tau,
        k,
        cap,
    ) = task
    total_pickups = float(actual.sum())
    g1 = solve_greedy_cap(f2, k, 1)
    g2 = solve_greedy_cap(f2, k, cap)
    init = g2[0]
    budget_g2 = compute_churn(g2)

    nom_res = SwapRiskOptimizer(
        k=k, cap=cap, lam=0.0, beta=0.25, window=28, time_limit_ms=10000.0, active_top_n=25
    ).fit(res_hist).solve(f2, initial=init, budget=budget_g2)

    sr_res = SwapRiskOptimizer(
        k=k, cap=cap, lam=0.5, beta=0.25, window=28, time_limit_ms=10000.0, active_top_n=25
    ).fit(res_hist).solve(f2, initial=init, budget=budget_g2)

    hyst_dev = solve_greedy_cap(f2, k, cap, initial=init, min_gain=float(dev_tau))
    hyst_day, day_tau = solve_hysteresis_for_target_churn(
        f2, k, cap, sr_res.predicted_churn, initial=init
    )

    candidates = [
        ("Greedy_Cap1", g1, True),
        ("Greedy_Cap2", g2, True),
        ("Hysteresis_Greedy_DevTau", hyst_dev, True),
        ("Hysteresis_Greedy_MatchedDay", hyst_day, True),
        ("Nominal_MILP", nom_res.schedule, nom_res.certified),
        ("Swap_Risk_MILP", sr_res.schedule, sr_res.certified),
    ]
    rows = []
    for name, sched, cert in candidates:
        captured = float((actual * sched).sum())
        ch = compute_churn(sched)
        ng = negative_gain_metrics(sched, actual)
        rows.append(
            {
                "dataset": dataset_name,
                "origin": origin_str,
                "policy": name,
                "certified": int(bool(cert)),
                "total_pickups": total_pickups,
                "captured_pickups": captured,
                "coverage_pct": 100.0 * captured / total_pickups,
                "churn": ch,
                "negative_hours": int(ng["negative_hours"]),
                "transition_hours": int(ng["transition_hours"]),
                "total_slots": int(ng["total_slots"]),
                "negative_swap_pickups": float(ng["negative_swap_pickups"]),
                "matched_day_tau": float(day_tau) if name == "Hysteresis_Greedy_MatchedDay" else float(dev_tau if name == "Hysteresis_Greedy_DevTau" else 0.0),
            }
        )
    return rows


def _calibrate_hysteresis_tau_on_dev(
    dev_f2: dict[str, np.ndarray],
    dev_daily: dict[pd.Timestamp, np.ndarray],
    dev_res_hist: dict[pd.Timestamp, np.ndarray],
    target_mean_churn: float,
    k: int = 10,
    cap: int = 2,
) -> float:
    """Tune a single scalar hysteresis threshold tau on HVFHV Dev (never touching D2/Yellow) to match Swap-Risk Dev churn (~29.3/day)."""
    origins = sorted(dev_f2)
    best_tau = 0.0
    best_diff = float("inf")
    for tau in np.linspace(0.0, 20.0, 81):
        churns = [compute_churn(solve_greedy_cap(dev_f2[d], k, cap, min_gain=float(tau))) for d in origins]
        diff = abs(float(np.mean(churns)) - target_mean_churn)
        if diff < best_diff:
            best_diff = diff
            best_tau = float(tau)
    return best_tau


def _build_residual_window(
    origin_ts: pd.Timestamp,
    res_map: dict[pd.Timestamp, np.ndarray],
    window: int = 28,
    r8_days: int = 8,
) -> np.ndarray:
    elig = [s for s in sorted(res_map) if s + pd.Timedelta(days=r8_days) <= origin_ts]
    if len(elig) < window:
        raise ValueError(f"Insufficient R8 residual history for {origin_ts.date()}: {len(elig)} < {window}")
    return np.stack([res_map[s] for s in elig[-window:]], axis=0)


def run_economic_sensitivity(output_dir: Path, *, max_workers: int = 6) -> dict[str, Any]:
    t0 = time.perf_counter()
    output_dir.mkdir(parents=True, exist_ok=True)

    # 1. HVFHV Dev + D2
    hvfhv_daily = load_complete_daily_panel(HVFHV_PANEL_PATH)
    hvfhv_res = build_f2_residual_history(hvfhv_daily)
    dev_dates, dev_f2 = load_cached_f2("dev")
    d2_dates, d2_f2 = load_cached_f2("d2")

    # Swap-Risk Dev mean churn from V5 summary is ~29.33; calibrate Hysteresis tau on HVFHV Dev only
    dev_tau_hvfhv = _calibrate_hysteresis_tau_on_dev(dev_f2, hvfhv_daily, hvfhv_res, target_mean_churn=29.33)

    # 2. Yellow Taxi panel + F2-R8
    zone_ids = list(range(1, 264))
    yellow_daily, _ = build_yellow_daily_panel()
    yellow_res = build_f2_residual_history(yellow_daily)
    yellow_d2_dates = sorted(
        d for d in yellow_daily if pd.Timestamp("2026-07-01") <= d <= pd.Timestamp("2026-09-30")
    )
    yellow_dev_dates = sorted(
        d for d in yellow_daily if pd.Timestamp("2026-05-01") <= d <= pd.Timestamp("2026-06-30")
    )

    def _yellow_f2(origin_ts: pd.Timestamp) -> np.ndarray:
        cutoff = origin_ts - pd.Timedelta(days=8)
        pit = {s: mat for s, mat in yellow_daily.items() if s <= cutoff}
        f2_mat, err = f2_r8_forecast(origin_ts, pit, zone_ids)
        if f2_mat is None:
            raise RuntimeError(f"Missing Yellow F2-R8 on {origin_ts.date()}: {err}")
        return f2_mat

    yellow_dev_f2 = {d.strftime("%Y-%m-%d"): _yellow_f2(d) for d in yellow_dev_dates}
    # Sample 8 Yellow Dev origins to get Swap-Risk Dev target churn cleanly without peeking Holdout
    dev_sample = [yellow_dev_dates[i] for i in np.linspace(0, len(yellow_dev_dates) - 1, 8, dtype=int)]
    yellow_dev_sr_churns = []
    for d_ts in dev_sample:
        w_dev = yellow_dev_f2[d_ts.strftime("%Y-%m-%d")]
        g_dev = solve_greedy_cap(w_dev, 10, 2)
        sr_dev = SwapRiskOptimizer(
            k=10, cap=2, lam=0.5, beta=0.25, window=28, time_limit_ms=10000.0, active_top_n=25
        ).fit(_build_residual_window(d_ts, yellow_res)).solve(w_dev, initial=g_dev[0], budget=compute_churn(g_dev))
        yellow_dev_sr_churns.append(sr_dev.predicted_churn)
    dev_tau_yellow = _calibrate_hysteresis_tau_on_dev(
        yellow_dev_f2, yellow_daily, yellow_res, target_mean_churn=float(np.mean(yellow_dev_sr_churns))
    )

    tasks = []
    for d_str in d2_dates:
        d_ts = pd.Timestamp(d_str).normalize()
        tasks.append(
            (
                "HVFHV_D2",
                d_str,
                d2_f2[d_str],
                hvfhv_daily[d_ts],
                _build_residual_window(d_ts, hvfhv_res),
                dev_tau_hvfhv,
                10,
                2,
            )
        )
    for d_ts in yellow_d2_dates:
        tasks.append(
            (
                "Yellow_Taxi_Confirmatory",
                d_ts.strftime("%Y-%m-%d"),
                _yellow_f2(d_ts),
                yellow_daily[d_ts],
                _build_residual_window(d_ts, yellow_res),
                dev_tau_yellow,
                10,
                2,
            )
        )

    all_rows: list[dict[str, Any]] = []
    with concurrent.futures.ProcessPoolExecutor(
        max_workers=max_workers, mp_context=mp.get_context("spawn")
    ) as pool:
        for i, res_rows in enumerate(pool.map(_eval_one_day, tasks), start=1):
            all_rows.extend(res_rows)
            if i % 40 == 0 or i == len(tasks):
                print(f"[WP-AS2] Completed {i}/{len(tasks)} days ({time.perf_counter()-t0:.1f}s)", flush=True)

    daily_df = pd.DataFrame(all_rows)
    daily_df.to_csv(output_dir / "wp_as2_daily_policies.csv", index=False)

    # Policy summary table per dataset
    summary_rows = []
    for (ds, pol), grp in daily_df.groupby(["dataset", "policy"], sort=False):
        tot = float(grp["total_pickups"].sum())
        cap_sum = float(grp["captured_pickups"].sum())
        th = float(grp["transition_hours"].sum())
        ts = float(grp["total_slots"].sum())
        neg_h = float(grp["negative_hours"].sum())
        summary_rows.append(
            {
                "dataset": ds,
                "policy": pol,
                "days": int(len(grp)),
                "certified_days": int(grp["certified"].sum()),
                "pooled_coverage_pct": 100.0 * cap_sum / tot,
                "captured_pickups_sum": cap_sum,
                "mean_daily_churn": float(grp["churn"].mean()),
                "total_churn": int(grp["churn"].sum()),
                "neg_gain_all23_pct": 100.0 * neg_h / ts if ts else 0.0,
                "neg_gain_given_swap_pct": 100.0 * neg_h / th if th else 0.0,
                "negative_swap_pickups_sum": float(grp["negative_swap_pickups"].sum()),
            }
        )
    summary_df = pd.DataFrame(summary_rows)
    summary_df.to_csv(output_dir / "wp_as2_policy_summary.csv", index=False)

    # Assumption-dependent utility regime grid
    grid_rows = []
    for ds, ds_grp in daily_df.groupby("dataset"):
        agg = ds_grp.groupby("policy", sort=False).agg(
            captured=("captured_pickups", "sum"),
            churn=("churn", "sum"),
            neg_loss=("negative_swap_pickups", "sum"),
            days=("origin", "size"),
        )
        for alpha in ALPHAS:
            for gamma in GAMMAS:
                scores = {
                    pol: float(r["captured"] - alpha * r["churn"] - gamma * r["neg_loss"])
                    for pol, r in agg.iterrows()
                }
                winner = max(scores, key=scores.get)
                hyst_best = max(scores["Hysteresis_Greedy_DevTau"], scores["Hysteresis_Greedy_MatchedDay"])
                best_greedy_all = max(scores["Greedy_Cap1"], scores["Greedy_Cap2"], hyst_best)
                sr_score = scores["Swap_Risk_MILP"]
                grid_rows.append(
                    {
                        "dataset": ds,
                        "alpha_swap_cost_ratio": alpha,
                        "gamma_bad_swap_penalty": gamma,
                        "winner_policy": winner,
                        "swap_risk_minus_matched_hyst_per_day": (sr_score - scores["Hysteresis_Greedy_MatchedDay"]) / 92.0,
                        "swap_risk_minus_best_greedy_per_day": (sr_score - best_greedy_all) / 92.0,
                        "swap_risk_minus_nominal_per_day": (sr_score - scores["Nominal_MILP"]) / 92.0,
                        "nominal_minus_greedy_cap2_per_day": (scores["Nominal_MILP"] - scores["Greedy_Cap2"]) / 92.0,
                    }
                )
    grid_df = pd.DataFrame(grid_rows)
    grid_df.to_csv(output_dir / "wp_as2_economic_regime_grid.csv", index=False)

    report = {
        "experiment": "WP-AS2 Assumption-Dependent Economic Sensitivity with Fair Matched-Churn Baselines",
        "disclaimer": (
            "alpha = c_swap / v_pickup and gamma = p_bad / v_pickup are scenario parameters "
            "(NOT observed platform operating costs); conclusions depend strictly on assumed (alpha, gamma)."
        ),
        "dev_calibrated_hysteresis_tau": {
            "hvfhv_dev_tau": dev_tau_hvfhv,
            "yellow_dev_tau": dev_tau_yellow,
        },
        "policy_summary": summary_rows,
        "winner_counts_across_48_scenarios": {
            ds: sub["winner_policy"].value_counts().to_dict()
            for ds, sub in grid_df.groupby("dataset")
        },
        "runtime_seconds": round(time.perf_counter() - t0, 2),
    }
    (output_dir / "wp_as2_report.json").write_text(json.dumps(report, indent=2) + "\n")
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--workers", type=int, default=6)
    args = parser.parse_args(argv)
    report = run_economic_sensitivity(args.output.resolve(), max_workers=args.workers)
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
