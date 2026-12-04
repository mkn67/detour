#!/usr/bin/env python3
"""Fit and freeze the Track 1 v4 Advisor using development cells only."""
from __future__ import annotations

import argparse
import hashlib
import json
import statistics
import time
from pathlib import Path
from typing import Any

import numpy as np


BASE_STRATEGIES = (
    "SMJ",
    "AQE-Coalesce",
    "AQE-Skew",
    "Forced-Broadcast",
    "Salting-S8",
    "Partial-Broadcast-Direct",
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def linear_model(points: list[tuple[float, float]], label: str) -> dict[str, float]:
    unique_x = {x for x, _ in points}
    if len(unique_x) < 2:
        raise ValueError(f"Need at least two distinct measured sizes to fit {label}.")
    slope, intercept = np.polyfit(
        np.asarray([point[0] for point in points], dtype=float),
        np.asarray([point[1] for point in points], dtype=float),
        1,
    )
    predicted = slope * np.asarray([point[0] for point in points]) + intercept
    observed = np.asarray([point[1] for point in points])
    total = float(((observed - observed.mean()) ** 2).sum())
    residual = float(((observed - predicted) ** 2).sum())
    return {
        "slope": float(slope),
        "intercept": float(intercept),
        "r_squared": float(1 - residual / total) if total else 1.0,
        "training_points": len(points),
        "distinct_sizes": len(unique_x),
    }


def median_cell_times(
    cells: list[dict[str, Any]],
    records_by_cell: dict[str, list[dict[str, Any]]],
) -> dict[str, dict[str, float]]:
    result = {}
    for cell in cells:
        runs = records_by_cell[cell["cell_id"]]
        result[cell["cell_id"]] = {}
        for strategy in BASE_STRATEGIES:
            times = [
                float(row["wall_clock_seconds"])
                for row in runs
                if row.get("strategy") == strategy
                and row.get("run_type") == "MEASURED"
                and row.get("run_status") == "OK"
                and row.get("validation_status") == "PASS"
                and row.get("collector_status") == "OK"
            ]
            if not times:
                raise ValueError(f"No valid measured run for {cell['cell_id']} / {strategy}")
            result[cell["cell_id"]][strategy] = statistics.median(times)
    return result


def decision_for_cell(
    profile: dict[str, Any],
    full_model: dict[str, float],
    hot_model: dict[str, float],
    safe_limit: int,
    theta_hot: float,
) -> str:
    full_jvm = full_model["slope"] * profile["dimension_parquet_bytes"] + full_model["intercept"]
    hot_jvm = (
        hot_model["slope"] * profile["estimated_hot_dimension_parquet_bytes"]
        + hot_model["intercept"]
    )
    if full_jvm <= safe_limit:
        return "Forced-Broadcast"
    if (
        profile["sampled_hotspot_pickup_ids"]
        and hot_jvm <= safe_limit
        and profile["hot_key_row_share"] is not None
        and float(profile["hot_key_row_share"]) >= theta_hot
    ):
        return "Partial-Broadcast-Direct"
    return "AQE-Skew"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-root", type=Path, required=True)
    args = parser.parse_args()
    run_root = args.run_root.resolve()
    manifest_path = run_root / "inputs/synthetic_v4_manifest.json"
    boundary_path = run_root / "forced_broadcast_boundary.json"
    protocol_path = run_root / "track1_v4_protocol.json"
    output_path = run_root / "advisor_frozen.json"
    if output_path.exists():
        raise FileExistsError(f"Advisor rules already frozen: {output_path}")
    if not manifest_path.is_file() or not boundary_path.is_file() or not protocol_path.is_file():
        raise FileNotFoundError("Synthetic input manifest, protocol, or broadcast boundary evidence is missing.")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    protocol = json.loads(protocol_path.read_text(encoding="utf-8"))
    if protocol.get("development_complete") is not True:
        raise RuntimeError("The complete 12-cell development grid is required before freezing the Advisor.")
    if protocol.get("held_out_complete"):
        raise RuntimeError("Held-out cells have already been opened; refusing a post-hoc Advisor lock.")
    boundary = json.loads(boundary_path.read_text(encoding="utf-8"))
    safe_limit = int(boundary["safe_broadcast_limit_bytes"])
    if safe_limit <= 0 or boundary.get("boundary_status") not in {
        "OOM_BRACKETED",
        "MEMORY_GUARD_BRACKETED",
        "CAPPED_NO_OOM",
    }:
        raise ValueError("Broadcast boundary evidence is not adequate for a safe physical threshold.")

    cells = [cell for cell in manifest["cells"] if cell["split"] == "development"]
    if len(cells) != 12:
        raise ValueError(f"Expected 12 development cells, found {len(cells)}")
    records_by_cell = {}
    full_points = []
    hot_points = []
    for cell in cells:
        cell_dir = run_root / "grid/development" / cell["cell_id"]
        records = read_jsonl(cell_dir / "run_records.jsonl")
        measured = [row for row in records if row.get("run_type") == "MEASURED"]
        expected_runs = len(BASE_STRATEGIES) * int(protocol["iterations_per_strategy"])
        if len(measured) != expected_runs:
            raise ValueError(f"Incomplete run record set for {cell['cell_id']}: {len(measured)} / {expected_runs}")
        if any(
            row.get("run_status") != "OK"
            or row.get("validation_status") != "PASS"
            or row.get("collector_status") != "OK"
            for row in measured
        ):
            raise ValueError(f"Development cell contains failed measurement or correctness: {cell['cell_id']}")
        records_by_cell[cell["cell_id"]] = records
        profile = json.loads((cell_dir / "input_profile.json").read_text(encoding="utf-8"))
        cell_dimension_bytes = int(profile["dimension_parquet_bytes"])
        for row in measured:
            if row["strategy"] == "Forced-Broadcast":
                value = row.get("broadcast_data_size_bytes")
                if value is not None:
                    full_points.append((cell_dimension_bytes, float(value)))
            if row["strategy"] == "Partial-Broadcast-Direct":
                value = row.get("broadcast_data_size_bytes")
                if value is not None:
                    hot_points.append(
                        (
                            float(profile["estimated_hot_dimension_parquet_bytes"]),
                            float(value),
                        )
                    )

    full_model = linear_model(full_points, "full dimension JVM size")
    hot_model = linear_model(hot_points, "hot dimension JVM size")
    timings = median_cell_times(cells, records_by_cell)
    fixed_policies = {
        f"Always-{strategy}": {cell["cell_id"]: strategy for cell in cells}
        for strategy in BASE_STRATEGIES
    }
    fixed_policies["Full-size-gate-Forced-else-AQE"] = {
        cell["cell_id"]: (
            "Forced-Broadcast"
            if full_model["slope"]
            * json.loads(
                (run_root / "grid/development" / cell["cell_id"] / "input_profile.json").read_text()
            )["dimension_parquet_bytes"]
            + full_model["intercept"]
            <= safe_limit
            else "AQE-Skew"
        )
        for cell in cells
    }
    profile_seconds = {
        cell["cell_id"]: float(
            json.loads(
                (run_root / "grid/development" / cell["cell_id"] / "input_profile.json").read_text()
            )["profile_wall_seconds"]
        )
        for cell in cells
    }
    fixed_e2e = {}
    for policy, choices in fixed_policies.items():
        per_cell = [
            timings[cell["cell_id"]][choices[cell["cell_id"]]] + profile_seconds[cell["cell_id"]]
            for cell in cells
        ]
        fixed_e2e[policy] = {"median_seconds": statistics.median(per_cell), "per_cell_seconds": per_cell}
    best_fixed_policy = min(fixed_e2e, key=lambda key: fixed_e2e[key]["median_seconds"])

    theta_candidates = sorted(
        {
            0.0,
            1.0,
            *(
                float(
                    json.loads(
                        (run_root / "grid/development" / cell["cell_id"] / "input_profile.json").read_text()
                    )["hot_key_row_share"]
                )
                for cell in cells
                if json.loads(
                    (run_root / "grid/development" / cell["cell_id"] / "input_profile.json").read_text()
                )["hot_key_row_share"] is not None
            ),
        }
    )
    theta_results = []
    for theta in theta_candidates:
        per_cell = []
        choices = {}
        for cell in cells:
            profile = json.loads(
                (run_root / "grid/development" / cell["cell_id"] / "input_profile.json").read_text()
            )
            chosen = decision_for_cell(profile, full_model, hot_model, safe_limit, theta)
            choices[cell["cell_id"]] = chosen
            per_cell.append(
                timings[cell["cell_id"]][chosen] + profile_seconds[cell["cell_id"]]
            )
        theta_results.append(
            {
                "theta_hot": theta,
                "median_e2e_seconds": statistics.median(per_cell),
                "choices": choices,
                "per_cell_e2e_seconds": per_cell,
            }
        )
    selected = min(theta_results, key=lambda item: (item["median_e2e_seconds"], item["theta_hot"]))

    lock = {
        "frozen": True,
        "frozen_before_held_out": True,
        "frozen_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "run_id": run_root.name,
        "input_manifest_sha256": sha256_file(manifest_path),
        "development_protocol_sha256": sha256_file(protocol_path),
        "broadcast_boundary_sha256": sha256_file(boundary_path),
        "development_cells": [cell["cell_id"] for cell in cells],
        "safe_broadcast_limit_bytes": safe_limit,
        "broadcast_boundary_status": boundary["boundary_status"],
        "safe_broadcast_limit_source": boundary["limit_interpretation"],
        "full_dimension_model": full_model,
        "hot_dimension_model": hot_model,
        "theta_hot": selected["theta_hot"],
        "physical_decision_threshold_count": 2,
        "rule": [
            "If estimated full-dimension JVM bytes <= safe_broadcast_limit_bytes: Forced-Broadcast.",
            "Else, if estimated hot-dimension JVM bytes <= safe_broadcast_limit_bytes and sampled hot_key_row_share >= theta_hot: Partial-Broadcast-Direct.",
            "Else: AQE-Skew.",
        ],
        "best_fixed_rule_development": best_fixed_policy,
        "best_fixed_rule_median_e2e_seconds": fixed_e2e[best_fixed_policy]["median_seconds"],
        "fixed_rule_development_medians": {
            key: value["median_seconds"] for key, value in fixed_e2e.items()
        },
        "theta_candidate_development_results": theta_results,
        "no_held_out_metrics_read": True,
    }
    output_path.write_text(json.dumps(lock, indent=2), encoding="utf-8")
    print(json.dumps(lock, indent=2))


if __name__ == "__main__":
    main()
