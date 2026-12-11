"""CLI entrypoint for `stable-topk` decision optimization engine."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from .benchmark_sla import run_sla_benchmark
from .solver import SwapRiskOptimizer, solve_greedy_cap


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="stable-topk", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p_sla = sub.add_parser("benchmark-sla", help="Measure p50/p95/p99 serving latency and timeout fallback.")
    p_sla.add_argument("--output", type=Path, default=None)
    p_sla.add_argument("--trials", type=int, default=8)

    p_solve = sub.add_parser("solve", help="Solve one day (24xZ) forecast matrix from .npy or Parquet.")
    p_solve.add_argument("--forecast-npy", type=Path, required=True)
    p_solve.add_argument("--residuals-npy", type=Path, required=True)
    p_solve.add_argument("--k", type=int, default=10)
    p_solve.add_argument("--cap", type=int, default=2)
    p_solve.add_argument("--lam", type=float, default=0.5)
    p_solve.add_argument("--beta", type=float, default=0.25)
    p_solve.add_argument("--time-limit-ms", type=float, default=2000.0)
    p_solve.add_argument("--active-top-n", type=int, default=30)
    p_solve.add_argument("--output-csv", type=Path, default=None)

    args = parser.parse_args(argv)
    if args.command == "benchmark-sla":
        report = run_sla_benchmark(args.output, trials=args.trials)
        print(json.dumps(report, indent=2))
        return 0

    forecast = np.load(args.forecast_npy)
    residuals = np.load(args.residuals_npy)
    opt = SwapRiskOptimizer(
        k=args.k,
        cap=args.cap,
        lam=args.lam,
        beta=args.beta,
        time_limit_ms=args.time_limit_ms,
        active_top_n=args.active_top_n,
    ).fit(residuals)
    res = opt.solve(forecast)
    greedy = solve_greedy_cap(forecast, args.k, args.cap)
    summary = {
        "method_used": res.method_used,
        "certified": res.certified,
        "fallback_used": res.fallback_used,
        "fallback_reason": res.fallback_reason,
        "solve_ms": round(res.solve_ms, 2),
        "expected_pickups": round(res.expected_pickups, 2),
        "predicted_churn": res.predicted_churn,
        "greedy_baseline_churn": int(np.logical_and(greedy[1:], ~greedy[:-1]).sum()),
    }
    if args.output_csv is not None:
        rows = [{"hour": int(t), "zone_idx": int(z)} for t, z in np.argwhere(res.schedule)]
        args.output_csv.parent.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(rows).to_csv(args.output_csv, index=False)
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
