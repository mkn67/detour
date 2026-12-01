"""Full May/June development policy comparison for C3b."""

import argparse
import hashlib
import json
import platform
import time
from pathlib import Path

import numpy as np
import pandas as pd

import r8_development as r8
from decision_certified import optimize
from uas_q import uas_greedy


ROOT = Path(__file__).resolve().parents[4]
V3 = ROOT / "data/benchmarks/alternative_pickup_hotspots/v3"
R8 = V3 / "r8_development_20261129_01"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_cube(field):
    frame = pd.read_parquet(
        R8 / "scored_residuals.parquet",
        columns=["origin", "hour", "zone_id", field],
    )
    frame["origin"] = pd.to_datetime(frame["origin"])
    result = {}
    for origin, group in frame.groupby("origin", sort=True):
        pivot = group.pivot(index="hour", columns="zone_id", values=field)
        pivot = pivot.reindex(index=range(24), columns=r8.ZONE_IDS)
        if pivot.isna().any().any():
            continue
        result[pd.Timestamp(origin)] = pivot.to_numpy(dtype=float)
    return result


def certified_schedule(weights, initial, budget):
    started = time.perf_counter()
    result, schedule = optimize(
        weights,
        r8.K,
        r8.ADD_CAP,
        budget,
        initial,
        time_limit=30,
        objective_tolerance=r8.OBJECTIVE_TOLERANCE,
    )
    elapsed = time.perf_counter() - started
    secondary = getattr(result, "secondary", None)
    certified = (
        result.status == 0
        and result.x is not None
        and schedule is not None
        and secondary is not None
        and secondary.status == 0
        and getattr(result, "mip_gap", None) is not None
        and result.mip_gap <= r8.GAP_TOLERANCE
        and getattr(secondary, "mip_gap", None) is not None
        and secondary.mip_gap <= r8.GAP_TOLERANCE
    )
    diagnostics = {
        "status": int(result.status),
        "primary_gap": getattr(result, "mip_gap", None),
        "secondary_gap": getattr(secondary, "mip_gap", None) if secondary is not None else None,
        "certified": bool(certified),
        "seconds": elapsed,
    }
    return schedule, diagnostics


def switching_metrics(schedule, actual):
    selected_actual = actual[slice(None), :] * schedule
    hourly = selected_actual.sum(axis=1)
    coverage = float(selected_actual.sum() / actual.sum())
    additions = np.logical_and(schedule[1:], ~schedule[:-1])
    hourly_gain = []
    negative_hours = 0
    negative_magnitude = 0.0
    for hour in range(1, 24):
        gain = float(
            actual[hour][schedule[hour]]
            .sum() - actual[hour][schedule[hour - 1]]
            .sum()
        )
        hourly_gain.append(gain)
        if gain < 0:
            negative_hours += 1
            negative_magnitude += gain
    return {
        "coverage": coverage,
        "churn": int(additions.sum()),
        "hourly_coverage_mean": float(hourly.mean() / actual.sum(axis=1).mean()),
        "hourly_lower_tail": float(np.quantile(hourly / actual.sum(axis=1), 0.10)),
        "negative_switch_hours": negative_hours,
        "negative_switch_magnitude": negative_magnitude,
        "negative_switch_fraction": negative_hours / 23,
    }


