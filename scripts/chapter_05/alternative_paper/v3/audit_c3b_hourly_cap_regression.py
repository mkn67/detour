"""Replay C3b UAS-Q/fixed-gain schedules and repair only hourly-cap violations."""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

import r8_development as r8
from run_c3_full_development import R8, V3, load_cube, switching_metrics
from uas_q import uas_greedy

SOURCE = V3 / "c3b_full_20261130_01"


def sha(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def legacy_uas_greedy(forecast, history, alpha, k, cap, budget, initial, method, threshold):
    """Exact pre-fix UAS implementation, retained here only for regression replay."""
    forecast = np.asarray(forecast, dtype=float)
    history = np.asarray(history, dtype=float)
    selected = set(np.flatnonzero(np.asarray(initial, dtype=bool)))
    remaining = int(budget)
    schedule = np.zeros((24, forecast.shape[1]), dtype=bool)
    schedule[0, sorted(selected)] = True
    for hour in range(1, 24):
        incoming = sorted((zone for zone in range(forecast.shape[1]) if zone not in selected),
                          key=lambda zone: (-forecast[hour, zone], zone))
        outgoing = sorted(selected, key=lambda zone: (forecast[hour, zone], -zone))
        for add in incoming:
            if remaining <= 0:
                break
            for remove in outgoing:
                margin = float(forecast[hour, add] - forecast[hour, remove])
                if method == "fixed":
                    score = margin
                elif method == "sd":
                    delta = history[:, hour, add] - history[:, hour, remove]
                    sd = float(np.std(delta, ddof=1)) if len(delta) > 1 else 0.0
                    score = margin / max(sd, 1.0)
                else:
                    delta_q, _ = __import__("uas_q").pooled_delta_quantile(
                        history, hour, add, remove, alpha,
                        forecast=forecast, target_margin=margin,
                    )
                    if not np.isfinite(delta_q):
                        continue
                    score = margin + delta_q
                if score <= threshold or remove not in selected:
                    continue
                selected.remove(remove)
                selected.add(add)
                remaining -= 1
                break
        schedule[hour, sorted(selected)] = True
    return schedule


def _validate_metrics_match(reference: pd.Series, metrics: dict) -> None:
    for key in ("coverage", "churn", "hourly_coverage_mean", "hourly_lower_tail",
                "negative_switch_hours", "negative_switch_magnitude", "negative_switch_fraction"):
        expected = float(reference[key])
        actual = float(metrics[key])
        if not np.isclose(expected, actual, rtol=0, atol=2e-9):
            raise AssertionError(f"legacy replay does not reproduce C3b {key}: {actual} != {expected}")


def verify_existing(run_id: str) -> dict:
    """Read-only verification of an existing C3b hourly-cap regression directory."""
    output = V3 / run_id
    manifest_path = output / "manifest.json"
    if not manifest_path.is_file():
        raise FileNotFoundError(f"Missing manifest: {manifest_path}")
    manifest = json.loads(manifest_path.read_text())
    for fname, expected_sha in manifest.get("output_sha256", {}).items():
        actual = sha(output / fname)
        if actual != expected_sha:
            raise AssertionError(f"{run_id}/{fname} digest mismatch: {actual} != {expected_sha}")
    summary = pd.read_csv(output / "full_development_summary_corrected.csv")
    if len(summary) == 0:
        raise AssertionError(f"{run_id}: empty summary CSV")
    return {
        "mode": "verify_only",
        "run_id": run_id,
        "replayed_policy_origins": manifest.get("replayed_policy_origins"),
        "affected_policy_origins": manifest.get("affected_policy_origins"),
        "legacy_hourly_violation_transitions": manifest.get("legacy_hourly_violation_transitions"),
        "outputs_verified": len(manifest.get("output_sha256", {})),
        "result": "PASS",
    }


def run(output_id: str) -> dict:
    if not output_id.startswith("c3b_hourly_cap_regression_"):
        raise ValueError("output_id must begin c3b_hourly_cap_regression_")
    output = V3 / output_id
    output.mkdir(parents=False, exist_ok=False)
    forecasts = load_cube("F2_R8")
    residuals = load_cube("residual")
    actuals = load_cube("snapshot_count")
    original = pd.read_csv(SOURCE / "full_development_metrics.csv", parse_dates=["origin"])
    corrected = original.copy()
    violation_rows, update_rows = [], []
    corrected_schedules = {}
    policy_specs = {
        "uas_q20": ("q", 0.20, 0.0),
        "uas_sd": ("sd", 0.20, 1.0),
        "fixed_gain5": ("fixed", 0.20, 5.0),
        "fixed_gain10": ("fixed", 0.20, 10.0),
    }
    origins = sorted(set(forecasts) & set(residuals) & set(actuals))
    origins = [d for d in origins if pd.Timestamp("2026-05-01") <= d <= pd.Timestamp("2026-06-30")]
    replayed = 0
    for origin in origins:
        selected_history = r8.available_history(origin, residuals)
        if selected_history is None:
            continue
        _, history = selected_history
        forecast, actual = forecasts[origin], actuals[origin]
        initial = np.zeros(len(r8.ZONE_IDS), dtype=bool)
        initial[np.argsort(-forecast[0], kind="stable")[:r8.K]] = True
        budget = int(r8.churn(r8.greedy(forecast, r8.K, r8.ADD_CAP, initial=initial)))
        for policy, (method, alpha, threshold) in policy_specs.items():
            reference = original.loc[(original.origin == origin) & (original.policy == policy)]
            if len(reference) != 1:
                raise AssertionError(f"expected one C3b row for {origin.date()} {policy}")
            reference = reference.iloc[0]
            previous = legacy_uas_greedy(forecast, history, alpha, r8.K, r8.ADD_CAP,
                                         budget, initial, method, threshold)
            replayed += 1
            old_additions = np.logical_and(previous[1:], ~previous[:-1]).sum(axis=1)
            for hour_index in np.flatnonzero(old_additions > r8.ADD_CAP):
                violation_rows.append({
                    "origin": origin.date().isoformat(), "policy": policy,
                    "transition_to_hour": int(hour_index + 1),
                    "legacy_additions": int(old_additions[hour_index]),
                    "hourly_cap": int(r8.ADD_CAP),
                })
            _validate_metrics_match(reference, switching_metrics(previous, actual))
            if not np.any(old_additions > r8.ADD_CAP):
                continue

            # Only policy-origin rows proven to breach the old hourly cap are rerun.
            rerun = uas_greedy(forecast, history, alpha=alpha, k=r8.K, cap=r8.ADD_CAP,
                               budget=budget, initial=initial, method=method, threshold=threshold)
            new_additions = np.logical_and(rerun[1:], ~rerun[:-1]).sum(axis=1)
            if np.any(new_additions > r8.ADD_CAP):
                raise AssertionError(f"fixed helper still violates cap: {origin.date()} {policy}")
            metrics = switching_metrics(rerun, actual)
            corrected_schedules[f"{policy}__{origin.strftime('%Y%m%d')}"] = rerun.astype(np.uint8)
            index = corrected.index[(corrected.origin == origin) & (corrected.policy == policy)]
            for key, value in metrics.items():
                corrected.loc[index, key] = value
            oracle_coverage = float(reference["oracle_coverage"])
            corrected.loc[index, "constrained_regret_percentage_points"] = 100.0 * (oracle_coverage - metrics["coverage"])
            update_rows.append({
                "origin": origin.date().isoformat(), "policy": policy,
                "legacy_churn": int(reference["churn"]), "corrected_churn": metrics["churn"],
                "legacy_coverage": float(reference["coverage"]), "corrected_coverage": metrics["coverage"],
                "legacy_negative_switch_fraction": float(reference["negative_switch_fraction"]),
                "corrected_negative_switch_fraction": metrics["negative_switch_fraction"],
                "legacy_hourly_violation_count": int(np.sum(old_additions > r8.ADD_CAP)),
                "legacy_max_hourly_additions": int(old_additions.max()),
                "corrected_max_hourly_additions": int(new_additions.max()),
                "corrected_schedule_sha256": hashlib.sha256(np.packbits(rerun).tobytes()).hexdigest(),
            })

    pd.DataFrame(violation_rows, columns=["origin", "policy", "transition_to_hour", "legacy_additions", "hourly_cap"]).to_csv(output / "legacy_hourly_cap_violations.csv", index=False)
    pd.DataFrame(update_rows).to_csv(output / "rerun_policy_origin_metrics.csv", index=False, float_format="%.12g")
    np.savez_compressed(output / "corrected_schedules.npz", **corrected_schedules)
    corrected.to_csv(output / "full_development_metrics_corrected.csv", index=False, float_format="%.12g")
    summary = []
    for policy, frame in corrected.groupby("policy", sort=True):
        coverage = frame["coverage"]
        regret = frame["constrained_regret_percentage_points"].dropna()
        summary.append({
            "policy": policy, "origins": int(frame.origin.nunique()),
            "coverage_mean": float(coverage.mean()), "coverage_p10": float(coverage.quantile(0.10)),
            "coverage_p50": float(coverage.median()), "coverage_p90": float(coverage.quantile(0.90)),
            "churn_mean": float(frame.churn.mean()),
            "regret_mean": None if regret.empty else float(regret.mean()),
            "regret_p90": None if regret.empty else float(regret.quantile(0.90)),
            "negative_switch_fraction_mean": float(frame.negative_switch_fraction.mean()),
            "negative_switch_magnitude_mean": float(frame.negative_switch_magnitude.mean()),
            "downside_regret_p90": None if regret.empty else float(regret.quantile(0.90)),
        })
    pd.DataFrame(summary).to_csv(output / "full_development_summary_corrected.csv", index=False, float_format="%.12g")
    manifest = {
        "run_id": output_id,
        "scope": "C3b May/June development regression; no holdout",
        "source_c3b": str(SOURCE.relative_to(V3.parents[2])),
        "replayed_policy_origins": replayed,
        "affected_policy_origins": len(update_rows),
        "legacy_hourly_violation_transitions": len(violation_rows),
        "affected_policy_origins_by_policy": pd.DataFrame(update_rows).groupby("policy").size().to_dict() if update_rows else {},
        "rerun_policy_origins_by_policy": pd.DataFrame(update_rows).groupby("policy").size().to_dict() if update_rows else {},
        "input_sha256": {
            "c3b_metrics": sha(SOURCE / "full_development_metrics.csv"),
            "c3b_manifest": sha(SOURCE / "manifest.json"),
            "scored_residuals": sha(R8 / "scored_residuals.parquet"),
            "forecasts_no_labels": sha(R8 / "forecasts_no_labels.parquet"),
        },
        "code_sha256": sha(Path(__file__)),
        "output_sha256": {},
    }
    manifest["output_sha256"] = {p.name: sha(p) for p in output.iterdir() if p.is_file() and p.name != "manifest.json"}
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return manifest


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--run-id",
        default="c3b_hourly_cap_regression_20261130_03",
        help="Run ID under data/benchmarks/alternative_pickup_hotspots/v3/.",
    )
    parser.add_argument(
        "--verify-only",
        action="store_true",
        help="Verify saved regression outputs read-only instead of creating a new run.",
    )
    parser.add_argument(
        "--rerun",
        action="store_true",
        help="Generate a brand-new regression directory (requires non-existing --run-id).",
    )
    args = parser.parse_args()
    target = V3 / args.run_id
    if args.verify_only or (not args.rerun and target.exists()):
        print(json.dumps(verify_existing(args.run_id), indent=2))
    else:
        print(json.dumps(run(args.run_id), indent=2))
