#!/usr/bin/env python3
"""Check completion timing for weekly lags under the Chapter 2 Silver filter."""
import argparse
import hashlib
import json
from pathlib import Path
import duckdb


def sha256(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(8 * 1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--raw', required=True, type=Path)
    p.add_argument('--panel-manifest', required=True, type=Path)
    p.add_argument('--output', required=True, type=Path)
    args = p.parse_args()
    manifest = json.loads(args.panel_manifest.read_text())
    if sha256(args.raw) != manifest['raw_sha256']:
        raise ValueError('Raw hash mismatch')
    args.output.mkdir(parents=True, exist_ok=False)
    con = duckdb.connect(config={'threads': 2})
    total, pending, max_seconds = con.execute("""
      SELECT count(*), count(*) FILTER (WHERE dropoff_datetime >= date_trunc('day',pickup_datetime)+INTERVAL 7 DAY),
             max(date_diff('second',pickup_datetime,dropoff_datetime))
      FROM read_parquet(?) WHERE pickup_datetime >= TIMESTAMP '2026-06-01' AND pickup_datetime < TIMESTAMP '2026-07-01'
        AND pickup_datetime IS NOT NULL AND dropoff_datetime IS NOT NULL
        AND PULocationID BETWEEN 1 AND 263 AND DOLocationID BETWEEN 1 AND 263
        AND trip_miles IS NOT NULL AND trip_time IS NOT NULL AND base_passenger_fare IS NOT NULL
        AND dropoff_datetime > pickup_datetime AND trip_time > 0 AND trip_miles > 0
        AND base_passenger_fare > 0 AND base_passenger_fare <= 500
        AND trip_time <= 14400 AND trip_miles <= 100 AND trip_miles/(trip_time/3600.0) <= 80
    """, [str(args.raw)]).fetchone()
    if total != manifest['eligible_pickup_rows']:
        raise ValueError('Count does not reconcile with prepared panel')
    output = {'rows': total, 'pending_after_seven_days': pending, 'max_elapsed_seconds': max_seconds,
              'raw_sha256': sha256(args.raw), 'code_sha256': sha256(Path(__file__)),
              'scope': 'completion timestamp only; collection and reporting delays are separate assumptions'}
    (args.output / 'manifest.json').write_text(json.dumps(output, indent=2) + '\n')
    print(json.dumps(output, indent=2))
    if pending:
        raise SystemExit('Weekly lags require an availability correction')


if __name__ == '__main__':
    main()
