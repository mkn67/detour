"""Benchmark serving latency SLA (p50/p95/p99 ms) and timeout fallback for `stable_topk`."""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

from .solver import SwapRiskOptimizer, compute_churn, validate_schedule


def _make_synthetic_instance(
    rng: np.random.Generator,
    horizon: int,
    zones: int,
    window: int,
) -> tuple[np.ndarray, np.ndarray]:
    base = np.exp(np.linspace(6.0, 1.0, zones))
    diurnal = 1.0 + 0.45 * np.sin(np.linspace(0.0, 2.0 * np.pi, horizon))[:, None]
    forecast = np.maximum(base[None, :] * diurnal + rng.normal(0.0, 6.0, (horizon, zones)), 0.1)
    common_shock = rng.normal(0.0, 2.0, (window, horizon, 1))
    idio = rng.normal(0.0, np.sqrt(np.maximum(forecast, 1.0))[None, :, :], (window, horizon, zones))
    residuals = common_shock + idio
    return forecast, residuals


def run_sla_benchmark(
    output_dir: Path | None = None,
    *,
    trials: int = 5,
    seed: int = 20261211,
) -> dict:
    rng = np.random.default_rng(seed)
    grid = [
        (50, 5, 1, None, "small_50z_full"),
        (263, 10, 2, 30, "nyc_263z_active30"),
        (263, 10, 2, None, "nyc_263z_full"),
        (1000, 10, 2, 35, "city_1000z_active35"),
    ]
    rows = []
    for zones, k, cap, active_n, label in grid:
        latencies = []
        certified_count = 0
        fallback_count = 0
        feasible_count = 0
        for _ in range(trials):
            forecast, residuals = _make_synthetic_instance(rng, 24, zones, 28)
            opt = SwapRiskOptimizer(
                k=k,
                cap=cap,
                lam=0.5,
                beta=0.25,
                window=28,
                time_limit_ms=3000.0,
                active_top_n=active_n,
                fallback_on_timeout=True,
            ).fit(residuals)
            res = opt.solve(forecast)
            latencies.append(res.solve_ms)
            certified_count += int(res.certified)
            fallback_count += int(res.fallback_used)
            feasible_count += int(validate_schedule(res.schedule, res.schedule[0], k, cap))
        arr = np.asarray(latencies, dtype=float)
        rows.append(
            {
                "profile": label,
                "zones": zones,
                "k": k,
                "cap": cap,
                "active_top_n": active_n if active_n is not None else zones,
                "trials": trials,
                "p50_ms": round(float(np.percentile(arr, 50)), 2),
                "p95_ms": round(float(np.percentile(arr, 95)), 2),
                "p99_ms": round(float(np.percentile(arr, 99)), 2),
                "max_ms": round(float(np.max(arr)), 2),
                "certified_rate": round(certified_count / trials, 4),
                "fallback_rate": round(fallback_count / trials, 4),
                "feasible_rate": round(feasible_count / trials, 4),
            }
        )

    # Explicit tight-SLA timeout stress check (0.05 ms budget forces safe fallback to Greedy)
    f_stress, r_stress = _make_synthetic_instance(rng, 24, 263, 28)
    tight_opt = SwapRiskOptimizer(
        k=10, cap=2, lam=0.5, beta=0.25, time_limit_ms=0.05, active_top_n=None, fallback_on_timeout=True
    ).fit(r_stress)
    t_res = tight_opt.solve(f_stress)
    fallback_test = {
        "time_limit_ms": 0.05,
        "method_used": t_res.method_used,
        "fallback_used": t_res.fallback_used,
        "feasible": validate_schedule(t_res.schedule, t_res.schedule[0], 10, 2),
        "churn": compute_churn(t_res.schedule),
    }

    payload = {
        "benchmark": "stable_topk_serving_sla",
        "scope": "Synthetic 24h matrices across Z in {50, 263, 1000}; measures HiGHS solve + matrix build + fallback safety",
        "sla_profiles": rows,
        "timeout_fallback_test": fallback_test,
    }
    if output_dir is not None:
        output_dir.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(rows).to_csv(output_dir / "sla_latency_summary.csv", index=False)
        (output_dir / "wp_as4_sla_report.json").write_text(json.dumps(payload, indent=2) + "\n")
    return payload


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--trials", type=int, default=5)
    args = parser.parse_args(argv)
    t0 = time.perf_counter()
    report = run_sla_benchmark(args.output, trials=args.trials)
    report["total_wall_s"] = round(time.perf_counter() - t0, 2)
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
