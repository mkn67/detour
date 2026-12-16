#!/usr/bin/env python3
"""Build an auditable local-hour pickup panel from immutable Silver files."""
import argparse
import csv
import datetime as dt
import hashlib
import json
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parents[4]
START, END = dt.datetime(2026, 1, 1), dt.datetime(2026, 6, 1)
TZ = ZoneInfo('America/New_York')


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(8 * 1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    files = []
    for month in range(1, 6):
        parts = sorted((ROOT / f'data/silver/fhvhv_2026_{month:02d}_clean.parquet').glob('*.parquet'))
        if not parts:
            raise FileNotFoundError(f'Silver month {month:02d} has no parquet files')
        files.extend(parts)
    lookup = ROOT / 'data/raw/taxi+_zone_lookup.csv'
    with lookup.open(newline='') as f:
        zones = sorted(int(row['LocationID']) for row in csv.DictReader(f)
                       if 1 <= int(row['LocationID']) <= 263)
    if zones != list(range(1, 264)):
        raise ValueError('Lookup must contain each ID 1–263 exactly once')
    args.output.mkdir(parents=True, exist_ok=False)
    con = duckdb.connect(config={'threads': 2})
    file_names = [str(p) for p in files]
    schema = con.execute('DESCRIBE SELECT pickup_datetime, PULocationID FROM read_parquet(?)', [file_names]).fetchall()
    if schema[0][1] != 'TIMESTAMP':
        raise ValueError(f'Expected local-naive TIMESTAMP, got {schema[0][1]}')
    # Classify each source row exactly once, including timestamps outside the five-month scope.
    categories = con.execute("""
      SELECT CASE
        WHEN pickup_datetime IS NULL THEN 'null_timestamp'
        WHEN pickup_datetime < TIMESTAMP '2026-01-01' OR pickup_datetime >= TIMESTAMP '2026-06-01' THEN 'outside_period'
        WHEN PULocationID IS NULL OR PULocationID NOT BETWEEN 1 AND 263 THEN 'invalid_zone'
        WHEN pickup_datetime >= TIMESTAMP '2026-03-08 02:00:00' AND pickup_datetime < TIMESTAMP '2026-03-08 03:00:00' THEN 'nonexistent_dst_hour'
        ELSE 'eligible' END AS category, count(*) AS rows
      FROM read_parquet(?) GROUP BY 1 ORDER BY 1
    """, [file_names]).fetchall()
    eligible = dict(categories).get('eligible', 0)
    observed = con.execute("""
      SELECT date_trunc('hour', pickup_datetime) AS local_timestamp,
             CAST(PULocationID AS INTEGER) AS zone_id, count(*) AS pickup_count
      FROM read_parquet(?)
      WHERE pickup_datetime >= TIMESTAMP '2026-01-01' AND pickup_datetime < TIMESTAMP '2026-06-01'
        AND PULocationID BETWEEN 1 AND 263
        AND NOT (pickup_datetime >= TIMESTAMP '2026-03-08 02:00:00' AND pickup_datetime < TIMESTAMP '2026-03-08 03:00:00')
      GROUP BY 1, 2
    """, [file_names]).df()
    if int(observed.pickup_count.sum()) != eligible or observed.duplicated(['local_timestamp', 'zone_id']).any():
        raise AssertionError('Observed aggregate does not reconcile or contains duplicate keys')
    calendar = []
    t = START
    while t < END:
        aware = t.replace(tzinfo=TZ)
        roundtrip = aware.astimezone(dt.timezone.utc).astimezone(TZ).replace(tzinfo=None)
        if roundtrip == t:
            calendar.append((t, int(aware.utcoffset().total_seconds() // 60)))
        t += dt.timedelta(hours=1)
    hours = pd.DataFrame(calendar, columns=['local_timestamp', 'utc_offset_minutes'])
    zone_frame = pd.DataFrame({'zone_id': zones})
    panel = hours.merge(zone_frame, how='cross').merge(observed, on=['local_timestamp', 'zone_id'], how='left', validate='one_to_one')
    panel['pickup_count'] = panel['pickup_count'].astype('Int64')
    panel['local_date'] = panel.local_timestamp.dt.date
    panel['local_hour'] = panel.local_timestamp.dt.hour
    panel['quality_flag'] = panel.pickup_count.notna().map({True: 'observed', False: 'unverified_missing_or_zero'})
    # Presence of other pickups in the hour alone cannot verify the upstream feed was complete.
    hourly = panel.groupby('local_timestamp', as_index=False).pickup_count.count().rename(columns={'pickup_count': 'observed_zones'})
    hourly['source_hour_observed'] = hourly.observed_zones > 0
    day = hourly.assign(local_date=hourly.local_timestamp.dt.date).groupby('local_date').agg(
        civil_hours=('local_timestamp', 'size'), observed_hours=('source_hour_observed', 'sum')).reset_index()
    day['calendar_24_and_observed'] = (day.civil_hours == 24) & (day.observed_hours == 24)
    con.register('panel_frame', panel)
    path = str((args.output / 'panel.parquet').resolve()).replace("'", "''")
    con.execute(f"COPY panel_frame TO '{path}' (FORMAT PARQUET, COMPRESSION ZSTD)")
    day.to_csv(args.output / 'valid_days.csv', index=False)
    with (args.output / 'excluded_rows.csv').open('w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['category', 'rows'])
        writer.writerows((category, count) for category, count in categories if category != 'eligible')
    manifest = {
        'status': 'data_quality_incomplete_no_confirmatory_use',
        'target': 'Silver recorded pickup trips, IDs 1–263',
        'timestamp_interpretation': 'local-naive America/New_York; DST gap excluded',
        'source_timestamp_type': schema[0][1], 'timezone': 'America/New_York',
        'rows_by_exclusive_category': dict(categories), 'total_source_rows': sum(n for _, n in categories),
        'panel_rows': len(panel), 'eligible_pickup_rows': eligible,
        'observed_zone_hours': int(panel.pickup_count.notna().sum()),
        'unverified_missing_or_zero_zone_hours': int(panel.pickup_count.isna().sum()),
        'valid_civil_hours': len(hours), 'calendar_24_and_observed_days': int(day.calendar_24_and_observed.sum()),
        'warning': 'An observed hour is not proof of complete input. Null counts remain unverified and are not zeros. Daily validity is calendar/presence only.',
        'source_files': [{'path': str(p.relative_to(ROOT)), 'bytes': p.stat().st_size, 'sha256': digest(p)} for p in files],
        'lookup_sha256': digest(lookup), 'script_sha256': digest(Path(__file__)),
        'panel_sha256': digest(args.output / 'panel.parquet'), 'duckdb_version': duckdb.__version__,
        'pandas_version': pd.__version__}
    (args.output / 'panel_manifest.json').write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + '\n')
    print(json.dumps({k: v for k, v in manifest.items() if k != 'source_files'}, indent=2))


if __name__ == '__main__':
    main()
