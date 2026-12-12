#!/usr/bin/env python3
"""WP-A5 Numerical Audit: Verify Proposition 1 Bottleneck Upper Bound on 368 HVFHV D2 Instances.

Independently checks:
    0 <= J_hat(x^M) - J_hat(x^G) <= sum_t sum_{j > c_t^rem} g_t^(j) <= sum_t max(0, d_t - c_t^rem) * g_t^(c_t^rem + 1)
across 4 regimes x 92 HVFHV D2 days = 368 day-instances:
  1. F2-R8 (c=1, matched budget)
  2. F2-R8 (c=2, matched budget)
  3. F1-R8-lag14 (c=2, Estimand 1 fixed F2-R8 budget)
  4. F1-R8-lag14 (c=2, Estimand 2 policy-specific budget)
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import multiprocessing as mp
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[4]
V5_DIR = Path(__file__).resolve().parent
V4_DIR = REPO_ROOT / "scripts/chapter_05/alternative_paper/v4"
V3_DIR = REPO_ROOT / "scripts/chapter_05/alternative_paper/v3"
for p in (REPO_ROOT, V5_DIR, V4_DIR, V3_DIR):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import decision_certified  # noqa: E402
from run_wp_a3_swap_risk import sha256_file  # noqa: E402

FORECAST_CACHE_ROOT = (
    REPO_ROOT / "data/benchmarks/alternative_pickup_hotspots/v4/robustness_20261207_03/forecast_cache/d2"
)
DEFAULT_OUTPUT = (
    REPO_ROOT / "data/benchmarks/alternative_pickup_hotspots/v5/wp_a5_prop1_verification"
)


def compute_proposition1_terms(
    w: np.ndarray, k: int, cap: int, budget: int
) -> tuple[np.ndarray, float, float, int, int]:
    """Run Greedy Cap-c with budget and compute exact Proposition 1 bounds & bottleneck hours."""
    horizon, zones = w.shape
    init = np.zeros(zones, dtype=bool)
    init[np.argsort(-w[0], kind="stable")[:k]] = True

    selected = set(np.flatnonzero(init).tolist())
    remaining = int(budget)
    greedy_sched = np.zeros((horizon, zones), dtype=bool)
    greedy_sched[0, sorted(selected)] = True

    tight_rhs = 0.0
    prod_rhs = 0.0
    bottleneck_hours = 0
    starved_hours = 0

    for t in range(1, horizon):
        row = w[t]
        prev_set = set(selected)
        c_rem = min(cap, remaining)
        if c_rem == 0:
            starved_hours += 1

        # Unconstrained Top-K at hour t using identical deterministic tie-break
        s_unc = set(np.argsort(-row, kind="stable")[:k].tolist())
        a_t = sorted(s_unc - prev_set, key=lambda z: (-row[z], z))
        r_t = sorted(prev_set - s_unc, key=lambda z: (row[z], -z))
        d_t = len(a_t)
        assert d_t == len(r_t)
        gains = [float(row[z_a] - row[z_r]) for z_a, z_r in zip(a_t, r_t)]
        if d_t > c_rem:
            bottleneck_hours += 1
            tight_rhs += sum(gains[c_rem:])
            prod_rhs += (d_t - c_rem) * gains[c_rem]

        # Execute greedy swaps up to c_rem
        swaps = c_rem
        if swaps > 0:
            incoming = sorted((z for z in range(zones) if z not in selected), key=lambda z: (-row[z], z))
            outgoing = sorted(selected, key=lambda z: (row[z], -z))
            for z_in, z_out in zip(incoming[:swaps], outgoing[:swaps]):
                if float(row[z_in] - row[z_out]) > 0.0:
                    selected.remove(z_out)
                    selected.add(z_in)
                    remaining -= 1
                else:
                    break
        greedy_sched[t, sorted(selected)] = True

    return greedy_sched, float(tight_rhs), float(prod_rhs), int(bottleneck_hours), int(starved_hours)


def _verify_one(task: tuple) -> dict[str, Any]:
    regime, d_str, w, cap, budget = task
    k = 10
    greedy_sched, tight_rhs, prod_rhs, bn_h, st_h = compute_proposition1_terms(w, k, cap, budget)
    res, milp_sched = decision_certified.optimize(w, k, cap, budget, initial=greedy_sched[0])
    if res.status != 0 or milp_sched is None:
        raise RuntimeError(f"Nominal MILP uncertified on {regime} {d_str}: {res.status}")
    j_g = float((w * greedy_sched).sum())
    j_m = float((w * milp_sched).sum())
    pred_gain = j_m - j_g
    tol = 1e-5
    violated = not (-tol <= pred_gain <= tight_rhs + tol and tight_rhs <= prod_rhs + tol)
    return {
        "regime": regime,
        "origin": d_str,
        "cap": cap,
        "budget": budget,
        "pred_gain_lhs": pred_gain,
        "tight_rhs": tight_rhs,
        "prod_rhs": prod_rhs,
        "bottleneck_hours": bn_h,
        "starved_hours": st_h,
        "tightness_ratio": (pred_gain / tight_rhs) if tight_rhs > 1e-9 else (1.0 if abs(pred_gain) <= tol else 0.0),
        "violated": int(violated),
    }


def _load_cached_models() -> tuple[list[str], dict[str, np.ndarray], dict[str, np.ndarray]]:
    commitment = json.loads((FORECAST_CACHE_ROOT / "forecast_commitment.json").read_text())
    dates, f2_map, f1_map = [], {}, {}
    for row in commitment["origins"]:
        d = row["origin"]
        fpath = FORECAST_CACHE_ROOT / row["forecast_file"]
        if sha256_file(fpath) != row["forecast_file_sha256"]:
            raise RuntimeError(f"Forecast cache SHA-256 mismatch: {fpath}")
        with np.load(fpath) as npz:
            f2_map[d] = np.asarray(npz["f2_r8"], dtype=np.float64)
            f1_map[d] = np.asarray(npz["f1_r8_lag14"], dtype=np.float64)
        dates.append(d)
    return sorted(dates), f2_map, f1_map


def verify_all(output_dir: Path | None = None, *, workers: int = 8) -> dict[str, Any]:
    t0 = time.perf_counter()
    dates, f2, f1 = _load_cached_models()

    tasks = []
    for d in dates:
        # 1. F2 c=1 matched
        b_f2_c1 = decision_certified.churn(decision_certified.greedy(f2[d], 10, 1))
        tasks.append(("F2_c1_matched", d, f2[d], 1, b_f2_c1))
        # 2. F2 c=2 matched
        b_f2_c2 = decision_certified.churn(decision_certified.greedy(f2[d], 10, 2))
        tasks.append(("F2_c2_matched", d, f2[d], 2, b_f2_c2))
        # 3. F1 c=2 Estimand 1 (fixed F2 budget)
        tasks.append(("F1_c2_Estimand1_fixedF2", d, f1[d], 2, b_f2_c2))
        # 4. F1 c=2 Estimand 2 (policy-specific F1 budget)
        b_f1_c2 = decision_certified.churn(decision_certified.greedy(f1[d], 10, 2))
        tasks.append(("F1_c2_Estimand2_ownB", d, f1[d], 2, b_f1_c2))

    rows: list[dict[str, Any]] = []
    with concurrent.futures.ProcessPoolExecutor(
        max_workers=workers, mp_context=mp.get_context("spawn")
    ) as pool:
        for r in pool.map(_verify_one, tasks):
            rows.append(r)

    df = pd.DataFrame(rows)
    summary_rows = []
    for reg, grp in df.groupby("regime", sort=False):
        mean_lhs = float(grp["pred_gain_lhs"].mean())
        mean_rhs = float(grp["tight_rhs"].mean())
        summary_rows.append(
            {
                "regime": reg,
                "days": int(len(grp)),
                "violations": int(grp["violated"].sum()),
                "mean_pred_gain_lhs": round(mean_lhs, 2),
                "mean_tight_rhs": round(mean_rhs, 2),
                "mean_prod_rhs": round(float(grp["prod_rhs"].mean()), 2),
                "pooled_tightness_pct": round(100.0 * mean_lhs / mean_rhs, 2) if mean_rhs > 0 else 100.0,
                "mean_bottleneck_hours": round(float(grp["bottleneck_hours"].mean()), 2),
                "mean_starved_hours": round(float(grp["starved_hours"].mean()), 2),
            }
        )

    total_violations = int(df["violated"].sum())
    if total_violations > 0:
        raise RuntimeError(f"Proposition 1 violated on {total_violations} instances!")

    report = {
        "audit": "WP-A5 Proposition 1 Numerical Verification (HVFHV D2 92d x 4 regimes = 368 instances)",
        "total_instances": int(len(df)),
        "total_violations": total_violations,
        "regime_summary": summary_rows,
        "runtime_seconds": round(time.perf_counter() - t0, 2),
    }
    if output_dir is not None:
        output_dir.mkdir(parents=True, exist_ok=True)
        df.to_csv(output_dir / "wp_a5_prop1_daily.csv", index=False)
        pd.DataFrame(summary_rows).to_csv(output_dir / "wp_a5_prop1_regime_summary.csv", index=False)
        (output_dir / "wp_a5_prop1_summary.json").write_text(json.dumps(report, indent=2) + "\n")
    return report


def verify_saved(output_dir: Path) -> dict[str, Any]:
    """Read-only verification of previously generated Proposition 1 daily and summary artifacts."""
    csv_path = output_dir / "wp_a5_prop1_daily.csv"
    json_path = output_dir / "wp_a5_prop1_summary.json"
    if not csv_path.is_file() or not json_path.is_file():
        raise FileNotFoundError(f"Missing saved Proposition 1 artifacts under {output_dir}")
    df = pd.read_csv(csv_path)
    if len(df) != 368:
        raise RuntimeError(f"Expected 368 Proposition 1 rows, found {len(df)}")
    bad = df.loc[
        (df["violated"] != 0)
        | (df["pred_gain_lhs"] < -1e-5)
        | (df["pred_gain_lhs"] > df["tight_rhs"] + 1e-5)
        | (df["tight_rhs"] > df["prod_rhs"] + 1e-5)
    ]
    if not bad.empty:
        raise RuntimeError(f"Saved Proposition 1 audit has {len(bad)} invalid/violated rows")
    report = json.loads(json_path.read_text())
    if report.get("total_violations") != 0 or report.get("total_instances") != 368:
        raise RuntimeError(f"Unexpected Proposition 1 summary metadata: {report}")
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--verify-only", action="store_true", help="Verify saved 368-instance Prop.1 artifacts without re-solving.")
    args = parser.parse_args(argv)
    out = args.output.resolve()
    report = verify_saved(out) if args.verify_only else verify_all(out, workers=args.workers)
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
