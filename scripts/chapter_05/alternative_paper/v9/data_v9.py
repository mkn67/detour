"""Self-contained, zero-leakage V9.5 data loader and causal forecaster.

Reads existing cached hourly count parquets on disk (zero downloads, zero writes
to v5-v8 directories):
  - NYC 2025 HVFHV & Yellow: fixed 263 TLC zones, symmetric DST skip 2025-03-09.
  - London Santander Cycles 2025: pre-Q3 active stations (Z=810, zero roster leak).

Synchronized causal residual cutoff across forecast lags L in {1, 7, 14}:
  For evaluation day d and lag L, information set is strictly F_{d-L}
  (cutoff c_cut(L) = L days). Both forecast y_hat^(L)_d and the M=28-day residual
  bank {y_s - y_hat^(L)_s} use strictly complete observed days s <= d - L,
  skipping missing/DST days so zero NaNs ever appear.
"""
from __future__ import annotations

from pathlib import Path
from typing import Iterable

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[4]
NYC_HVFHV_2025 = ROOT / "data/benchmarks/alternative_pickup_hotspots/v8/g4_transfer_and_regimes/hvfhv_2025_hourly_zone_counts.parquet"
NYC_YELLOW_2025 = ROOT / "data/benchmarks/alternative_pickup_hotspots/v8/g4_transfer_and_regimes/yellow_2025_hourly_zone_counts.parquet"
NYC_HVFHV_2026 = ROOT / "data/benchmarks/alternative_pickup_hotspots/v3/stage_d_panel_20261130_01/panel.parquet"
NYC_YELLOW_2026_RAW = ROOT / "data/raw_yellow"
NYC_YELLOW_2026_CACHE = ROOT / "data/benchmarks/alternative_pickup_hotspots/v9/cache/yellow_2026_hourly_zone_counts.parquet"
LONDON_2025 = ROOT / "data/benchmarks/alternative_pickup_hotspots/v8/g4_london_stress/london_hourly_station_counts.parquet"

DST_SKIP_2025 = pd.Timestamp("2025-03-09")
DST_SKIP_2026 = pd.Timestamp("2026-03-08")
N_NYC_ZONES = 263


def select_topk_deterministic(scores: np.ndarray, k: int) -> np.ndarray:
    """Select top-K indices breaking ties by ascending zone index (0..Z-1)."""
    s = np.asarray(scores, dtype=np.float64)
    if s.ndim != 1 or k < 0 or k > s.size:
        raise ValueError(f"Invalid scores shape {s.shape} or k={k}")
    mask = np.zeros(s.size, dtype=bool)
    if k > 0:
        order = np.argsort(-s, kind="mergesort")
        mask[order[:k]] = True
    return mask


def compute_sigma_l1(residuals: np.ndarray) -> np.ndarray:
    """MAD from zero: sigma[t, z] = mean_s |e[s, t, z]|."""
    res = np.asarray(residuals, dtype=np.float64)
    if res.ndim != 3 or res.shape[0] < 1 or not np.isfinite(res).all():
        raise ValueError("residuals must be finite (M, T, Z) with M >= 1")
    return np.mean(np.abs(res), axis=0)


def load_nyc_2025_daily(service: str) -> dict[pd.Timestamp, np.ndarray]:
    """Load NYC 2025 HVFHV or Yellow into complete (24, 263) daily matrices.

    Pads every day to fixed 263 TLC zones (IDs 1..263) and excludes DST
    2025-03-09 symmetrically on BOTH services (plus any day with < 24 hours).
    """
    svc = service.strip().lower()
    if svc == "hvfhv":
        path = NYC_HVFHV_2025
    elif svc == "yellow":
        path = NYC_YELLOW_2025
    else:
        raise ValueError(f"Unknown NYC service: {service!r}")
    if not path.is_file():
        raise FileNotFoundError(path)

    df = pq.read_table(path, columns=["local_timestamp", "zone_id", "snapshot_count"]).to_pandas()
    ts = pd.to_datetime(df["local_timestamp"])
    days = ts.dt.normalize()
    hours = ts.dt.hour.to_numpy(dtype=np.int32)
    zones = df["zone_id"].to_numpy(dtype=np.int32) - 1
    counts = df["snapshot_count"].to_numpy(dtype=np.float64)

    valid_z = (zones >= 0) & (zones < N_NYC_ZONES)
    days = days[valid_z]
    hours = hours[valid_z]
    zones = zones[valid_z]
    counts = counts[valid_z]

    daily: dict[pd.Timestamp, np.ndarray] = {}
    hour_sets: dict[pd.Timestamp, set[int]] = {}
    for d_val, h, z, c in zip(days, hours, zones, counts):
        d = pd.Timestamp(d_val)
        if d == DST_SKIP_2025:
            continue
        arr = daily.get(d)
        if arr is None:
            arr = np.zeros((24, N_NYC_ZONES), dtype=np.float64)
            daily[d] = arr
            hour_sets[d] = set()
        arr[h, z] = c
        hour_sets[d].add(int(h))

    return {d: a for d, a in sorted(daily.items()) if len(hour_sets[d]) == 24}


