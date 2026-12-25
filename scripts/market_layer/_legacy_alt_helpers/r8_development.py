"""Reproducible F2-R8 scenario and policy development pipeline."""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import scipy

HERE = Path(__file__).resolve().parent
PAPER_SCRIPTS = HERE.parent
sys.path.insert(0, str(PAPER_SCRIPTS))

from decision import churn, greedy
from decision_certified import optimize
from scenario_milp import ScenarioSolveError, solve as solve_scenarios, _solver_record
from scenario_quality_audit import (
    GROUPS,
    METHODS,
    SEED_ROOTS,
    WINDOW,
    energy_score,
    generate_scenarios,
    score_ensemble,
)

HOUR_COUNT = 24
ZONE_IDS = tuple(range(1, 264))
R8_DAYS = 8
FORECAST_LAGS = (14, 21, 28, 35)
EVALUATION_START = pd.Timestamp("2026-05-01")
EVALUATION_END = pd.Timestamp("2026-07-01")
POLICY_ORIGINS = tuple(
    pd.Timestamp(value)
    for value in (
        "2026-05-01",
        "2026-05-11",
        "2026-05-21",
        "2026-05-31",
        "2026-06-10",
        "2026-06-20",
        "2026-06-30",
    )
)
SMOKE_ORIGIN = pd.Timestamp("2026-05-15")
K = 10
ADD_CAP = 2
ALPHA = 0.20
LAMBDA = 0.50
POLICY_SCENARIOS = 20
SMOKE_SCENARIOS = 8
SMOKE_TIME_LIMIT_SECONDS = 300.0
SOLVER_TIME_LIMIT_SECONDS = 30.0
OBJECTIVE_TOLERANCE = 1e-8
GAP_TOLERANCE = 1e-8


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _json_value(value):
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        value = float(value)
    if isinstance(value, float) and not np.isfinite(value):
        return None
    if isinstance(value, (pd.Timestamp,)):
        return value.isoformat()
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, (np.ndarray,)):
        return [_json_value(item) for item in value.tolist()]
    raise TypeError(f"not JSON serializable: {type(value).__name__}")


def write_json(path: Path, payload: dict) -> None:
    path.write_text(
        json.dumps(payload, indent=2, allow_nan=False, default=_json_value) + "\n"
    )


def load_source_panels(jan_may_path: Path, june_path: Path) -> pd.DataFrame:
    required = ["local_timestamp", "zone_id", "snapshot_count"]
    jan_may = pd.read_parquet(jan_may_path, columns=required)
    june = pd.read_parquet(june_path, columns=required)
    panel = pd.concat([jan_may, june], ignore_index=True)
    panel["local_timestamp"] = pd.to_datetime(panel["local_timestamp"])
    panel["zone_id"] = pd.to_numeric(panel["zone_id"], errors="raise").astype(int)
    panel["snapshot_count"] = pd.to_numeric(
        panel["snapshot_count"], errors="raise"
    )
    if panel.duplicated(["local_timestamp", "zone_id"]).any():
        raise ValueError("source panels contain duplicate local-hour-zone keys")
    if not panel["zone_id"].isin(ZONE_IDS).all():
        raise ValueError("source panel contains a zone outside frozen universe 1..263")
    if (panel["snapshot_count"].dropna() < 0).any():
        raise ValueError("source panel contains negative pickup counts")
    return panel.sort_values(["local_timestamp", "zone_id"]).reset_index(drop=True)


def day_matrices(
    panel: pd.DataFrame, zone_ids: tuple[int, ...] = ZONE_IDS
) -> tuple[dict[pd.Timestamp, np.ndarray], dict[pd.Timestamp, str]]:
    cubes: dict[pd.Timestamp, np.ndarray] = {}
    excluded: dict[pd.Timestamp, str] = {}
    dated = panel.assign(day=panel["local_timestamp"].dt.normalize())
    for day, frame in dated.groupby("day", sort=True):
        day = pd.Timestamp(day)
        if frame["local_timestamp"].nunique() != HOUR_COUNT:
            excluded[day] = "not_24_local_hours"
            continue
        if len(frame) != HOUR_COUNT * len(zone_ids):
            excluded[day] = "incomplete_hour_zone_universe"
            continue
        matrix = (
            frame.pivot(
                index="local_timestamp", columns="zone_id", values="snapshot_count"
            )
            .reindex(
                index=pd.date_range(day, periods=HOUR_COUNT, freq="h"),
                columns=zone_ids,
            )
            .to_numpy(dtype=float)
        )
        if matrix.shape != (HOUR_COUNT, len(zone_ids)):
            excluded[day] = "incomplete_hour_zone_universe"
            continue
        if not np.isfinite(matrix).all():
            excluded[day] = "missing_source_label"
            continue
        cubes[day] = matrix
    return cubes, excluded


def build_r8_forecast(
    origin: pd.Timestamp,
    cubes: dict[pd.Timestamp, np.ndarray],
    zone_ids: tuple[int, ...] = ZONE_IDS,
) -> tuple[np.ndarray, tuple[pd.Timestamp, ...]]:
    """Create F2-R8 from only the four allowed prior same-weekday labels."""
    origin = pd.Timestamp(origin).normalize()
    source_days = tuple(origin - pd.Timedelta(days=lag) for lag in FORECAST_LAGS)
    if any(day + pd.Timedelta(days=R8_DAYS) > origin for day in source_days):
        raise ValueError(f"forecast source violates R8 at {origin.date()}")
    missing = [day.date().isoformat() for day in source_days if day not in cubes]
    if missing:
        raise ValueError(
            f"F2-R8 at {origin.date()} has missing complete source day(s): {missing}"
        )
    source_values = [np.asarray(cubes[day], dtype=float) for day in source_days]
    expected_shape = (HOUR_COUNT, len(zone_ids))
    if any(value.shape != expected_shape for value in source_values):
        raise ValueError("F2-R8 source matrices do not match the frozen universe")
    if any(not np.isfinite(value).all() for value in source_values):
        raise ValueError("F2-R8 source labels contain missing or non-finite values")
    forecast = np.mean(np.stack(source_values, axis=0), axis=0)
    return forecast, source_days


