"""Development-only comparison of R8 scenarios at the forecast Top-K boundary."""

import argparse
import json
import platform
from pathlib import Path
from shutil import copyfile

import numpy as np
import pandas as pd

import r8_development as r8
import scenario_quality_audit as scenario


ROOT = Path(__file__).resolve().parents[4]
V3 = ROOT / "data/benchmarks/alternative_pickup_hotspots/v3"
SOURCE = V3 / "r8_development_20261129_01"
PROTOCOL = (
    ROOT / "chapters/05_conclusion_future_work/alternative_paper/v3/SCENARIO_GATE_DECISION.md"
)
INPUTS = (
    "forecasts_no_labels.parquet",
    "scored_residuals.parquet",
    "scenario_history_by_origin.csv",
    "scenario_quality_by_origin_method_seed.csv",
)
COUNT = 100
SHAPE = (r8.HOUR_COUNT, len(r8.ZONE_IDS))
KEYS = pd.MultiIndex.from_product(
    [range(r8.HOUR_COUNT), r8.ZONE_IDS], names=["hour", "zone_id"]
)


def load_cubes(path, fields):
    frame = pd.read_parquet(path, columns=["origin", *KEYS.names, *fields])
    frame["origin"] = pd.to_datetime(frame["origin"])
    if not frame["origin"].eq(frame["origin"].dt.normalize()).all():
        raise ValueError("origin must be a local calendar date")
    result = {}
    for origin, rows in frame.groupby("origin", sort=True):
        indexed = rows.set_index(KEYS.names).sort_index()
        if not indexed.index.equals(KEYS):
            raise ValueError(f"incomplete, duplicate or invalid hour-zone keys at {origin}")
        columns = tuple(indexed[field].to_numpy(dtype=float).reshape(SHAPE) for field in fields)
        if not all(np.isfinite(values).all() for values in columns):
            raise ValueError(f"non-finite input at {origin}")
        result[origin] = columns
    return result


def score(samples, actual, inside, outside):
    hours = np.arange(SHAPE[0])[:, None, None]
    differences = (
        samples[:, hours, inside[:, :, None]]
        - samples[:, hours, outside[:, None, :]]
    )
    realized = actual[hours, inside[:, :, None]] - actual[hours, outside[:, None, :]]
    pair_interval = scenario.interval_metrics(differences, realized)
    day_interval = scenario.interval_metrics(samples.sum(axis=(1, 2)), actual.sum())
    pair_lower, pair_upper = np.quantile(differences, [0.10, 0.90], axis=0)
    pair_width = pair_upper - pair_lower
    pair_interval_score = float(
        np.mean(pair_width)
        + 10.0 * np.mean(np.maximum(pair_lower - realized, 0))
        + 10.0 * np.mean(np.maximum(realized - pair_upper, 0))
    )
    return {
        "boundary_crps": r8._crps_ensemble(differences, realized),
        "boundary_coverage": pair_interval["coverage"],
        "boundary_width": pair_interval["width"],
        "boundary_interval_score": pair_interval_score,
        "boundary_brier": float(np.mean(((differences < 0).mean(axis=0) - (realized < 0)) ** 2)),
        "daily_coverage": day_interval["coverage"],
        "daily_width": day_interval["width"],
    }


