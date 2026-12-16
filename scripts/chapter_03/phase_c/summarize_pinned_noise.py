#!/usr/bin/env python3
"""Summarize pinned-affinity versus unpinned same-plan noise evidence."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path


def _read_summary(run_dir: Path) -> dict:
    return json.loads((run_dir / "audit" / "summary.json").read_text())


def _cpu_evidence(run_dir: Path) -> dict[str, dict[str, str]]:
    evidence = {}
    for path in sorted(run_dir.glob("*_cpu_stat.txt")):
        container = path.name.removesuffix("_cpu_stat.txt")
        values = {}
        for line in path.read_text().splitlines():
            if ":" in line:
                key, value = line.split(":", 1)
                if key.strip() == "Cpus_allowed_list":
                    values["Cpus_allowed_list"] = value.strip()
            else:
                parts = line.split()
                if len(parts) == 2 and parts[0] in ("nr_throttled", "throttled_usec"):
                    values[parts[0]] = parts[1]
        evidence[container] = values
    return evidence


def summarize(pinned: Path, unpinned: Path, output: Path) -> dict:
    pinned_summary = _read_summary(pinned)
    unpinned_summary = _read_summary(unpinned)
    pinned_median = float(pinned_summary["median_abs_y_div_x_minus_1_pct"])
    unpinned_median = float(unpinned_summary["median_abs_y_div_x_minus_1_pct"])
    pinned_max = float(pinned_summary["max_abs_pct"])
    unpinned_max = float(unpinned_summary["max_abs_pct"])
    report = {
        "protocol": "DETOUR-WP-M1-PINNED-AFFINITY",
        "scope": "same host and same input; process-affinity fallback because rootless Podman rejected container cpuset",
        "pinned": {
            "run_dir": str(pinned),
            "summary": pinned_summary,
            "cpu_evidence": _cpu_evidence(pinned),
        },
        "unpinned": {
            "run_dir": str(unpinned),
            "summary": unpinned_summary,
        },
        "comparison": {
            "median_abs_pct_pinned": pinned_median,
            "median_abs_pct_unpinned": unpinned_median,
            "median_reduction_pct": (unpinned_median - pinned_median) / unpinned_median * 100,
            "max_abs_pct_pinned": pinned_max,
            "max_abs_pct_unpinned": unpinned_max,
            "max_reduction_pct": (unpinned_max - pinned_max) / unpinned_max * 100,
        },
        "legacy_plan_reference": {
            "median_abs_pct": 4.63,
            "max_abs_pct": 10.80,
            "note": "Reference from the pre-run plan; not a newly replayed baseline",
        },
    }
    output.mkdir(parents=True, exist_ok=True)
    (output / "comparison.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    with (output / "comparison.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(
            stream,
            fieldnames=[
                "variant",
                "median_abs_y_div_x_minus_1_pct",
                "max_abs_pct",
                "actions",
                "blocks",
            ],
        )
        writer.writeheader()
        writer.writerow(
            {
                "variant": "pinned_process_affinity",
                "median_abs_y_div_x_minus_1_pct": pinned_median,
                "max_abs_pct": pinned_max,
                "actions": pinned_summary["actions"],
                "blocks": pinned_summary["blocks"],
            }
        )
        writer.writerow(
            {
                "variant": "unpinned",
                "median_abs_y_div_x_minus_1_pct": unpinned_median,
                "max_abs_pct": unpinned_max,
                "actions": unpinned_summary["actions"],
                "blocks": unpinned_summary["blocks"],
            }
        )
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pinned", type=Path, required=True)
    parser.add_argument("--unpinned", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    print(json.dumps(summarize(args.pinned, args.unpinned, args.output), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