def build_forecast_artifacts(
    panel: pd.DataFrame, output: Path
) -> tuple[
    dict[pd.Timestamp, np.ndarray],
    dict[pd.Timestamp, str],
    pd.DataFrame,
]:
    cubes, excluded = day_matrices(panel)
    all_days = sorted(
        set(panel["local_timestamp"].dt.normalize().unique()).union(cubes)
    )
    forecast_chunks = []
    status_rows = []
    forecast_cubes: dict[pd.Timestamp, np.ndarray] = {}
    for origin_value in all_days:
        origin = pd.Timestamp(origin_value).normalize()
        try:
            forecast, source_days = build_r8_forecast(origin, cubes)
        except ValueError as error:
            status_rows.append(
                {"origin": origin, "status": "NA", "reason": str(error)}
            )
            continue
        forecast_cubes[origin] = forecast
        source_text = json.dumps([day.date().isoformat() for day in source_days])
        latest_feature_timestamp = (
            max(source_days) + pd.Timedelta(hours=HOUR_COUNT - 1)
        )
        forecast_chunks.append(
            pd.DataFrame(
                {
                    "origin": np.repeat(origin, HOUR_COUNT * len(ZONE_IDS)),
                    "local_timestamp": np.repeat(
                        pd.date_range(origin, periods=HOUR_COUNT, freq="h").to_numpy(),
                        len(ZONE_IDS),
                    ),
                    "hour": np.repeat(np.arange(HOUR_COUNT), len(ZONE_IDS)),
                    "zone_id": np.tile(ZONE_IDS, HOUR_COUNT),
                    "F2_R8": forecast.reshape(-1),
                    "feature_source_dates": source_text,
                    "feature_max_timestamp": latest_feature_timestamp,
                }
            )
        )
        status_rows.append({"origin": origin, "status": "OK", "reason": ""})

    forecasts = pd.concat(forecast_chunks, ignore_index=True)
    if forecasts.empty or forecasts.duplicated(
        ["origin", "hour", "zone_id"]
    ).any():
        raise ValueError("no valid F2-R8 forecasts or duplicate forecast keys")
    if (forecasts["feature_max_timestamp"] >= forecasts["origin"]).any():
        raise ValueError("feature timestamp is not before forecast origin")
    forecasts.to_parquet(output / "forecasts_no_labels.parquet", index=False)
    pd.DataFrame(status_rows).to_csv(output / "forecast_origin_status.csv", index=False)

    excluded_rows = [
        {"day": day, "reason": reason} for day, reason in sorted(excluded.items())
    ]
    pd.DataFrame(excluded_rows, columns=["day", "reason"]).to_csv(
        output / "incomplete_source_days.csv", index=False
    )
    return forecast_cubes, excluded, forecasts


def score_forecasts_with_labels(
    panel: pd.DataFrame,
    forecast_cubes: dict[pd.Timestamp, np.ndarray],
    output: Path,
) -> tuple[dict[pd.Timestamp, np.ndarray], pd.DataFrame]:
    label_cubes, _ = day_matrices(panel)
    residual_cubes: dict[pd.Timestamp, np.ndarray] = {}
    residual_chunks = []
    for origin, forecast in sorted(forecast_cubes.items()):
        actual = label_cubes.get(origin)
        if actual is None:
            continue
        residual = actual - forecast
        residual_cubes[origin] = residual
        residual_chunks.append(
            pd.DataFrame(
                {
                    "origin": np.repeat(origin, HOUR_COUNT * len(ZONE_IDS)),
                    "hour": np.repeat(np.arange(HOUR_COUNT), len(ZONE_IDS)),
                    "zone_id": np.tile(ZONE_IDS, HOUR_COUNT),
                    "F2_R8": forecast.reshape(-1),
                    "snapshot_count": actual.reshape(-1),
                    "residual": residual.reshape(-1),
                }
            )
        )
    residual_frame = pd.concat(residual_chunks, ignore_index=True)
    if residual_frame.empty or residual_frame.duplicated(
        ["origin", "hour", "zone_id"]
    ).any():
        raise ValueError("no complete residual origins or duplicate residual keys")
    residual_frame.to_parquet(output / "scored_residuals.parquet", index=False)
    return residual_cubes, residual_frame


def available_history(
    origin: pd.Timestamp,
    residual_cubes: dict[pd.Timestamp, np.ndarray],
    window: int = WINDOW,
) -> tuple[tuple[pd.Timestamp, ...], np.ndarray] | None:
    origin = pd.Timestamp(origin).normalize()
    eligible = sorted(
        day
        for day in residual_cubes
        if day + pd.Timedelta(days=R8_DAYS) <= origin
    )
    if len(eligible) < window:
        return None
    chosen = tuple(eligible[-window:])
    values = np.stack([residual_cubes[day] for day in chosen])
    if not np.isfinite(values).all():
        raise ValueError("eligible residual history contains missing values")
    return chosen, values


def _group_indices(lookup: pd.DataFrame) -> list[np.ndarray]:
    required = {"LocationID", "Borough"}
    if not required.issubset(lookup.columns):
        raise ValueError("zone lookup is missing LocationID or Borough")
    location = lookup.loc[lookup["LocationID"].between(1, 263)].copy()
    if location["LocationID"].nunique() != 263 or location["Borough"].isna().any():
        raise ValueError("lookup does not define a borough for each frozen zone")
    mapping = location.set_index("LocationID")["Borough"].reindex(ZONE_IDS)
    if tuple(sorted(mapping.unique())) != GROUPS:
        raise ValueError(f"lookup groups do not match expected groups {GROUPS}")
    return [np.flatnonzero(mapping.to_numpy() == group) for group in GROUPS]


def _crps_ensemble(samples: np.ndarray, actual: np.ndarray) -> float:
    ordered = np.sort(np.asarray(samples, dtype=float), axis=0)
    count = ordered.shape[0]
    coefficients = (2 * np.arange(count) - count + 1).reshape(
        (count,) + (1,) * (ordered.ndim - 1)
    )
    pair_term = (coefficients * ordered).sum(axis=0) / (count**2)
    score = np.abs(ordered - actual[None, ...]).mean(axis=0) - pair_term
    return float(score.mean())


def _interval_summary(samples: np.ndarray, actual: np.ndarray) -> dict[str, float]:
    lower, upper = np.quantile(samples, [0.1, 0.9], axis=0, method="linear")
    return {
        "coverage": float(((actual >= lower) & (actual <= upper)).mean()),
        "lower_miss": float((actual < lower).mean()),
        "upper_miss": float((actual > upper).mean()),
        "mean_width": float((upper - lower).mean()),
    }


def _lower_tail_mean(values: np.ndarray, alpha: float = ALPHA) -> float:
    values = np.asarray(values, dtype=float)
    if values.ndim != 1 or not np.isfinite(values).all() or not 0 < alpha <= 1:
        raise ValueError("invalid lower-tail coverage values or probability")
    ordered = np.sort(values)
    mass = alpha * len(ordered)
    whole = int(np.floor(mass))
    fraction = mass - whole
    total = float(ordered[:whole].sum())
    if fraction and whole < len(ordered):
        total += float(fraction * ordered[whole])
    return total / mass


def _scenario_schedule_coverage(
    scenarios: np.ndarray, schedule: np.ndarray
) -> tuple[float, float]:
    totals = scenarios.sum(axis=(1, 2))
    if (totals <= 0).any():
        raise ValueError("scenario schedule diagnostic has a zero-total scenario")
    coverages = (scenarios * schedule[None, :, :]).sum(axis=(1, 2)) / totals
    return float(coverages.mean()), _lower_tail_mean(coverages)


