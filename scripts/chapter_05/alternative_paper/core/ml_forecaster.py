#!/usr/bin/env python3
"""Strictly causal learned ML forecasters (HistGBDT-Poisson & Ridge) with weekly expanding refits.

Zero-leakage design:
  - For evaluation day d and lag L in {1, 14}, every feature x_{d,h,z} depends ONLY on complete
    observed days s <= d - L (skipping DST days symmetrically).
  - Out-of-sample (OOS) predictions are produced in disjoint 7-day blocks [b0, b0 + 6].
    The model for block [b0, b0 + 6] is trained STRICTLY on valid feature days u with
    dates[u] <= dates[b0] - L (so u <= s - L for every day s in the block).
  - The M=28-day causal residual bank {y_s - y_hat_OOS_s} for day d selects the 28 most recent
    OOS days s <= d - L, producing sigma[t, z] = mean_s |e[s, t, z]| synchronized identically
    with the Same-DOW baselines.
"""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path
from typing import Any, Iterable

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
PKG = HERE.parent
if str(PKG) not in sys.path:
    sys.path.insert(0, str(PKG))

from core.data_loader import (  # noqa: E402
    build_causal_bundles,
    compute_sigma_l1,
    load_nyc_2025_daily,
    load_nyc_2026_daily,
)

CACHE_DIR = ROOT / "data/benchmarks/alternative_pickup_hotspots/cache"
CACHE_PATH = CACHE_DIR / "ml_forecasts_cache.npz"

FEATURE_NAMES = (
    "lag_L_same_hr",
    "lag_dow1",
    "lag_dow2",
    "mean_dow_4w",
    "mean_7d_hr",
    "mean_28d_hr",
    "mean_7d_z_tot",
    "ratio_7d_28d_z",
    "prev_hr_dow4w",
    "next_hr_dow4w",
    "hour_sin",
    "hour_cos",
    "dow",
    "is_weekend",
    "zone_idx",
)
N_FEATURES = len(FEATURE_NAMES)
DEFAULT_OOS_START_2025 = "2025-03-18"
DEFAULT_OOS_START_2026 = "2026-05-15"


def build_feature_matrix_for_day(
    dates: list[pd.Timestamp],
    dows: np.ndarray,
    Y: np.ndarray,
    day_idx: int,
    lag_days: int,
) -> np.ndarray | None:
    """Build strictly causal (24*Z, N_FEATURES) float32 matrix for dates[day_idx].

    Reads ONLY rows i < day_idx with dates[i] <= dates[day_idx] - lag_days.
    Returns None if fewer than 28 complete history days or fewer than 2 same-DOW
    days exist at or before the cutoff.
    """
    d = dates[day_idx]
    cutoff = d - pd.Timedelta(days=lag_days)
    # Find largest index <= cutoff (dates is strictly sorted).
    end = day_idx
    hist_idxs = [i for i in range(end) if dates[i] <= cutoff]
    if len(hist_idxs) < 28:
        return None
    dow_d = int(dows[day_idx])
    same_dow = [i for i in reversed(hist_idxs) if int(dows[i]) == dow_d]
    if len(same_dow) < 2:
        return None

    _, T, Z = Y.shape
    lag_L = Y[hist_idxs[-1]]
    lag_dow1 = Y[same_dow[0]]
    lag_dow2 = Y[same_dow[1]]
    mean_dow4 = Y[same_dow[:4]].mean(axis=0)
    mean_7d = Y[hist_idxs[-7:]].mean(axis=0)
    mean_28d = Y[hist_idxs[-28:]].mean(axis=0)
    z_tot_7 = mean_7d.sum(axis=0, keepdims=True)
    z_tot_28 = mean_28d.sum(axis=0, keepdims=True)
    ratio_7_28 = (z_tot_7 + 1.0) / (z_tot_28 + 1.0)

    prev_dow4 = np.roll(mean_dow4, 1, axis=0)
    next_dow4 = np.roll(mean_dow4, -1, axis=0)

    hours = np.arange(T, dtype=np.float32)[:, None]
    h_sin = np.sin(2.0 * np.pi * hours / 24.0)
    h_cos = np.cos(2.0 * np.pi * hours / 24.0)
    z_idx = np.arange(Z, dtype=np.float32)[None, :]

    X = np.empty((T, Z, N_FEATURES), dtype=np.float32)
    X[:, :, 0] = lag_L
    X[:, :, 1] = lag_dow1
    X[:, :, 2] = lag_dow2
    X[:, :, 3] = mean_dow4
    X[:, :, 4] = mean_7d
    X[:, :, 5] = mean_28d
    X[:, :, 6] = z_tot_7
    X[:, :, 7] = ratio_7_28
    X[:, :, 8] = prev_dow4
    X[:, :, 9] = next_dow4
    X[:, :, 10] = h_sin
    X[:, :, 11] = h_cos
    X[:, :, 12] = float(dow_d)
    X[:, :, 13] = 1.0 if dow_d >= 5 else 0.0
    X[:, :, 14] = z_idx
    return X.reshape(T * Z, N_FEATURES)


