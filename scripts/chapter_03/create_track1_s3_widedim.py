#!/usr/bin/env python3
"""Create a semi-synthetic wide OD dimension while preserving every S3 key."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.dataset as ds
import pyarrow.parquet as pq


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def input_file_manifest(path: Path) -> list[dict[str, int | str]]:
    files = sorted(path.glob("*.parquet")) if path.is_dir() else [path]
    if not files:
        raise FileNotFoundError(f"No parquet files found at {path}")
    return [
        {"name": file.name, "bytes": file.stat().st_size, "sha256": sha256_file(file)}
        for file in files
    ]


def build_dimension(
    source: pa.Table,
    output: Path,
    target_bytes: int,
    seed: int,
) -> dict:
    rows = source.num_rows
    payload_bytes = max(1, target_bytes // rows - 64)
    schema = pa.schema(
        [
            ("PULocationID", pa.int32()),
            ("DOLocationID", pa.int32()),
            ("PU_Borough", pa.string()),
            ("DO_Borough", pa.string()),
            ("dim_payload", pa.binary()),
        ]
    )
    writer = pq.ParquetWriter(output, schema, compression="snappy")
    rng = np.random.default_rng(seed)
    try:
        for start in range(0, rows, 4096):
            stop = min(start + 4096, rows)
            batch_size = stop - start
            raw_payload = rng.bytes(batch_size * payload_bytes)
            payload = [
                raw_payload[offset : offset + payload_bytes]
                for offset in range(0, len(raw_payload), payload_bytes)
            ]
            writer.write_table(
                pa.Table.from_arrays(
                    [
                        source["PULocationID"].slice(start, batch_size),
                        source["DOLocationID"].slice(start, batch_size),
                        source["PU_Borough"].slice(start, batch_size),
                        source["DO_Borough"].slice(start, batch_size),
                        pa.array(payload, type=pa.binary()),
                    ],
                    schema=schema,
                )
            )
    finally:
        writer.close()

    return {
        "target_parquet_bytes": target_bytes,
        "actual_parquet_bytes": output.stat().st_size,
        "rows": rows,
        "payload_bytes_per_row": payload_bytes,
        "path": output.name,
        "sha256": sha256_file(output),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--target-mib", type=int, nargs="+", required=True)
    parser.add_argument("--seed", type=int, default=20261204)
    args = parser.parse_args()
    if any(value <= 0 for value in args.target_mib):
        parser.error("--target-mib values must be positive")

    repo_root = args.repo_root.resolve()
    source_path = repo_root / "data/benchmarks/scaling/s3_jan_may/od_matrix"
    facts_path = repo_root / "data/benchmarks/scaling/s3_jan_may/silver"
    source_manifest_path = repo_root / "data/benchmarks/scaling/s3_jan_may/s5_input_manifest.json"
    hotspot_path = repo_root / "data/benchmarks/scaling/s3_jan_may/hotspots_p95_pu"
    if not facts_path.is_dir() or not source_manifest_path.is_file():
        raise FileNotFoundError("The frozen Jan-May S3 fact data or its input manifest is missing.")
    args.output.mkdir(parents=True, exist_ok=False)

    source = ds.dataset(str(source_path), format="parquet").to_table(
        columns=["PULocationID", "DOLocationID", "PU_Borough", "DO_Borough"]
    )
    if source.num_rows != 63_572:
        raise ValueError(f"S3 OD row count changed: expected 63,572, got {source.num_rows}")
    keys = list(zip(source["PULocationID"].to_pylist(), source["DOLocationID"].to_pylist()))
    if len(set(keys)) != len(keys) or any(pu is None or do is None for pu, do in keys):
        raise ValueError("S3 OD must retain unique, non-null composite keys.")
    hotspot_ids = sorted(
        int(value)
        for value in ds.dataset(str(hotspot_path), format="parquet")
        .to_table(columns=["PULocationID"])["PULocationID"]
        .to_pylist()
    )
    if not hotspot_ids or not set(hotspot_ids).issubset(set(source["PULocationID"].to_pylist())):
        raise ValueError("S3 pickup P95 hotspot artifact is empty or references absent OD pickup IDs.")

    source_manifest = json.loads(source_manifest_path.read_text(encoding="utf-8"))
    if source_manifest.get("total_rows") != 101_263_728:
        raise ValueError("S3 Silver manifest row count does not match the frozen 101,263,728 rows.")
    dimensions = {}
    for index, target_mib in enumerate(args.target_mib):
        label = f"{target_mib}mib"
        dimensions[label] = build_dimension(
            source,
            args.output / f"nd3_widedim_{label}.parquet",
            target_mib * 1024 * 1024,
            args.seed + index,
        )

    fact_sha = sha256_file(source_manifest_path)
    container_fact_path = "/opt/spark/data/benchmarks/scaling/s3_jan_may/silver"
    dimension_manifest = {}
    cells = []
    for label, detail in dimensions.items():
        dimension_manifest[label] = {**detail, "path": detail["path"]}
        cells.append(
            {
                "cell_id": f"nd3_s3_{label}",
                "split": "development",
                "fact_rows": 101_263_728,
                "zipf_exponent": "empirical_s3",
                "dimension_target_bytes": detail["target_parquet_bytes"],
                "dimension_actual_parquet_bytes": detail["actual_parquet_bytes"],
                "fact_path": container_fact_path,
                "dimension_path": detail["path"],
                "hotspot_path": "/opt/spark/data/benchmarks/scaling/s3_jan_may/hotspots_p95_pu",
                "hotspot_pickup_ids": hotspot_ids,
            }
        )

    manifest = {
        "protocol": "track1_nd3_widedim_s3",
        "run_id": args.output.resolve().parent.name,
        "dataset_classification": "semi-synthetic dimension; observed S3 composite keys preserved",
        "seed": args.seed,
        "facts": {
            "s3_101m": {
                "path": container_fact_path,
                "rows": source_manifest["total_rows"],
                "sha256": fact_sha,
            }
        },
        "dimensions": dimension_manifest,
        "cells": cells,
        "source_silver": {
            "path_in_container": container_fact_path,
            "rows": source_manifest["total_rows"],
            "manifest_sha256": fact_sha,
            "files": input_file_manifest(facts_path),
        },
        "source_od": {
            "path_in_container": "/opt/spark/data/benchmarks/scaling/s3_jan_may/od_matrix",
            "rows": source.num_rows,
            "unique_composite_keys": len(set(keys)),
            "files": input_file_manifest(source_path),
            "hotspot_path_in_container": "/opt/spark/data/benchmarks/scaling/s3_jan_may/hotspots_p95_pu",
            "hotspot_pickup_ids": hotspot_ids,
        },
        "dimension_files": dimensions,
        "warning": "Parquet size is not in-memory broadcast size; use BroadcastExchange SQL metrics for JVM data size.",
    }
    manifest_path = args.output / "s3_widedim_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps({"manifest": str(manifest_path), "dimensions": dimensions}, indent=2))


if __name__ == "__main__":
    main()
