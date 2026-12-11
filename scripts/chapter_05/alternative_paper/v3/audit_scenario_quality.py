"""Independently replay core scenario-interval metrics for the first seed."""
import argparse
import hashlib
import json
import platform
from pathlib import Path

import numpy as np
import pandas as pd


CORE_METRICS = (
    "cell_coverage",
    "cell_mean_width",
    "daily_total_covered",
    "daily_total_interval_width",
    "hourly_total_coverage",
    "hourly_total_mean_width",
    "group_total_coverage",
    "group_total_mean_width",
)


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def generate_independently(history, forecast, seed, method):
    rng = np.random.default_rng(seed)
    window, hours, zones = history.shape
    base_days = rng.integers(window, size=100)
    if method == "joint_day":
        residual = history[base_days]
    elif method == "independent_cell":
        day_index = rng.integers(window, size=(100, hours, zones))
        residual = history[
            day_index,
            np.arange(hours)[None, :, None],
            np.arange(zones)[None, None, :],
        ]
    elif method == "zone_shift_control":
        residual = np.empty((100, hours, zones), dtype=float)
        for zone in range(zones):
            residual[:, :, zone] = history[
                (base_days + zone) % window, :, zone
            ]
    else:
        raise ValueError(f"unrecognized method: {method}")
    return np.maximum(forecast[None, :, :] + residual, 0)


def interval_summary(samples, actual):
    lower, upper = np.quantile(
        samples, (0.1, 0.9), axis=0, method="linear"
    )
    return float(np.mean((actual >= lower) & (actual <= upper))), float(
        np.mean(upper - lower)
    )


def score_independently(samples, actual, group_indices):
    cell_coverage, cell_width = interval_summary(samples, actual)
    daily = samples.sum(axis=(1, 2))
    daily_lower, daily_upper = np.quantile(
        daily, (0.1, 0.9), method="linear"
    )
    hourly_metrics = interval_summary(
        samples.sum(axis=2), actual.sum(axis=1)
    )
    group_samples = np.stack(
        [samples[:, :, indices].sum(axis=(1, 2)) for indices in group_indices],
        axis=1,
    )
    group_actual = np.array(
        [actual[:, indices].sum() for indices in group_indices]
    )
    group_metrics = interval_summary(group_samples, group_actual)
    return {
        "cell_coverage": cell_coverage,
        "cell_mean_width": cell_width,
        "daily_total_covered": bool(
            daily_lower <= actual.sum() <= daily_upper
        ),
        "daily_total_interval_width": float(daily_upper - daily_lower),
        "hourly_total_coverage": hourly_metrics[0],
        "hourly_total_mean_width": hourly_metrics[1],
        "group_total_coverage": group_metrics[0],
        "group_total_mean_width": group_metrics[1],
    }


