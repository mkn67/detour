"""Availability-bounded seasonal and walk-forward forecasts for the v4 grid."""
from __future__ import annotations

from datetime import date, datetime

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor

R8_LAGS = (14, 21, 28, 35)
AVAILABILITY_LAG_DAYS = 8
MIN_TRAIN_DAYS = 28
FEATURE_COLUMNS = (
    "zone_id",
    "hour",
    "weekday",
    "is_weekend",
    "hour_sin",
    "hour_cos",
    "weekday_sin",
    "weekday_cos",
    "lag_14",
    "lag_21",
    "lag_28",
    "lag_35",
    "weekly_mean",
)


def _day(value: date | datetime | pd.Timestamp) -> pd.Timestamp:
    stamp = pd.Timestamp(value)
    if stamp.tz is not None:
        raise ValueError("R8 forecast dates must be timezone-naive local dates")
    return stamp.normalize()


def _feature_frame(
    target_day: pd.Timestamp,
    daily: dict[pd.Timestamp, np.ndarray],
    zone_ids: tuple[int, ...],
) -> tuple[pd.DataFrame, pd.Timestamp] | None:
    lag_values = []
    lag_days = []
    for lag in R8_LAGS:
        source_day = target_day - pd.Timedelta(days=lag)
        matrix = daily.get(source_day)
        if matrix is None or matrix.shape != (24, len(zone_ids)):
            return None
        if not np.isfinite(matrix).all() or (matrix < 0).any():
            raise ValueError(f"invalid R8 source values for {source_day.date()}")
        lag_values.append(matrix.reshape(-1))
        lag_days.append(source_day)

    hours = np.repeat(np.arange(24, dtype=np.int16), len(zone_ids))
    weekdays = np.full(hours.size, target_day.weekday(), dtype=np.int8)
    frame = pd.DataFrame(
        {
            "zone_id": np.tile(np.asarray(zone_ids, dtype=np.int16), 24),
            "hour": hours,
            "weekday": weekdays,
            "is_weekend": (weekdays >= 5).astype(np.int8),
            "hour_sin": np.sin(2 * np.pi * hours / 24),
            "hour_cos": np.cos(2 * np.pi * hours / 24),
            "weekday_sin": np.sin(2 * np.pi * weekdays / 7),
            "weekday_cos": np.cos(2 * np.pi * weekdays / 7),
            "lag_14": lag_values[0],
            "lag_21": lag_values[1],
            "lag_28": lag_values[2],
            "lag_35": lag_values[3],
        }
    )
    frame["weekly_mean"] = np.mean(np.column_stack(lag_values), axis=1)
    max_source_timestamp = max(lag_days) + pd.Timedelta(hours=23)
    return frame.loc[:, FEATURE_COLUMNS], max_source_timestamp


def f1_r8_forecast(
    origin: date | datetime | pd.Timestamp,
    daily: dict[pd.Timestamp, np.ndarray],
    zone_ids: tuple[int, ...],
) -> tuple[np.ndarray | None, dict]:
    day = _day(origin)
    source_day = day - pd.Timedelta(days=14)
    values = daily.get(source_day)
    if values is None:
        return None, {"status": "NA", "reason": f"missing R8-eligible source day {source_day.date()}"}
    if values.shape != (24, len(zone_ids)) or not np.isfinite(values).all() or (values < 0).any():
        raise ValueError(f"invalid F1-R8 source values for {source_day.date()}")
    return values.astype(float, copy=True), {
        "status": "OK",
        "source_day": source_day.date().isoformat(),
        "feature_max_timestamp": (source_day + pd.Timedelta(hours=23)).isoformat(),
    }


