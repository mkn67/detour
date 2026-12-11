#!/usr/bin/env python3
"""Build a development-only January hourly panel and reproduce the V1 pilot."""
import argparse
import csv
import datetime as dt
import hashlib
import json
from collections import defaultdict
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[4]


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(8 * 1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path, help="A new output directory")
    args = parser.parse_args()
    input_dir = ROOT / "data/silver/fhvhv_2026_01_clean.parquet"
    lookup = ROOT / "data/raw/taxi+_zone_lookup.csv"
    parts = sorted(input_dir.glob("*.parquet"))
    if not parts or not lookup.is_file():
        raise FileNotFoundError("January Silver files or zone lookup missing")
    args.output.mkdir(parents=True, exist_ok=False)
    con = duckdb.connect(config={"threads": 2})
    files = [str(p) for p in parts]
    schema = con.execute("DESCRIBE SELECT pickup_datetime, PULocationID FROM read_parquet(?)", [files]).fetchall()
    if schema[0][1] != "TIMESTAMP":
        raise ValueError(f"Timestamp semantics require review: {schema[0]}")
    total, eligible = con.execute("""
        SELECT count(*), count(*) FILTER (
          WHERE pickup_datetime >= TIMESTAMP '2026-01-01'
            AND pickup_datetime < TIMESTAMP '2026-02-01'
            AND PULocationID BETWEEN 1 AND 263)
        FROM read_parquet(?)
    """, [files]).fetchone()
    rows = con.execute("""
        SELECT date_trunc('hour', pickup_datetime) AS hour,
               PULocationID AS zone_id, count(*) AS trips
        FROM read_parquet(?)
        WHERE pickup_datetime >= TIMESTAMP '2026-01-01'
          AND pickup_datetime < TIMESTAMP '2026-02-01'
          AND PULocationID BETWEEN 1 AND 263
        GROUP BY ALL ORDER BY hour, zone_id
    """, [files]).fetchall()
    valid_zones = [int(row["LocationID"]) for row in csv.DictReader(lookup.open()) if 1 <= int(row["LocationID"]) <= 263]
    hours = defaultdict(dict)
    for hour, zone, count in rows:
        hours[hour][zone] = count
    if sum(count for _, _, count in rows) != eligible:
        raise AssertionError("Counts do not reconcile")
    # The V1 pilot used observed January zone IDs; retain that historical scope.
    pilot_zones = sorted({zone for _, zone, _ in rows})
    windows = sorted(hour for hour in hours if hour.day >= 8 and hour - dt.timedelta(days=7) in hours)
    covered = defaultdict(int)
    changes = defaultdict(int)
    prior = {}
    observed_total = 0
    for hour in windows:
        past = hours[hour - dt.timedelta(days=7)]
        observed = hours[hour]
        ranking = sorted(pilot_zones, key=lambda z: (-past.get(z, 0), z))
        for policy, cap in (("weekly_hourly", 10), ("weekly_cap_2", 2)):
            previous = prior.get(policy)
            if hour.hour == 0 or previous is None:
                selected = set(ranking[:10])
            else:
                selected = previous.copy()
                candidates = [z for z in ranking if z not in previous]
                removable = sorted(previous, key=lambda z: (past.get(z, 0), -z))
                for addition, removal in list(zip(candidates, removable))[:cap]:
                    if past.get(addition, 0) <= past.get(removal, 0):
                        break
                    selected.remove(removal)
                    selected.add(addition)
                changes[policy] += len(selected - previous)
            covered[policy] += sum(observed.get(z, 0) for z in selected)
            prior[policy] = selected
        observed_total += sum(observed.values())
    results = {policy: {"covered": covered[policy], "coverage_pct": covered[policy] * 100 / observed_total,
                        "changes": changes[policy]} for policy in covered}
    expected = {"weekly_hourly": (1296, 2176829), "weekly_cap_2": (988, 2174104)}
    pilot_matches = len(windows) == 576 and observed_total == 15933393 and all(
        (results[key]["changes"], results[key]["covered"]) == value for key, value in expected.items())
    out_path = str((args.output / "january_observed_zone_hour.parquet").resolve()).replace("'", "''")
    con.execute(f"COPY (SELECT date_trunc('hour', pickup_datetime) AS hour, PULocationID AS zone_id, count(*) AS trips FROM read_parquet(?) WHERE pickup_datetime >= TIMESTAMP '2026-01-01' AND pickup_datetime < TIMESTAMP '2026-02-01' AND PULocationID BETWEEN 1 AND 263 GROUP BY ALL) TO '{out_path}' (FORMAT PARQUET)", [files])
    manifest = {"status": "exploratory_development_only", "month": "2026-01", "timestamp_type": schema[0][1],
                "timezone": "source local-naive; not converted", "total_rows": total, "eligible_rows": eligible,
                "excluded_rows": total - eligible, "observed_zone_hour_rows": len(rows), "hours_observed": len(hours),
                "lookup_zone_count_1_263": len(valid_zones), "pilot_observed_zone_count": len(pilot_zones),
                "pilot_hours": len(windows), "pilot_total_trips": observed_total, "pilot_results": results,
                "pilot_matches_v1": pilot_matches, "source_files": [{"path": str(p), "size": p.stat().st_size, "sha256": sha256(p)} for p in parts],
                "lookup_sha256": sha256(lookup), "script_sha256": sha256(Path(__file__)), "duckdb_version": duckdb.__version__,
                "limits": "Observed rows only; zero/missing and DST remain unresolved; not a complete V2 panel."}
    (args.output / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps(manifest, indent=2, ensure_ascii=False))
    if not pilot_matches:
        raise SystemExit("V1 pilot mismatch; review manifest before continuing")


if __name__ == "__main__":
    main()
