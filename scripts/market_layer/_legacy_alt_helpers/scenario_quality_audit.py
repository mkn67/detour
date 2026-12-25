"""Exploratory R8 scenario diagnostics; no NYC policy optimization."""
import argparse
import hashlib
import json
import platform
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import scipy
from scipy.spatial.distance import pdist


METHODS = ("joint_day", "independent_cell", "zone_shift_control")
SEED_ROOTS = (20261129, 20261209, 20261219)
GROUPS = ("Bronx", "Brooklyn", "EWR", "Manhattan", "Queens", "Staten Island")
WINDOW = 28
N_SCENARIOS = 100


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def finite_or_none(value):
    value = float(value)
    return value if np.isfinite(value) else None


def mean_or_none(values):
    values = np.asarray(values, dtype=float)
    finite = values[np.isfinite(values)]
    return finite_or_none(finite.mean()) if finite.size else None


def generate_scenarios(history, prediction, count, seed, method):
    if len(history) != WINDOW or history.isna().any().any() or prediction.isna().any():
        raise ValueError("history or forecast is incomplete")
    if not history.columns.equals(prediction.index):
        raise ValueError("history and forecast keys differ")
    hours = sorted(set(history.columns.get_level_values("hour")))
    zones = sorted(set(history.columns.get_level_values("zone_id")))
    expected = pd.MultiIndex.from_product(
        [hours, zones], names=["hour", "zone_id"]
    )
    if not history.columns.equals(expected) or len(hours) != 24 or len(zones) != 263:
        raise ValueError("history must have a complete ordered 24-by-263 panel")
    residuals = history.to_numpy().reshape(WINDOW, len(hours), len(zones))
    forecast = prediction.to_numpy().reshape(len(hours), len(zones))
    rng = np.random.default_rng(seed)
    base_days = rng.integers(WINDOW, size=count)

    if method == "joint_day":
        sampled_residuals = residuals[base_days]
    elif method == "independent_cell":
        day_index = rng.integers(
            WINDOW, size=(count, len(hours), len(zones))
        )
        sampled_residuals = residuals[
            day_index,
            np.arange(len(hours))[None, :, None],
            np.arange(len(zones))[None, None, :],
        ]
    elif method == "zone_shift_control":
        sampled_residuals = np.empty(
            (count, len(hours), len(zones)), dtype=float
        )
        for zone_index in range(len(zones)):
            shifted_days = (base_days + zone_index) % WINDOW
            sampled_residuals[:, :, zone_index] = residuals[
                shifted_days, :, zone_index
            ]
    else:
        raise ValueError(f"unknown scenario method: {method}")

    raw = forecast[None, :, :] + sampled_residuals
    counts = np.maximum(raw, 0)
    return raw, counts, forecast


def select_available_history(origin, history, window=WINDOW):
    if not isinstance(history.index, pd.DatetimeIndex) or history.index.has_duplicates:
        raise ValueError("history index must contain unique timestamps")
    eligible = history.loc[
        history.index + pd.Timedelta(days=8) <= pd.Timestamp(origin)
    ].sort_index()
    if len(eligible) < window:
        return None
    chosen = eligible.tail(window)
    if chosen.isna().any().any():
        raise ValueError("eligible residual history contains missing values")
    return chosen


def interval_metrics(samples, actual):
    lower, upper = np.quantile(samples, [0.1, 0.9], axis=0, method="linear")
    return {
        "coverage": float(((actual >= lower) & (actual <= upper)).mean()),
        "width": float((upper - lower).mean()),
    }


def mean_lag1_correlation(values):
    correlations = []
    for hour in range(values.shape[1] - 1):
        left, right = values[:, hour], values[:, hour + 1]
        if np.std(left) == 0 or np.std(right) == 0:
            continue
        correlation = np.corrcoef(left, right)[0, 1]
        if np.isfinite(correlation):
            correlations.append(float(correlation))
    mean = finite_or_none(np.mean(correlations)) if correlations else None
    return mean, len(correlations)


def mean_within_hour_group_correlation(values):
    correlations = []
    hours_used = 0
    for hour in range(values.shape[1]):
        varying_groups = np.std(values[:, hour, :], axis=0) > 0
        if varying_groups.sum() < 2:
            continue
        correlation_matrix = np.corrcoef(
            values[:, hour, varying_groups], rowvar=False
        )
        upper = correlation_matrix[
            np.triu_indices(correlation_matrix.shape[0], k=1)
        ]
        finite = upper[np.isfinite(upper)]
        if finite.size:
            hours_used += 1
        correlations.extend(finite.tolist())
    mean = finite_or_none(np.mean(correlations)) if correlations else None
    return mean, hours_used, len(correlations)


