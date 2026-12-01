"""Check one Stage D development dry-run against C3b's frozen implementation."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

import r8_development as r8
import stage_d_runner as stage_d
from run_c3_full_development import R8, V3, load_cube, switching_metrics

C3 = V3 / "c3b_full_20261130_01"
CAPFIX = V3 / "c3b_hourly_cap_regression_20261130_03"
DRYRUN = V3 / "stage_d_capfix_dev_20261130_01"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def compare() -> dict:
    commit = stage_d.verify_commitment(DRYRUN)
    if len(commit["origins"]) != 1 or commit["origins"][0]["origin"] != "2026-06-30":
        raise ValueError("expected the single June 30 development dry-run")
    forecasts, residuals, actuals = (load_cube(name) for name in ("F2_R8", "residual", "snapshot_count"))
    origin = pd.Timestamp("2026-06-30")
    forecast = forecasts[origin]
    actual = actuals[origin]
    history_pair = r8.available_history(origin, residuals)
    if history_pair is None:
        raise AssertionError("C3 has insufficient PIT residual history at the reference origin")
    c3_history_days, history = history_pair
    provider = stage_d.PointInTimeHistoricalProvider(R8)
    stage_d_forecast, forecast_metadata = provider.forecast(origin)
    stage_d_history, stage_d_history_days = provider.history(origin)
    stage_d_actual = provider.actual(origin)
    if not np.array_equal(stage_d_forecast, forecast):
        raise AssertionError("Stage D point-in-time forecast differs from the C3 F2-R8 reference")
    if stage_d_history_days != c3_history_days or not np.array_equal(stage_d_history, history):
        raise AssertionError("Stage D point-in-time residual history differs from the C3 reference")
    if not np.array_equal(stage_d_actual, actual):
        raise AssertionError("Stage D development target differs from the C3 reference target")
    expected, diagnostics = stage_d.build_schedules(forecast, history)
    row = commit["origins"][0]
    stored = np.load(DRYRUN / row["schedule_file"], allow_pickle=False)
    old_metrics = pd.read_csv(C3 / "full_development_metrics.csv", parse_dates=["origin"])
    corrected_metrics = pd.read_csv(CAPFIX / "full_development_metrics_corrected.csv", parse_dates=["origin"])
    solver = pd.read_csv(C3 / "full_development_solver.csv", parse_dates=["origin"])
    c3_solver = solver.loc[(solver.origin == origin) & (solver.policy == "nominal_milp")].iloc[0]
    c3_budget = int(old_metrics.loc[(old_metrics.origin == origin) & (old_metrics.policy == "greedy_cap2"), "daily_budget"].iloc[0])
    if c3_budget != int(diagnostics["daily_budget_additions"]):
        raise AssertionError("Stage D and C3 use different daily matched budgets")
    if not bool(c3_solver.certified) or float(c3_solver.primary_gap) > 1e-8 or float(c3_solver.secondary_gap) > 1e-8:
        raise AssertionError("C3 nominal reference lacks the frozen solver certificate")

    aliases = {"nominal_milp": "nominal_milp", "greedy_cap2": "greedy_cap2",
               "uas_q": "uas_q20", "fixed_gain10": "fixed_gain10"}
    comparisons = []
    initial = np.zeros(len(r8.ZONE_IDS), dtype=bool)
    initial[np.argsort(-forecast[0], kind="stable")[:r8.K]] = True
    for policy, ref_name in aliases.items():
        stored_schedule = stored[policy].astype(bool)
        regenerated = expected[policy]
        if not np.array_equal(stored_schedule, regenerated):
            raise AssertionError(f"committed Stage D {policy} schedule does not replay identically")
        feasibility = stage_d.validate_schedule(stored_schedule, initial, c3_budget, stage_d.DEFAULT_PROTOCOL)
        observed = switching_metrics(stored_schedule, actual)
        ref_frame = corrected_metrics if policy in ("uas_q", "fixed_gain10") else old_metrics
        reference = ref_frame.loc[(ref_frame.origin == origin) & (ref_frame.policy == ref_name)].iloc[0]
        for key in observed:
            if not np.isclose(float(observed[key]), float(reference[key]), rtol=0, atol=2e-9):
                raise AssertionError(f"Stage D {policy} {key} differs from C3 reference")
        predicted_objective = float((forecast * stored_schedule).sum())
        if policy == "nominal_milp":
            if not np.isfinite(predicted_objective) or not np.isclose(
                predicted_objective, diagnostics["solver"]["primary_objective"], rtol=0, atol=1e-8
            ):
                raise AssertionError("nominal forecast objective does not match the solver objective")
            if abs(predicted_objective + diagnostics["solver"]["primary_bound"]) > 1e-8:
                raise AssertionError("nominal forecast objective does not close against the dual bound")
        comparisons.append({
            "policy": policy, "C3_reference_policy": ref_name,
            "schedule_equivalent_to_replay": True, "feasibility": feasibility,
            "realized_coverage": observed["coverage"], "churn": observed["churn"],
            "negative_switch_fraction": observed["negative_switch_fraction"],
            "corrected_metrics_equivalent": True,
            "forecast_objective": predicted_objective,
            "solver_certificate": diagnostics["solver"] if policy == "nominal_milp" else None,
        })
    result = {
        "status": "PASS",
        "scope": "single Jan--June development origin; no holdout",
        "origin": origin.date().isoformat(),
        "forecast_values_identical_to_C3": True,
        "forecast_source_dates": forecast_metadata["source_dates"],
        "residual_history_days_identical_to_C3": True,
        "evaluation_target_identical_to_C3": True,
        "C3_nominal_solver_certified": bool(c3_solver.certified),
        "daily_budget": c3_budget,
        "policies": comparisons,
        "inputs_sha256": {
            "C3_metrics": sha(C3 / "full_development_metrics.csv"),
            "C3_solver": sha(C3 / "full_development_solver.csv"),
            "corrected_metrics": sha(CAPFIX / "full_development_metrics_corrected.csv"),
            "schedule_commitment": sha(DRYRUN / "schedule_commitment.json"),
            "R8_forecast": sha(R8 / "forecasts_no_labels.parquet"),
            "R8_scored_development": sha(R8 / "scored_residuals.parquet"),
        },
    }
    output_path = CAPFIX / "stage_d_c3_reference_comparison.json"
    output_path.write_text(json.dumps(result, indent=2) + "\n")
    manifest_path = CAPFIX / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    manifest["stage_d_c3_reference_comparison_sha256"] = sha(output_path)
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    return result


if __name__ == "__main__":
    print(json.dumps(compare(), indent=2))