def main():
    repo_root = Path(__file__).resolve().parents[4]
    v3_data = repo_root / "data/benchmarks/alternative_pickup_hotspots/v3"
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--run-dir",
        type=Path,
        default=v3_data / "scenario_quality_audit_20261129_02",
    )
    parser.add_argument(
        "--residuals",
        type=Path,
        default=v3_data / "characterization_20261129_01/residual_exploratory.parquet",
    )
    parser.add_argument(
        "--lookup",
        type=Path,
        default=repo_root / "data/raw/taxi+_zone_lookup.csv",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Optional directory to write replay.csv and audit.json; omit for read-only verification.",
    )
    args = parser.parse_args()
    if args.output is not None:
        args.output.mkdir(parents=True, exist_ok=False)

    run_manifest_path = args.run_dir / "manifest.json"
    manifest = json.loads(run_manifest_path.read_text())
    input_path = args.run_dir / "per_origin_method_seed.csv"
    expected_hashes = manifest["input_sha256"]
    if sha256(args.residuals) != expected_hashes["residual_panel"]:
        raise ValueError("residual input hash differs from scenario manifest")
    if sha256(args.lookup) != expected_hashes["zone_lookup"]:
        raise ValueError("lookup hash differs from scenario manifest")
    if sha256(input_path) != manifest["outputs_sha256"][input_path.name]:
        raise ValueError("per-origin output hash differs from scenario manifest")

    residuals = pd.read_parquet(args.residuals)
    lookup = pd.read_csv(args.lookup)
    zone_groups = (
        lookup.loc[lookup.LocationID.between(1, 263)]
        .set_index("LocationID")
        .Borough.sort_index()
    )
    group_names = (
        "Bronx",
        "Brooklyn",
        "EWR",
        "Manhattan",
        "Queens",
        "Staten Island",
    )
    zones = sorted(zone_groups.index.tolist())
    group_indices = [
        np.flatnonzero(zone_groups.reindex(zones).to_numpy() == group)
        for group in group_names
    ]
    history_panel = residuals.pivot(
        index="origin", columns=["hour", "zone_id"], values="residual"
    ).sort_index()
    forecast_panel = residuals.pivot(
        index="origin", columns=["hour", "zone_id"], values="F2"
    ).sort_index()
    actual_panel = residuals.pivot(
        index="origin", columns=["hour", "zone_id"], values="snapshot_count"
    ).sort_index()

    seed_root = int(manifest["config"]["seed_roots"][0])
    methods = manifest["config"]["methods"]
    recorded = pd.read_csv(input_path)
    recorded = recorded.loc[recorded.seed_root == seed_root]
    replay_rows = []
    for origin_index, origin in enumerate(history_panel.index.sort_values()):
        available = history_panel.loc[
            history_panel.index + pd.Timedelta(days=8) <= origin
        ].sort_index()
        if len(available) < 28:
            continue
        available = available.tail(28)
        history = available.to_numpy(dtype=float).reshape(28, 24, 263)
        forecast = forecast_panel.loc[origin].to_numpy(dtype=float).reshape(
            24, 263
        )
        actual = actual_panel.loc[origin].to_numpy(dtype=float).reshape(
            24, 263
        )
        for method in methods:
            seed = seed_root + origin_index
            scenarios = generate_independently(history, forecast, seed, method)
            metrics = score_independently(scenarios, actual, group_indices)
            expected = recorded.loc[
                (recorded.origin == str(origin.date()))
                & (recorded.method == method)
            ]
            if len(expected) != 1:
                raise ValueError(f"expected exactly one stored row for {origin}/{method}")
            stored = expected.iloc[0]
            failures = [
                metric
                for metric in CORE_METRICS
                if (
                    bool(stored[metric]) != metrics[metric]
                    if metric == "daily_total_covered"
                    else not np.isclose(
                        float(stored[metric]),
                        metrics[metric],
                        rtol=1e-10,
                        atol=1e-10,
                    )
                )
            ]
            replay_rows.append(
                {
                    "origin": str(origin.date()),
                    "method": method,
                    "seed_root": seed_root,
                    "seed": seed,
                    "metrics_replayed": len(CORE_METRICS),
                    "mismatch_metrics": failures,
                }
            )
    replay = pd.DataFrame(replay_rows)
    if len(replay) != 26 * len(methods):
        raise ValueError(f"unexpected replay count: {len(replay)}")
    mismatch_count = int(
        replay.mismatch_metrics.map(bool).sum()
    )
    if mismatch_count:
        raise ValueError(f"metric replay mismatches in {mismatch_count} rows")

    replay_sha = hashlib.sha256(replay.to_csv(index=False).encode("utf-8")).hexdigest()
    audit_code_sha = sha256(Path(__file__))
    if args.output is not None:
        replay_path = args.output / "replay.csv"
        replay.to_csv(replay_path, index=False)
        replay_sha = sha256(replay_path)
    audit = {
        "run_id": manifest["run_id"],
        "scope": "independent replay of core interval metrics for seed root 1",
        "seed_root": seed_root,
        "n_origin_method_rows": int(len(replay)),
        "n_core_metrics_per_row": len(CORE_METRICS),
        "n_metric_comparisons": int(len(replay) * len(CORE_METRICS)),
        "mismatch_count": mismatch_count,
        "versions": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "pandas": pd.__version__,
        },
        "inputs_sha256": {
            "scenario_manifest": sha256(run_manifest_path),
            "residual_panel": sha256(args.residuals),
            "zone_lookup": sha256(args.lookup),
            "recorded_metrics": sha256(input_path),
            "audit_code": audit_code_sha,
        },
        "replay_sha256": replay_sha,
        "result": "PASS",
    }
    if args.output is not None:
        audit_path = args.output / "audit.json"
        audit_path.write_text(json.dumps(audit, indent=2, allow_nan=False) + "\n")
    print(json.dumps(audit, indent=2))


if __name__ == "__main__":
    main()