def energy_score(samples, actual):
    flattened = samples.reshape(len(samples), -1)
    first_term = np.linalg.norm(flattened - actual.ravel(), axis=1).mean()
    pairwise_sum = pdist(flattened, metric="euclidean").sum()
    score = (first_term - pairwise_sum / len(samples) ** 2) / np.sqrt(
        flattened.shape[1]
    )
    return float(score)


def score_ensemble(
    raw,
    samples,
    forecast,
    actual,
    history_cube,
    group_indices,
):
    hours, zones = forecast.shape
    groups = len(group_indices)

    cell = interval_metrics(samples, actual)
    daily_samples = samples.sum(axis=(1, 2))
    daily_actual = float(actual.sum())
    daily_lower, daily_upper = np.quantile(
        daily_samples, [0.1, 0.9], method="linear"
    )

    hourly_samples = samples.sum(axis=2)
    hourly_actual = actual.sum(axis=1)
    hourly = interval_metrics(hourly_samples, hourly_actual)

    group_hour_samples = np.stack(
        [samples[:, :, indices].sum(axis=2) for indices in group_indices],
        axis=2,
    )
    group_samples = group_hour_samples.sum(axis=1)
    group_actual = np.array(
        [actual[:, indices].sum() for indices in group_indices], dtype=float
    )
    grouped = interval_metrics(group_samples, group_actual)

    forecast_group_hour = np.stack(
        [forecast[:, indices].sum(axis=1) for indices in group_indices],
        axis=1,
    )
    forecast_group = forecast_group_hour.sum(axis=0)
    history_daily_residual = history_cube.sum(axis=(1, 2))
    scenario_daily_residual = daily_samples - forecast.sum()
    historical_daily_sd = np.std(history_daily_residual, ddof=1)
    daily_sd_ratio = (
        np.std(scenario_daily_residual, ddof=1) / historical_daily_sd
        if historical_daily_sd > 0
        else np.nan
    )

    historical_hour_residual = history_cube.sum(axis=2)
    scenario_hour_residual = hourly_samples - forecast.sum(axis=1)
    historical_group_residual = np.stack(
        [history_cube[:, :, indices].sum(axis=2) for indices in group_indices],
        axis=2,
    )
    scenario_group_residual = (
        group_hour_samples - forecast_group_hour[None, :, :]
    )
    history_hourly_lag1, history_hourly_lag1_pairs = (
        mean_lag1_correlation(historical_hour_residual)
    )
    scenario_hourly_lag1, scenario_hourly_lag1_pairs = (
        mean_lag1_correlation(scenario_hour_residual)
    )
    history_group_corr, history_group_hours, history_group_pairs = (
        mean_within_hour_group_correlation(historical_group_residual)
    )
    scenario_group_corr, scenario_group_hours, scenario_group_pairs = (
        mean_within_hour_group_correlation(scenario_group_residual)
    )
    return {
        "cell_coverage": cell["coverage"],
        "cell_mean_width": cell["width"],
        "daily_total_covered": bool(daily_lower <= daily_actual <= daily_upper),
        "daily_total_interval_width": float(daily_upper - daily_lower),
        "hourly_total_coverage": hourly["coverage"],
        "hourly_total_mean_width": hourly["width"],
        "group_total_coverage": grouped["coverage"],
        "group_total_mean_width": grouped["width"],
        "energy_score_normalized": energy_score(samples, actual),
        "daily_residual_sd_ratio": finite_or_none(daily_sd_ratio),
        "history_hourly_lag1_corr": history_hourly_lag1,
        "history_hourly_lag1_pairs": history_hourly_lag1_pairs,
        "scenario_hourly_lag1_corr": scenario_hourly_lag1,
        "scenario_hourly_lag1_pairs": scenario_hourly_lag1_pairs,
        "history_within_hour_group_corr": history_group_corr,
        "history_within_hour_group_hours": history_group_hours,
        "history_within_hour_group_pairs": history_group_pairs,
        "scenario_within_hour_group_corr": scenario_group_corr,
        "scenario_within_hour_group_hours": scenario_group_hours,
        "scenario_within_hour_group_pairs": scenario_group_pairs,
        "clip_cell_fraction": float((raw < 0).mean()),
        "clip_any_scenario_fraction": float((raw < 0).any(axis=(1, 2)).mean()),
        "clip_mass_over_forecast_total": (
            float(np.maximum(-raw, 0).sum() / (len(samples) * forecast.sum()))
            if forecast.sum() > 0
            else None
        ),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--residuals", type=Path, required=True)
    parser.add_argument("--lookup", type=Path, required=True)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)

    residuals = pd.read_parquet(args.residuals)
    lookup = pd.read_csv(args.lookup)
    required = {
        "origin",
        "feature_max_timestamp",
        "hour",
        "zone_id",
        "F2",
        "snapshot_count",
        "residual",
        "borough",
    }
    if not required.issubset(residuals.columns):
        raise ValueError(f"missing residual fields: {sorted(required-residuals.columns)}")
    keys = ["origin", "hour", "zone_id"]
    if residuals.duplicated(keys).any():
        raise ValueError("duplicate origin-hour-zone keys")
    if (residuals["feature_max_timestamp"] >= residuals["origin"]).any():
        raise ValueError("feature cutoff at or after origin")
    if not np.isfinite(
        residuals[["F2", "snapshot_count", "residual"]].to_numpy(dtype=float)
    ).all():
        raise ValueError("non-finite forecast, label, or residual")

    location = lookup.loc[lookup.LocationID.between(1, 263)].copy()
    if location.LocationID.nunique() != 263 or location.Borough.isna().any():
        raise ValueError("lookup does not define all 263 zone groups")
    lookup_groups = location.set_index("LocationID").Borough.sort_index()
    lookup_groups.index.name = "zone_id"
    lookup_groups.name = "borough"
    observed_groups = residuals.groupby("zone_id").borough.nunique()
    observed_group_map = residuals.groupby("zone_id").borough.first().sort_index()
    observed_group_map.name = "borough"
    if (
        len(observed_groups) != 263
        or (observed_groups != 1).any()
        or not observed_group_map.equals(lookup_groups)
    ):
        raise ValueError("residual borough mapping differs from the lookup")
    if tuple(sorted(observed_group_map.unique())) != GROUPS:
        raise ValueError("unexpected borough/service groups")
    zone_ids = sorted(observed_group_map.index.tolist())
    group_indices = [
        np.flatnonzero(observed_group_map.reindex(zone_ids).to_numpy() == group)
        for group in GROUPS
    ]

    history = residuals.pivot(
        index="origin", columns=["hour", "zone_id"], values="residual"
    ).sort_index()
    forecasts = residuals.pivot(
        index="origin", columns=["hour", "zone_id"], values="F2"
    ).sort_index()
    actual = residuals.pivot(
        index="origin", columns=["hour", "zone_id"], values="snapshot_count"
    ).sort_index()
    expected_columns = pd.MultiIndex.from_product(
        [range(24), zone_ids], names=["hour", "zone_id"]
    )
    hours = sorted(set(history.columns.get_level_values("hour")))
    zones = sorted(set(history.columns.get_level_values("zone_id")))
    if (
        history.shape != (61, 24 * 263)
        or not history.columns.equals(expected_columns)
        or history.isna().any().any()
        or forecasts.isna().any().any()
        or actual.isna().any().any()
    ):
        raise ValueError("incomplete or misordered 61-by-24-by-263 panel")

    rows = []
    cold_starts = []
    sorted_origins = history.index.sort_values()
    for origin_index, origin in enumerate(sorted_origins):
        eligible_history = select_available_history(origin, history)
        if eligible_history is None:
            cold_starts.append(str(origin.date()))
            continue
        used_dates = eligible_history.index
        pred = forecasts.loc[origin]
        target = actual.loc[origin].to_numpy(dtype=float).reshape(24, 263)
        hist_cube = eligible_history.to_numpy(dtype=float).reshape(WINDOW, 24, 263)

        for seed_root in SEED_ROOTS:
            seed = seed_root + origin_index
            for method in METHODS:
                raw, samples, forecast = generate_scenarios(
                    eligible_history, pred, N_SCENARIOS, seed, method
                )
                metrics = score_ensemble(
                    raw, samples, forecast, target, hist_cube, group_indices
                )
                rows.append(
                    {
                        "origin_index": origin_index,
                        "origin": str(origin.date()),
                        "method": method,
                        "seed_root": seed_root,
                        "seed": seed,
                        "history_start": str(used_dates[0].date()),
                        "history_end": str(used_dates[-1].date()),
                        "history_days": len(used_dates),
                        "n_scenarios": N_SCENARIOS,
                        **metrics,
                    }
                )

    output = pd.DataFrame(rows)
    if output.empty or output.origin.nunique() != 26 or len(cold_starts) != 35:
        raise ValueError(
            f"unexpected origin eligibility: scored={output.origin.nunique()}, "
            f"cold_start={len(cold_starts)}"
        )
    if not (output.history_days == WINDOW).all():
        raise ValueError("history window count mismatch")
    output_path = args.output / "per_origin_method_seed.csv"
    output.to_csv(output_path, index=False, float_format="%.12g")

    metrics = [
        "cell_coverage",
        "cell_mean_width",
        "daily_total_covered",
        "daily_total_interval_width",
        "hourly_total_coverage",
        "hourly_total_mean_width",
        "group_total_coverage",
        "group_total_mean_width",
        "energy_score_normalized",
        "daily_residual_sd_ratio",
        "history_hourly_lag1_corr",
        "history_hourly_lag1_pairs",
        "scenario_hourly_lag1_corr",
        "scenario_hourly_lag1_pairs",
        "history_within_hour_group_corr",
        "history_within_hour_group_hours",
        "history_within_hour_group_pairs",
        "scenario_within_hour_group_corr",
        "scenario_within_hour_group_hours",
        "scenario_within_hour_group_pairs",
        "clip_cell_fraction",
        "clip_any_scenario_fraction",
        "clip_mass_over_forecast_total",
    ]
    by_seed = (
        output.groupby(["method", "seed_root"], as_index=False)[metrics]
        .mean(numeric_only=True)
        .sort_values(["method", "seed_root"])
    )
    by_seed.insert(
        2,
        "n_unique_origins",
        output.groupby(["method", "seed_root"]).origin.nunique().to_numpy(),
    )
    by_seed_path = args.output / "summary_by_method_seed.csv"
    by_seed.to_csv(by_seed_path, index=False, float_format="%.12g")

    across_seeds = {}
    for method, group in by_seed.groupby("method"):
        across_seeds[method] = {
            "n_unique_origins": int(group.n_unique_origins.min()),
            "seed_roots": list(SEED_ROOTS),
            "seed_range": {
                metric: {
                    "min": finite_or_none(group[metric].min()),
                    "max": finite_or_none(group[metric].max()),
                }
                for metric in metrics
            },
        }

    summary_path = args.output / "summary.json"
    summary_path.write_text(
        json.dumps(across_seeds, indent=2, allow_nan=False) + "\n"
    )
    outputs = [output_path, by_seed_path, summary_path]
    manifest = {
        "run_id": args.output.name,
        "scope": (
            "exploratory simulated R8; May/June labels previously viewed; "
            "no policy optimization or calibration claim"
        ),
        "timestamp_local": pd.Timestamp.now().isoformat(),
        "protocol_sha256": digest(args.protocol),
        "input_sha256": {
            "residual_panel": digest(args.residuals),
            "zone_lookup": digest(args.lookup),
        },
        "code_sha256": {
            "scenario_quality_audit.py": digest(Path(__file__)),
        },
        "versions": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "pandas": pd.__version__,
            "scipy": scipy.__version__,
        },
        "config": {
            "r8_assumption_days": 8,
            "history_window_days": WINDOW,
            "n_scenarios": N_SCENARIOS,
            "seed_roots": list(SEED_ROOTS),
            "seed_rule": "seed_root + sorted origin row index",
            "scenario_probabilities": "equal",
            "quantiles": [0.1, 0.9],
            "quantile_method": "linear",
            "methods": list(METHODS),
            "clipping": "max(0, F2 + residual); raw pre-clipping values measured",
            "groups": list(GROUPS),
            "policy_evaluation": False,
        },
        "counts": {
            "input_rows": int(len(residuals)),
            "input_origins": int(len(sorted_origins)),
            "hours": int(len(hours)),
            "zones": int(len(zones)),
            "scored_origins": int(output.origin.nunique()),
            "cold_start_origins": len(cold_starts),
            "cold_start_dates": cold_starts,
            "origin_seed_method_rows": int(len(output)),
            "replicate_seeds_are_not_independent_origins": True,
            "label_receipt_timestamps_verified": False,
        },
        "summary_across_seeds": across_seeds,
        "outputs_sha256": {path.name: digest(path) for path in outputs},
        "interpretation": (
            "Descriptive diagnostics only. Seed replicates quantify Monte Carlo "
            "sensitivity, not additional evaluation days. Small-sample dependence "
            "correlations and interval coverage do not establish calibration."
        ),
    }
    (args.output / "manifest.json").write_text(
        json.dumps(manifest, indent=2, allow_nan=False) + "\n"
    )
    (args.output / "summary.json").write_text(
        json.dumps(across_seeds, indent=2, allow_nan=False) + "\n"
    )
    print(json.dumps(manifest["counts"], indent=2))
    print(json.dumps(across_seeds, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
