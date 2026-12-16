#!/usr/bin/env python3
"""WP-D2: Zero-Scan O(1) Parquet Metadata Cost Advisor (no row-group decompression)."""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import pyarrow.parquet as pq


def parquet_files(path: Path) -> list[Path]:
    files = sorted(path.rglob("*.parquet")) if path.is_dir() else [path]
    if not files:
        raise FileNotFoundError(f"No parquet files found at {path}")
    return files


def zero_scan_profile(fact_path: Path, dimension_path: Path) -> dict[str, Any]:
    """Read ONLY file stat sizes and Parquet footers (zero row-group data reads)."""
    t0 = time.perf_counter()
    fact_files = parquet_files(fact_path)
    dim_files = parquet_files(dimension_path)

    fact_bytes = 0
    fact_rows = 0
    fact_uncompressed = 0
    for fp in fact_files:
        fact_bytes += fp.stat().st_size
        md = pq.read_metadata(fp)
        fact_rows += int(md.num_rows)
        for rg in range(md.num_row_groups):
            fact_uncompressed += int(md.row_group(rg).total_byte_size)

    dim_bytes = 0
    dim_rows = 0
    dim_uncompressed = 0
    for dp in dim_files:
        dim_bytes += dp.stat().st_size
        md = pq.read_metadata(dp)
        dim_rows += int(md.num_rows)
        for rg in range(md.num_row_groups):
            dim_uncompressed += int(md.row_group(rg).total_byte_size)

    elapsed = time.perf_counter() - t0
    return {
        "fact_parquet_bytes": fact_bytes,
        "fact_rows_from_footers": fact_rows,
        "fact_uncompressed_bytes": fact_uncompressed,
        "dimension_parquet_bytes": dim_bytes,
        "dimension_rows_from_footers": dim_rows,
        "dimension_uncompressed_bytes": dim_uncompressed,
        "profile_wall_seconds": round(elapsed, 6),
        "profile_method": "zero_scan_parquet_footer_metadata_only",
    }


def decide_zero_scan(
    profile: dict[str, Any],
    *,
    slope: float,
    intercept: float,
    effective_safe_limit_bytes: int,
    fallback_strategy: str = "AQE-Skew",
) -> dict[str, Any]:
    est_jvm = slope * float(profile["dimension_parquet_bytes"]) + intercept
    if est_jvm <= float(effective_safe_limit_bytes):
        chosen = "Forced-Broadcast"
        reason = "estimated_jvm_within_safe_broadcast_limit"
    else:
        chosen = fallback_strategy
        reason = "estimated_jvm_exceeds_safe_broadcast_limit_avoid_memory_guard"
    return {
        "chosen_strategy": chosen,
        "estimated_broadcast_jvm_bytes": round(est_jvm, 2),
        "effective_safe_limit_bytes": int(effective_safe_limit_bytes),
        "reason": reason,
    }


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fact", type=Path, required=True)
    parser.add_argument("--dimension", type=Path, required=True)
    parser.add_argument("--protocol", type=Path, required=True)
    args = parser.parse_args()
    spec = json.loads(args.protocol.read_text(encoding="utf-8"))["dev_calibrated_model"]
    prof = zero_scan_profile(args.fact, args.dimension)
    dec = decide_zero_scan(
        prof,
        slope=float(spec["slope"]),
        intercept=float(spec["intercept"]),
        effective_safe_limit_bytes=int(spec["effective_safe_limit_bytes"]),
        fallback_strategy=str(spec["fallback_safe_strategy"]),
    )
    print(json.dumps({"profile": prof, "decision": dec}, indent=2))