def _scenario_quality_row(
    raw: np.ndarray,
    clipped: np.ndarray,
    forecast: np.ndarray,
    actual: np.ndarray,
    history: np.ndarray,
    groups: list[np.ndarray],
) -> dict:
    record = {}
    for name, samples in (("raw", raw), ("clipped", clipped)):
        cell = _interval_summary(samples, actual)
        daily = _interval_summary(
            samples.sum(axis=(1, 2))[:, None], np.asarray([actual.sum()])
        )
        hourly = _interval_summary(
            samples.sum(axis=2), actual.sum(axis=1)
        )
        group_samples = np.stack(
            [samples[:, :, indices].sum(axis=(1, 2)) for indices in groups], axis=1
        )
        group_actual = np.asarray([actual[:, indices].sum() for indices in groups])
        grouped = _interval_summary(group_samples, group_actual)
        record.update(
            {
                f"{name}_cell_coverage": cell["coverage"],
                f"{name}_cell_lower_miss": cell["lower_miss"],
                f"{name}_cell_upper_miss": cell["upper_miss"],
                f"{name}_cell_mean_width": cell["mean_width"],
                f"{name}_daily_coverage": daily["coverage"],
                f"{name}_daily_lower_miss": daily["lower_miss"],
                f"{name}_daily_upper_miss": daily["upper_miss"],
                f"{name}_daily_interval_width": daily["mean_width"],
                f"{name}_hourly_coverage": hourly["coverage"],
                f"{name}_hourly_lower_miss": hourly["lower_miss"],
                f"{name}_hourly_upper_miss": hourly["upper_miss"],
                f"{name}_hourly_mean_width": hourly["mean_width"],
                f"{name}_borough_coverage": grouped["coverage"],
                f"{name}_borough_lower_miss": grouped["lower_miss"],
                f"{name}_borough_upper_miss": grouped["upper_miss"],
                f"{name}_borough_mean_width": grouped["mean_width"],
                f"{name}_cell_crps": _crps_ensemble(samples, actual),
                f"{name}_daily_crps": _crps_ensemble(
                    samples.sum(axis=(1, 2))[:, None], np.asarray([actual.sum()])
                ),
                f"{name}_energy_score_normalized": (
                    energy_score(samples, actual) if name == "raw" else None
                ),
            }
        )
    record.update(
        {
            "negative_raw_cell_fraction": float((raw < 0).mean()),
            "negative_raw_scenario_fraction": float((raw < 0).any(axis=(1, 2)).mean()),
            "negative_raw_mass_over_forecast": float(
                np.maximum(-raw, 0).sum() / (len(raw) * forecast.sum())
            )
            if forecast.sum() > 0
            else None,
            "raw_mean_daily_total": float(raw.sum(axis=(1, 2)).mean()),
            "clipped_mean_daily_total": float(clipped.sum(axis=(1, 2)).mean()),
            "raw_sd_daily_total": float(raw.sum(axis=(1, 2)).std(ddof=1)),
            "clipped_sd_daily_total": float(clipped.sum(axis=(1, 2)).std(ddof=1)),
        }
    )
    quality = score_ensemble(raw, clipped, forecast, actual, history, groups)
    record["clipped_energy_score_normalized"] = quality["energy_score_normalized"]
    record.update(
        {f"dependence_{key}": value for key, value in quality.items()}
        | {
            key: quality[key]
            for key in (
                "clip_cell_fraction",
                "clip_any_scenario_fraction",
                "clip_mass_over_forecast_total",
            )
        }
    )
    return record