def evaluate(output):
    origins = pd.read_csv(SOURCE / INPUTS[2], parse_dates=["origin", "history_start", "history_end"])
    expected = pd.date_range("2026-05-01", "2026-06-30", freq="D")
    if not pd.DatetimeIndex(origins["origin"]).equals(expected):
        raise ValueError("development origin list does not match the locked calendar")
    forecasts = load_cubes(SOURCE / INPUTS[0], ["F2_R8"])
    labeled = load_cubes(SOURCE / INPUTS[1], ["F2_R8", "snapshot_count", "residual"])
    for day, (fit, actual, residual) in labeled.items():
        if (
            not np.array_equal(fit, forecasts[day][0])
            or not np.array_equal(actual - fit, residual)
            or (actual < 0).any()
            or (fit < 0).any()
        ):
            raise ValueError(f"inconsistent forecast, label or residual at {day}")
    residuals = {day: values[2] for day, values in labeled.items()}
    previous = pd.read_csv(SOURCE / INPUTS[3], parse_dates=["origin"]).set_index(
        ["origin", "method", "seed_root"], verify_integrity=True
    )
    records = []
    replay_count = 0
    for index, row in enumerate(origins.itertuples(index=False)):
        origin = row.origin
        selection = r8.available_history(origin, residuals)
        status = "COLD_START" if selection is None else (
            "SCORED" if origin in labeled else "NA_TARGET_LABEL"
        )
        if row.status != status:
            raise ValueError(f"history eligibility changed for {origin}")
        if status != "SCORED":
            continue
        days, history = selection
        if (len(days), days[0], days[-1]) != (row.history_days, row.history_start, row.history_end):
            raise ValueError(f"history window differs from the archived run at {origin}")
        forecast = forecasts[origin][0]
        actual = labeled[origin][1]
        ranks = np.argsort(-forecast, axis=1, kind="stable")
        inside, outside = ranks[:, 7:10], ranks[:, 10:13]
        history_frame = pd.DataFrame(history.reshape(r8.WINDOW, -1), index=days, columns=KEYS)
        prediction = pd.Series(forecast.ravel(), index=KEYS)
        for seed_root in scenario.SEED_ROOTS:
            seed = seed_root + index
            for method in (*scenario.METHODS, "scale21"):
                if method == "scale21":
                    sets, _ = r8._policy_scenario_sets(forecast, history, COUNT, seed)
                    samples = sets[method]
                else:
                    _, samples, _ = scenario.generate_scenarios(
                        history_frame, prediction, COUNT, seed, method
                    )
                values = score(samples, actual, inside, outside)
                if not np.isfinite(list(values.values())).all():
                    raise ValueError(f"non-finite scenario metrics at {origin}: {method}")
                if method != "scale21":
                    archived = previous.loc[(origin, method, seed_root)]
                    if archived["seed"] != seed or not np.allclose(
                        [values["daily_coverage"], values["daily_width"]],
                        archived[["clipped_daily_coverage", "clipped_daily_interval_width"]].to_numpy(float),
                        atol=1e-9, rtol=1e-11,
                    ):
                        raise ValueError(f"archived daily metrics differ at {origin}: {method}, {seed}")
                    replay_count += 2
                records.append(
                    {"origin": origin, "method": method, "seed_root": seed_root, **values}
                )

    scores = pd.DataFrame(records)
    by_origin = scores.groupby(["origin", "method"]).mean(numeric_only=True).drop(columns="seed_root")
    wide = by_origin["boundary_crps"].unstack("method")
    delta = (wide["joint_day"] - wide["independent_cell"]).rename("delta_crps")
    if delta.isna().any() or len(delta) != (origins["status"] == "SCORED").sum():
        raise ValueError("paired scores do not cover all scored origins")
    equal = np.isclose(delta, 0, rtol=0, atol=1e-12)
    origins.to_csv(output / "origin_eligibility.csv", index=False)
    scores.to_csv(output / "scores_by_origin_seed.csv", index=False)
    by_origin.to_csv(output / "scores_by_origin.csv")
    delta.to_csv(output / "paired_boundary_crps.csv")
    summary = by_origin.groupby("method").mean()
    summary.to_csv(output / "summary.csv")
    return {
        "scored_origins": len(delta),
        "origin_status_counts": origins["status"].value_counts().to_dict(),
        "origin_method_seed_rows": len(scores),
        "archived_daily_metric_comparisons_matched": replay_count,
        "mean_joint_minus_independent_crps": float(delta.mean()),
        "joint_better_days": int(((delta < 0) & ~equal).sum()),
        "same_days": int(equal.sum()),
        "joint_worse_days": int(((delta > 0) & ~equal).sum()),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", required=True)
    args = parser.parse_args()
    if not args.run_id.startswith("r8_boundary_") or not args.run_id.replace("_", "").isalnum():
        parser.error("use an unused r8_boundary_* run ID")
    output = V3 / args.run_id
    parent = json.loads((SOURCE / "manifest.json").read_text())
    inputs = {name: r8.sha256(SOURCE / name) for name in INPUTS}
    if any(parent["output_sha256"].get(name) != digest for name, digest in inputs.items()):
        raise ValueError("development input hash does not match the archived run")
    output.mkdir()
    protocol_snapshot = output / "protocol_snapshot.md"
    copyfile(PROTOCOL, protocol_snapshot)
    manifest = {
        "scope": "viewed May/June 2026 development only; simulated R8",
        "source_run": SOURCE.name,
        "source_manifest_sha256": r8.sha256(SOURCE / "manifest.json"),
        "input_sha256": inputs,
        "protocol_sha256": r8.sha256(protocol_snapshot),
        "code_sha256": {
            Path(path).name: r8.sha256(Path(path))
            for path in (__file__, r8.__file__, scenario.__file__)
        },
        "environment": {
            "python": platform.python_version(), "numpy": np.__version__, "pandas": pd.__version__
        },
        "state": "locked_before_scoring",
    }
    r8.write_json(output / "manifest.json", manifest)
    summary = evaluate(output)
    manifest.update(
        state="completed_development_diagnostic",
        summary=summary,
        output_sha256={
            path.name: r8.sha256(path)
            for path in sorted(output.glob("*.csv"))
        },
    )
    r8.write_json(output / "manifest.json", manifest)
    print(json.dumps(summary, indent=2))
    print(output)


if __name__ == "__main__":
    main()
