#!/usr/bin/env python3
"""Build a local-month holdout panel from raw TLC parquet and Chapter 2 filters."""
import argparse
import hashlib
import json
from pathlib import Path
import duckdb
import pandas as pd


def sha256(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(8 * 1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--raw', required=True, type=Path)
    p.add_argument('--output', required=True, type=Path)
    p.add_argument('--month', default='2026-06')
    args = p.parse_args()
    start = pd.Timestamp(args.month + '-01')
    end = start + pd.offsets.MonthBegin(1)
    if args.month != '2026-06':
        raise ValueError('This protocol is frozen for June 2026')
    if not args.raw.is_file():
        raise FileNotFoundError(args.raw)
    args.output.mkdir(parents=True, exist_ok=False)
    con = duckdb.connect(config={'threads': 2})
    schema = con.execute('DESCRIBE SELECT pickup_datetime, dropoff_datetime FROM read_parquet(?)', [str(args.raw)]).fetchall()
    if any(column[1] != 'TIMESTAMP' for column in schema):
        raise ValueError('Expected local-naive TIMESTAMP values for pickup and dropoff')
    # Reproduce the Chapter 2 Silver filter without touching existing Silver.
    filtered = """
      SELECT pickup_datetime, dropoff_datetime, PULocationID
      FROM read_parquet(?)
      WHERE pickup_datetime IS NOT NULL AND dropoff_datetime IS NOT NULL
        AND PULocationID BETWEEN 1 AND 263 AND DOLocationID BETWEEN 1 AND 263
        AND trip_miles IS NOT NULL AND trip_time IS NOT NULL AND base_passenger_fare IS NOT NULL
        AND dropoff_datetime > pickup_datetime AND trip_time > 0 AND trip_miles > 0
        AND base_passenger_fare > 0 AND base_passenger_fare <= 500
        AND trip_time <= 14400 AND trip_miles <= 100
        AND trip_miles / (trip_time / 3600.0) <= 80
    """
    con.execute('CREATE TEMP TABLE filtered AS ' + filtered, [str(args.raw)])
    raw_count = con.execute('SELECT count(*) FROM read_parquet(?)', [str(args.raw)]).fetchone()[0]
    clean_count, eligible, pending = con.execute("""
      SELECT count(*), count(*) FILTER (WHERE pickup_datetime >= ? AND pickup_datetime < ?),
             count(*) FILTER (WHERE pickup_datetime >= ? AND pickup_datetime < ?
               AND dropoff_datetime >= date_trunc('day', pickup_datetime) + INTERVAL 1 DAY)
      FROM filtered
    """, [start, end, start, end]).fetchone()
    observed = con.execute("""
      SELECT date_trunc('hour', pickup_datetime) AS local_timestamp,
             CAST(PULocationID AS INTEGER) AS zone_id, count(*) AS snapshot_count,
             count(*) FILTER (WHERE dropoff_datetime < date_trunc('day', pickup_datetime) + INTERVAL 1 DAY) AS available_count
      FROM filtered WHERE pickup_datetime >= ? AND pickup_datetime < ?
      GROUP BY 1, 2
    """, [start, end]).df()
    if int(observed.snapshot_count.sum()) != eligible:
        raise ValueError('Hourly counts do not reconcile')
    hours = pd.DataFrame({'local_timestamp': pd.date_range(start, end, freq='h', inclusive='left')})
    observed_hours = set(observed.local_timestamp)
    hours['source_hour_observed'] = hours.local_timestamp.isin(observed_hours)
    panel = hours.merge(pd.DataFrame({'zone_id': range(1, 264)}), how='cross').merge(
        observed, on=['local_timestamp', 'zone_id'], how='left', validate='one_to_one')
    # A zero is defined within this audited snapshot only. An absent source hour stays null.
    mask = panel.source_hour_observed
    for col in ('snapshot_count', 'available_count'):
        panel.loc[mask, col] = panel.loc[mask, col].fillna(0)
        panel[col] = panel[col].astype('Int64')
    panel['quality_flag'] = panel.source_hour_observed.map({True: 'audited_snapshot', False: 'source_hour_unobserved'})
    con.register('prepared', panel)
    for name, columns in [('panel.parquet', 'local_timestamp, zone_id, snapshot_count, quality_flag'),
                          ('availability.parquet', 'local_timestamp, zone_id, available_count')]:
        target = str((args.output / name).resolve()).replace("'", "''")
        con.execute(f"COPY (SELECT {columns} FROM prepared) TO '{target}' (FORMAT PARQUET, COMPRESSION ZSTD)")
    manifest = {'month': args.month, 'raw_path': str(args.raw), 'raw_sha256': sha256(args.raw),
                'raw_rows': raw_count, 'silver_filter_rows': clean_count,
                'eligible_pickup_rows': eligible, 'filtered_rows_outside_month': clean_count - eligible,
                'pending_at_next_midnight': pending, 'unobserved_hours': int((~hours.source_hour_observed).sum()),
                'panel_sha256': sha256(args.output / 'panel.parquet'),
                'availability_sha256': sha256(args.output / 'availability.parquet'),
                'timestamp_schema': {column[0]: column[1] for column in schema},
                'script_sha256': sha256(Path(__file__)),
                'assumption': 'snapshot recorded counts; upstream completeness and timely feed remain unverified'}
    (args.output / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print(json.dumps(manifest, indent=2))


if __name__ == '__main__':
    main()