def load_nyc_2026_daily(service: str) -> dict[pd.Timestamp, np.ndarray]:
    """Load NYC 2026 HVFHV or Yellow into complete (24, 263) daily matrices.

    Pads every day to fixed 263 TLC zones (IDs 1..263) and excludes DST
    2026-03-08 symmetrically on BOTH services (plus any day with < 24 hours).
    Caches aggregated Yellow 2026 hourly counts under v9/cache/ on first read.
    """
    svc = service.strip().lower()
    if svc == "hvfhv":
        path = NYC_HVFHV_2026
        if not path.is_file():
            raise FileNotFoundError(path)
    elif svc == "yellow":
        path = NYC_YELLOW_2026_CACHE
        if not path.is_file():
            import duckdb

            paths = [str(NYC_YELLOW_2026_RAW / f"yellow_tripdata_2026-{m:02d}.parquet") for m in range(1, 10)]
            missing = [p for p in paths if not Path(p).is_file()]
            if missing:
                raise FileNotFoundError(missing[0])
            path.parent.mkdir(parents=True, exist_ok=True)
            con = duckdb.connect()
            con.execute("SET threads=4")
            con.execute(
                "COPY (SELECT date_trunc('hour', tpep_pickup_datetime) AS local_timestamp, "
                "CAST(PULocationID AS INTEGER) AS zone_id, count(*)::BIGINT AS snapshot_count "
                "FROM read_parquet(?) "
                "WHERE tpep_pickup_datetime >= TIMESTAMP '2026-01-01' AND tpep_pickup_datetime < TIMESTAMP '2026-10-01' "
                "AND PULocationID BETWEEN 1 AND 263 "
                f"GROUP BY 1, 2) TO '{path}' (FORMAT PARQUET, COMPRESSION ZSTD)",
                [paths],
            )
            con.close()
    else:
        raise ValueError(f"Unknown NYC service: {service!r}")

    df = pq.read_table(path, columns=["local_timestamp", "zone_id", "snapshot_count"]).to_pandas()
    ts = pd.to_datetime(df["local_timestamp"])
    days = ts.dt.normalize()
    hours = ts.dt.hour.to_numpy(dtype=np.int32)
    zones = df["zone_id"].to_numpy(dtype=np.int32) - 1
    counts = df["snapshot_count"].to_numpy(dtype=np.float64)

    valid_z = (zones >= 0) & (zones < N_NYC_ZONES)
    days = days[valid_z]
    hours = hours[valid_z]
    zones = zones[valid_z]
    counts = counts[valid_z]

    daily: dict[pd.Timestamp, np.ndarray] = {}
    hour_sets: dict[pd.Timestamp, set[int]] = {}
    for d_val, h, z, c in zip(days, hours, zones, counts):
        d = pd.Timestamp(d_val)
        if d == DST_SKIP_2026:
            continue
        arr = daily.get(d)
        if arr is None:
            arr = np.zeros((24, N_NYC_ZONES), dtype=np.float64)
            daily[d] = arr
            hour_sets[d] = set()
        arr[h, z] = c
        hour_sets[d].add(int(h))

    return {d: a for d, a in sorted(daily.items()) if len(hour_sets[d]) == 24}