def _make_model(model_name: str, seed: int = 20261225):
    if model_name == "ml_hgbt":
        return HistGradientBoostingRegressor(
            loss="poisson",
            max_iter=150,
            max_depth=6,
            learning_rate=0.06,
            min_samples_leaf=50,
            l2_regularization=1.0,
            random_state=seed,
        )
    if model_name == "ml_ridge":
        return Pipeline([("scaler", StandardScaler()), ("ridge", Ridge(alpha=10.0))])
    raise ValueError(f"Unknown ML model: {model_name!r}")


def generate_oos_predictions(
    daily: dict[pd.Timestamp, np.ndarray],
    lag_days: int,
    model_name: str,
    oos_start: str | pd.Timestamp,
    block_days: int = 7,
    seed: int = 20261225,
    max_train_days: int | None = None,
) -> dict[pd.Timestamp, np.ndarray]:
    """Generate strictly causal weekly expanding-window OOS predictions.

    Guaranteed invariant: for every evaluation day s in [block_start, block_start+6],
    every training day u satisfies dates[u] <= dates[block_start] - lag_days <= dates[s] - lag_days,
    and every feature x_{u,h,z} reads only days <= dates[u] - lag_days.
    """
    dates = sorted(daily.keys())
    Y = np.stack([daily[d] for d in dates], axis=0).astype(np.float32)
    dows = np.asarray([d.dayofweek for d in dates], dtype=np.int32)
    _, T, Z = Y.shape
    oos_start_ts = pd.Timestamp(oos_start)

    # Precompute feature matrices only for days where features exist.
    feat_by_idx: dict[int, np.ndarray] = {}
    for i in range(len(dates)):
        Xi = build_feature_matrix_for_day(dates, dows, Y, i, lag_days=lag_days)
        if Xi is not None:
            feat_by_idx[i] = Xi

    valid_idxs = sorted(feat_by_idx.keys())
    target_idxs = [i for i in valid_idxs if dates[i] >= oos_start_ts]
    if not target_idxs:
        raise ValueError(f"No valid OOS target days >= {oos_start_ts.date()} for lag={lag_days}")

    preds: dict[pd.Timestamp, np.ndarray] = {}
    # Partition target_idxs into disjoint calendar blocks of width `block_days`.
    pos = 0
    while pos < len(target_idxs):
        b_start_idx = target_idxs[pos]
        b_start_date = dates[b_start_idx]
        b_end_date = b_start_date + pd.Timedelta(days=block_days)
        block_idxs: list[int] = []
        while pos < len(target_idxs) and dates[target_idxs[pos]] < b_end_date:
            block_idxs.append(target_idxs[pos])
            pos += 1

        train_cutoff = b_start_date - pd.Timedelta(days=lag_days)
        train_idxs = [i for i in valid_idxs if dates[i] <= train_cutoff]
        if max_train_days is not None and len(train_idxs) > max_train_days:
            train_idxs = train_idxs[-max_train_days:]
        if not train_idxs:
            raise ValueError(
                f"No valid training days <= {train_cutoff.date()} for block starting {b_start_date.date()} (lag={lag_days})"
            )

        X_tr = np.concatenate([feat_by_idx[i] for i in train_idxs], axis=0)
        y_tr = Y[train_idxs].reshape(-1)
        model = _make_model(model_name, seed=seed)
        model.fit(X_tr, y_tr)

        X_te = np.concatenate([feat_by_idx[i] for i in block_idxs], axis=0)
        yhat = np.maximum(0.0, np.asarray(model.predict(X_te), dtype=np.float64)).reshape(len(block_idxs), T, Z)
        for k, i in enumerate(block_idxs):
            preds[dates[i]] = yhat[k]

    return preds


