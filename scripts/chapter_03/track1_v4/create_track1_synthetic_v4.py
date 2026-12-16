#!/usr/bin/env python3
"""Generate Track 1's frozen 18-cell synthetic join grid and input manifest."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq


ZIPF_LEVELS = ((0.8, "z0_8"), (1.4, "z1_4"), (2.0, "z2_0"))
FACT_LEVELS = ((5_000_000, "5m"), (10_000_000, "10m"))
DIMENSION_LEVELS = (
    (5 * 1024 * 1024, "5mib"),
    (25 * 1024 * 1024, "25mib"),
    (60 * 1024 * 1024, "60mib"),
)
PAYLOAD_BYTES = 256
PARQUET_BATCH_ROWS = 8192


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def fact_hotspots(counts: np.ndarray) -> tuple[list[int], int]:
    threshold = int(np.sort(counts)[math.ceil(0.95 * len(counts)) - 1])
    return (np.flatnonzero(counts >= threshold) + 1).astype(int).tolist(), threshold


def write_fact(path: Path, row_count: int, exponent: float, seed: int) -> dict:
    rng = np.random.default_rng(seed)
    ranks = np.arange(1, 257, dtype=np.float64)
    weights = ranks ** (-exponent)
    pickup = rng.choice(
        np.arange(1, 257, dtype=np.int32),
        row_count,
        p=weights / weights.sum(),
    )
    seconds = rng.integers(0, 86400, row_count, dtype=np.int64)
    base = np.datetime64("2026-01-15T00:00:00", "s")
    table = pa.table(
        {
            "PULocationID": pickup,
            "DOLocationID": np.ones(row_count, dtype=np.int32),
            "pickup_datetime": base + seconds.astype("timedelta64[s]"),
            "dropoff_datetime": base + (seconds + 600).astype("timedelta64[s]"),
            "trip_miles": rng.uniform(0.5, 25.0, row_count),
            "base_passenger_fare": rng.uniform(2.0, 90.0, row_count),
        }
    )
    pq.write_table(table, path, compression="snappy")
    counts = np.bincount(pickup, minlength=257)[1:]
    hotspots, threshold = fact_hotspots(counts)
    return {
        "rows": row_count,
        "zipf_exponent": exponent,
        "hotspot_pickup_ids": hotspots,
        "p95_threshold_rows": threshold,
        "hotspot_trip_share": float(counts[np.asarray(hotspots) - 1].sum() / row_count),
        "path": path.name,
        "bytes": path.stat().st_size,
        "sha256": sha256_file(path),
    }


def write_dimension(path: Path, target_bytes: int, seed: int) -> dict:
    row_count = max(257, target_bytes // (PAYLOAD_BYTES + 16))
    schema = pa.schema(
        [
            ("PULocationID", pa.int32()),
            ("DOLocationID", pa.int32()),
            ("PU_Borough", pa.string()),
            ("DO_Borough", pa.string()),
            ("dim_payload", pa.binary()),
        ]
    )
    writer = pq.ParquetWriter(path, schema, compression="snappy")
    rng = np.random.default_rng(seed)
    try:
        for start in range(0, row_count, PARQUET_BATCH_ROWS):
            stop = min(start + PARQUET_BATCH_ROWS, row_count)
            ids = np.arange(start + 1, stop + 1, dtype=np.int32)
            boroughs = [f"PU_{int(value):08d}" for value in ids]
            raw_payload = rng.bytes((stop - start) * PAYLOAD_BYTES)
            payload = [
                raw_payload[offset : offset + PAYLOAD_BYTES]
                for offset in range(0, len(raw_payload), PAYLOAD_BYTES)
            ]
            writer.write_table(
                pa.Table.from_arrays(
                    [
                        pa.array(ids),
                        pa.array(np.ones(stop - start, dtype=np.int32)),
                        pa.array(boroughs),
                        pa.array(["DO"] * (stop - start)),
                        pa.array(payload, type=pa.binary()),
                    ],
                    schema=schema,
                )
            )
    finally:
        writer.close()

    return {
        "rows": row_count,
        "matched_key_rows": 256,
        "target_parquet_bytes": target_bytes,
        "actual_parquet_bytes": path.stat().st_size,
        "path": path.name,
        "sha256": sha256_file(path),
        "payload_column": "dim_payload",
        "payload_bytes_per_row": PAYLOAD_BYTES,
    }


def build_manifest(output: Path, seed: int, fact_rows: tuple[int, ...]) -> dict:
    dimensions: dict[int, dict] = {}
    for dimension_index, (target_bytes, label) in enumerate(DIMENSION_LEVELS):
        path = output / f"dimension_{label}.parquet"
        dimensions[dimension_index] = write_dimension(path, target_bytes, seed + 900 + dimension_index)

    cells = []
    facts: dict[str, dict] = {}
    hotspot_files = {}
    for zipf_index, (exponent, zipf_label) in enumerate(ZIPF_LEVELS):
        for dimension_index, (_, dimension_label) in enumerate(DIMENSION_LEVELS):
            for fact_index, row_count in enumerate(fact_rows):
                cell_id = f"{zipf_label}_{dimension_label}_{row_count // 1_000_000}m"
                fact_path = output / f"fact_{cell_id}.parquet"
                fact = write_fact(
                    fact_path,
                    row_count,
                    exponent,
                    seed + zipf_index * 100_000 + dimension_index * 1_000 + fact_index,
                )
                facts[cell_id] = fact
                hotspot_path = output / f"hotspots_{cell_id}.parquet"
                pq.write_table(
                    pa.table(
                        {
                            "PULocationID": np.asarray(
                                fact["hotspot_pickup_ids"], dtype=np.int32
                            )
                        }
                    ),
                    hotspot_path,
                )
                hotspot_files[cell_id] = {
                    "path": hotspot_path.name,
                    "rows": len(fact["hotspot_pickup_ids"]),
                    "sha256": sha256_file(hotspot_path),
                }
                dim = dimensions[dimension_index]
                split = "held_out" if (zipf_index + dimension_index + fact_index) % 3 == 0 else "development"
                cells.append(
                    {
                        "cell_id": cell_id,
                        "zipf_exponent": exponent,
                        "fact_rows": row_count,
                        "dimension_target_bytes": DIMENSION_LEVELS[dimension_index][0],
                        "dimension_actual_parquet_bytes": dim["actual_parquet_bytes"],
                        "split": split,
                        "fact_path": fact["path"],
                        "dimension_path": dim["path"],
                        "hotspot_path": hotspot_path.name,
                        "hotspot_pickup_ids": fact["hotspot_pickup_ids"],
                    }
                )

    if len(cells) != 18 or sum(cell["split"] == "held_out" for cell in cells) != 6:
        raise AssertionError("The frozen design must contain 18 cells and exactly 6 held-out cells.")

    return {
        "protocol": "track1_synthetic_v4",
        "run_id": output.resolve().parent.name,
        "seed": seed,
        "design": {
            "zipf_exponents": [level[0] for level in ZIPF_LEVELS],
            "fact_rows": list(fact_rows),
            "dimension_target_bytes": [level[0] for level in DIMENSION_LEVELS],
            "dimension_payload_bytes_per_row": PAYLOAD_BYTES,
            "split_rule": "(zipf_index + dimension_index + fact_index) mod 3 == 0 is held_out",
            "development_cells": 12,
            "held_out_cells": 6,
        },
        "facts": facts,
        "dimensions": {
            DIMENSION_LEVELS[i][1]: item for i, item in dimensions.items()
        },
        "hotspots": hotspot_files,
        "cells": cells,
        "warning": "Parquet bytes are storage size only; JVM broadcast data size is measured from Spark SQL metrics per action.",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=20261204)
    parser.add_argument(
        "--fact-rows",
        type=int,
        nargs=2,
        default=[5_000_000, 10_000_000],
        metavar=("LOW", "HIGH"),
    )
    args = parser.parse_args()
    if args.fact_rows[0] <= 0 or args.fact_rows[1] <= args.fact_rows[0]:
        parser.error("--fact-rows must provide two positive increasing sizes")
    args.output.mkdir(parents=True, exist_ok=False)
    manifest = build_manifest(args.output, args.seed, tuple(args.fact_rows))
    manifest_path = args.output / "synthetic_v4_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(
        json.dumps(
            {
                "cells": len(manifest["cells"]),
                "development": manifest["design"]["development_cells"],
                "held_out": manifest["design"]["held_out_cells"],
                "dimensions": {
                    name: detail["actual_parquet_bytes"]
                    for name, detail in manifest["dimensions"].items()
                },
                "manifest": str(manifest_path),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