def load_london_2025_daily(
    history_cutoff: pd.Timestamp = pd.Timestamp("2025-07-01"),
) -> tuple[dict[pd.Timestamp, np.ndarray], list[str], float]:
    """Load London Santander Cycles 2025 using only pre-cutoff active stations.

    Prevents future-roster leakage by retaining only station IDs with strictly
    positive trip count before ``history_cutoff`` (expected Z = 810 for Q3/2025).
    """
    if not LONDON_2025.is_file():
        raise FileNotFoundError(LONDON_2025)
    df = pq.read_table(LONDON_2025, columns=["local_timestamp", "station_id", "trip_count"]).to_pandas()
    df["local_timestamp"] = pd.to_datetime(df["local_timestamp"])
    df["station_id"] = df["station_id"].astype(str)

    active_pre = sorted(
        df.loc[(df["local_timestamp"] < history_cutoff) & (df["trip_count"] > 0), "station_id"].unique()
    )
    end_q3 = pd.Timestamp("2025-10-01")
    all_q3 = float(df.loc[(df["local_timestamp"] >= history_cutoff) & (df["local_timestamp"] < end_q3), "trip_count"].sum())
    df_filt = df[df["station_id"].isin(active_pre)].copy()
    kept_q3 = float(df_filt.loc[(df_filt["local_timestamp"] >= history_cutoff) & (df_filt["local_timestamp"] < end_q3), "trip_count"].sum())
    excluded_share = (all_q3 - kept_q3) / all_q3 if all_q3 > 0 else 0.0

    sid_to_idx = {s: i for i, s in enumerate(active_pre)}
    Z = len(active_pre)
    ts = df_filt["local_timestamp"]
    days = ts.dt.normalize()
    hours = ts.dt.hour.to_numpy(dtype=np.int32)
    zidx = df_filt["station_id"].map(sid_to_idx).to_numpy(dtype=np.int32)
    cnts = df_filt["trip_count"].to_numpy(dtype=np.float64)

    daily: dict[pd.Timestamp, np.ndarray] = {}
    hour_sets: dict[pd.Timestamp, set[int]] = {}
    for d_val, h, z, c in zip(days, hours, zidx, cnts):
        d = pd.Timestamp(d_val)
        arr = daily.get(d)
        if arr is None:
            arr = np.zeros((24, Z), dtype=np.float64)
            daily[d] = arr
            hour_sets[d] = set()
        arr[h, z] = c
        hour_sets[d].add(int(h))

    complete = {d: a for d, a in sorted(daily.items()) if len(hour_sets[d]) == 24}
    return complete, active_pre, excluded_share


def causal_forecast_for_day(
    daily: dict[pd.Timestamp, np.ndarray],
    day: pd.Timestamp,
    lag_days: int,
) -> np.ndarray:
    """Compute strictly causal point forecast y_hat^(L)_d using only s <= d - L.

    - lag_days == 14 (F2-R8): mean of valid same-DOW lags in {14, 21, 28, 35}.
      If one lag lands on DST 2025-03-09 (missing), averages the remaining 3.
    - lag_days == 7: mean of valid same-DOW lags in {7, 14, 21, 28}.
    - lag_days == 1: level-adjusted same-DOW using observed d-1 vs d-8
      (additive shift capped to preserve non-negativity, strictly in F_{d-1}).
    """
    d = pd.Timestamp(day)
    if lag_days == 14:
        lags = (14, 21, 28, 35)
    elif lag_days == 7:
        lags = (7, 14, 21, 28)
    elif lag_days == 1:
        lags = (7, 14, 21, 28)
    else:
        raise ValueError(f"Unsupported lag_days={lag_days}; expected 1, 7, or 14")

    mats = [daily[d - pd.Timedelta(days=ell)] for ell in lags if (d - pd.Timedelta(days=ell)) in daily]
    if not mats:
        raise KeyError(f"No valid historical lag days for {d.date()} at lag={lag_days}")
    base = np.mean(mats, axis=0)

    if lag_days == 1:
        d1 = d - pd.Timedelta(days=1)
        d8 = d - pd.Timedelta(days=8)
        if d1 in daily and d8 in daily:
            # Pure causal 1-day-ahead adjustment in F_{d-1}: alpha=0.10 locked on
            # May-Jun 2025 Tuning (strict WAPE(lag1) < WAPE(lag7) < WAPE(lag14) on both services).
            delta = daily[d1] - daily[d8]
            base = np.maximum(0.0, base + 0.10 * delta)
    if not np.isfinite(base).all():
        raise ValueError(f"Non-finite forecast at {d.date()} lag={lag_days}")
    return base