def build_ml_bundles(
    daily: dict[pd.Timestamp, np.ndarray],
    oos_preds: dict[pd.Timestamp, np.ndarray],
    eval_days: Iterable[pd.Timestamp],
    lag_days: int,
    m_window: int = 28,
) -> list[dict[str, Any]]:
    """Build synchronized causal ML forecast + M-day OOS residual bank bundles."""
    sorted_days = sorted(daily.keys())
    bundles: list[dict[str, Any]] = []
    for raw_d in eval_days:
        d = pd.Timestamp(raw_d)
        if d not in daily:
            raise KeyError(f"Evaluation day {d.date()} missing from daily panel")
        if d not in oos_preds:
            raise KeyError(f"OOS ML forecast missing for {d.date()}")
        cutoff = d - pd.Timedelta(days=lag_days)
        bank: list[np.ndarray] = []
        bank_dates: list[pd.Timestamp] = []
        for s in reversed(sorted_days):
            if s > cutoff or s not in oos_preds:
                continue
            bank.append(daily[s] - oos_preds[s])
            bank_dates.append(s)
            if len(bank) == m_window:
                break
        if len(bank) < m_window:
            raise ValueError(
                f"Insufficient ML causal residual bank for {d.date()} lag={lag_days}: got {len(bank)} < {m_window}"
            )
        residuals = np.stack(bank, axis=0)
        sigma = compute_sigma_l1(residuals)
        bundles.append(
            {
                "origin": d.strftime("%Y-%m-%d"),
                "date": d,
                "lag_days": int(lag_days),
                "cutoff_date": cutoff.strftime("%Y-%m-%d"),
                "y": daily[d],
                "w": oos_preds[d],
                "residuals": residuals,
                "sigma": sigma,
                "bank_dates": [x.strftime("%Y-%m-%d") for x in reversed(bank_dates)],
            }
        )
    return bundles


def _cache_key(year: int, service: str, lag_days: int, model_name: str) -> str:
    return f"{year}_{service.lower()}_lag{lag_days}_{model_name}"


