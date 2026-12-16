"""Decision-relevant residual-difference audit for P2 switching pairs."""

import argparse
import hashlib
import json
import platform
import sys
from pathlib import Path

import numpy as np
import pandas as pd

V3_DIR = Path(__file__).resolve().parents[1]
if str(V3_DIR) not in sys.path:
    sys.path.insert(0, str(V3_DIR))

import r8_development as r8


ROOT = Path(__file__).resolve().parents[5]
V3 = ROOT / "data/benchmarks/alternative_pickup_hotspots/v3"
BASE = ROOT / "data/benchmarks/alternative_pickup_hotspots"
R8 = V3 / "r8_development_20261129_01"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def margin_bin(margin):
    if margin < 0:
        return "negative"
    if margin < 5:
        return "0_5"
    if margin < 20:
        return "5_20"
    return "20_plus"


def load_cube(path, field):
    frame = pd.read_parquet(path, columns=["origin", "hour", "zone_id", field])
    frame["origin"] = pd.to_datetime(frame["origin"])
    result = {}
    for origin, group in frame.groupby("origin", sort=True):
        pivot = group.pivot(index="hour", columns="zone_id", values=field)
        pivot = pivot.reindex(index=range(24), columns=r8.ZONE_IDS)
        if pivot.isna().any().any():
            continue
        result[pd.Timestamp(origin)] = pivot.to_numpy(dtype=float)
    return result


