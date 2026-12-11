"""Recompute/verify raw-vs-clipped scenario statistics and policy schedule feasibility."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
V3_DATA = ROOT / "data/benchmarks/alternative_pickup_hotspots/v3"
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from r8_development import available_history, _scale_fit_calibrate


def _cubes(old_dir: Path, filename: str, col: str) -> dict[pd.Timestamp, np.ndarray]:
    frame = pd.read_parquet(old_dir / filename)
    return {
        pd.Timestamp(k): v.sort_values(["hour", "zone_id"])[col].to_numpy().reshape(24, 263)
        for k, v in frame.groupby("origin")
    }


def _stats(a: np.ndarray) -> dict[str, float | int | None]:
    agg = a.sum(axis=2)
    c = np.corrcoef(agg[:, :-1].ravel(), agg[:, 1:].ravel())[0, 1]
    spatial = []
    for h in range(24):
        x = a[:, h, :]
        valid = x.std(axis=0) > 1e-12
        if valid.sum() < 2:
            continue
        corr = np.corrcoef(x[:, valid], rowvar=False)
        spatial.extend(corr[np.triu_indices(corr.shape[0], 1)].tolist())
    return {
        "mean": float(a.mean()),
        "variance": float(a.var()),
        "mean_cell_p10_p90_width": float(np.mean(np.quantile(a, 0.9, axis=0) - np.quantile(a, 0.1, axis=0))),
        "hourly_total_lag1_correlation": float(c),
        "mean_zone_pair_correlation_within_hour_across_scenarios": float(np.mean(spatial)) if spatial else None,
        "spatial_pair_hour_count": len(spatial),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--run-id",
        default="r8_gap_diagnostic_20261129_03",
        help="V3 gap diagnostic run ID under data/benchmarks/alternative_pickup_hotspots/v3/.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Optional directory to write outputs; if omitted runs read-only verification without mutating archived run files.",
    )
    args = parser.parse_args(argv)

    old = V3_DATA / "r8_development_20261129_01"
    run_dir = V3_DATA / args.run_id
    if not run_dir.is_dir():
        raise FileNotFoundError(f"Run directory not found: {run_dir}")

    meta = json.loads((run_dir / "manifest.json").read_text())
    result_meta = json.loads((run_dir / "result.json").read_text())
    sched_path = run_dir / "schedules.parquet"
    if not sched_path.is_file():
        print(
            json.dumps(
                {
                    "run_id": args.run_id,
                    "status": result_meta.get("status", "incomplete"),
                    "error": result_meta.get("error"),
                    "schedules_present": False,
                    "note": "No schedules.parquet in this failed/exploratory run; use r8_gap_diagnostic_20261129_02 or _03 for full audit.",
                },
                indent=2,
            )
        )
        return 0 if result_meta.get("status") == "failed" else 1

    day = pd.Timestamp(meta["origin"])
    seed = int(meta["seed"])
    f = _cubes(old, "forecasts_no_labels.parquet", "F2_R8")
    r = _cubes(old, "scored_residuals.parquet", "residual")
    _, h = available_history(day, r)
    adj, _ = _scale_fit_calibrate(h[:21], h[21:])
    idx = np.random.default_rng(seed).integers(0, 21, size=20)
    raw = f[day][None, :, :] + adj[idx]
    clipped = np.maximum(raw, 0)
    report = {
        "same_samples": True,
        "origin": str(day),
        "scenario_count": 20,
        "clipped_cell_fraction": float((raw < 0).mean()),
        "raw": _stats(raw),
        "clipped": _stats(clipped),
        "scope": "one development origin scale21, pooled within-scenario hourly total lag1, descriptive; no calibration claim",
        "schedule_objective_effect": "unavailable: raw negative counts violate scenario model domain; no matched raw policy run",
    }

    s = pd.read_parquet(sched_path)
    init = set(np.argsort(-f[day][0], kind="stable")[:10] + 1)
    budget = int(result_meta["context"]["daily_addition_budget"])
    rows = []
    for policy, g in s.groupby("policy"):
        sets = [set(g.loc[g.hour.eq(i), "zone_id"]) for i in range(24)]
        adds = [len(sets[i] - sets[i - 1]) for i in range(1, 24)]
        actual = f[day] + r[day]
        cov = sum(actual[t, list(np.array(sorted(sets[t])) - 1)].sum() for t in range(24)) / actual.sum()
        constrained = policy != "hourly_top10_unconstrained"
        rows.append(
            {
                "policy": policy,
                "hours": len(sets),
                "k_valid": all(len(x) == 10 for x in sets),
                "initial_match": sets[0] == init,
                "max_additions": max(adds),
                "total_additions": sum(adds),
                "daily_budget": budget,
                "constrained_feasible": (
                    sets[0] == init and all(len(x) == 10 for x in sets) and max(adds) <= 2 and sum(adds) <= budget
                )
                if constrained
                else None,
                "actual_coverage": cov,
            }
        )
    df = pd.DataFrame(rows)
    if args.output is not None:
        args.output.mkdir(parents=True, exist_ok=False)
        (args.output / "raw_clipped_diagnostic.json").write_text(json.dumps(report, indent=2) + "\n")
        df.to_csv(args.output / "independent_feasibility_coverage.csv", index=False)
    else:
        saved_report = run_dir / "raw_clipped_diagnostic.json"
        if saved_report.is_file():
            stored = json.loads(saved_report.read_text())
            if abs(float(stored["clipped_cell_fraction"]) - report["clipped_cell_fraction"]) > 1e-12:
                raise AssertionError("clipped_cell_fraction mismatch vs stored artifact")
    print(json.dumps(report, indent=2))
    print(df.to_string(index=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