def f2_r8_forecast(
    origin: date | datetime | pd.Timestamp,
    daily: dict[pd.Timestamp, np.ndarray],
    zone_ids: tuple[int, ...],
) -> tuple[np.ndarray | None, dict]:
    day = _day(origin)
    source_days = tuple(day - pd.Timedelta(days=lag) for lag in R8_LAGS)
    absent = [source_day.date().isoformat() for source_day in source_days if source_day not in daily]
    if absent:
        return None, {"status": "NA", "reason": f"missing R8-eligible source days: {absent}"}
    matrices = [daily[source_day] for source_day in source_days]
    if any(
        matrix.shape != (24, len(zone_ids))
        or not np.isfinite(matrix).all()
        or (matrix < 0).any()
        for matrix in matrices
    ):
        raise ValueError(f"invalid F2-R8 source values for {day.date()}")
    return np.mean(np.stack(matrices), axis=0), {
        "status": "OK",
        "source_days": [source_day.date().isoformat() for source_day in source_days],
        "feature_max_timestamp": (max(source_days) + pd.Timedelta(hours=23)).isoformat(),
    }


def f4_r8_forecast(
    origin: date | datetime | pd.Timestamp,
    daily: dict[pd.Timestamp, np.ndarray],
    zone_ids: tuple[int, ...],
    *,
    min_train_days: int = MIN_TRAIN_DAYS,
) -> tuple[np.ndarray | None, dict]:
    day = _day(origin)
    if min_train_days < 1:
        raise ValueError("min_train_days must be positive")
    cutoff = day - pd.Timedelta(days=AVAILABILITY_LAG_DAYS)
    train_days: list[pd.Timestamp] = []
    train_features: list[pd.DataFrame] = []
    train_targets: list[np.ndarray] = []
    for label_day in sorted(daily):
        if label_day > cutoff:
            continue
        features = _feature_frame(label_day, daily, zone_ids)
        if features is None:
            continue
        train_days.append(label_day)
        train_features.append(features[0])
        target = np.asarray(daily[label_day], dtype=float)
        if target.shape != (24, len(zone_ids)) or not np.isfinite(target).all() or (target < 0).any():
            raise ValueError(f"invalid F4 training labels for {label_day.date()}")
        train_targets.append(target.reshape(-1))

    target_features = _feature_frame(day, daily, zone_ids)
    if target_features is None:
        return None, {
            "status": "NA",
            "reason": "one or more target R8 source days are missing or incomplete",
            "availability_cutoff": cutoff.date().isoformat(),
            "training_days": len(train_days),
            "training_dates": [item.date().isoformat() for item in train_days],
        }
    if len(train_days) < min_train_days:
        return None, {
            "status": "NA",
            "reason": f"need {min_train_days} eligible training days; found {len(train_days)}",
            "availability_cutoff": cutoff.date().isoformat(),
            "training_days": len(train_days),
            "training_dates": [item.date().isoformat() for item in train_days],
        }
    if any(label_day + pd.Timedelta(days=AVAILABILITY_LAG_DAYS) > day for label_day in train_days):
        raise AssertionError("F4 training labels exceed the R8 availability cutoff")

    model = HistGradientBoostingRegressor(
        loss="poisson",
        max_iter=60,
        max_leaf_nodes=31,
        learning_rate=0.1,
        l2_regularization=1.0,
        early_stopping=False,
        random_state=20261129,
    )
    model.fit(pd.concat(train_features, ignore_index=True), np.concatenate(train_targets))
    prediction = model.predict(target_features[0]).reshape(24, len(zone_ids))
    if not np.isfinite(prediction).all() or (prediction < 0).any():
        raise ValueError(f"F4-R8 produced invalid predictions for {day.date()}")
    return prediction, {
        "status": "OK",
        "availability_cutoff": cutoff.date().isoformat(),
        "training_days": len(train_days),
        "training_dates": [item.date().isoformat() for item in train_days],
        "training_end": train_days[-1].date().isoformat(),
        "target_source_max_timestamp": target_features[1].isoformat(),
        "feature_columns": list(FEATURE_COLUMNS),
    }
