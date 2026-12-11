#!/usr/bin/env python3
"""Recompute Silver pickup-hour counts from monthly raw with Chapter 2 filters."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import duckdb

ROOT = Path(__file__).resolve().parents[4]


def sha256(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(8 * 1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    con = duckdb.connect(config={'threads': 2})
    results = []
    raw_sources = []
    silver_sources = []
    for month in range(1, 6):
        raw = ROOT / f'data/raw/fhvhv_tripdata_2026-{month:02d}.parquet'
        silver = sorted((ROOT / f'data/silver/fhvhv_2026_{month:02d}_clean.parquet').glob('*.parquet'))
        if not raw.is_file() or not silver:
            raise FileNotFoundError(f'Raw or Silver missing for month {month:02d}')
        silver_sources.extend({'path': str(p.relative_to(ROOT)), 'bytes': p.stat().st_size, 'sha256': sha256(p)} for p in silver)
        result = con.execute("""
          WITH raw_filtered AS (
            SELECT date_trunc('hour', pickup_datetime) AS hour, PULocationID AS zone, count(*) AS n
            FROM read_parquet(?)
            WHERE pickup_datetime IS NOT NULL AND dropoff_datetime IS NOT NULL
              AND PULocationID BETWEEN 1 AND 263 AND DOLocationID BETWEEN 1 AND 263
              AND trip_miles IS NOT NULL AND trip_time IS NOT NULL AND base_passenger_fare IS NOT NULL
              AND dropoff_datetime > pickup_datetime AND trip_time > 0 AND trip_miles > 0
              AND base_passenger_fare > 0 AND base_passenger_fare <= 500
              AND trip_time <= 14400 AND trip_miles <= 100
              AND trip_miles / (trip_time / 3600.0) <= 80
            GROUP BY 1, 2
          ), silver_agg AS (
            SELECT date_trunc('hour', pickup_datetime) AS hour, PULocationID AS zone, count(*) AS n
            FROM read_parquet(?) GROUP BY 1, 2
          )
          SELECT coalesce(sum(r.n),0), coalesce(sum(s.n),0),
                 count(*) FILTER (WHERE coalesce(r.n,0) != coalesce(s.n,0)),
                 coalesce(sum(abs(coalesce(r.n,0)-coalesce(s.n,0))),0)
          FROM raw_filtered r FULL OUTER JOIN silver_agg s ON r.hour = s.hour AND r.zone = s.zone
        """, [str(raw), [str(p) for p in silver]]).fetchone()
        entry = dict(zip(['raw_after_filter', 'silver_rows', 'mismatched_zone_hours', 'absolute_count_difference'], map(int, result)))
        entry['month'] = f'2026-{month:02d}'
        results.append(entry)
        raw_sources.append({'path': str(raw.relative_to(ROOT)), 'bytes': raw.stat().st_size, 'sha256': sha256(raw)})
        print(json.dumps(entry), flush=True)
    with (args.output / 'raw_silver_comparison.csv').open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=['month','raw_after_filter','silver_rows','mismatched_zone_hours','absolute_count_difference'])
        writer.writeheader()
        writer.writerows(results)
    summary = {'all_zone_hours_match': all(x['mismatched_zone_hours'] == 0 for x in results),
               'scope': 'Reproduces current Chapter 2 filtering at zone-hour aggregate granularity, not individual-row equality.',
               'limitation': 'Agreement with local monthly raw snapshots does not establish upstream feed completeness.',
               'raw_sources': raw_sources, 'silver_sources': silver_sources, 'script_sha256': sha256(Path(__file__)), 'duckdb_version': duckdb.__version__}
    (args.output / 'audit_manifest.json').write_text(json.dumps(summary, indent=2) + '\n')
    if not summary['all_zone_hours_match']:
        raise SystemExit('Raw/Silver zone-hour mismatches require investigation')


if __name__ == '__main__':
    main()