def causal_forecast_named(
    daily: dict[pd.Timestamp, np.ndarray],
    day: pd.Timestamp,
    name: str,
) -> np.ndarray:
    """Strictly causal point forecast for broadened 5-forecaster family.

    Supported names (all strictly respecting s <= d - lag):
      - ``lag1``, ``lag7``, ``lag14``: delegate to ``causal_forecast_for_day``.
      - ``global28``: non-DOW rolling mean of the 28 most recent complete days
        with s <= d - 14 (heavily smoothed, wider WAPE).
      - ``raw_lag14``: unsmoothed single-day same-DOW lag y_{d-14} (falls back
        to d-21 only if d-14 is missing/DST; zero multi-week averaging).
    """
    key = name.strip().lower()
    if key in ("lag1", "lag7", "lag14"):
        return causal_forecast_for_day(daily, day, lag_days=int(key[3:]))
    d = pd.Timestamp(day)
    if key == "global28":
        cutoff = d - pd.Timedelta(days=14)
        hist = [daily[s] for s in sorted(daily.keys(), reverse=True) if s <= cutoff][:28]
        if len(hist) < 28:
            raise KeyError(f"Insufficient global28 history at {d.date()}: got {len(hist)}")
        out = np.mean(hist, axis=0)
    elif key == "raw_lag14":
        cand = None
        for ell in (14, 21, 28, 35):
            dt = d - pd.Timedelta(days=ell)
            if dt in daily:
                cand = daily[dt]
                break
        if cand is None:
            raise KeyError(f"No raw_lag14 history at {d.date()}")
        out = np.array(cand, dtype=np.float64, copy=True)
    else:
        raise ValueError(f"Unknown forecaster name: {name!r}")
    if not np.isfinite(out).all():
        raise ValueError(f"Non-finite forecast for {name} at {d.date()}")
    return out


def build_causal_bundles(
    daily: dict[pd.Timestamp, np.ndarray],
    eval_days: Iterable[pd.Timestamp],
    lag_days: int = 14,
    m_window: int = 28,
) -> list[dict]:
    """Build synchronized causal forecast + M-day residual bank bundles.

    For day d and lag L: cutoff is c_cut(L) = L days, so both y_hat^(L)_d and
    every residual e_s = y_s - y_hat^(L)_s use strictly s <= d - L.
    DST/missing dates are skipped and the bank extends further back so that
    exactly ``m_window`` complete historical residual days are included.
    """
    sorted_days = sorted(daily.keys())
    forecast_cache: dict[pd.Timestamp, np.ndarray] = {}

    def _get_f(dt: pd.Timestamp) -> np.ndarray | None:
        if dt in forecast_cache:
            return forecast_cache[dt]
        try:
            f = causal_forecast_for_day(daily, dt, lag_days=lag_days)
        except KeyError:
            return None
        forecast_cache[dt] = f
        return f

    bundles: list[dict] = []
    for raw_d in eval_days:
        d = pd.Timestamp(raw_d)
        if d not in daily:
            raise KeyError(f"Evaluation day {d.date()} missing from complete daily panel")
        y = daily[d]
        w = _get_f(d)
        if w is None:
            raise KeyError(f"Forecast unavailable for evaluation day {d.date()} lag={lag_days}")

        cutoff = d - pd.Timedelta(days=lag_days)
        bank: list[np.ndarray] = []
        bank_dates: list[pd.Timestamp] = []
        for s in reversed(sorted_days):
            if s > cutoff:
                continue
            fs = _get_f(s)
            if fs is None:
                continue
            bank.append(daily[s] - fs)
            bank_dates.append(s)
            if len(bank) == m_window:
                break
        if len(bank) < m_window:
            raise ValueError(
                f"Insufficient causal residual bank for {d.date()} lag={lag_days}: "
                f"got {len(bank)} < {m_window}"
            )
        residuals = np.stack(bank, axis=0)
        sigma = compute_sigma_l1(residuals)
        bundles.append(
            {
                "origin": d.strftime("%Y-%m-%d"),
                "date": d,
                "lag_days": int(lag_days),
                "cutoff_date": cutoff.strftime("%Y-%m-%d"),
                "y": y,
                "w": w,
                "residuals": residuals,
                "sigma": sigma,
                "bank_dates": [x.strftime("%Y-%m-%d") for x in reversed(bank_dates)],
            }
        )
    return bundles
