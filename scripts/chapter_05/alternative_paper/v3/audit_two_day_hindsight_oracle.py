"""Retrospective certified oracle audit and verification for two fixed R8 development schedules."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from decision_certified import optimize

ROOT = Path(__file__).resolve().parents[4]
BASE = ROOT / "data/benchmarks/alternative_pickup_hotspots/v3"
OLD = BASE / "r8_development_20261129_01"
DEFAULT_OUT = BASE / "r8_hindsight_oracle_20261130_01"
PROTOCOL = ROOT / "chapters/05_conclusion_future_work/alternative_paper/v3/SCENARIO_GATE_DECISION.md"
RUNS = [("2026-05-11", "r8_exploratory_20261129_01"), ("2026-05-21", "r8_exploratory_20261129_02")]


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def record(r):
    if r is None:
        return None

    def finite(name):
        x = getattr(r, name, None)
        return float(x) if x is not None and np.isfinite(x) else None

    fun, bound, gap = finite("fun"), finite("mip_dual_bound"), finite("mip_gap")
    return {
        "status": int(r.status),
        "message": str(r.message),
        "incumbent_minimized": fun,
        "dual_bound_minimized": bound,
        "relative_gap": gap,
        "absolute_gap": abs(fun - bound) if fun is not None and bound is not None else None,
    }


def feasible(schedule: np.ndarray, initial: np.ndarray, budget: int) -> bool:
    if schedule.shape != (24, 263) or not np.isin(schedule, (0, 1)).all():
        return False
    adds = np.logical_and(schedule[1:], ~schedule[:-1]).sum(axis=1)
    return bool(
        np.array_equal(schedule[0], initial)
        and np.all(schedule.sum(axis=1) == 10)
        and np.all(adds <= 2)
        and adds.sum() <= budget
    )


def verify_saved(out_dir: Path) -> dict:
    """Read-only verification of saved hindsight oracle outputs, hashes, constraints, and certificates."""
    if not out_dir.is_dir():
        raise FileNotFoundError(f"Saved oracle directory not found: {out_dir}")
    output_hashes = json.loads((out_dir / "output_hashes.json").read_text())
    for fname, expected in output_hashes.items():
        actual = digest(out_dir / fname)
        if actual != expected:
            raise AssertionError(f"{fname} digest mismatch: {actual} != {expected}")

    labels = pd.read_parquet(
        OLD / "scored_residuals.parquet", columns=["origin", "hour", "zone_id", "snapshot_count"]
    )
    oracle = pd.read_csv(out_dir / "oracle_schedules.csv")
    metrics = pd.read_csv(out_dir / "constrained_regret.csv")
    verified_days = []
    for day, run in RUNS:
        ctx = json.loads((BASE / run / "result.json").read_text())["context"]
        res = json.loads((out_dir / f"{day}_result.json").read_text())
        for stage_key in ("primary", "tie_break"):
            st = res[stage_key]
            if st["status"] != 0 or st["absolute_gap"] > 1e-8 or st["relative_gap"] > 1e-8:
                raise AssertionError(f"{day} {stage_key} failed optimality certificate: {st}")
        day_actual = (
            labels.loc[labels.origin.eq(pd.Timestamp(day))]
            .sort_values(["hour", "zone_id"])
            .snapshot_count.to_numpy(dtype=float)
            .reshape(24, 263)
        )
        initial = np.zeros(263, dtype=bool)
        initial[np.array(ctx["initial_zone_ids"], dtype=int) - 1] = True
        budget = int(ctx["daily_addition_budget"])

        o_sub = oracle.loc[oracle.origin.eq(day)]
        o_mask = np.zeros((24, 263), dtype=bool)
        o_mask[o_sub.hour.to_numpy(int), o_sub.zone_id.to_numpy(int) - 1] = True
        if not feasible(o_mask, initial, budget):
            raise AssertionError(f"{day} oracle schedule infeasible")
        o_score = float((day_actual * o_mask).sum())
        if abs(o_score - float(res["oracle_pickups_recomputed"])) > 1e-6:
            raise AssertionError(f"{day} oracle pickup mismatch")

        pol = pd.read_parquet(BASE / run / "schedules.parquet")
        m_sub = metrics.loc[metrics.origin.eq(day)]
        for row in m_sub.itertuples():
            g = pol.loc[pol.policy.eq(row.policy)]
            p_mask = np.zeros((24, 263), dtype=bool)
            p_mask[g.hour.to_numpy(int), g.zone_id.to_numpy(int) - 1] = True
            if not feasible(p_mask, initial, budget):
                raise AssertionError(f"{day} {row.policy} infeasible")
            val = float((day_actual * p_mask).sum())
            if abs(val - row.actual_pickups) > 1e-6 or val > o_score + 1e-6:
                raise AssertionError(f"{day} {row.policy} pickup/oracle bound mismatch")
        verified_days.append(
            {"origin": day, "oracle_pickups": o_score, "policies_verified": int(len(m_sub)), "result": "PASS"}
        )
    summary = {"mode": "verify_only", "run_dir": str(out_dir), "verified": verified_days, "result": "PASS"}
    print(json.dumps(summary, indent=2))
    return summary


def rerun_oracle(out_dir: Path) -> list[dict]:
    out_dir.mkdir(parents=True, exist_ok=False)
    inputs = [OLD / "scored_residuals.parquet", PROTOCOL, Path(__file__), Path(__file__).with_name("decision_certified.py")]
    for _, run in RUNS:
        inputs.extend(BASE / run / name for name in ("manifest.json", "result.json", "schedules.parquet"))
    manifest = {
        "scope": "retrospective development; simulated R8; not holdout",
        "origins": [x[0] for x in RUNS],
        "time_limit_per_stage_seconds": 30,
        "relative_gap_limit": 1e-8,
        "absolute_gap_limit_pickups": 1e-8,
        "policy_excess_tolerance_pickups": 1e-6,
        "inputs_sha256": {str(p.relative_to(ROOT)): digest(p) for p in inputs},
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2))
    (out_dir / "protocol_snapshot.md").write_bytes(PROTOCOL.read_bytes())
    labels = pd.read_parquet(
        OLD / "scored_residuals.parquet", columns=["origin", "hour", "zone_id", "snapshot_count"]
    )
    metrics, results, schedules = [], [], []
    for date, run in RUNS:
        start = time.perf_counter()
        info = {"origin": date, "source_run": run}
        directory = BASE / run
        try:
            meta = json.loads((directory / "manifest.json").read_text())
            context = json.loads((directory / "result.json").read_text())["context"]
            if digest(OLD / "scored_residuals.parquet") != meta["input_sha256"]["scored_residuals.parquet"]:
                raise ValueError("labels hash differs from pilot input")
            day = labels.loc[labels.origin.eq(pd.Timestamp(date))].sort_values(["hour", "zone_id"])
            expected = pd.MultiIndex.from_product([range(24), range(1, 264)], names=["hour", "zone_id"])
            if not pd.MultiIndex.from_frame(day[["hour", "zone_id"]]).equals(expected):
                raise ValueError("missing/duplicate zone-hour")
            actual = day.snapshot_count.to_numpy(dtype=float).reshape(24, 263)
            if not np.isfinite(actual).all() or (actual < 0).any() or actual.sum() <= 0:
                raise ValueError("invalid labels")
            initial = np.zeros(263, dtype=bool)
            initial[np.array(context["initial_zone_ids"]) - 1] = True
            budget = int(context["daily_addition_budget"])
            t = time.perf_counter()
            result, sched = optimize(actual, 10, 2, budget, initial, time_limit=30, objective_tolerance=1e-8)
            info["solve_seconds"] = time.perf_counter() - t
            info["primary"] = record(result)
            info["tie_break"] = record(result.secondary)
            if sched is None or not feasible(sched, initial, budget):
                raise ValueError("no certified feasible oracle schedule")
            score = float((actual * sched).sum())
            incumbent = -float(result.fun)
            bound = -float(result.mip_dual_bound)
            if abs(score - incumbent) > 1e-6 or score > bound + 1e-6:
                raise ValueError("oracle schedule disagrees with certificate")
            policy = pd.read_parquet(directory / "schedules.parquet")
            day_metrics = []
            for name, g in policy.groupby("policy"):
                if name == "hourly_top10_unconstrained":
                    continue
                if g.duplicated(["hour", "zone_id"]).any() or not g.hour.between(0, 23).all() or not g.zone_id.between(1, 263).all():
                    raise ValueError("invalid policy keys")
                mask = np.zeros((24, 263), dtype=bool)
                mask[g.hour.to_numpy(int), g.zone_id.to_numpy(int) - 1] = True
                if not feasible(mask, initial, budget):
                    raise ValueError(f"policy {name} infeasible")
                val = float((actual * mask).sum())
                if val > bound + 1e-6 or val > score + 1e-6:
                    raise ValueError(f"policy {name} exceeds certified oracle")
                day_metrics.append(
                    {
                        "origin": date,
                        "policy": name,
                        "actual_pickups": val,
                        "oracle_pickups": score,
                        "daily_pickups": float(actual.sum()),
                        "policy_coverage": val / actual.sum(),
                        "oracle_coverage": score / actual.sum(),
                        "regret_percentage_points": 100 * (score - val) / actual.sum(),
                        "churn": int(np.logical_and(mask[1:], ~mask[:-1]).sum()),
                    }
                )
            metrics.extend(day_metrics)
            for h, z in np.argwhere(sched):
                schedules.append({"origin": date, "hour": int(h), "zone_id": int(z + 1)})
            info.update(
                {
                    "status": "certified",
                    "oracle_pickups_recomputed": score,
                    "oracle_coverage": score / actual.sum(),
                    "daily_pickups": float(actual.sum()),
                    "budget": budget,
                    "policies_audited": len(day_metrics),
                    "feasibility": "pass",
                    "regret": "computed",
                }
            )
        except Exception as exc:
            info.update({"status": "failed", "error_type": type(exc).__name__, "error": str(exc), "regret": "NA"})
        info["elapsed_seconds"] = time.perf_counter() - start
        results.append(info)
        (out_dir / f"{date}_result.json").write_text(json.dumps(info, indent=2, allow_nan=False))
    pd.DataFrame(metrics).to_csv(out_dir / "constrained_regret.csv", index=False)
    pd.DataFrame(schedules, columns=["origin", "hour", "zone_id"]).to_csv(out_dir / "oracle_schedules.csv", index=False)
    outputs = {p.name: digest(p) for p in out_dir.iterdir() if p.is_file() and p.name != "output_hashes.json"}
    (out_dir / "output_hashes.json").write_text(json.dumps(outputs, indent=2))
    print(json.dumps(results, indent=2))
    if any(x["status"] != "certified" for x in results):
        sys.exit(1)
    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUT,
        help="Oracle run directory to verify (or target path when --rerun is given).",
    )
    parser.add_argument(
        "--rerun",
        action="store_true",
        help="Re-solve the 2-day oracle into a non-existing --output directory instead of read-only verification.",
    )
    args = parser.parse_args(argv)
    if args.rerun:
        rerun_oracle(args.output.resolve())
    else:
        verify_saved(args.output.resolve())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
