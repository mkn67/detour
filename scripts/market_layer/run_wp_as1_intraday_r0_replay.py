#!/usr/bin/env python3
"""WP-AS1: Strictly Causal Day-Ahead Offline Replay (R0-D1 1-Day Lag vs F2-R8 8-Day Lag).

Eliminates intraday lookahead leakage by restricting all ML features for day `d`
strictly to observations at or before `d - 1 23:00` (valid at 00:00 forecast origin).
Models `HistGradientBoostingRegressor` (Poisson mean + Quantile q10/q90) compare
latest 1-day-lag telemetry (`R0-D1`: yesterday's 22h/23h, yesterday same-hour,
yesterday zone total, 7-day rolling mean, yesterday-vs-7d anomaly) against 8-day-delayed
seasonal batch baseline (`F2-R8`) over the 92-day HVFHV D2 holdout (Jul-Sep 2026).

Framing caveat: NYC TLC records are published monthly; `ML_R0_D1_Causal` simulates
day-ahead 00:00 forecast origin availability (1-day lag), NOT intraday real-time updates.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import multiprocessing as mp
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor

REPO_ROOT = Path(__file__).resolve().parents[2]
for p in (
    REPO_ROOT,
    REPO_ROOT / "scripts/chapter_05/alternative_paper/v5",
    REPO_ROOT / "scripts/chapter_05/alternative_paper/v4",
    REPO_ROOT / "scripts/chapter_05/alternative_paper/v3",
):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from run_wp_a3_swap_risk import (  # noqa: E402
    PANEL_PATH,
    build_f2_residual_history,
    load_cached_f2,
    load_complete_daily_panel,
)
from stable_topk import (  # noqa: E402
    SwapRiskOptimizer,
    compute_churn,
    negative_gain_metrics,
    solve_greedy_cap,
)

DEFAULT_OUTPUT = REPO_ROOT / "data/market_layer/wp_as1_intraday_r0_replay"

FEATURE_NAMES = [
    "lag_d1_same_hr",
    "lag_d1_prev_hr",
    "yesterday_23h",
    "yesterday_22h",
    "yesterday_zone_total",
    "yesterday_vs_d8_total",
    "lag_d2_same_hr",
    "lag_d7_same_hr",
    "roll_7d_same_hr",
    "roll_4w_same_hr",
    "hour_of_day",
    "day_of_week",
    "is_weekend",
    "zone_idx",
]


def build_causal_day_ahead_features(
    y: np.ndarray, idx: pd.DatetimeIndex
) -> np.ndarray:
    """Build strictly 00:00-causal (<= d-1 23:00) feature tensor from dense hourly matrix y (H, Z).

    Every feature at timestamp `(d, h)` depends strictly on days `<= d - 1` so feeding
    all 24 hours into a day-ahead MILP has zero same-day future leakage.
    """
    h_tot, n_zones = y.shape
    if h_tot % 24 != 0:
        raise ValueError(f"Expected multiple of 24 hours, got {h_tot}")
    n_days = h_tot // 24
    y_day = y.reshape(n_days, 24, n_zones)  # (D, 24, Z)

    def day_shift(k_days: int) -> np.ndarray:
        out = np.full_like(y_day, np.nan)
        if k_days < n_days:
            out[k_days:] = y_day[:-k_days]
        return out

    d1 = day_shift(1)
    d2 = day_shift(2)
    d7 = day_shift(7)
    d8 = day_shift(8)
    d14 = day_shift(14)
    d21 = day_shift(21)
    d28 = day_shift(28)

    # Yesterday prev-hour: for h=0 use d-2 23:00 (still <= d-1!), for h>0 use d-1 h-1
    d1_prev_hr = np.roll(d1, shift=1, axis=1)
    d1_prev_hr[:, 0, :] = d2[:, 23, :]

    # Broadcast yesterday 23:00, 22:00, and yesterday 24h zone total across all 24h of day d
    y_23h = np.broadcast_to(d1[:, 23:24, :], (n_days, 24, n_zones))
    y_22h = np.broadcast_to(d1[:, 22:23, :], (n_days, 24, n_zones))
    y_tot = np.broadcast_to(d1.sum(axis=1, keepdims=True), (n_days, 24, n_zones))
    d8_tot = np.broadcast_to(d8.sum(axis=1, keepdims=True), (n_days, 24, n_zones))
    y_vs_d8_tot = y_tot - d8_tot

    roll_7d = sum(day_shift(k) for k in range(1, 8)) / 7.0
    roll_4w = (d7 + d14 + d21 + d28) / 4.0

    feats_day = np.stack(
        [
            d1,
            d1_prev_hr,
            y_23h,
            y_22h,
            y_tot,
            y_vs_d8_tot,
            d2,
            d7,
            roll_7d,
            roll_4w,
        ],
        axis=-1,
    )  # (D, 24, Z, 10)
    feats = feats_day.reshape(h_tot, n_zones, 10)

    hours = np.broadcast_to(idx.hour.to_numpy(dtype=np.float64)[:, None], (h_tot, n_zones))
    dows = np.broadcast_to(idx.dayofweek.to_numpy(dtype=np.float64)[:, None], (h_tot, n_zones))
    wknd = (dows >= 5).astype(np.float64)
    zones = np.broadcast_to(np.arange(n_zones, dtype=np.float64)[None, :], (h_tot, n_zones))

    extra = np.stack([hours, dows, wknd, zones], axis=-1)
    return np.concatenate([feats, extra], axis=-1)


def build_hourly_feature_tensor(panel_path: Path) -> tuple[pd.DatetimeIndex, np.ndarray, np.ndarray]:
    """Load HVFHV hourly panel and build 00:00-causal (R0-D1) feature tensor."""
    df = pd.read_parquet(panel_path)
    df["local_timestamp"] = pd.to_datetime(df["local_timestamp"])
    idx = pd.date_range("2026-01-01 00:00:00", "2026-09-30 23:00:00", freq="1h")
    piv = (
        df.pivot(index="local_timestamp", columns="zone_id", values="snapshot_count")
        .reindex(index=idx, columns=list(range(1, 264)))
        .fillna(0.0)
    )
    y = piv.to_numpy(dtype=np.float64)  # (H, 263)
    feats = build_causal_day_ahead_features(y, idx)
    return idx, y, feats


def _flatten_window(
    idx: pd.DatetimeIndex,
    y: np.ndarray,
    feats: np.ndarray,
    start_date: str,
    end_date: str,
) -> tuple[np.ndarray, np.ndarray]:
    mask = (idx >= pd.Timestamp(start_date)) & (idx <= pd.Timestamp(end_date) + pd.Timedelta(hours=23))
    x_sub = feats[mask].reshape(-1, feats.shape[-1])
    y_sub = y[mask].reshape(-1)
    return x_sub, y_sub


def _eval_regime_day(task: tuple) -> list[dict[str, Any]]:
    regime, d_str, w, y_act, res_win, tau_dev = task
    k, cap = 10, 2
    tot = float(y_act.sum())
    g2 = solve_greedy_cap(w, k, cap)
    init = g2[0]
    budget = compute_churn(g2)
    hyst = solve_greedy_cap(w, k, cap, initial=init, min_gain=float(tau_dev))
    nom = SwapRiskOptimizer(
        k=k, cap=cap, lam=0.0, beta=0.25, window=28, time_limit_ms=10000.0, active_top_n=25
    ).fit(res_win).solve(w, initial=init, budget=budget)
    sr = SwapRiskOptimizer(
        k=k, cap=cap, lam=0.5, beta=0.25, window=28, time_limit_ms=10000.0, active_top_n=25
    ).fit(res_win).solve(w, initial=init, budget=budget)

    rows = []
    for pol, sched, cert in [
        ("Greedy_Cap2", g2, True),
        ("Hysteresis_Greedy_DevTau", hyst, True),
        ("Nominal_MILP", nom.schedule, nom.certified),
        ("Swap_Risk_MILP", sr.schedule, sr.certified),
    ]:
        cov = float((y_act * sched).sum())
        ng = negative_gain_metrics(sched, y_act)
        rows.append(
            {
                "regime": regime,
                "origin": d_str,
                "policy": pol,
                "certified": int(bool(cert)),
                "total_pickups": tot,
                "captured_pickups": cov,
                "coverage_pct": 100.0 * cov / tot,
                "churn": compute_churn(sched),
                "negative_hours": int(ng["negative_hours"]),
                "transition_hours": int(ng["transition_hours"]),
                "total_slots": int(ng["total_slots"]),
                "negative_swap_pickups": float(ng["negative_swap_pickups"]),
            }
        )
    return rows


def run_replay(output_dir: Path, *, workers: int = 8) -> dict[str, Any]:
    t0 = time.perf_counter()
    output_dir.mkdir(parents=True, exist_ok=True)

    idx, y_mat, feats = build_hourly_feature_tensor(PANEL_PATH)
    daily_panel = load_complete_daily_panel(PANEL_PATH)
    f2_res_map = build_f2_residual_history(daily_panel)
    dev_dates, dev_f2 = load_cached_f2("dev")
    d2_dates, d2_f2 = load_cached_f2("d2")

    # Stage 1 model (trained Jan 29 - Apr 30) to generate out-of-sample Dev forecasts & residuals (May-Jun)
    x_tr1, y_tr1 = _flatten_window(idx, y_mat, feats, "2026-01-29", "2026-04-30")
    model_dev = HistGradientBoostingRegressor(
        loss="poisson", max_depth=8, learning_rate=0.06, max_iter=200, random_state=42
    ).fit(x_tr1, y_tr1)

    # Stage 2 model (trained Jan 29 - Jun 30) + Quantile q10/q90 for D2 (Jul-Sep)
    x_tr2, y_tr2 = _flatten_window(idx, y_mat, feats, "2026-01-29", "2026-06-30")
    model_d2 = HistGradientBoostingRegressor(
        loss="poisson", max_depth=8, learning_rate=0.06, max_iter=200, random_state=42
    ).fit(x_tr2, y_tr2)

    q10_mod = HistGradientBoostingRegressor(
        loss="quantile", quantile=0.10, max_depth=6, learning_rate=0.08, max_iter=120, random_state=42
    ).fit(x_tr2, y_tr2)
    q90_mod = HistGradientBoostingRegressor(
        loss="quantile", quantile=0.90, max_depth=6, learning_rate=0.08, max_iter=120, random_state=42
    ).fit(x_tr2, y_tr2)

    def predict_daily(model, start_d: str, end_d: str) -> dict[str, np.ndarray]:
        sub_mask = (idx >= pd.Timestamp(start_d)) & (idx <= pd.Timestamp(end_d) + pd.Timedelta(hours=23))
        sub_idx = idx[sub_mask]
        x_flat = feats[sub_mask].reshape(-1, feats.shape[-1])
        pred = np.maximum(model.predict(x_flat).reshape(len(sub_idx), 263), 0.0)
        out: dict[str, np.ndarray] = {}
        dates = sorted({ts.strftime("%Y-%m-%d") for ts in sub_idx})
        for d_s in dates:
            day_mask = sub_idx.strftime("%Y-%m-%d") == d_s
            if int(day_mask.sum()) == 24:
                out[d_s] = pred[day_mask]
        return out

    dev_r0 = predict_daily(model_dev, "2026-05-01", "2026-06-30")
    d2_r0 = predict_daily(model_d2, "2026-07-01", "2026-09-30")
    d2_q10 = predict_daily(q10_mod, "2026-07-01", "2026-09-30")
    d2_q90 = predict_daily(q90_mod, "2026-07-01", "2026-09-30")

    jun_r0 = {k: v for k, v in dev_r0.items() if k >= "2026-06-01"}
    r0_all_preds = {**jun_r0, **d2_r0}
    r0_res_map: dict[pd.Timestamp, np.ndarray] = {}
    for d_s, pred_mat in r0_all_preds.items():
        d_ts = pd.Timestamp(d_s).normalize()
        if d_ts in daily_panel:
            r0_res_map[d_ts] = daily_panel[d_ts] - pred_mat

    f2_abs_err, f2_sq_err, f2_tot = 0.0, 0.0, 0.0
    r0_abs_err, r0_sq_err, r0_tot = 0.0, 0.0, 0.0
    r0_pi80_cover, r0_pi80_width, r0_n_cells = 0.0, 0.0, 0
    for d_s in d2_dates:
        y_act = daily_panel[pd.Timestamp(d_s).normalize()]
        e_f2 = y_act - d2_f2[d_s]
        e_r0 = y_act - d2_r0[d_s]
        f2_abs_err += float(np.abs(e_f2).sum())
        f2_sq_err += float((e_f2 ** 2).sum())
        f2_tot += float(y_act.sum())
        r0_abs_err += float(np.abs(e_r0).sum())
        r0_sq_err += float((e_r0 ** 2).sum())
        r0_tot += float(y_act.sum())
        lo, hi = d2_q10[d_s], d2_q90[d_s]
        r0_pi80_cover += float(((y_act >= lo) & (y_act <= hi)).sum())
        r0_pi80_width += float(np.maximum(hi - lo, 0.0).sum())
        r0_n_cells += int(y_act.size)

    def calibrate_tau(dev_dict: dict[str, np.ndarray], res_source: dict[pd.Timestamp, np.ndarray], cutoff_days: int) -> float:
        sample_days = [sorted(dev_dict)[i] for i in np.linspace(28, len(dev_dict) - 1, 8, dtype=int)]
        sr_churns = []
        for d_s in sample_days:
            d_ts = pd.Timestamp(d_s).normalize()
            elig = [s for s in sorted(res_source) if s + pd.Timedelta(days=cutoff_days) <= d_ts][-28:]
            if len(elig) < 10:
                continue
            rwin = np.stack([res_source[s] for s in elig], axis=0)
            w_d = dev_dict[d_s]
            g_d = solve_greedy_cap(w_d, 10, 2)
            sr_d = SwapRiskOptimizer(
                k=10, cap=2, lam=0.5, beta=0.25, window=min(28, len(elig)), time_limit_ms=10000.0, active_top_n=25
            ).fit(rwin).solve(w_d, initial=g_d[0], budget=compute_churn(g_d))
            sr_churns.append(sr_d.predicted_churn)
        target_ch = float(np.mean(sr_churns)) if sr_churns else 29.0
        best_tau, best_diff = 0.0, float("inf")
        all_dev = sorted(dev_dict)
        for tau in np.linspace(0.0, 20.0, 81):
            mean_ch = float(np.mean([compute_churn(solve_greedy_cap(dev_dict[d], 10, 2, min_gain=float(tau))) for d in all_dev]))
            diff = abs(mean_ch - target_ch)
            if diff < best_diff:
                best_diff = diff
                best_tau = float(tau)
        return best_tau

    tau_f2 = calibrate_tau(dev_f2, f2_res_map, 8)
    tau_r0 = calibrate_tau(dev_r0, r0_res_map, 1)

    tasks = []
    sorted_f2_res = sorted(f2_res_map)
    sorted_r0_res = sorted(r0_res_map)
    for d_s in d2_dates:
        d_ts = pd.Timestamp(d_s).normalize()
        y_act = daily_panel[d_ts]
        f2_elig = [s for s in sorted_f2_res if s + pd.Timedelta(days=8) <= d_ts][-28:]
        r0_elig = [s for s in sorted_r0_res if s + pd.Timedelta(days=1) <= d_ts][-28:]
        tasks.append(
            ("F2_R8_Batch", d_s, d2_f2[d_s], y_act, np.stack([f2_res_map[s] for s in f2_elig], axis=0), tau_f2)
        )
        tasks.append(
            ("ML_R0_D1_Causal", d_s, d2_r0[d_s], y_act, np.stack([r0_res_map[s] for s in r0_elig], axis=0), tau_r0)
        )

    rows: list[dict[str, Any]] = []
    with concurrent.futures.ProcessPoolExecutor(
        max_workers=workers, mp_context=mp.get_context("spawn")
    ) as pool:
        for i, res_rows in enumerate(pool.map(_eval_regime_day, tasks), start=1):
            rows.extend(res_rows)
            if i % 40 == 0 or i == len(tasks):
                print(f"[WP-AS1] Completed {i}/{len(tasks)} regime-days ({time.perf_counter()-t0:.1f}s)", flush=True)

    daily_df = pd.DataFrame(rows)
    daily_df.to_csv(output_dir / "wp_as1_daily_replay.csv", index=False)

    summary_rows = []
    for (reg, pol), grp in daily_df.groupby(["regime", "policy"], sort=False):
        tot = float(grp["total_pickups"].sum())
        cov = float(grp["captured_pickups"].sum())
        th = float(grp["transition_hours"].sum())
        ts = float(grp["total_slots"].sum())
        neg_h = float(grp["negative_hours"].sum())
        summary_rows.append(
            {
                "regime": reg,
                "policy": pol,
                "days": int(len(grp)),
                "certified_days": int(grp["certified"].sum()),
                "pooled_coverage_pct": 100.0 * cov / tot,
                "mean_daily_churn": float(grp["churn"].mean()),
                "neg_gain_all23_pct": 100.0 * neg_h / ts if ts else 0.0,
                "neg_gain_given_swap_pct": 100.0 * neg_h / th if th else 0.0,
                "negative_swap_pickups_sum": float(grp["negative_swap_pickups"].sum()),
            }
        )
    summary_df = pd.DataFrame(summary_rows)
    summary_df.to_csv(output_dir / "wp_as1_policy_summary.csv", index=False)

    report = {
        "experiment": "WP-AS1 Strictly Causal Day-Ahead Replay (ML_R0_D1_Causal vs Batch F2_R8)",
        "disclaimer": (
            "NYC TLC trip records are published monthly; ML_R0_D1_Causal uses strictly <= d-1 23:00 "
            "telemetry (1-day lag available at 00:00 forecast origin) vs F2_R8 batch delay (8-day lag), "
            "with zero same-day future leakage into 24h MILP."
        ),
        "forecast_accuracy_d2_92d": {
            "F2_R8_Batch": {
                "wape_pct": round(100.0 * f2_abs_err / f2_tot, 4),
                "rmse": round(float(np.sqrt(f2_sq_err / r0_n_cells)), 4),
            },
            "ML_R0_D1_Causal": {
                "wape_pct": round(100.0 * r0_abs_err / r0_tot, 4),
                "rmse": round(float(np.sqrt(r0_sq_err / r0_n_cells)), 4),
                "pi80_empirical_coverage_pct": round(100.0 * r0_pi80_cover / r0_n_cells, 2),
                "pi80_mean_width_pickups": round(r0_pi80_width / r0_n_cells, 2),
            },
        },
        "dev_hysteresis_tau": {"F2_R8": tau_f2, "ML_R0_D1_Causal": tau_r0},
        "policy_summary": summary_rows,
        "runtime_seconds": round(time.perf_counter() - t0, 2),
    }
    (output_dir / "wp_as1_report.json").write_text(json.dumps(report, indent=2) + "\n")
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args(argv)
    report = run_replay(args.output.resolve(), workers=args.workers)
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