def run_scenario_diagnostics(
    forecast_cubes: dict[pd.Timestamp, np.ndarray],
    residual_cubes: dict[pd.Timestamp, np.ndarray],
    label_cubes: dict[pd.Timestamp, np.ndarray],
    lookup: pd.DataFrame,
    output: Path,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    groups = _group_indices(lookup)
    records = []
    history_records = []
    evaluation_origins = [
        day
        for day in sorted(forecast_cubes)
        if EVALUATION_START <= day < EVALUATION_END
    ]
    for origin_index, origin in enumerate(evaluation_origins):
        selection = available_history(origin, residual_cubes)
        if selection is None:
            history_records.append(
                {"origin": origin, "status": "COLD_START", "history_days": 0}
            )
            continue
        if origin not in label_cubes:
            history_records.append(
                {"origin": origin, "status": "NA_TARGET_LABEL", "history_days": len(selection[0])}
            )
            continue
        dates, history = selection
        history_records.append(
            {
                "origin": origin,
                "status": "SCORED",
                "history_days": len(dates),
                "history_start": dates[0],
                "history_end": dates[-1],
            }
        )
        forecast = forecast_cubes[origin]
        actual = label_cubes[origin]
        history_frame = pd.DataFrame(
            history.reshape(WINDOW, -1),
            index=pd.DatetimeIndex(dates),
            columns=pd.MultiIndex.from_product(
                [range(HOUR_COUNT), ZONE_IDS], names=["hour", "zone_id"]
            ),
        )
        prediction = pd.Series(
            forecast.reshape(-1), index=history_frame.columns, dtype=float
        )
        for seed_root in SEED_ROOTS:
            seed = seed_root + origin_index
            for method in METHODS:
                raw, clipped, returned_forecast = generate_scenarios(
                    history_frame, prediction, 100, seed, method
                )
                if not np.array_equal(returned_forecast, forecast):
                    raise ValueError("scenario helper changed the F2-R8 forecast")
                metrics = _scenario_quality_row(
                    raw, clipped, forecast, actual, history, groups
                )
                records.append(
                    {
                        "origin_index": origin_index,
                        "origin": origin,
                        "method": method,
                        "seed_root": seed_root,
                        "seed": seed,
                        "history_days": len(dates),
                        "history_start": dates[0],
                        "history_end": dates[-1],
                        "scenario_count": 100,
                        **metrics,
                    }
                )
    quality_frame = pd.DataFrame(records)
    history_frame = pd.DataFrame(history_records)
    if quality_frame.empty:
        raise ValueError("no complete May/June origins have 28 eligible residuals")
    quality_frame.to_csv(
        output / "scenario_quality_by_origin_method_seed.csv",
        index=False,
        float_format="%.12g",
    )
    history_frame.to_csv(output / "scenario_history_by_origin.csv", index=False)
    return quality_frame, history_frame


def run_scale_adjustment_diagnostics(
    forecast_cubes: dict[pd.Timestamp, np.ndarray],
    residual_cubes: dict[pd.Timestamp, np.ndarray],
    label_cubes: dict[pd.Timestamp, np.ndarray],
    lookup: pd.DataFrame,
    raw_quality: pd.DataFrame,
    output: Path,
) -> pd.DataFrame:
    groups = _group_indices(lookup)
    selected_origins = [day for day in POLICY_ORIGINS if day in forecast_cubes]
    if len(selected_origins) != len(POLICY_ORIGINS):
        raise ValueError("scale-adjustment origins do not match frozen policy origins")
    rows = []
    for origin in selected_origins:
        selection = available_history(origin, residual_cubes)
        if selection is None or origin not in label_cubes:
            raise ValueError(f"scale-adjustment origin is incomplete: {origin.date()}")
        dates, history = selection
        fit, calibration = history[:21], history[21:]
        adjusted_fit, ratio = _scale_fit_calibrate(fit, calibration)
        forecast = forecast_cubes[origin]
        actual = label_cubes[origin]
        origin_index = sorted(
            day
            for day in forecast_cubes
            if EVALUATION_START <= day < EVALUATION_END
        ).index(origin)
        raw_rows = raw_quality.loc[
            raw_quality["origin"].eq(origin)
            & raw_quality["method"].eq("joint_day")
        ].set_index("seed_root")
        for seed_root in SEED_ROOTS:
            seed = seed_root + origin_index
            rng = np.random.default_rng(seed)
            indices = rng.integers(0, len(fit), size=100)
            raw = forecast[None, ...] + adjusted_fit[indices]
            clipped = np.maximum(raw, 0)
            metrics = _scenario_quality_row(
                raw, clipped, forecast, actual, history, groups
            )
            raw_record = raw_rows.loc[seed_root].to_dict()
            rows.append(
                {
                    "origin": origin,
                    "seed_root": seed_root,
                    "seed": seed,
                    "history_start": dates[0],
                    "history_end": dates[-1],
                    "fit_days": 21,
                    "calibration_days": 7,
                    "scale_ratio": ratio,
                    **{
                        f"raw28_{key}": value
                        for key, value in raw_record.items()
                        if key not in {"origin", "method", "seed_root", "seed"}
                    },
                    **{f"scale21_{key}": value for key, value in metrics.items()},
                }
            )
    result = pd.DataFrame(rows)
    result.to_csv(
        output / "scale_adjustment_sensitivity.csv",
        index=False,
        float_format="%.12g",
    )
    return result


def _residual_diagnostics(
    residual_frame: pd.DataFrame, forecasts: pd.DataFrame, lookup: pd.DataFrame, output: Path
) -> dict:
    zone_groups = lookup.loc[lookup["LocationID"].between(1, 263), ["LocationID", "Borough"]]
    frame = residual_frame.merge(
        zone_groups, left_on="zone_id", right_on="LocationID", how="left", validate="many_to_one"
    )
    if frame["Borough"].isna().any():
        raise ValueError("residual diagnostic has unmapped zones")
    frame["month"] = frame["origin"].dt.strftime("%Y-%m")
    frame["origin_weekday"] = frame["origin"].dt.day_name()
    training = forecasts.loc[forecasts["origin"] < EVALUATION_START, "F2_R8"].to_numpy()
    if training.size == 0:
        raise ValueError("no pre-May forecasts for fixed demand strata")
    demand_edges = np.unique(np.quantile(training, [0.2, 0.4, 0.6, 0.8]))
    frame["demand_bin"] = np.searchsorted(
        demand_edges, frame["F2_R8"].to_numpy(), side="right"
    ).astype(str)

    dimensions = {
        "hour": "hour",
        "borough": "Borough",
        "demand_bin": "demand_bin",
        "month": "month",
        "zone": "zone_id",
    }
    summary_rows = []
    for dimension, column in dimensions.items():
        for key, group in frame.groupby(column, dropna=False, sort=True):
            residual = group["residual"].to_numpy(dtype=float)
            summary_rows.append(
                {
                    "dimension": dimension,
                    "group": str(key),
                    "n_zone_hours": int(len(group)),
                    "mean_forecast": float(group["F2_R8"].mean()),
                    "mean_bias_actual_minus_forecast": float(residual.mean()),
                    "mae": float(np.abs(residual).mean()),
                    "rmse": float(np.sqrt(np.mean(residual**2))),
                    "residual_sd": float(residual.std(ddof=1)),
                    "q05": float(np.quantile(residual, 0.05)),
                    "q50": float(np.quantile(residual, 0.50)),
                    "q95": float(np.quantile(residual, 0.95)),
                    "skew": float(pd.Series(residual).skew()),
                    "negative_fraction": float((residual < 0).mean()),
                }
            )
    summaries = pd.DataFrame(summary_rows)
    summaries.to_csv(output / "residual_diagnostics.csv", index=False, float_format="%.12g")

    daily = (
        frame.groupby("origin", sort=True)
        .agg(
            mean_bias=("residual", "mean"),
            mae=("residual", lambda values: float(np.abs(values).mean())),
            rmse=("residual", lambda values: float(np.sqrt(np.mean(values**2)))),
            daily_total_residual=("residual", "sum"),
            daily_total_actual=("snapshot_count", "sum"),
            daily_total_forecast=("F2_R8", "sum"),
        )
        .reset_index()
    )
    daily["rolling_14_origin_bias"] = daily["mean_bias"].rolling(14, min_periods=7).mean()
    daily["rolling_14_origin_mae"] = daily["mae"].rolling(14, min_periods=7).mean()
    daily["month"] = daily["origin"].dt.strftime("%Y-%m")
    daily.to_csv(output / "residual_drift_by_origin.csv", index=False, float_format="%.12g")

    group_daily = (
        frame.groupby(["origin", "Borough"], sort=True)["residual"]
        .sum()
        .unstack("Borough")
        .reindex(columns=GROUPS)
    )
    group_corr = group_daily.corr(min_periods=3)
    group_corr.to_csv(output / "daily_borough_residual_correlation.csv", float_format="%.12g")
    return {
        "scoring_origins": int(frame["origin"].nunique()),
        "scoring_zone_hours": int(len(frame)),
        "demand_bin_edges_from_pre_may_forecasts": [float(x) for x in demand_edges],
        "scope": "descriptive, May/June development data; no causal interpretation",
    }


def _scale_fit_calibrate(fit: np.ndarray, calibration: np.ndarray) -> tuple[np.ndarray, float]:
    fit_mean = fit.mean(axis=0)
    fit_scale = float(np.sqrt(np.mean((fit - fit_mean) ** 2)))
    calibration_mean = calibration.mean(axis=0)
    calibration_scale = float(
        np.sqrt(np.mean((calibration - calibration_mean) ** 2))
    )
    if not np.isfinite(fit_scale) or fit_scale <= 0:
        raise ValueError("scale calibration has non-finite or zero fit scale")
    ratio = calibration_scale / fit_scale
    if not np.isfinite(ratio):
        raise ValueError("scale calibration produced a non-finite ratio")
    adjusted_fit = fit_mean[None, ...] + ratio * (fit - fit_mean[None, ...])
    return adjusted_fit, float(ratio)


def _policy_scenario_sets(
    forecast: np.ndarray,
    history: np.ndarray,
    count: int,
    seed: int,
) -> tuple[dict[str, np.ndarray], float]:
    fit, calibration = history[:21], history[21:]
    adjusted_fit, ratio = _scale_fit_calibrate(fit, calibration)
    rng = np.random.default_rng(seed)
    indices = rng.integers(0, len(fit), size=count)
    return {
        "raw21": np.maximum(forecast[None, ...] + fit[indices], 0),
        "scale21": np.maximum(forecast[None, ...] + adjusted_fit[indices], 0),
        "raw28": np.maximum(
            forecast[None, ...] + history[
                np.random.default_rng(seed + 1).integers(0, len(history), size=count)
            ],
            0,
        ),
    }, ratio


def _solver_summary(result: dict, policy: str, origin: pd.Timestamp) -> dict:
    stages = result.get("main_solver_stages", [])
    statuses = [stage.get("status") for stage in stages]
    gaps = [stage.get("mip_gap") for stage in stages]
    if not stages or statuses != [0] * len(stages):
        raise ValueError(f"{policy} did not prove every solver stage optimal")
    if any(gap is None or gap > GAP_TOLERANCE for gap in gaps):
        raise ValueError(f"{policy} did not meet the frozen MIP gap tolerance")
    return {
        "origin": origin,
        "policy": policy,
        "status": int(result["status"]),
        "solver_stages": len(stages),
        "stage_statuses": json.dumps(statuses),
        "stage_gaps": json.dumps(gaps),
        "stage_diagnostics": json.dumps(stages),
        "objective_recomputation": json.dumps(result.get("diagnostics", {}).get("objective_recomputation")),
        "mip_gap": max(gaps),
        "main_seconds": float(result.get("main_seconds", 0.0)),
        "oracle_seconds": float(result.get("oracle_seconds", 0.0)),
        "oracle_scenario_calls": int(result.get("oracle_count", 0)),
        "main_milp_calls": int(result.get("main_milp_calls", 0)),
        "oracle_milp_calls": int(result.get("oracle_milp_calls", 0)),
        "scenario_mean_coverage": float(result.get("mean_coverage", np.nan)),
        "scenario_lower_tail_coverage": float(
            result.get("lower_tail_coverage", np.nan)
        ),
        "primary_objective_value": float(
            result.get("primary_objective_value", np.nan)
        ),
        "failure": "",
    }


def _schedule_rows(
    origin: pd.Timestamp, policy: str, schedule: np.ndarray
) -> list[dict]:
    if schedule.shape != (HOUR_COUNT, len(ZONE_IDS)):
        raise ValueError(f"{policy} returned a schedule with an invalid shape")
    return [
        {
            "origin": origin,
            "hour": hour,
            "zone_id": ZONE_IDS[zone_index],
            "policy": policy,
            "selected": bool(schedule[hour, zone_index]),
        }
        for hour in range(HOUR_COUNT)
        for zone_index in range(len(ZONE_IDS))
        if schedule[hour, zone_index]
    ]


def _run_policy_origin(
    origin: pd.Timestamp,
    forecast: np.ndarray,
    history: np.ndarray,
    scenario_count: int,
    seed: int,
    deadline: float | None = None,
) -> tuple[list[dict], list[dict], dict]:
    def stage_limit(stage_count: int) -> float:
        if deadline is None:
            return SOLVER_TIME_LIMIT_SECONDS
        remaining = deadline - time.perf_counter()
        if remaining <= 0:
            raise TimeoutError("policy smoke reached its five-minute wall-time limit")
        return min(SOLVER_TIME_LIMIT_SECONDS, remaining / stage_count)

    initial = np.zeros(len(ZONE_IDS), dtype=bool)
    initial[np.argsort(-forecast[0], kind="stable")[:K]] = True
    greedy_schedule = greedy(forecast, K, ADD_CAP, initial=initial)
    budget = churn(greedy_schedule)
    lookahead_schedule = greedy(
        forecast,
        K,
        ADD_CAP,
        budget=budget,
        initial=initial,
        lookahead=3,
    )
    rows = []
    solver_rows = []
    for name, schedule in (
        ("greedy_cap2", greedy_schedule),
        ("lookahead3", lookahead_schedule),
    ):
        rows.extend(_schedule_rows(origin, name, schedule))
        solver_rows.append(
            {
                "origin": origin,
                "policy": name,
                "status": 0,
                "solver_stages": 0,
                "stage_statuses": "[]",
                "stage_gaps": "[]",
                "mip_gap": None,
                "main_seconds": 0.0,
                "oracle_seconds": 0.0,
                "oracle_scenario_calls": 0,
                "main_milp_calls": 0,
                "oracle_milp_calls": 0,
                "scenario_mean_coverage": None,
                "scenario_lower_tail_coverage": None,
                "primary_objective_value": None,
                "failure": "",
            }
        )

    top_hourly = np.zeros_like(forecast, dtype=bool)
    for hour in range(HOUR_COUNT):
        top_hourly[hour, np.argsort(-forecast[hour], kind="stable")[:K]] = True
    rows.extend(_schedule_rows(origin, "hourly_top10_unconstrained", top_hourly))

    for name, weights in (("nominal_milp", forecast),):
        started = time.perf_counter()
        result, schedule = optimize(
            weights,
            K,
            ADD_CAP,
            budget,
            initial,
            time_limit=stage_limit(2),
            objective_tolerance=OBJECTIVE_TOLERANCE,
        )
        elapsed = time.perf_counter() - started
        secondary = getattr(result, "secondary", None)
        if (
            result.status != 0
            or result.x is None
            or secondary is None
            or secondary.status != 0
            or getattr(result, "mip_gap", None) is None
            or result.mip_gap > GAP_TOLERANCE
            or getattr(secondary, "mip_gap", None) is None
            or secondary.mip_gap > GAP_TOLERANCE
            or schedule is None
        ):
            raise RuntimeError(
                f"{name} failed optimality/gap check at {origin.date()}: "
                f"primary={result.status}/{getattr(result, 'mip_gap', None)}, "
                f"secondary={getattr(secondary, 'status', None)}/"
                f"{getattr(secondary, 'mip_gap', None)}"
            )
        rows.extend(_schedule_rows(origin, name, schedule))
        solver_rows.append(
            {
                "origin": origin,
                "policy": name,
                "status": int(result.status),
                "solver_stages": 2,
                "stage_statuses": json.dumps([result.status, secondary.status]),
                "stage_gaps": json.dumps([result.mip_gap, secondary.mip_gap]),
                "stage_diagnostics": json.dumps([_solver_record(result), _solver_record(secondary)]),
                "mip_gap": max(result.mip_gap, secondary.mip_gap),
                "main_seconds": float(elapsed),
                "oracle_seconds": 0.0,
                "oracle_scenario_calls": 0,
                "main_milp_calls": 2,
                "oracle_milp_calls": 0,
                "scenario_mean_coverage": None,
                "scenario_lower_tail_coverage": None,
                "primary_objective_value": None,
                "failure": "",
            }
        )

    scenario_sets, scale_ratio = _policy_scenario_sets(
        forecast, history, scenario_count, seed
    )
    policy_specs = (
        ("raw28", "mean_scenario_raw28", 0.0),
        ("raw28", "coverage_cvar_raw28", LAMBDA),
        ("scale21", "mean_scenario_scale21", 0.0),
        ("scale21", "coverage_cvar_scale21", LAMBDA),
    )
    for regime, policy, lam in policy_specs:
        started = time.perf_counter()
        try:
            result = solve_scenarios(
                scenario_sets[regime],
                np.full(scenario_count, 1.0 / scenario_count),
                K, initial, ADD_CAP, budget, ALPHA, lam,
                objective="coverage", time_limit=stage_limit(3),
                objective_tolerance=OBJECTIVE_TOLERANCE,
                mip_gap_tolerance=GAP_TOLERANCE,
            )
        except ScenarioSolveError as error:
            error.diagnostics["policy"] = policy
            error.diagnostics["scenario_regime"] = regime
            raise
        elapsed = time.perf_counter() - started
        rows.extend(_schedule_rows(origin, policy, result["schedule"]))
        solver_row = _solver_summary(result, policy, origin)
        solver_row["main_seconds"] = elapsed
        solver_rows.append(solver_row)

    context = {
        "origin": origin,
        "initial_zone_ids": [
            ZONE_IDS[index] for index in np.flatnonzero(initial)
        ],
        "daily_addition_budget": budget,
        "greedy_churn": churn(greedy_schedule),
        "lookahead_churn": churn(lookahead_schedule),
        "scale_ratio": scale_ratio,
        "scenario_count": scenario_count,
        "seed": seed,
    }
    return rows, solver_rows, context


def build_policy_schedules(
    forecast_cubes: dict[pd.Timestamp, np.ndarray],
    residual_cubes: dict[pd.Timestamp, np.ndarray],
    output: Path,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, bool]:
    smoke_selection = available_history(SMOKE_ORIGIN, residual_cubes)
    if SMOKE_ORIGIN not in forecast_cubes or smoke_selection is None:
        raise ValueError("policy smoke lacks its F2-R8 forecast or 28 eligible residuals")
    smoke_dates, smoke_history = smoke_selection
    started = time.perf_counter()
    try:
        smoke_rows, smoke_solvers, smoke_context = _run_policy_origin(
            SMOKE_ORIGIN,
            forecast_cubes[SMOKE_ORIGIN],
            smoke_history,
            SMOKE_SCENARIOS,
            20261129,
            deadline=started + SMOKE_TIME_LIMIT_SECONDS,
        )
    except (ScenarioSolveError, RuntimeError, TimeoutError) as error:
        failure = {
            "origin": SMOKE_ORIGIN,
            "failure_type": type(error).__name__,
            "message": str(error),
        }
        if isinstance(error, ScenarioSolveError):
            failure["solver_diagnostics"] = error.diagnostics
        write_json(output / "policy_smoke_failure.json", failure)
        raise
    smoke_elapsed = time.perf_counter() - started
    smoke_frame = pd.DataFrame(smoke_rows)
    smoke_solver_frame = pd.DataFrame(smoke_solvers)
    smoke_frame.to_parquet(output / "policy_smoke_schedules.parquet", index=False)
    smoke_solver_frame.to_csv(
        output / "policy_smoke_solver.csv", index=False, float_format="%.12g"
    )
    write_json(
        output / "policy_smoke.json",
        {
            "origin": SMOKE_ORIGIN,
            "history_start": smoke_dates[0],
            "history_end": smoke_dates[-1],
            "elapsed_seconds": smoke_elapsed,
            "time_limit_seconds": SMOKE_TIME_LIMIT_SECONDS,
            "all_solver_stages_optimal": bool(
                smoke_solver_frame["status"].eq(0).all()
                and smoke_solver_frame.loc[
                    smoke_solver_frame["solver_stages"] > 0, "mip_gap"
                ].le(GAP_TOLERANCE).all()
            ),
            "expanded": False,
            "context": smoke_context,
        },
    )
    if smoke_elapsed > SMOKE_TIME_LIMIT_SECONDS:
        raise RuntimeError(
            f"policy smoke exceeded frozen 5-minute ceiling: {smoke_elapsed:.3f}s"
        )
    if not (
        smoke_solver_frame["status"].eq(0).all()
        and smoke_solver_frame.loc[
            smoke_solver_frame["solver_stages"] > 0, "mip_gap"
        ].le(GAP_TOLERANCE).all()
    ):
        raise RuntimeError("policy smoke did not prove every constrained stage optimal")

    all_rows = []
    all_solver_rows = []
    contexts = []
    for index, origin in enumerate(POLICY_ORIGINS):
        if origin not in forecast_cubes:
            raise ValueError(f"missing F2-R8 forecast at policy origin {origin.date()}")
        history_selection = available_history(origin, residual_cubes)
        if history_selection is None:
            raise ValueError(
                f"policy origin {origin.date()} lacks 28 R8-eligible residual days"
            )
        dates, history = history_selection
        try:
            rows, solver_rows, context = _run_policy_origin(
                origin,
                forecast_cubes[origin],
                history,
                POLICY_SCENARIOS,
                20261129 + index,
            )
        except (ScenarioSolveError, RuntimeError) as error:
            failure = {
                "origin": origin,
                "failure_type": type(error).__name__,
                "message": str(error),
            }
            if isinstance(error, ScenarioSolveError):
                failure["solver_diagnostics"] = error.diagnostics
            write_json(output / "policy_expansion_failure.json", failure)
            raise
        context.update({"history_start": dates[0], "history_end": dates[-1]})
        all_rows.extend(rows)
        all_solver_rows.extend(solver_rows)
        contexts.append(context)

    schedules = pd.DataFrame(all_rows)
    solvers = pd.DataFrame(all_solver_rows)
    contexts_frame = pd.DataFrame(contexts)
    smoke_payload = json.loads((output / "policy_smoke.json").read_text())
    smoke_payload["expanded"] = True
    write_json(output / "policy_smoke.json", smoke_payload)
    schedules.to_parquet(output / "policy_schedules.parquet", index=False)
    solvers.to_csv(output / "policy_solver_diagnostics.csv", index=False, float_format="%.12g")
    contexts_frame.to_csv(output / "policy_origin_context.csv", index=False)
    return schedules, solvers, contexts_frame, True


def score_policy_schedules(
    panel: pd.DataFrame,
    forecasts: pd.DataFrame,
    residual_cubes: dict[pd.Timestamp, np.ndarray],
    schedules: pd.DataFrame,
    solvers: pd.DataFrame,
    output: Path,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    label_cubes, _ = day_matrices(panel)
    forecast_lookup = {
        origin: group.pivot(index="hour", columns="zone_id", values="F2_R8")
        .reindex(index=range(HOUR_COUNT), columns=ZONE_IDS)
        .to_numpy(dtype=float)
        for origin, group in forecasts.groupby("origin")
    }
    schedule_frames = {
        (origin, policy): group.pivot(index="hour", columns="zone_id", values="selected")
        .reindex(index=range(HOUR_COUNT), columns=ZONE_IDS)
        .fillna(False)
        .to_numpy(dtype=bool)
        for (origin, policy), group in schedules.groupby(["origin", "policy"])
    }
    if schedules["selected"].isna().any():
        raise ValueError("saved policy schedule contains missing selections")

    labels = []
    hindsight_schedule_rows = []
    hindsight_solver_rows = []
    for origin in POLICY_ORIGINS:
        if origin not in label_cubes:
            raise ValueError(f"policy evaluation target label is incomplete: {origin.date()}")
        actual = label_cubes[origin]
        history_selection = available_history(origin, residual_cubes)
        if history_selection is None:
            raise ValueError(
                f"policy metrics lack 28 eligible histories at {origin.date()}"
            )
        history_dates, history = history_selection
        origin_index = POLICY_ORIGINS.index(origin)
        scenario_sets, scale_ratio = _policy_scenario_sets(
            forecast_lookup[origin],
            history,
            POLICY_SCENARIOS,
            20261129 + origin_index,
        )
        baseline = schedule_frames[(origin, "greedy_cap2")]
        initial = baseline[0]
        budget = churn(baseline)
        started = time.perf_counter()
        oracle_result, oracle_schedule = optimize(
            actual,
            K,
            ADD_CAP,
            budget,
            initial,
            time_limit=SOLVER_TIME_LIMIT_SECONDS,
            objective_tolerance=OBJECTIVE_TOLERANCE,
        )
        oracle_elapsed = time.perf_counter() - started
        secondary = getattr(oracle_result, "secondary", None)
        if (
            oracle_result.status != 0
            or oracle_schedule is None
            or secondary is None
            or secondary.status != 0
            or getattr(oracle_result, "mip_gap", None) is None
            or oracle_result.mip_gap > GAP_TOLERANCE
            or getattr(secondary, "mip_gap", None) is None
            or secondary.mip_gap > GAP_TOLERANCE
        ):
            raise RuntimeError(
                f"hindsight oracle not proven optimal at {origin.date()}: "
                f"{oracle_result.status}/{getattr(oracle_result, 'mip_gap', None)}"
            )
        hindsight_schedule_rows.extend(
            _schedule_rows(origin, "hindsight_constrained_oracle", oracle_schedule)
        )
        denominator = float(actual.sum())
        if denominator <= 0:
            raise ValueError(f"zero-total actual target at {origin.date()}")
        oracle_coverage = float((actual * oracle_schedule).sum() / denominator)
        for (schedule_origin, policy), schedule in schedule_frames.items():
            if schedule_origin != origin:
                continue
            additions = np.logical_and(schedule[1:], ~schedule[:-1])
            if not np.all(schedule.sum(axis=1) == K):
                raise ValueError(f"{policy} violates K at {origin.date()}")
            if not np.array_equal(schedule[0], initial):
                raise ValueError(f"{policy} violates initialization at {origin.date()}")
            if policy != "hourly_top10_unconstrained":
                if np.any(additions.sum(axis=1) > ADD_CAP) or additions.sum() > budget:
                    raise ValueError(f"{policy} violates cap/budget at {origin.date()}")
            policy_coverage = float((actual * schedule).sum() / denominator)
            solver_row = solvers.loc[
                solvers["origin"].eq(origin) & solvers["policy"].eq(policy)
            ]
            solver_record = solver_row.iloc[0].to_dict() if not solver_row.empty else {}
            raw28_mean, raw28_tail = _scenario_schedule_coverage(
                scenario_sets["raw28"], schedule
            )
            scale21_mean, scale21_tail = _scenario_schedule_coverage(
                scenario_sets["scale21"], schedule
            )
            labels.append(
                {
                    "origin": origin,
                    "policy": policy,
                    "actual_coverage": policy_coverage,
                    "actual_total": denominator,
                    "covered_pickups": float((actual * schedule).sum()),
                    "churn_additions": churn(schedule),
                    "constrained_regret": (
                        oracle_coverage - policy_coverage
                        if policy != "hourly_top10_unconstrained"
                        else None
                    ),
                    "hindsight_oracle_coverage": oracle_coverage,
                    "raw28_scenario_mean_coverage": raw28_mean,
                    "raw28_scenario_lower_tail_coverage": raw28_tail,
                    "scale21_scenario_mean_coverage": scale21_mean,
                    "scale21_scenario_lower_tail_coverage": scale21_tail,
                    "policy_scenario_regime": (
                        "raw28"
                        if policy.endswith("raw28")
                        else "scale21"
                        if policy.endswith("scale21")
                        else "both_diagnostic"
                    ),
                    "scale_ratio": scale_ratio,
                    "residual_history_start": history_dates[0],
                    "residual_history_end": history_dates[-1],
                    "solver_status": solver_record.get("status"),
                    "solver_mip_gap": solver_record.get("mip_gap"),
                    "solver_main_seconds": solver_record.get("main_seconds"),
                    "oracle_seconds": oracle_elapsed,
                    "oracle_calls": solver_record.get("oracle_scenario_calls"),
                }
            )
        solver_labels = {
            "origin": origin,
            "policy": "hindsight_constrained_oracle",
            "status": int(oracle_result.status),
            "solver_stages": 2,
            "stage_statuses": json.dumps([oracle_result.status, secondary.status]),
            "stage_gaps": json.dumps([oracle_result.mip_gap, secondary.mip_gap]),
            "mip_gap": max(oracle_result.mip_gap, secondary.mip_gap),
            "main_seconds": float(oracle_elapsed),
            "oracle_seconds": 0.0,
            "oracle_scenario_calls": 0,
            "main_milp_calls": 2,
            "oracle_milp_calls": 0,
            "failure": "",
        }
        hindsight_solver_rows.append(solver_labels)

    metrics = pd.DataFrame(labels)
    oracle_frame = pd.DataFrame(hindsight_schedule_rows)
    metrics.to_csv(output / "policy_metrics.csv", index=False, float_format="%.12g")
    oracle_frame.to_parquet(output / "hindsight_oracle_schedules.parquet", index=False)
    pd.DataFrame(hindsight_solver_rows).to_csv(
        output / "hindsight_oracle_solver.csv", index=False, float_format="%.12g"
    )
    return metrics, oracle_frame


def _input_provenance(
    jan_may_path: Path,
    june_path: Path,
    jan_may_manifest: Path,
    june_manifest: Path,
    lookup_path: Path,
    protocol: Path,
) -> dict:
    return {
        "jan_may_panel": {
            "path": str(jan_may_path),
            "sha256": sha256(jan_may_path),
            "manifest": str(jan_may_manifest),
            "manifest_sha256": sha256(jan_may_manifest),
        },
        "june_panel": {
            "path": str(june_path),
            "sha256": sha256(june_path),
            "manifest": str(june_manifest),
            "manifest_sha256": sha256(june_manifest),
        },
        "zone_lookup": {"path": str(lookup_path), "sha256": sha256(lookup_path)},
        "protocol": {"path": str(protocol), "sha256": sha256(protocol)},
    }


def run(args) -> dict:
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    provenance = _input_provenance(
        args.jan_may_panel,
        args.june_panel,
        args.jan_may_manifest,
        args.june_manifest,
        args.lookup,
        args.protocol,
    )
    code_paths = [
        Path(__file__).resolve(),
        HERE / "scenario_quality_audit.py",
        HERE / "scenario_milp.py",
        PAPER_SCRIPTS / "decision.py",
    ]
    config = {
        "run_id": output.name,
        "scope": "May/June development; simulated R8; not holdout or feed receipt validation",
        "created_at": pd.Timestamp.now().isoformat(),
        "provenance": provenance,
        "code_sha256": {str(path): sha256(path) for path in code_paths},
        "config": {
            "zone_ids": list(ZONE_IDS),
            "hours": HOUR_COUNT,
            "availability_rule": "label day d available at origin D iff d + 8 calendar days <= D",
            "forecast": "F2-R8 mean same local hour at D-14, D-21, D-28, D-35",
            "residual_window": WINDOW,
            "scenario_methods": list(METHODS),
            "scenario_seeds": list(SEED_ROOTS),
            "scenario_count": 100,
            "scenario_probabilities": "equal",
            "policy_origins": [day.date().isoformat() for day in POLICY_ORIGINS],
            "smoke_origin": SMOKE_ORIGIN.date().isoformat(),
            "smoke_scenarios": SMOKE_SCENARIOS,
            "policy_scenarios": POLICY_SCENARIOS,
            "K": K,
            "hourly_add_cap": ADD_CAP,
            "daily_budget": "forecast-only greedy Cap-2 additions",
            "alpha_tail_probability": ALPHA,
            "lambda": LAMBDA,
            "time_limit_seconds_per_solver_stage": SOLVER_TIME_LIMIT_SECONDS,
            "objective_tolerance": OBJECTIVE_TOLERANCE,
            "gap_tolerance": GAP_TOLERANCE,
        },
        "environment": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "pandas": pd.__version__,
            "scipy": scipy.__version__,
        },
        "state": "inputs_hashed_before_forecast_and_label_scoring",
    }
    write_json(output / "run_config.json", config)

    panel = load_source_panels(args.jan_may_panel, args.june_panel)
    lookup = pd.read_csv(args.lookup)
    forecast_cubes, incomplete, forecasts = build_forecast_artifacts(panel, output)
    forecast_file_hash = sha256(output / "forecasts_no_labels.parquet")
    residual_cubes, residual_frame = score_forecasts_with_labels(
        panel, forecast_cubes, output
    )
    label_cubes, _ = day_matrices(panel)
    diagnostic_provenance = _residual_diagnostics(
        residual_frame, forecasts, lookup, output
    )
    quality, history_status = run_scenario_diagnostics(
        forecast_cubes, residual_cubes, label_cubes, lookup, output
    )
    scale_diagnostics = run_scale_adjustment_diagnostics(
        forecast_cubes,
        residual_cubes,
        label_cubes,
        lookup,
        quality,
        output,
    )

    schedules, solvers, policy_context, expanded = build_policy_schedules(
        forecast_cubes, residual_cubes, output
    )
    schedule_hash = sha256(output / "policy_schedules.parquet")
    policy_metrics, oracle = score_policy_schedules(
        panel, forecasts, residual_cubes, schedules, solvers, output
    )

    output_paths = sorted(
        path for path in output.iterdir() if path.is_file() and path.name != "manifest.json"
    )
    manifest = {
        **config,
        "state": "complete_with_policy_audit",
        "forecast_rows": int(len(forecasts)),
        "forecast_origins": int(forecasts["origin"].nunique()),
        "residual_rows": int(len(residual_frame)),
        "residual_origins": int(residual_frame["origin"].nunique()),
        "incomplete_source_days": {
            day.date().isoformat(): reason for day, reason in incomplete.items()
        },
        "scenario_diagnostic": {
            **diagnostic_provenance,
            "origin_status_counts": {
                str(key): int(value)
                for key, value in history_status["status"].value_counts().items()
            },
            "origin_method_seed_rows": int(len(quality)),
            "scenario_origin_count": int(quality["origin"].nunique()),
            "seed_roots": list(SEED_ROOTS),
            "no_temporal_bootstrap": True,
        },
        "scale_adjustment_diagnostic": {
            "origin_count": int(scale_diagnostics["origin"].nunique()),
            "seed_roots": list(SEED_ROOTS),
            "rows": int(len(scale_diagnostics)),
            "fit_days": 21,
            "calibration_days": 7,
            "no_target_label_used_for_scale": True,
        },
        "policy_pilot": {
            "expanded": expanded,
            "origins": [day.date().isoformat() for day in POLICY_ORIGINS],
            "policy_rows": int(len(policy_metrics)),
            "schedule_sha256_before_label_scoring": schedule_hash,
            "hindsight_oracle_origin_count": int(oracle["origin"].nunique()),
            "actual_metrics_recomputed_from_saved_schedules": True,
            "context_rows": int(len(policy_context)),
        },
        "forecast_file_sha256_before_label_scoring": forecast_file_hash,
        "output_sha256": {
            path.name: sha256(path) for path in output_paths if path.exists()
        },
    }
    write_json(output / "manifest.json", manifest)
    return manifest


def parse_args():
    root = Path(__file__).resolve().parents[4]
    data = root / "data/benchmarks/alternative_pickup_hotspots"
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--jan-may-panel",
        type=Path,
        default=data / "panel_audit_20261129_03/panel_snapshot_classified.parquet",
    )
    parser.add_argument(
        "--jan-may-manifest",
        type=Path,
        default=data / "panel_audit_20261129_03/manifest.json",
    )
    parser.add_argument(
        "--june-panel",
        type=Path,
        default=data / "june_panel_20261129_01/panel.parquet",
    )
    parser.add_argument(
        "--june-manifest",
        type=Path,
        default=data / "june_panel_20261129_01/manifest.json",
    )
    parser.add_argument(
        "--lookup", type=Path, default=root / "data/raw/taxi+_zone_lookup.csv"
    )
    parser.add_argument(
        "--protocol",
        type=Path,
        default=root
        / "chapters/05_conclusion_future_work/alternative_paper/v3/"
        "C_STAGE_C_R8_DEVELOPMENT_PROTOCOL_20261129_01.md",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=data / "v3/r8_development_20261129_01",
    )
    return parser.parse_args()


if __name__ == "__main__":
    run(parse_args())
