"""Paired uncertainty and interval calibration summary for boundary scenarios."""

import argparse
import hashlib
import json
import platform
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import binomtest


ROOT = Path(__file__).resolve().parents[4]
V3 = ROOT / "data/benchmarks/alternative_pickup_hotspots/v3"
SOURCE = V3 / "r8_boundary_replay_20261130_01"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", required=True)
    args = parser.parse_args()
    if not args.run_id.startswith("c3a_paired_"):
        parser.error("run-id must start with c3a_paired_")

    output = V3 / args.run_id
    output.mkdir(parents=False, exist_ok=False)
    paired = pd.read_csv(SOURCE / "paired_boundary_crps.csv", parse_dates=["origin"])
    delta = paired["delta_crps"].to_numpy(dtype=float)
    rng = np.random.default_rng(20261130)
    bootstrap = np.array([
        rng.choice(delta, size=len(delta), replace=True).mean()
        for _ in range(10000)
    ])
    joint_better = int((delta < 0).sum())
    equal = int(np.isclose(delta, 0, rtol=0, atol=1e-12).sum())
    joint_worse = int((delta > 0).sum())
    sign = binomtest(joint_better, n=len(delta) - equal, p=0.5, alternative="two-sided")

    block_rng = np.random.default_rng(20261201)
    blocks = np.array_split(np.arange(len(delta)), 7)
    block_bootstrap = np.array([
        np.mean(np.concatenate([
            delta[block_rng.choice(block, size=len(block), replace=True)]
            for block in blocks
        ]))
        for _ in range(10000)
    ])

    score = pd.read_csv(SOURCE / "scores_by_origin_seed.csv")
    score_origin = (
        score.groupby(["origin", "method"], as_index=False)
        .mean(numeric_only=True)
    )
    interval_pivot = score_origin.pivot(index="origin", columns="method")
    summary_rows = []
    for method in ["independent_cell", "joint_day", "zone_shift_control", "scale21"]:
        if method not in score_origin["method"].unique():
            continue
        rows = score_origin.loc[score_origin["method"].eq(method)]
        summary_rows.append({
            "method": method,
            "boundary_crps_mean": float(rows["boundary_crps"].mean()),
            "boundary_coverage_mean": float(rows["boundary_coverage"].mean()),
            "boundary_width_mean": float(rows["boundary_width"].mean()),
            "boundary_interval_score_mean": float(rows["boundary_interval_score"].mean()),
            "daily_coverage_mean": float(rows["daily_coverage"].mean()),
            "daily_width_mean": float(rows["daily_width"].mean()),
        })
    summary = pd.DataFrame(summary_rows)
    summary.to_csv(output / "scenario_paired_summary.csv", index=False, float_format="%.12g")

    uncertainty = {
        "paired_delta_mean": float(delta.mean()),
        "paired_delta_median": float(np.median(delta)),
        "paired_delta_sd": float(delta.std(ddof=1)),
        "bootstrap_origin_percentile_ci95": [
            float(np.quantile(bootstrap, 0.025)),
            float(np.quantile(bootstrap, 0.975)),
        ],
        "block_bootstrap_7_blocks_ci95": [
            float(np.quantile(block_bootstrap, 0.025)),
            float(np.quantile(block_bootstrap, 0.975)),
        ],
        "joint_better_origins": joint_better,
        "equal_origins": equal,
        "joint_worse_origins": joint_worse,
        "sign_test_pvalue": float(sign.pvalue),
        "sign_test_statistic": joint_better,
        "unit": "origin/day; seeds not independent",
        "scope": "May/June viewed development under simulated R8",
    }
    (output / "paired_uncertainty.json").write_text(
        json.dumps(uncertainty, indent=2) + "\n"
    )
    manifest = {
        "run_id": args.run_id,
        "scope": uncertainty["scope"],
        "environment": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "pandas": pd.__version__,
            "scipy": __import__("scipy").__version__,
        },
        "source_run": SOURCE.name,
        "source_sha256": sha(SOURCE / "manifest.json"),
        "code_sha256": sha(__file__),
        "uncertainty": uncertainty,
    }
    manifest_path = output / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    manifest["output_sha256"] = {
        path.name: sha(path)
        for path in sorted(output.glob("*"))
        if path.name != "manifest.json"
    }
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps(uncertainty, indent=2))


if __name__ == "__main__":
    main()