def evaluate(output):
    forecasts = load_cube("F2_R8")
    residuals = load_cube("residual")
    actuals = load_cube("snapshot_count")
    policy_rows = []
    solver_rows = []

    origins = sorted(set(forecasts) & set(residuals) & set(actuals))
    origins = [
        origin for origin in origins
        if origin >= pd.Timestamp("2026-05-01")
        and origin <= pd.Timestamp("2026-06-30")
    ]
    for origin in origins:
        selection = r8.available_history(origin, residuals)
        if selection is None:
            continue
        _, history = selection
        forecast = forecasts[origin]
        actual = actuals[origin]
        initial = np.zeros(len(r8.ZONE_IDS), dtype=bool)
        initial[np.argsort(-forecast[0], kind="stable")[:r8.K]] = True

        greedy_schedule = r8.greedy(
            forecast, r8.K, r8.ADD_CAP, initial=initial
        )
        budget = r8.churn(greedy_schedule)
        lookahead_schedule = r8.greedy(
            forecast, r8.K, r8.ADD_CAP, budget=budget,
            initial=initial, lookahead=3,
        )

        policies = {
            "greedy_cap2": greedy_schedule,
            "lookahead3": lookahead_schedule,
            "fixed_gain5": uas_greedy(
                forecast, history, k=r8.K, cap=r8.ADD_CAP,
                budget=budget, initial=initial,
                method="fixed", threshold=5.0,
            ),
            "fixed_gain10": uas_greedy(
                forecast, history, k=r8.K, cap=r8.ADD_CAP,
                budget=budget, initial=initial,
                method="fixed", threshold=10.0,
            ),
            "uas_sd": uas_greedy(
                forecast, history, k=r8.K, cap=r8.ADD_CAP,
                budget=budget, initial=initial,
                method="sd", threshold=1.0,
            ),
            "uas_q20": uas_greedy(
                forecast, history, alpha=0.20, k=r8.K,
                cap=r8.ADD_CAP, budget=budget, initial=initial,
                method="q",
            ),
        }

        mean_residual = history.mean(axis=0)
        mean_weights = np.maximum(forecast + mean_residual, 0)
        mean_schedule, mean_diag = certified_schedule(mean_weights, initial, budget)
        if mean_schedule is not None:
            policies["mean_scenario"] = mean_schedule
        solver_rows.append({
            "origin": origin, "policy": "mean_scenario", **mean_diag,
        })

        nominal_schedule, nominal_diag = certified_schedule(forecast, initial, budget)
        if nominal_schedule is not None:
            policies["nominal_milp"] = nominal_schedule
        solver_rows.append({
            "origin": origin, "policy": "nominal_milp", **nominal_diag,
        })

        oracle_schedule, oracle_diag = certified_schedule(actual, initial, budget)
        oracle_coverage = None
        if oracle_schedule is not None:
            oracle_coverage = float(actual[oracle_schedule].sum() / actual.sum())
        solver_rows.append({
            "origin": origin, "policy": "constrained_oracle", **oracle_diag,
        })

        for policy, schedule in policies.items():
            metrics = switching_metrics(schedule, actual)
            regret = (
                None if oracle_coverage is None
                else 100.0 * (oracle_coverage - metrics["coverage"])
            )
            policy_rows.append({
                "origin": origin,
                "policy": policy,
                "daily_actual_pickups": float(actual.sum()),
                "daily_forecast_pickups": float(forecast.sum()),
                "daily_budget": budget,
                "oracle_coverage": oracle_coverage,
                **metrics,
                "constrained_regret_percentage_points": regret,
            })

    policy_frame = pd.DataFrame(policy_rows)
    policy_frame.to_csv(output / "full_development_metrics.csv", index=False, float_format="%.12g")
    solver_frame = pd.DataFrame(solver_rows)
    solver_frame.to_csv(output / "full_development_solver.csv", index=False, float_format="%.12g")

    summary = []
    for policy, frame in policy_frame.groupby("policy"):
        coverage = frame["coverage"]
        regret = frame["constrained_regret_percentage_points"].dropna()
        summary.append({
            "policy": policy,
            "origins": frame["origin"].nunique(),
            "coverage_mean": float(coverage.mean()),
            "coverage_p10": float(coverage.quantile(0.10)),
            "coverage_p50": float(coverage.median()),
            "coverage_p90": float(coverage.quantile(0.90)),
            "churn_mean": float(frame["churn"].mean()),
            "regret_mean": None if regret.empty else float(regret.mean()),
            "regret_p90": None if regret.empty else float(regret.quantile(0.90)),
            "negative_switch_fraction_mean": float(frame["negative_switch_fraction"].mean()),
            "negative_switch_magnitude_mean": float(frame["negative_switch_magnitude"].mean()),
            "downside_regret_p90": None if regret.empty else float(regret.quantile(0.90)),
        })
    summary_frame = pd.DataFrame(summary)
    summary_frame.to_csv(output / "full_development_summary.csv", index=False, float_format="%.12g")
    return {
        "eligible_origins": len(origins),
        "policy_rows": len(policy_frame),
        "policy_summary": summary,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", required=True)
    args = parser.parse_args()
    if not args.run_id.startswith("c3b_full_"):
        parser.error("run-id must start with c3b_full_")
    output = V3 / args.run_id
    output.mkdir(parents=False, exist_ok=False)
    started = time.perf_counter()
    summary = evaluate(output)
    summary["elapsed_seconds"] = time.monotonic() - started
    manifest = {
        "run_id": args.run_id,
        "scope": "May/June R8 development, no holdout, matched fixed constraints",
        "created_at": pd.Timestamp.now(tz="UTC").isoformat(),
        "environment": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "pandas": pd.__version__,
            "scipy": __import__("scipy").__version__,
        },
        "config": {
            "k": r8.K,
            "cap": r8.ADD_CAP,
            "uas_alpha": 0.20,
            "fixed_gains": [5.0, 10.0],
            "uas_sd_threshold": 1.0,
            "mip_time_limit_seconds": 30,
            "gap_tolerance": r8.GAP_TOLERANCE,
            "oracle_enabled": True,
        },
        "code_sha256": {
            "runner": sha(__file__),
            "uas_q": sha(Path(__file__).with_name("uas_q.py")),
            "decision_certified": sha(Path(__file__).with_name("decision_certified.py")),
        },
        "summary": summary,
    }
    manifest_path = output / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    manifest["output_sha256"] = {
        path.name: sha(path)
        for path in sorted(output.glob("*"))
        if path.name != "manifest.json"
    }
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
