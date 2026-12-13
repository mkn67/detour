#!/usr/bin/env python3
"""Download NYC TLC 2026 (HVFHV & Yellow Taxi) Parquet files with SHA-256 verification
and optionally export compact 24x263 hourly-zone panels (~4-5 MB total) for fast artifact evaluation.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import urllib.request
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

REPO_ROOT = Path(__file__).resolve().parents[4]
BASE_URL = "https://d37ci6vzurychx.cloudfront.net/trip-data"

YELLOW_SHA256: dict[str, str] = {
    "yellow_tripdata_2026-01.parquet": "8b3933fe6f0d7b6d8826613c0dd724edc680ff7c49e2bd4c7635c05102728637",
    "yellow_tripdata_2026-02.parquet": "5352ca800f29c40a221ed5b0c6392c451fde7fcd236a73651bd5aea74713a26c",
    "yellow_tripdata_2026-03.parquet": "d7af794a7ac06cbbb5afb4d1df9e86d84f2e878584de708ff2ffca4bd7d234d9",
    "yellow_tripdata_2026-04.parquet": "e03b82d5722a6b21d4fbce011afd8837495202c0b5db77ff0d8d15dd80834ba8",
    "yellow_tripdata_2026-05.parquet": "9aa5a1609e2bf07d9051b7d530de05b1019e12a560ecb2c59c137c8b3a8b6750",
    "yellow_tripdata_2026-06.parquet": "f340c62a18885c56176433c9db28e97d0a8a14e6e49869276ad8afb20ebf088b",
    "yellow_tripdata_2026-07.parquet": "3260bb629c2f334055f8a566cbb02c15476b15120c45d7ad0aae46fc4bb06612",
    "yellow_tripdata_2026-08.parquet": "6683a025443afcbb28ac4f238fcbb6334767dc69fab4a16b1eb16a78dcd013cd",
    "yellow_tripdata_2026-09.parquet": "32d8d883e3fb9c0d681f4d47b205afe0fcb2a4830739673b4dd3bafbac9b0086",
}

HVFHV_SHA256: dict[str, str] = {
    "fhvhv_tripdata_2026-01.parquet": "d7cdc852912fd7864166448a93cb40d7d6b09f136057b10ae31e9bb53d59c6f2",
    "fhvhv_tripdata_2026-02.parquet": "7f3c6737ed9a65884c9867ac2b8e05e358e56b42ecaf6d43f8009d40a9fce5c2",
    "fhvhv_tripdata_2026-03.parquet": "0f63d67cb9253b5a818cc4a1b2ddaf3a79955a6bf31c7577c53ff97fa040a262",
    "fhvhv_tripdata_2026-04.parquet": "15525aea9f82d55b885c6053414054e63f4c9abb3cdc44d78120a77d3aecc92b",
    "fhvhv_tripdata_2026-05.parquet": "e2b633a5be2280da537b4138f5bcb198eb04a6d3c2ef6bf7bd647f5b2c995287",
    "fhvhv_tripdata_2026-06.parquet": "300f8dccfae9025383deeec3c1daecf6c16653615dbdcfec8d77a76804314f48",
    "fhvhv_tripdata_2026-07.parquet": "8da280d9d23813aae02a6e1d1d1caa8b96eb5e8d38efcbc9a570faf1e418f5a8",
    "fhvhv_tripdata_2026-08.parquet": "0015770b14420035b9c7708091b765eb59d70f25cd7d663d2462194208a198f6",
    "fhvhv_tripdata_2026-09.parquet": "b146f2cff09b004395b0fb22cea74e2e2ea7932982969949d859a6d6d9064376",
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_or_download(
    target_dir: Path,
    checksums: dict[str, str],
    *,
    verify_only: bool = False,
) -> list[dict[str, Any]]:
    target_dir.mkdir(parents=True, exist_ok=True)
    records: list[dict[str, Any]] = []
    for name, expected_sha in sorted(checksums.items()):
        dest = target_dir / name
        if not dest.is_file():
            if verify_only:
                raise FileNotFoundError(f"Missing expected TLC file: {dest}")
            url = f"{BASE_URL}/{name}"
            print(f"Downloading {url} -> {dest}", file=sys.stderr)
            tmp = dest.with_suffix(".parquet.part")
            urllib.request.urlretrieve(url, tmp)
            tmp.replace(dest)
        actual_sha = sha256_file(dest)
        if actual_sha != expected_sha:
            raise RuntimeError(
                f"SHA-256 mismatch for {dest}: expected {expected_sha}, got {actual_sha}"
            )
        records.append(
            {
                "file": name,
                "path": str(dest),
                "bytes": dest.stat().st_size,
                "sha256": actual_sha,
            }
        )
    return records


def build_compact_yellow_panel(raw_yellow_dir: Path, out_parquet: Path) -> dict[str, Any]:
    """Aggregate yellow_tripdata_2026-01..09.parquet into canonical (local_timestamp, zone_id, snapshot_count) panel."""
    start_ts = pd.Timestamp("2026-01-01 00:00:00")
    end_ts = pd.Timestamp("2026-10-01 00:00:00")
    counts: dict[pd.Timestamp, np.ndarray] = {}
    hour_seen: dict[pd.Timestamp, set[int]] = {}
    raw_rows = 0
    valid_rows = 0

    for m in range(1, 10):
        fpath = raw_yellow_dir / f"yellow_tripdata_2026-{m:02d}.parquet"
        if not fpath.is_file():
            raise FileNotFoundError(fpath)
        df = pq.read_table(fpath, columns=["tpep_pickup_datetime", "PULocationID"]).to_pandas()
        raw_rows += len(df)
        ts = pd.to_datetime(df["tpep_pickup_datetime"], errors="coerce")
        pu = pd.to_numeric(df["PULocationID"], errors="coerce")
        mask = ts.notna() & (ts >= start_ts) & (ts < end_ts) & pu.notna() & (pu >= 1) & (pu <= 263)
        sub = pd.DataFrame(
            {
                "day": ts[mask].dt.normalize(),
                "hour": ts[mask].dt.hour.astype(np.int16),
                "zone_idx": (pu[mask].astype(np.int32) - 1),
            }
        )
        valid_rows += len(sub)
        for (day, hr, zidx), cnt in sub.groupby(["day", "hour", "zone_idx"]).size().items():
            day_ts = pd.Timestamp(day).normalize()
            if day_ts not in counts:
                counts[day_ts] = np.zeros((24, 263), dtype=np.int64)
                hour_seen[day_ts] = set()
            counts[day_ts][int(hr), int(zidx)] += int(cnt)
            hour_seen[day_ts].add(int(hr))

    # Keep complete 24-hour days (skips DST 23h day 2026-03-08 consistently with protocol)
    complete_days = sorted(d for d, hrs in hour_seen.items() if len(hrs) == 24)
    ts_list: list[pd.Timestamp] = []
    zone_list: list[np.ndarray] = []
    cnt_list: list[np.ndarray] = []
    zones = np.arange(1, 264, dtype=np.int32)
    for d in complete_days:
        mat = counts[d]
        for hr in range(24):
            ts_list.extend([d + pd.Timedelta(hours=hr)] * 263)
            zone_list.append(zones)
            cnt_list.append(mat[hr])

    table = pa.table(
        {
            "local_timestamp": pa.array(ts_list, type=pa.timestamp("us")),
            "zone_id": pa.array(np.concatenate(zone_list), type=pa.int32()),
            "snapshot_count": pa.array(np.concatenate(cnt_list), type=pa.int64()),
        }
    )
    out_parquet.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(table, out_parquet, compression="zstd")
    return {
        "path": out_parquet.name,
        "bytes": out_parquet.stat().st_size,
        "sha256": sha256_file(out_parquet),
        "complete_days": len(complete_days),
        "rows": table.num_rows,
        "raw_rows_total": raw_rows,
        "valid_rows_total": valid_rows,
    }


def export_compact_panels(
    raw_yellow_dir: Path,
    hvfhv_panel_src: Path,
    export_dir: Path,
) -> dict[str, Any]:
    """Export lightweight (~4-5 MB total) HVFHV + Yellow 24x263 panels and SHA-256 manifest."""
    export_dir.mkdir(parents=True, exist_ok=True)
    if not hvfhv_panel_src.is_file():
        raise FileNotFoundError(
            f"Missing canonical HVFHV panel: {hvfhv_panel_src}. "
            "Run Stage D panel preparation or download raw HVFHV first."
        )
    hvf_out = export_dir / "hvfhv_2026_01_09_panel.parquet"
    hvf_out.write_bytes(hvfhv_panel_src.read_bytes())

    yel_out = export_dir / "yellow_2026_01_09_panel.parquet"
    yel_meta = build_compact_yellow_panel(raw_yellow_dir, yel_out)

    manifest = {
        "format": "compact-24x263-hourly-panel-v1",
        "hvfhv_panel": {
            "path": hvf_out.name,
            "bytes": hvf_out.stat().st_size,
            "sha256": sha256_file(hvf_out),
        },
        "yellow_panel": yel_meta,
        "total_bytes": hvf_out.stat().st_size + yel_out.stat().st_size,
    }
    (export_dir / "panel_checksums.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dataset",
        choices=("yellow", "hvfhv", "all"),
        default="yellow",
        help="Which raw TLC dataset(s) to verify/download.",
    )
    parser.add_argument("--raw-yellow-dir", type=Path, default=REPO_ROOT / "data/raw_yellow")
    parser.add_argument("--raw-hvfhv-dir", type=Path, default=REPO_ROOT / "data/raw")
    parser.add_argument(
        "--verify-only",
        action="store_true",
        help="Verify local files against SHA-256 without downloading.",
    )
    parser.add_argument(
        "--export-panels",
        type=Path,
        default=None,
        help="Export compact (~4-5 MB) HVFHV + Yellow 24x263 panels to this directory.",
    )
    parser.add_argument(
        "--hvfhv-panel-src",
        type=Path,
        default=REPO_ROOT / "data/benchmarks/alternative_pickup_hotspots/v3/stage_d_panel_20261130_01/panel.parquet",
    )
    args = parser.parse_args(argv)

    result: dict[str, Any] = {}
    if args.dataset in ("yellow", "all"):
        result["yellow"] = verify_or_download(
            args.raw_yellow_dir.resolve(), YELLOW_SHA256, verify_only=args.verify_only
        )
    if args.dataset in ("hvfhv", "all"):
        result["hvfhv"] = verify_or_download(
            args.raw_hvfhv_dir.resolve(), HVFHV_SHA256, verify_only=args.verify_only
        )
    if args.export_panels is not None:
        result["exported_panels"] = export_compact_panels(
            args.raw_yellow_dir.resolve(),
            args.hvfhv_panel_src.resolve(),
            args.export_panels.resolve(),
        )

    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