def load_or_build_ml_cache(
    force_rebuild: bool = False,
    models: tuple[str, ...] = ("ml_hgbt", "ml_ridge"),
    lags: tuple[int, ...] = (1, 14),
    services: tuple[str, ...] = ("HVFHV", "Yellow"),
    years: tuple[int, ...] = (2025, 2026),
) -> dict[str, dict[pd.Timestamp, np.ndarray]]:
    """Load cached OOS ML predictions or compute & persist all missing combinations."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    existing: dict[str, np.ndarray] = {}
    if CACHE_PATH.is_file() and not force_rebuild:
        with np.load(CACHE_PATH, allow_pickle=False) as zf:
            existing = {k: zf[k] for k in zf.files}

    needed: list[tuple[int, str, int, str]] = []
    for yr in years:
        for svc in services:
            for lag in lags:
                for mn in models:
                    ck = _cache_key(yr, svc, lag, mn)
                    if force_rebuild or f"{ck}_dates" not in existing or f"{ck}_preds" not in existing:
                        needed.append((yr, svc, lag, mn))

    if needed:
        t0 = time.perf_counter()
        daily_map: dict[tuple[int, str], dict[pd.Timestamp, np.ndarray]] = {}
        for yr, svc, lag, mn in needed:
            if (yr, svc) not in daily_map:
                daily_map[(yr, svc)] = load_nyc_2025_daily(svc) if yr == 2025 else load_nyc_2026_daily(svc)
            oos_start = DEFAULT_OOS_START_2025 if yr == 2025 else DEFAULT_OOS_START_2026
            t1 = time.perf_counter()
            preds = generate_oos_predictions(
                daily_map[(yr, svc)],
                lag_days=lag,
                model_name=mn,
                oos_start=oos_start,
                block_days=7,
            )
            dt_list = sorted(preds.keys())
            ck = _cache_key(yr, svc, lag, mn)
            existing[f"{ck}_dates"] = np.asarray([d.strftime("%Y-%m-%d") for d in dt_list], dtype="U10")
            existing[f"{ck}_preds"] = np.stack([preds[d] for d in dt_list], axis=0).astype(np.float32)
            print(
                f"  [ML Cache] built {ck}: {len(dt_list)} days ({dt_list[0].date()}..{dt_list[-1].date()}) "
                f"in {time.perf_counter() - t1:.1f}s",
                flush=True,
            )
        np.savez_compressed(CACHE_PATH, **existing)
        print(f"[ML Cache] saved {CACHE_PATH} ({CACHE_PATH.stat().st_size / 1e6:.2f} MB) in {time.perf_counter() - t0:.1f}s", flush=True)

    out: dict[str, dict[pd.Timestamp, np.ndarray]] = {}
    for yr in years:
        for svc in services:
            for lag in lags:
                for mn in models:
                    ck = _cache_key(yr, svc, lag, mn)
                    if f"{ck}_dates" in existing and f"{ck}_preds" in existing:
                        ds = existing[f"{ck}_dates"]
                        ps = existing[f"{ck}_preds"]
                        out[ck] = {pd.Timestamp(str(ds[i])): ps[i].astype(np.float64) for i in range(len(ds))}
    return out


def _wape(bundles: list[dict[str, Any]]) -> float:
    abs_err = sum(float(np.abs(b["y"] - b["w"]).sum()) for b in bundles)
    tot_y = sum(float(b["y"].sum()) for b in bundles)
    return 100.0 * abs_err / tot_y if tot_y > 0 else float("nan")


def main() -> None:
    cache = load_or_build_ml_cache(force_rebuild=False)
    print("\n=== WAPE COMPARISON: Same-DOW vs. HistGBDT-Poisson vs. Ridge ===")
    print(f"{'Year':<6} {'Split':<10} {'Service':<8} {'Lag':>3} | {'Same-DOW':>9} {'HistGBDT':>9} {'Ridge':>9} | {'d(HGBT-DOW)':>11}")
    print("-" * 78)
    for yr, splits in (
        (2025, (("MayJun", "2025-05-01", "2025-07-01"), ("Q3", "2025-07-01", "2025-10-01"))),
        (2026, (("Q3", "2026-07-01", "2026-10-01"),)),
    ):
        for svc in ("HVFHV", "Yellow"):
            daily = load_nyc_2025_daily(svc) if yr == 2025 else load_nyc_2026_daily(svc)
            for sp_name, s0, s1 in splits:
                ev = [d for d in sorted(daily) if pd.Timestamp(s0) <= d < pd.Timestamp(s1)]
                for lag in (1, 14):
                    b_dow = build_causal_bundles(daily, ev, lag_days=lag, m_window=28)
                    b_hgbt = build_ml_bundles(daily, cache[_cache_key(yr, svc, lag, "ml_hgbt")], ev, lag_days=lag, m_window=28)
                    b_ridge = build_ml_bundles(daily, cache[_cache_key(yr, svc, lag, "ml_ridge")], ev, lag_days=lag, m_window=28)
                    wd, wh, wr = _wape(b_dow), _wape(b_hgbt), _wape(b_ridge)
                    print(f"{yr:<6} {sp_name:<10} {svc:<8} {lag:>3} | {wd:>8.2f}% {wh:>8.2f}% {wr:>8.2f}% | {wh - wd:>+10.2f}pp")


if __name__ == "__main__":
    main()
