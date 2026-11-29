"""Small synthetic smoke test; not a calibrated or real-data validation."""
import argparse
import hashlib
import json
import resource
import sys
import time
from pathlib import Path

import numpy as np
import scipy
from scipy.optimize._highspy import _core

from scenario_milp import solve


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)

    seed = 20261129
    rng = np.random.default_rng(seed)
    scenario_inputs = {
        count: rng.integers(1, 30, size=(count, 6, 8)).astype(float)
        for count in (3, 8, 16)
    }
    input_path = args.output / "input_scenarios.npz"
    np.savez(input_path, **{f"scenarios_{n}": value for n, value in scenario_inputs.items()})

    results = []
    rss_before_kb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    for count, scenarios in scenario_inputs.items():
        probabilities = np.ones(count) / count
        initial = np.array([1, 1, 0, 0, 0, 0, 0, 0], dtype=bool)
        for objective in ("coverage", "regret"):
            cpu_start = time.process_time()
            result = solve(
                scenarios,
                probabilities,
                2,
                initial,
                1,
                3,
                0.25,
                0.5,
                objective,
                time_limit=10,
            )
            rss_after_kb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            results.append(
                {
                    "scenario_count": count,
                    "objective": objective,
                    "main_seconds": result["main_seconds"],
                    "total_cpu_seconds": time.process_time() - cpu_start,
                    "main_milp_calls": result["main_milp_calls"],
                    "main_solver_stages": result["main_solver_stages"],
                    "oracle_scenario_calls": result["oracle_count"],
                    "oracle_milp_calls": result["oracle_milp_calls"],
                    "oracle_seconds": result["oracle_seconds"],
                    "oracle_solver_stages": result["oracle_status"],
                    "feasible": True,
                    "process_max_rss_kb": rss_after_kb,
                }
            )

    highs_version = ".".join(
        str(getattr(_core, name))
        for name in (
            "HIGHS_VERSION_MAJOR",
            "HIGHS_VERSION_MINOR",
            "HIGHS_VERSION_PATCH",
        )
    )
    code_files = {
        "run_synthetic_scenario_pilot.py": Path(__file__),
        "scenario_milp.py": Path(__file__).with_name("scenario_milp.py"),
        "decision.py": Path(__file__).resolve().parents[1] / "decision.py",
        "tiny_scenario_reference.py": Path(__file__).with_name(
            "tiny_scenario_reference.py"
        ),
    }
    record = {
        "scope": "uncalibrated synthetic smoke test; no NYC data",
        "seed": seed,
        "config": {
            "hours": 6,
            "zones": 8,
            "k": 2,
            "cap": 1,
            "daily_addition_budget": 3,
            "alpha_tail_probability": 0.25,
            "lambda_risk_weight": 0.5,
            "scenario_counts": list(scenario_inputs),
            "probabilities": "equal",
            "time_limit_per_milp_seconds": 10,
            "objective_tolerance": 1e-8,
            "mip_rel_gap": 0.0,
            "mip_gap_acceptance_tolerance": 1e-8,
            "tie_break": "minimum additions, then minimum aggregate zone rank",
        },
        "versions": {
            "python": sys.version.split()[0],
            "numpy": np.__version__,
            "scipy": scipy.__version__,
            "highs_bundled_with_scipy": highs_version,
        },
        "input_sha256": digest(input_path),
        "code_sha256": {name: digest(path) for name, path in code_files.items()},
        "resource_note": (
            "process_max_rss_kb is process high-water RSS, cumulative rather than "
            "an isolated per-solve allocation; no GPU or distributed resources used"
        ),
        "process_max_rss_kb_before": rss_before_kb,
        "results": results,
    }
    (args.output / "manifest.json").write_text(json.dumps(record, indent=2) + "\n")
    print(json.dumps(results, indent=2))


if __name__=='__main__':main()