def evaluate(output):
    forecasts = load_cube(R8 / "scored_residuals.parquet", "F2_R8")
    residuals = load_cube(R8 / "scored_residuals.parquet", "residual")
    actuals = load_cube(R8 / "scored_residuals.parquet", "snapshot_count")

    schedule_paths = {
        "may": BASE / "may_backtest_20261129_01/schedules.parquet",
        "june": BASE / "june_evaluation_20261129_01/schedules.parquet",
    }
    records = []
    for month, schedule_path in schedule_paths.items():
        schedules = pd.read_parquet(schedule_path)
        schedules = schedules.loc[schedules["policy"].eq("P2_c2")]
        for origin, group in schedules.groupby("origin", sort=True):
            origin = pd.Timestamp(origin)
            selection = r8.available_history(origin, residuals)
            if selection is None or origin not in forecasts or origin not in actuals:
                continue
            history_dates, history = selection
            by_hour = {
                int(hour): set(hour_group["zone_id"].tolist())
                for hour, hour_group in group.groupby(group["local_timestamp"].dt.hour)
            }
            for hour in range(1, 24):
                before = by_hour.get(hour - 1)
                after = by_hour.get(hour)
                if before is None or after is None:
                    continue
                adds = sorted(after - before)
                removes = sorted(before - after)
                if not adds or not removes:
                    continue
                forecast = forecasts[origin]
                actual = actuals[origin]
                residual_history = history
                for add_zone in adds:
                    add_index = r8.ZONE_IDS.index(add_zone)
                    for remove_zone in removes:
                        remove_index = r8.ZONE_IDS.index(remove_zone)
                        predicted = float(
                            forecast[hour, add_index] - forecast[hour, remove_index]
                        )
                        realized = float(
                            actual[hour, add_index] - actual[hour, remove_index]
                        )
                        delta_history = residual_history[
                            :, hour, add_index
                        ] - residual_history[:, hour, remove_index]
                        if not np.isfinite(delta_history).all():
                            continue
                        q10 = float(np.quantile(delta_history, 0.10, method="linear"))
                        q50 = float(np.quantile(delta_history, 0.50, method="linear"))
                        mean_delta = float(delta_history.mean())
                        sd_delta = float(delta_history.std(ddof=1))
                        persisted = add_zone in by_hour.get(hour + 1, set())
                        records.append({
                            "month": month,
                            "origin": origin,
                            "hour": hour,
                            "add_zone": add_zone,
                            "remove_zone": remove_zone,
                            "forecast_margin": predicted,
                            "realized_gain": realized,
                            "delta_error_mean": mean_delta,
                            "delta_error_sd": sd_delta,
                            "delta_error_q10": q10,
                            "delta_error_q50": q50,
                            "residual_history_n": len(delta_history),
                            "margin_bin": margin_bin(predicted),
                            "rank_inversion": bool(realized < 0),
                            "negative_switch": bool(realized < 0),
                            "persisted_next_hour": bool(persisted),
                        })

    frame = pd.DataFrame(records)
    if frame.empty:
        raise ValueError("no P2 candidate switching pairs found")
    frame.to_csv(output / "candidate_pairs.csv", index=False, float_format="%.12g")

    strata = []
    for month, month_frame in frame.groupby("month"):
        for hour, hour_frame in month_frame.groupby("hour"):
            residual = hour_frame["realized_gain"] - hour_frame["forecast_margin"]
            strata.append({
                "month": month,
                "conditioning": "hour",
                "group": str(hour),
                "pairs": len(hour_frame),
                "unique_pairs": int(hour_frame.groupby(["add_zone", "remove_zone"]).ngroups),
                "mean_realized_gain": float(hour_frame["realized_gain"].mean()),
                "mean_forecast_margin": float(hour_frame["forecast_margin"].mean()),
                "mean_residual_difference": float(residual.mean()),
                "sd_residual_difference": float(residual.std(ddof=1)),
                "negative_switch_fraction": float(hour_frame["negative_switch"].mean()),
            })
        for bin_name, bin_frame in month_frame.groupby("margin_bin"):
            residual = bin_frame["realized_gain"] - bin_frame["forecast_margin"]
            strata.append({
                "month": month,
                "conditioning": "margin_bin",
                "group": str(bin_name),
                "pairs": len(bin_frame),
                "unique_pairs": int(bin_frame.groupby(["add_zone", "remove_zone"]).ngroups),
                "mean_realized_gain": float(bin_frame["realized_gain"].mean()),
                "mean_forecast_margin": float(bin_frame["forecast_margin"].mean()),
                "mean_residual_difference": float(residual.mean()),
                "sd_residual_difference": float(residual.std(ddof=1)),
                "negative_switch_fraction": float(bin_frame["negative_switch"].mean()),
            })
    pd.DataFrame(strata).to_csv(output / "decision_strata.csv", index=False, float_format="%.12g")

    summary = {
        "candidate_pairs": len(frame),
        "unique_add_remove_pairs": int(frame.groupby(["add_zone", "remove_zone"]).ngroups),
        "origins": int(frame["origin"].nunique()),
        "negative_switch_fraction": float(frame["negative_switch"].mean()),
        "rank_inversion_fraction": float(frame["rank_inversion"].mean()),
        "persistence_fraction": float(frame["persisted_next_hour"].mean()),
        "mean_forecast_margin": float(frame["forecast_margin"].mean()),
        "mean_realized_gain": float(frame["realized_gain"].mean()),
        "mean_pair_residual_delta": float(
            (frame["realized_gain"] - frame["forecast_margin"]).mean()
        ),
        "residual_history_n_min": int(frame["residual_history_n"].min()),
        "residual_history_n_max": int(frame["residual_history_n"].max()),
        "scope": "P2 candidate pairs, PIT R8 residual history, May/June viewed development",
    }
    pd.DataFrame([summary]).to_json(output / "summary.json", orient="records", indent=2)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", required=True)
    args = parser.parse_args()
    if not args.run_id.startswith("c3_decision_"):
        parser.error("run-id must start with c3_decision_")

    output = V3 / args.run_id
    output.mkdir(parents=False, exist_ok=False)
    summary = evaluate(output)
    manifest = {
        "run_id": args.run_id,
        "scope": "PIT P2 candidate-pair uncertainty; May/June viewed development",
        "created_at": pd.Timestamp.now(tz="UTC").isoformat(),
        "environment": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "pandas": pd.__version__,
        },
        "code_sha256": sha(__file__),
        "input_sha256": {
            "scored_residuals": sha(R8 / "scored_residuals.parquet"),
            "may_p2_schedules": sha(BASE / "may_backtest_20261129_01/schedules.parquet"),
            "june_p2_schedules": sha(BASE / "june_evaluation_20261129_01/schedules.parquet"),
        },
        "summary": summary,
    }
    manifest_path = output / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    for path in output.glob("*.csv"):
        manifest.setdefault("output_sha256", {})[path.name] = sha(path)
    manifest["output_sha256"]["summary.json"] = sha(output / "summary.json")
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
