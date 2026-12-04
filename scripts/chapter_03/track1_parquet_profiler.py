#!/usr/bin/env python3
"""Profile Parquet inputs from footers and at most two deterministic row groups."""
from __future__ import annotations

import math
import time
from collections import Counter
from pathlib import Path
from typing import Any

import pyarrow.parquet as pq


def parquet_files(path: Path) -> list[Path]:
    files = sorted(path.rglob("*.parquet")) if path.is_dir() else [path]
    if not files:
        raise FileNotFoundError(f"No parquet files found at {path}")
    return files


def row_group_inventory(files: list[Path]) -> tuple[int, list[dict[str, Any]]]:
    total_bytes = 0
    groups = []
    for file_path in files:
        parquet = pq.ParquetFile(file_path)
        total_bytes += file_path.stat().st_size
        for index in range(parquet.metadata.num_row_groups):
            groups.append(
                {
                    "path": file_path,
                    "row_group": index,
                    "rows": parquet.metadata.row_group(index).num_rows,
                }
            )
    return total_bytes, groups


def sample_row_groups(groups: list[dict[str, Any]], limit: int = 2) -> list[dict[str, Any]]:
    if not groups:
        return []
    count = min(limit, len(groups))
    if count == 2:
        return [groups[0], groups[-1]]
    selected_indices = sorted(
        {
            min(len(groups) - 1, math.floor((index + 0.5) * len(groups) / count))
            for index in range(count)
        }
    )
    return [groups[index] for index in selected_indices]


def read_key_sample(groups: list[dict[str, Any]]) -> tuple[Counter[int], list[dict[str, Any]]]:
    counts: Counter[int] = Counter()
    evidence = []
    for group in sample_row_groups(groups):
        table = pq.ParquetFile(group["path"]).read_row_group(
            group["row_group"], columns=["PULocationID"]
        )
        values = [int(value) for value in table["PULocationID"].to_pylist() if value is not None]
        counts.update(values)
        evidence.append(
            {
                "file": group["path"].name,
                "row_group": group["row_group"],
                "footer_rows": group["rows"],
                "sampled_rows": len(values),
            }
        )
    return counts, evidence


def profile_inputs(fact_path: Path, dimension_path: Path) -> dict[str, Any]:
    started = time.perf_counter()
    fact_files = parquet_files(fact_path)
    dimension_files = parquet_files(dimension_path)
    fact_bytes, fact_groups = row_group_inventory(fact_files)
    dimension_bytes, dimension_groups = row_group_inventory(dimension_files)
    fact_rows = sum(int(group["rows"]) for group in fact_groups)
    dimension_rows = sum(int(group["rows"]) for group in dimension_groups)
    fact_counts, fact_sample_groups = read_key_sample(fact_groups)
    dimension_counts, dimension_sample_groups = read_key_sample(dimension_groups)

    top_count = max(1, math.ceil(len(fact_counts) * 0.05)) if fact_counts else 0
    sampled_hot_ids = [
        key
        for key, _ in sorted(fact_counts.items(), key=lambda item: (-item[1], item[0]))[:top_count]
    ]
    fact_sample_rows = sum(fact_counts.values())
    hot_key_row_share = (
        sum(fact_counts[key] for key in sampled_hot_ids) / fact_sample_rows
        if fact_sample_rows
        else None
    )
    dimension_sample_rows = sum(dimension_counts.values())
    sampled_hot_dimension_rows = sum(
        count for key, count in dimension_counts.items() if key in set(sampled_hot_ids)
    )
    hot_dimension_row_share = (
        sampled_hot_dimension_rows / dimension_sample_rows
        if dimension_sample_rows
        else 0.0
    )
    return {
        "dimension_parquet_bytes": dimension_bytes,
        "dimension_rows_from_footers": dimension_rows,
        "fact_parquet_bytes": fact_bytes,
        "fact_rows_from_footers": fact_rows,
        "sampled_hotspot_pickup_ids": sampled_hot_ids,
        "hot_key_row_share": hot_key_row_share,
        "hot_dimension_row_share": hot_dimension_row_share,
        "estimated_hot_dimension_parquet_bytes": round(dimension_bytes * hot_dimension_row_share),
        "fact_sample_rows": fact_sample_rows,
        "dimension_sample_rows": dimension_sample_rows,
        "fact_sample_row_groups": fact_sample_groups,
        "dimension_sample_row_groups": dimension_sample_groups,
        "profile_wall_seconds": round(time.perf_counter() - started, 6),
        "profile_method": "footer inventory plus at most two evenly spaced row groups per input",
    }


if __name__ == "__main__":
    import argparse
    import json

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fact", type=Path, required=True)
    parser.add_argument("--dimension", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    profile = profile_inputs(args.fact, args.dimension)
    args.output.write_text(json.dumps(profile, indent=2), encoding="utf-8")
    print(json.dumps(profile, indent=2))
