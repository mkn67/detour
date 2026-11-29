"""Independent replay of F2-R8 inputs, saved schedules, and policy metrics."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd


ZONE_IDS = tuple(range(1, 264))
HOURS = tuple(range(24))
K = 10
CAP = 2
ALPHA = 0.20
R8_DAYS = 8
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
CONSTRAINED_POLICIES = {
    "greedy_cap2",
    "lookahead3",
    "nominal_milp",
    "mean_scenario_raw28",
    "coverage_cvar_raw28",
    "mean_scenario_scale21",
    "coverage_cvar_scale21",
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def replay_forecasts_from_inputs(
    forecast: pd.DataFrame, panel_paths: list[Path]
) -> tuple[pd.DataFrame, pd.DataFrame]:
    panel = pd.concat(
        [
            pd.read_parquet(
                path, columns=["local_timestamp", "zone_id", "snapshot_count"]
            )
            for path in panel_paths
        ],
        ignore_index=True,
    )
    panel["local_timestamp"] = pd.to_datetime(panel["local_timestamp"])
    if panel.duplicated(["local_timestamp", "zone_id"]).any():
        raise ValueError("source panels have duplicate label keys")
    labels = panel.set_index(["local_timestamp", "zone_id"])["snapshot_count"]
    keys = pd.MultiIndex.from_arrays(
        [
            forecast["origin"]
            + pd.to_timedelta(forecast["hour"], unit="h"),
            forecast["zone_id"],
        ],
        names=["local_timestamp", "zone_id"],
    )
    source_values = np.empty((len(forecast), 4), dtype=float)
    for column, lag in enumerate((14, 21, 28, 35)):
        lagged_keys = pd.MultiIndex.from_arrays(
            [
                keys.get_level_values("local_timestamp")
                - pd.Timedelta(days=lag),
                keys.get_level_values("zone_id"),
            ],
            names=["local_timestamp", "zone_id"],
        )
        source_values[:, column] = labels.reindex(lagged_keys).to_numpy(dtype=float)
    replay = pd.DataFrame(
        {
            "source_count": np.isfinite(source_values).sum(axis=1),
            "independent_mean": np.nanmean(source_values, axis=1),
        }
    )
    replay["absolute_error"] = np.abs(
        forecast["F2_R8"].to_numpy(dtype=float) - replay["independent_mean"]
    )
    return replay, panel


def lower_tail_mean(values: np.ndarray, alpha: float = ALPHA) -> float:
    ordered = np.sort(np.asarray(values, dtype=float))
    mass = alpha * len(ordered)
    whole = int(np.floor(mass))
    fraction = mass - whole
    total = float(ordered[:whole].sum())
    if fraction:
        total += float(fraction * ordered[whole])
    return total / mass


def build_r8_residuals(
    panel: pd.DataFrame, forecast: pd.DataFrame
) -> tuple[dict[pd.Timestamp, np.ndarray], dict[pd.Timestamp, np.ndarray]]:
    panel["local_timestamp"] = pd.to_datetime(panel["local_timestamp"])
    forecast["origin"] = pd.to_datetime(forecast["origin"])
    forecast["local_timestamp"] = pd.to_datetime(forecast["local_timestamp"])
    label_cubes = {}
    residual_cubes = {}
    for day, frame in panel.assign(
        day=panel["local_timestamp"].dt.normalize()
    ).groupby("day", sort=True):
        day = pd.Timestamp(day)
        if (
            frame["local_timestamp"].nunique() != 24
            or len(frame) != 24 * len(ZONE_IDS)
        ):
            continue
        cube = (
            frame.pivot(index="local_timestamp", columns="zone_id", values="snapshot_count")
            .reindex(
                index=pd.date_range(day, periods=24, freq="h"),
                columns=ZONE_IDS,
            )
            .to_numpy(dtype=float)
        )
        if cube.shape == (24, len(ZONE_IDS)) and np.isfinite(cube).all():
            label_cubes[day] = cube
    forecast_cubes = {
        day: frame.pivot(index="hour", columns="zone_id", values="F2_R8")
        .reindex(index=HOURS, columns=ZONE_IDS)
        .to_numpy(dtype=float)
        for day, frame in forecast.groupby("origin")
    }
    for day, cube in label_cubes.items():
        if day in forecast_cubes:
            residual_cubes[day] = cube - forecast_cubes[day]
    return label_cubes, residual_cubes


def replay_scenario_sets(
    forecast: np.ndarray, history: np.ndarray, seed: int, count: int
) -> tuple[dict[str, np.ndarray], float]:
    fit, calibration = history[:21], history[21:]
    fit_mean = fit.mean(axis=0)
    fit_scale = np.sqrt(np.mean((fit - fit_mean) ** 2))
    calibration_mean = calibration.mean(axis=0)
    calibration_scale = np.sqrt(np.mean((calibration - calibration_mean) ** 2))
    if not np.isfinite(fit_scale) or fit_scale <= 0:
        raise ValueError("audit found zero/non-finite fit scale")
    ratio = float(calibration_scale / fit_scale)
    adjusted_fit = fit_mean[None, ...] + ratio * (fit - fit_mean[None, ...])
    indices = np.random.default_rng(seed).integers(0, len(fit), size=count)
    raw28_indices = np.random.default_rng(seed + 1).integers(
        0, len(history), size=count
    )
    return {
        "raw28": np.maximum(forecast[None, ...] + history[raw28_indices], 0),
        "scale21": np.maximum(forecast[None, ...] + adjusted_fit[indices], 0),
    }, ratio


def _interval_values(samples: np.ndarray, actual: np.ndarray) -> tuple[float, float]:
    lower, upper = np.quantile(samples, [0.1, 0.9], axis=0, method="linear")
    coverage = ((actual >= lower) & (actual <= upper)).mean()
    return float(coverage), float((upper - lower).mean())


def _scenario_interval_metrics(
    raw: np.ndarray, actual: np.ndarray, groups: list[np.ndarray]
) -> dict[str, float]:
    clipped = np.maximum(raw, 0)
    result = {}
    for label, samples in (("raw", raw), ("clipped", clipped)):
        cell = _interval_values(samples, actual)
        daily = _interval_values(
            samples.sum(axis=(1, 2))[:, None], np.asarray([actual.sum()])
        )
        hourly = _interval_values(samples.sum(axis=2), actual.sum(axis=1))
        borough_samples = np.stack(
            [samples[:, :, indices].sum(axis=(1, 2)) for indices in groups],
            axis=1,
        )
        borough_actual = np.asarray(
            [actual[:, indices].sum() for indices in groups]
        )
        borough = _interval_values(borough_samples, borough_actual)
        result.update(
            {
                f"{label}_cell_coverage": cell[0],
                f"{label}_cell_mean_width": cell[1],
                f"{label}_daily_coverage": daily[0],
                f"{label}_daily_interval_width": daily[1],
                f"{label}_hourly_coverage": hourly[0],
                f"{label}_hourly_mean_width": hourly[1],
                f"{label}_borough_coverage": borough[0],
                f"{label}_borough_mean_width": borough[1],
            }
        )
    return result


def replay_scenario_intervals(
    run_dir: Path,
    forecast: pd.DataFrame,
    label_cubes: dict[pd.Timestamp, np.ndarray],
    residual_cubes: dict[pd.Timestamp, np.ndarray],
    lookup_path: Path,
) -> dict:
    replay_path = run_dir / "independent_scenario_interval_replay.csv"
    if replay_path.exists():
        raise FileExistsError(f"refusing to overwrite {replay_path}")
    lookup = pd.read_csv(lookup_path)
    locations = lookup.loc[
        lookup["LocationID"].between(1, 263)
    ].set_index("LocationID")["Borough"].reindex(ZONE_IDS)
    if locations.isna().any():
        raise ValueError("independent scenario audit found unmapped zones")
    groups = [
        np.flatnonzero(locations.to_numpy() == group)
        for group in sorted(locations.unique())
    ]
    scenario_rows = pd.read_csv(
        run_dir / "scenario_quality_by_origin_method_seed.csv",
        parse_dates=["origin"],
    )
    history_status = pd.read_csv(
        run_dir / "scenario_history_by_origin.csv", parse_dates=["origin"]
    )
    scoring_origins = sorted(
        history_status.loc[history_status["status"].eq("SCORED"), "origin"].tolist()
    )
    forecast_cubes = {
        origin: group.pivot(index="hour", columns="zone_id", values="F2_R8")
        .reindex(index=HOURS, columns=ZONE_IDS)
        .to_numpy(dtype=float)
        for origin, group in forecast.groupby("origin")
    }
    replay_rows = []
    replay_tolerance = 1e-6
    for origin_index, origin in enumerate(scoring_origins):
        eligible = sorted(
            day
            for day in residual_cubes
            if day + pd.Timedelta(days=R8_DAYS) <= origin
        )
        if len(eligible) < 28 or origin not in label_cubes:
            raise ValueError(f"scenario replay history/label missing: {origin.date()}")
        history = np.stack([residual_cubes[day] for day in eligible[-28:]])
        forecast_day = forecast_cubes[origin]
        actual = label_cubes[origin]
        for seed_root in (20261129, 20261209, 20261219):
            seed = seed_root + origin_index
            for method in ("joint_day", "independent_cell", "zone_shift_control"):
                rng = np.random.default_rng(seed)
                base_days = rng.integers(28, size=100)
                if method == "joint_day":
                    draws = history[base_days]
                elif method == "independent_cell":
                    day_index = rng.integers(28, size=(100, 24, 263))
                    draws = history[
                        day_index,
                        np.arange(24)[None, :, None],
                        np.arange(263)[None, None, :],
                    ]
                else:
                    draws = np.empty((100, 24, 263), dtype=float)
                    for zone_index in range(263):
                        shifted = (base_days + zone_index) % 28
                        draws[:, :, zone_index] = history[
                            shifted, :, zone_index
                        ]
                metrics = _scenario_interval_metrics(
                    forecast_day[None, ...] + draws, actual, groups
                )
                stored = scenario_rows.loc[
                    scenario_rows["origin"].eq(origin)
                    & scenario_rows["method"].eq(method)
                    & scenario_rows["seed_root"].eq(seed_root)
                ]
                if len(stored) != 1:
                    raise ValueError(
                        f"missing stored scenario interval metrics: {origin} {method} {seed_root}"
                    )
                for key, value in metrics.items():
                    stored_value = float(stored.iloc[0][key])
                    if abs(stored_value - value) > replay_tolerance:
                        raise ValueError(
                            f"scenario interval replay mismatch: {origin} {method} "
                            f"{seed_root} {key} stored={stored_value} replayed={value}"
                        )
                    replay_rows.append(
                        {
                            "origin": origin,
                            "method": method,
                            "seed_root": seed_root,
                            "metric": key,
                            "stored": float(stored.iloc[0][key]),
                            "replayed": value,
                            "absolute_error": abs(float(stored.iloc[0][key]) - value),
                        }
                    )

    scale_rows = pd.read_csv(
        run_dir / "scale_adjustment_sensitivity.csv", parse_dates=["origin"]
    )
    for origin in POLICY_ORIGINS:
        eligible = sorted(
            day
            for day in residual_cubes
            if day + pd.Timedelta(days=R8_DAYS) <= origin
        )
        if len(eligible) < 28 or origin not in label_cubes:
            raise ValueError(f"scale replay history/label missing: {origin.date()}")
        history = np.stack([residual_cubes[day] for day in eligible[-28:]])
        fit, calibration = history[:21], history[21:]
        fit_mean = fit.mean(axis=0)
        fit_scale = np.sqrt(np.mean((fit - fit_mean) ** 2))
        calibration_mean = calibration.mean(axis=0)
        calibration_scale = np.sqrt(np.mean((calibration - calibration_mean) ** 2))
        if not np.isfinite(fit_scale) or fit_scale <= 0:
            raise ValueError(f"scale replay fit scale invalid: {origin.date()}")
        ratio = calibration_scale / fit_scale
        adjusted_fit = fit_mean[None, ...] + ratio * (fit - fit_mean[None, ...])
        forecast_day = forecast_cubes[origin]
        actual = label_cubes[origin]
        origin_index = scoring_origins.index(origin)
        for seed_root in (20261129, 20261209, 20261219):
            seed = seed_root + origin_index
            indices = np.random.default_rng(seed).integers(21, size=100)
            metrics = _scenario_interval_metrics(
                forecast_day[None, ...] + adjusted_fit[indices], actual, groups
            )
            stored = scale_rows.loc[
                scale_rows["origin"].eq(origin)
                & scale_rows["seed_root"].eq(seed_root)
            ]
            if len(stored) != 1 or abs(float(stored.iloc[0]["scale_ratio"]) - ratio) > 1e-10:
                raise ValueError(f"scale ratio replay mismatch: {origin} {seed_root}")
            for key, value in metrics.items():
                stored_key = f"scale21_{key}"
                if abs(float(stored.iloc[0][stored_key]) - value) > replay_tolerance:
                    raise ValueError(
                        f"scale interval replay mismatch: {origin} {seed_root} {key}"
                    )
                replay_rows.append(
                    {
                        "origin": origin,
                        "method": "scale_calibrated_joint21",
                        "seed_root": seed_root,
                        "metric": key,
                        "stored": float(stored.iloc[0][stored_key]),
                        "replayed": value,
                        "absolute_error": abs(
                            float(stored.iloc[0][stored_key]) - value
                        ),
                    }
                )

    replay = pd.DataFrame(replay_rows)
    replay.to_csv(replay_path, index=False, float_format="%.12g")
    return {
        "status": "PASS_FOR_INTERVAL_METRICS_ONLY",
        "scenario_rows": int(len(scenario_rows)),
        "scale_adjustment_rows": int(len(scale_rows)),
        "interval_comparisons": int(len(replay)),
        "matches_within_tolerance": int(
            replay["absolute_error"].le(replay_tolerance).sum()
        ),
        "absolute_tolerance_for_csv_rounding": replay_tolerance,
        "max_absolute_error": float(replay["absolute_error"].max()),
        "replayed_metrics": [
            "cell/hourly/borough/daily q10-q90 coverage and width, raw and clipped"
        ],
        "not_replayed": [
            "energy score",
            "CRPS",
            "correlation/dependence summaries",
            "complete scenario-generation pipeline",
        ],
        "audit_code_sha256": sha256(Path(__file__).resolve()),
        "replay_csv_sha256": sha256(replay_path),
    }


def _schedule_matrix(
    frame: pd.DataFrame, origin: pd.Timestamp, policy: str
) -> np.ndarray:
    selected = frame.loc[
        frame["origin"].eq(origin) & frame["policy"].eq(policy)
    ]
    if selected.duplicated(["hour", "zone_id"]).any():
        raise ValueError(f"duplicate saved schedule rows: {origin.date()} {policy}")
    matrix = np.zeros((24, len(ZONE_IDS)), dtype=bool)
    if not selected.empty:
        hour_index = selected["hour"].to_numpy(dtype=int)
        zone_index = selected["zone_id"].to_numpy(dtype=int) - 1
        if (
            not np.isin(hour_index, HOURS).all()
            or not np.isin(zone_index, np.arange(len(ZONE_IDS))).all()
        ):
            raise ValueError("schedule contains an out-of-universe hour or zone")
        matrix[hour_index, zone_index] = True
    return matrix


def _churn(schedule: np.ndarray) -> int:
    return int(np.logical_and(schedule[1:], ~schedule[:-1]).sum())


def audit_partial_smoke(run_dir: Path) -> dict:
    config = json.loads((run_dir / "run_config.json").read_text())
    inputs = config["provenance"]
    for item in ("jan_may_panel", "june_panel", "zone_lookup", "protocol"):
        path = Path(inputs[item]["path"])
        if sha256(path) != inputs[item]["sha256"]:
            raise ValueError(f"input hash changed after development run: {item}")

    forecast_path = run_dir / "forecasts_no_labels.parquet"
    forecast = pd.read_parquet(forecast_path)
    forecast["origin"] = pd.to_datetime(forecast["origin"])
    forecast["local_timestamp"] = pd.to_datetime(forecast["local_timestamp"])
    for origin, group in forecast.groupby("origin"):
        expected = [
            (origin - pd.Timedelta(days=lag)).date().isoformat()
            for lag in (14, 21, 28, 35)
        ]
        if json.loads(group["feature_source_dates"].iloc[0]) != expected:
            raise ValueError(f"partial-run forecast source dates invalid: {origin.date()}")

    panel_paths = [
        Path(inputs["jan_may_panel"]["path"]),
        Path(inputs["june_panel"]["path"]),
    ]
    forecast_replay, panel = replay_forecasts_from_inputs(forecast, panel_paths)
    if (
        len(forecast_replay) != len(forecast)
        or not forecast_replay["source_count"].eq(4).all()
        or forecast_replay["absolute_error"].max() > 1e-12
    ):
        raise ValueError("partial-run independent F2-R8 replay did not match")
    label_cubes, residual_cubes = build_r8_residuals(panel, forecast)
    origin = pd.Timestamp(config["config"]["smoke_origin"])
    if origin not in label_cubes or origin not in residual_cubes:
        raise ValueError("partial-run smoke target or residual history is incomplete")

    smoke_path = run_dir / "policy_smoke_schedules.parquet"
    smoke = pd.read_parquet(smoke_path)
    smoke["origin"] = pd.to_datetime(smoke["origin"])
    solver = pd.read_csv(run_dir / "policy_smoke_solver.csv", parse_dates=["origin"])
    if smoke["origin"].nunique() != 1 or not smoke["origin"].eq(origin).all():
        raise ValueError("partial-run smoke schedules do not match frozen origin")
    expected_policies = {
        "greedy_cap2",
        "lookahead3",
        "nominal_milp",
        "mean_scenario_raw28",
        "coverage_cvar_raw28",
        "mean_scenario_scale21",
        "coverage_cvar_scale21",
        "hourly_top10_unconstrained",
    }
    if set(smoke["policy"]) != expected_policies:
        raise ValueError("partial-run smoke policy set differs from protocol")
    if (
        not solver["status"].eq(0).all()
        or (
            solver.loc[solver["solver_stages"] > 0, "mip_gap"] > 1e-8
        ).any()
    ):
        raise ValueError("partial-run smoke solver status/gap failed")

    actual = label_cubes[origin]
    forecast_day = (
        forecast.loc[forecast["origin"].eq(origin)]
        .pivot(index="hour", columns="zone_id", values="F2_R8")
        .reindex(index=HOURS, columns=ZONE_IDS)
        .to_numpy(dtype=float)
    )
    initial = np.zeros(263, dtype=bool)
    initial[np.argsort(-forecast_day[0], kind="stable")[:K]] = True
    schedules = {}
    for policy in expected_policies:
        schedule = _schedule_matrix(smoke, origin, policy)
        if not np.all(schedule.sum(axis=1) == K) or not np.array_equal(
            schedule[0], initial
        ):
            raise ValueError(f"partial-run smoke schedule invalid: {policy}")
        schedules[policy] = schedule
    budget = _churn(schedules["greedy_cap2"])
    for policy, schedule in schedules.items():
        additions = np.logical_and(schedule[1:], ~schedule[:-1])
        if policy != "hourly_top10_unconstrained" and (
            np.any(additions.sum(axis=1) > CAP) or additions.sum() > budget
        ):
            raise ValueError(f"partial-run smoke schedule violates budget: {policy}")

    eligible = sorted(
        day
        for day in residual_cubes
        if day + pd.Timedelta(days=R8_DAYS) <= origin
    )
    history = np.stack([residual_cubes[day] for day in eligible[-28:]])
    scenario_sets, scale_ratio = replay_scenario_sets(
        forecast_day, history, 20261129, int(config["config"]["smoke_scenarios"])
    )
    total = float(actual.sum())
    if total <= 0:
        raise ValueError("partial-run smoke actual total is zero")
    metrics = []
    for policy, schedule in schedules.items():
        raw_coverage = (
            scenario_sets["raw28"] * schedule[None, :, :]
        ).sum(axis=(1, 2)) / scenario_sets["raw28"].sum(axis=(1, 2))
        scale_coverage = (
            scenario_sets["scale21"] * schedule[None, :, :]
        ).sum(axis=(1, 2)) / scenario_sets["scale21"].sum(axis=(1, 2))
        metrics.append(
            {
                "origin": origin,
                "policy": policy,
                "actual_coverage": float((actual * schedule).sum() / total),
                "actual_total": total,
                "covered_pickups": float((actual * schedule).sum()),
                "churn_additions": _churn(schedule),
                "constrained_regret": None,
                "raw28_scenario_mean_coverage": float(raw_coverage.mean()),
                "raw28_scenario_lower_tail_coverage": lower_tail_mean(raw_coverage),
                "scale21_scenario_mean_coverage": float(scale_coverage.mean()),
                "scale21_scenario_lower_tail_coverage": lower_tail_mean(scale_coverage),
                "scale_ratio": scale_ratio,
            }
        )
    metrics_path = run_dir / "smoke_policy_metrics.csv"
    pd.DataFrame(metrics).to_csv(metrics_path, index=False, float_format="%.12g")
    failure = json.loads((run_dir / "policy_expansion_failure.json").read_text())
    files = sorted(
        path
        for path in run_dir.iterdir()
        if path.is_file() and path.name not in {"manifest.json"}
    )
    audit = {
        "status": "PASS_FOR_FORECAST_AND_ENGINEERING_SMOKE",
        "forecast_file_sha256": sha256(forecast_path),
        "forecast_row_count": int(len(forecast)),
        "forecast_origin_count": int(forecast["origin"].nunique()),
        "forecast_max_independent_absolute_error": float(
            forecast_replay["absolute_error"].max()
        ),
        "forecast_source_count_min_max": [
            int(forecast_replay["source_count"].min()),
            int(forecast_replay["source_count"].max()),
        ],
        "smoke_origin": origin.date().isoformat(),
        "smoke_schedule_count": len(expected_policies),
        "smoke_solver_stages_optimal": True,
        "smoke_schedule_constraints_replayed": True,
        "smoke_actual_and_scenario_metrics_replayed": True,
        "smoke_metric_file_sha256": sha256(metrics_path),
        "expansion_stop": failure,
        "policy_result_scope": "single engineering smoke origin, exploratory only; not a seven-origin pilot",
        "audit_code_sha256": sha256(Path(__file__).resolve()),
    }
    audit_path = run_dir / "independent_audit.json"
    audit_path.write_text(json.dumps(audit, indent=2, allow_nan=False) + "\n")
    output_hashes = {path.name: sha256(path) for path in files}
    output_hashes["smoke_policy_metrics.csv"] = sha256(metrics_path)
    output_hashes["independent_audit.json"] = sha256(audit_path)
    manifest = {
        **config,
        "state": "partial_policy_stop_gap_gate",
        "stop_reason": failure,
        "forecast_file_sha256_before_label_scoring": sha256(forecast_path),
        "scenario_diagnostic": {
            "origin_status_counts": {
                "SCORED": int(
                    pd.read_csv(run_dir / "scenario_history_by_origin.csv")["status"]
                    .eq("SCORED")
                    .sum()
                )
            },
            "origin_method_seed_rows": int(
                len(pd.read_csv(run_dir / "scenario_quality_by_origin_method_seed.csv"))
            ),
            "scenario_count": 100,
            "method_count": 3,
            "seed_roots": [20261129, 20261209, 20261219],
            "no_temporal_bootstrap": True,
        },
        "policy_smoke": {
            "status": "PASS",
            "elapsed_seconds": json.loads(
                (run_dir / "policy_smoke.json").read_text()
            )["elapsed_seconds"],
            "evaluated_origin_count": 1,
            "actual_metrics_are_smoke_only": True,
            "constrained_regret": "NA; no hindsight oracle run for smoke",
        },
        "policy_expansion": {
            "status": "STOPPED",
            "completed_origin_count": 0,
            "failure_origin": failure["origin"],
            "failure_type": failure["failure_type"],
            "solver_message": failure["message"],
        },
        "independent_audit": audit,
        "output_sha256": output_hashes,
    }
    (run_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2, allow_nan=False) + "\n"
    )
    return audit


def audit_partial_scenario_intervals(run_dir: Path) -> dict:
    manifest_path = run_dir / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    if "scenario_interval_replay" in manifest:
        raise FileExistsError("scenario interval replay is already recorded")
    config = json.loads((run_dir / "run_config.json").read_text())
    inputs = config["provenance"]
    for item in ("jan_may_panel", "june_panel", "zone_lookup", "protocol"):
        path = Path(inputs[item]["path"])
        if sha256(path) != inputs[item]["sha256"]:
            raise ValueError(f"input hash changed after development run: {item}")
    forecast = pd.read_parquet(run_dir / "forecasts_no_labels.parquet")
    forecast["origin"] = pd.to_datetime(forecast["origin"])
    panel_paths = [
        Path(inputs["jan_may_panel"]["path"]),
        Path(inputs["june_panel"]["path"]),
    ]
    replay, panel = replay_forecasts_from_inputs(forecast, panel_paths)
    if (
        not replay["source_count"].eq(4).all()
        or replay["absolute_error"].max() > 1e-12
    ):
        raise ValueError("partial-run forecast replay failed before scenario audit")
    label_cubes, residual_cubes = build_r8_residuals(panel, forecast)
    scenario_audit = replay_scenario_intervals(
        run_dir,
        forecast,
        label_cubes,
        residual_cubes,
        Path(inputs["zone_lookup"]["path"]),
    )
    manifest["scenario_interval_replay"] = scenario_audit
    manifest["output_sha256"]["independent_scenario_interval_replay.csv"] = (
        scenario_audit["replay_csv_sha256"]
    )
    manifest_path.write_text(json.dumps(manifest, indent=2, allow_nan=False) + "\n")
    return scenario_audit


def run_audit(args) -> dict:
    run_dir = args.run.resolve()
    manifest_path = run_dir / "manifest.json"
    if not manifest_path.exists():
        if (run_dir / "policy_expansion_failure.json").exists():
            return audit_partial_smoke(run_dir)
        raise FileNotFoundError(f"development manifest does not exist: {manifest_path}")
    manifest = json.loads(manifest_path.read_text())
    if manifest.get("state") == "partial_policy_stop_gap_gate":
        if "scenario_interval_replay" not in manifest:
            return audit_partial_scenario_intervals(run_dir)
        return manifest["scenario_interval_replay"]
    config = json.loads((run_dir / "run_config.json").read_text())
    inputs = config["provenance"]
    for item in ("jan_may_panel", "june_panel", "zone_lookup", "protocol"):
        path = Path(inputs[item]["path"])
        if sha256(path) != inputs[item]["sha256"]:
            raise ValueError(f"input hash changed after development run: {item}")

    forecast_path = run_dir / "forecasts_no_labels.parquet"
    forecast = pd.read_parquet(forecast_path)
    if sha256(forecast_path) != manifest["forecast_file_sha256_before_label_scoring"]:
        raise ValueError("no-label forecast artifact hash changed")
    forecast["origin"] = pd.to_datetime(forecast["origin"])
    forecast["local_timestamp"] = pd.to_datetime(forecast["local_timestamp"])
    if forecast.duplicated(["origin", "hour", "zone_id"]).any():
        raise ValueError("duplicate F2-R8 forecast keys")
    if (forecast["feature_max_timestamp"] >= forecast["origin"]).any():
        raise ValueError("forecast has a feature timestamp at/after origin")
    for origin, group in forecast.groupby("origin"):
        source_days = json.loads(group["feature_source_dates"].iloc[0])
        expected = [
            (origin - pd.Timedelta(days=lag)).date().isoformat()
            for lag in (14, 21, 28, 35)
        ]
        if source_days != expected or any(
            pd.Timestamp(day) + pd.Timedelta(days=R8_DAYS) > origin
            for day in source_days
        ):
            raise ValueError(f"forecast has invalid R8 source dates: {origin.date()}")

    panel_paths = [
        Path(inputs["jan_may_panel"]["path"]),
        Path(inputs["june_panel"]["path"]),
    ]
    recomputed, panel = replay_forecasts_from_inputs(forecast, panel_paths)
    if len(recomputed) != len(forecast):
        raise ValueError("independent forecast replay row count differs")
    if (
        not recomputed["source_count"].eq(4).all()
        or recomputed["absolute_error"].max() > 1e-12
    ):
        raise ValueError("independent source-key replay found invalid forecast values")

    label_cubes, residual_cubes = build_r8_residuals(panel, forecast)
    schedules_path = run_dir / "policy_schedules.parquet"
    schedules = pd.read_parquet(schedules_path)
    schedules["origin"] = pd.to_datetime(schedules["origin"])
    if sha256(schedules_path) != manifest["policy_pilot"]["schedule_sha256_before_label_scoring"]:
        raise ValueError("saved policy schedule hash changed after optimization")
    policy_metrics = pd.read_csv(run_dir / "policy_metrics.csv", parse_dates=["origin"])
    solver = pd.read_csv(run_dir / "policy_solver_diagnostics.csv", parse_dates=["origin"])
    oracle_solver = pd.read_csv(
        run_dir / "hindsight_oracle_solver.csv", parse_dates=["origin"]
    )
    oracle_path = run_dir / "hindsight_oracle_schedules.parquet"
    oracle_schedules = pd.read_parquet(oracle_path)
    oracle_schedules["origin"] = pd.to_datetime(oracle_schedules["origin"])

    if policy_metrics["origin"].nunique() != len(POLICY_ORIGINS):
        raise ValueError("policy metrics do not cover the seven frozen origins")
    if len(policy_metrics) != len(POLICY_ORIGINS) * 8:
        raise ValueError("policy metrics do not cover the eight expected policies")
    if not CONSTRAINED_POLICIES.issubset(set(policy_metrics["policy"])):
        raise ValueError("one or more constrained policies are missing")

    audit_rows = []
    scenario_tolerance = 1e-10
    for origin_index, origin in enumerate(POLICY_ORIGINS):
        if origin not in label_cubes or origin not in residual_cubes:
            raise ValueError(f"policy origin lacks a complete panel: {origin.date()}")
        actual = label_cubes[origin]
        forecast_day = (
            forecast.loc[forecast["origin"].eq(origin)]
            .pivot(index="hour", columns="zone_id", values="F2_R8")
            .reindex(index=HOURS, columns=ZONE_IDS)
            .to_numpy(dtype=float)
        )
        if forecast_day.shape != (24, 263) or not np.isfinite(forecast_day).all():
            raise ValueError(f"forecast incomplete at policy origin {origin.date()}")
        greedy_schedule = _schedule_matrix(schedules, origin, "greedy_cap2")
        initial = np.zeros(263, dtype=bool)
        initial[np.argsort(-forecast_day[0], kind="stable")[:K]] = True
        if not np.array_equal(greedy_schedule[0], initial):
            raise ValueError(f"greedy initialization mismatch at {origin.date()}")
        budget = _churn(greedy_schedule)
        eligible_days = sorted(
            day
            for day in residual_cubes
            if day + pd.Timedelta(days=R8_DAYS) <= origin
        )
        if len(eligible_days) < 28:
            raise ValueError(f"independent audit found cold start at {origin.date()}")
        history_days = eligible_days[-28:]
        history = np.stack([residual_cubes[day] for day in history_days])
        seed = 20261129 + origin_index
        scenario_sets, scale_ratio = replay_scenario_sets(
            forecast_day, history, seed, 20
        )
        actual_total = float(actual.sum())
        if actual_total <= 0:
            raise ValueError(f"zero actual total at {origin.date()}")
        oracle = _schedule_matrix(
            oracle_schedules, origin, "hindsight_constrained_oracle"
        )
        if not np.array_equal(oracle[0], initial):
            raise ValueError(f"hindsight oracle initialization mismatch at {origin.date()}")
        if not np.all(oracle.sum(axis=1) == K):
            raise ValueError(f"hindsight oracle violates K at {origin.date()}")
        oracle_additions = np.logical_and(oracle[1:], ~oracle[:-1])
        if np.any(oracle_additions.sum(axis=1) > CAP) or oracle_additions.sum() > budget:
            raise ValueError(f"hindsight oracle violates cap/budget at {origin.date()}")
        oracle_coverage = float((actual * oracle).sum() / actual_total)

        for policy in sorted(set(policy_metrics["policy"])):
            schedule = _schedule_matrix(schedules, origin, policy)
            if not np.all(schedule.sum(axis=1) == K):
                raise ValueError(f"{policy} violates K at {origin.date()}")
            if not np.array_equal(schedule[0], initial):
                raise ValueError(f"{policy} violates initialization at {origin.date()}")
            additions = np.logical_and(schedule[1:], ~schedule[:-1])
            if policy != "hourly_top10_unconstrained":
                if np.any(additions.sum(axis=1) > CAP) or additions.sum() > budget:
                    raise ValueError(f"{policy} violates cap/budget at {origin.date()}")
            coverage = float((actual * schedule).sum() / actual_total)
            raw_coverage = (
                scenario_sets["raw28"] * schedule[None, :, :]
            ).sum(axis=(1, 2)) / scenario_sets["raw28"].sum(axis=(1, 2))
            scale_coverage = (
                scenario_sets["scale21"] * schedule[None, :, :]
            ).sum(axis=(1, 2)) / scenario_sets["scale21"].sum(axis=(1, 2))
            stored = policy_metrics.loc[
                policy_metrics["origin"].eq(origin)
                & policy_metrics["policy"].eq(policy)
            ]
            if len(stored) != 1:
                raise ValueError(f"expected exactly one policy metric row: {origin} {policy}")
            record = stored.iloc[0]
            expected_values = {
                "actual_coverage": coverage,
                "churn_additions": _churn(schedule),
                "raw28_scenario_mean_coverage": float(raw_coverage.mean()),
                "raw28_scenario_lower_tail_coverage": lower_tail_mean(raw_coverage),
                "scale21_scenario_mean_coverage": float(scale_coverage.mean()),
                "scale21_scenario_lower_tail_coverage": lower_tail_mean(scale_coverage),
                "scale_ratio": scale_ratio,
            }
            if policy != "hourly_top10_unconstrained":
                expected_values["constrained_regret"] = oracle_coverage - coverage
            for column, expected_value in expected_values.items():
                observed = record[column]
                if not np.isfinite(observed) or abs(float(observed) - expected_value) > scenario_tolerance:
                    raise ValueError(
                        f"independent replay mismatch for {origin.date()} {policy} "
                        f"{column}: {observed} != {expected_value}"
                    )
            audit_rows.append(
                {
                    "origin": origin,
                    "policy": policy,
                    **expected_values,
                    "hindsight_oracle_coverage": oracle_coverage,
                }
            )

        origin_solver = solver.loc[solver["origin"].eq(origin)]
        if len(origin_solver) != 7:
            raise ValueError(f"solver log incomplete at {origin.date()}")
        constrained_solver = origin_solver.loc[
            origin_solver["policy"].isin(CONSTRAINED_POLICIES)
        ]
        if len(constrained_solver) != len(CONSTRAINED_POLICIES):
            raise ValueError(f"constrained solver records incomplete at {origin.date()}")
        if (
            not constrained_solver["status"].eq(0).all()
            or constrained_solver["mip_gap"].isna().any()
            or (constrained_solver["mip_gap"] > 1e-8).any()
        ):
            raise ValueError(f"constrained solver stage failed audit at {origin.date()}")
        oracle_log = oracle_solver.loc[oracle_solver["origin"].eq(origin)]
        if (
            len(oracle_log) != 1
            or not oracle_log["status"].eq(0).all()
            or oracle_log["mip_gap"].isna().any()
            or (oracle_log["mip_gap"] > 1e-8).any()
        ):
            raise ValueError(f"hindsight oracle solver record failed at {origin.date()}")

    audit_frame = pd.DataFrame(audit_rows)
    audit_metrics_path = run_dir / "independent_policy_replay.csv"
    audit_frame.to_csv(audit_metrics_path, index=False, float_format="%.12g")
    audit = {
        "status": "PASS",
        "forecast_rows_replayed_independently": int(len(recomputed)),
        "forecast_max_absolute_error": float(recomputed["absolute_error"].max()),
        "forecast_source_count_min_max": [
            int(recomputed["source_count"].min()),
            int(recomputed["source_count"].max()),
        ],
        "policy_origins": len(POLICY_ORIGINS),
        "policy_rows_replayed": int(len(audit_frame)),
        "schedule_constraints_replayed": True,
        "actual_and_scenario_metrics_replayed": True,
        "solver_status_and_gap_checked": True,
        "audit_code_sha256": sha256(Path(__file__).resolve()),
        "replay_csv_sha256": sha256(audit_metrics_path),
        "may_june_scope": "development/exploratory; not holdout or feed receipt validation",
    }
    audit_path = run_dir / "independent_audit.json"
    audit_path.write_text(json.dumps(audit, indent=2, allow_nan=False) + "\n")
    manifest["independent_audit"] = audit
    manifest["output_sha256"]["independent_policy_replay.csv"] = sha256(
        audit_metrics_path
    )
    manifest["output_sha256"]["independent_audit.json"] = sha256(audit_path)
    manifest_path.write_text(json.dumps(manifest, indent=2, allow_nan=False) + "\n")
    return audit


def parse_args():
    root = Path(__file__).resolve().parents[4]
    data = root / "data/benchmarks/alternative_pickup_hotspots"
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, default=data / "v3/r8_development_20261129_01")
    return parser.parse_args()


if __name__ == "__main__":
    print(json.dumps(run_audit(parse_args()), indent=2))
