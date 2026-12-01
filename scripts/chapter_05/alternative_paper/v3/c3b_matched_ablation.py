"""Matched paired ablation for C3b development policies."""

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
SOURCE = V3 / "c3b_full_20261130_01"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", required=True)
    parser.add_argument(
        "--source-metrics", type=Path,
        default=SOURCE / "full_development_metrics.csv",
        help="C3b metric table to compare; enables reproducible regression updates",
    )
    args = parser.parse_args()
    if not args.run_id.startswith("c3b_ablation_"):
        parser.error("run-id must start with c3b_ablation_")
    output = V3 / args.run_id
    output.mkdir(parents=False, exist_ok=False)
    frame = pd.read_csv(args.source_metrics, parse_dates=["origin"])
    pivots = {
        metric: frame.pivot(index="origin", columns="policy", values=metric)
        for metric in (
            "coverage",
            "churn",
            "constrained_regret_percentage_points",
            "negative_switch_fraction",
        )
    }
    rows = []
    policies = sorted(frame["policy"].unique())
    for reference in ("greedy_cap2", "nominal_milp"):
        for policy in policies:
            if policy == reference:
                continue
            coverage = pivots["coverage"][policy] - pivots["coverage"][reference]
            churn = pivots["churn"][policy] - pivots["churn"][reference]
            regret = (
                pivots["constrained_regret_percentage_points"][policy]
                - pivots["constrained_regret_percentage_points"][reference]
            )
            negative = (
                pivots["negative_switch_fraction"][policy]
                - pivots["negative_switch_fraction"][reference]
            )
            rng = np.random.default_rng(20261130 + len(rows))
            coverage_boot = np.array([
                rng.choice(coverage.to_numpy(), len(coverage), replace=True).mean()
                for _ in range(10000)
            ])
            positive = int((coverage > 0).sum())
            equal = int(np.isclose(coverage, 0, rtol=0, atol=1e-12).sum())
            negative_count = int((coverage < 0).sum())
            sign = binomtest(
                positive,
                n=len(coverage) - equal,
                p=0.5,
                alternative="two-sided",
            )
            rows.append({
                "reference": reference,
                "policy": policy,
                "origins": len(coverage),
                "coverage_delta_mean": float(coverage.mean()),
                "coverage_delta_median": float(coverage.median()),
                "coverage_delta_ci95_low": float(np.quantile(coverage_boot, 0.025)),
                "coverage_delta_ci95_high": float(np.quantile(coverage_boot, 0.975)),
                "coverage_better_origins": positive,
                "coverage_worse_origins": negative_count,
                "coverage_sign_pvalue": float(sign.pvalue),
                "churn_delta_mean": float(churn.mean()),
                "regret_delta_mean": float(regret.mean()),
                "negative_switch_fraction_delta_mean": float(negative.mean()),
            })
    out = pd.DataFrame(rows)
    out.to_csv(output / "matched_ablation.csv", index=False, float_format="%.12g")
    manifest = {
        "run_id": args.run_id,
        "scope": "61-origin May/June development, matched origin comparisons only",
        "environment": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "pandas": pd.__version__,
            "scipy": __import__("scipy").__version__,
        },
        "source_metrics": str(args.source_metrics),
        "source_metrics_sha256": sha(args.source_metrics),
        "source_manifest_sha256": (
            sha(args.source_metrics.parent / "manifest.json")
            if (args.source_metrics.parent / "manifest.json").is_file() else None
        ),
        "code_sha256": sha(__file__),
    }
    manifest_path = output / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    manifest["output_sha256"] = {
        path.name: sha(path)
        for path in sorted(output.glob("*"))
        if path.name != "manifest.json"
    }
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    print(out.to_string(index=False))


if __name__ == "__main__":
    main()
