#!/usr/bin/env python3
"""Independently reconstruct seasonal forecasts from audited historical counts."""
import argparse
import hashlib
import json
from pathlib import Path
import duckdb


def sha256(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda: f.read(8 * 1024 * 1024), b''):
            h.update(b)
    return h.hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--forecasts', type=Path, required=True)
    p.add_argument('--historic-panel', type=Path, required=True)
    p.add_argument('--historic-availability', type=Path, required=True)
    p.add_argument('--fresh-dir', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    a.output.mkdir(parents=True, exist_ok=False)
    c = duckdb.connect(config={'threads': 2})
    query = """
      WITH history AS (
        SELECT local_timestamp, zone_id, snapshot_count FROM read_parquet(?)
        UNION ALL SELECT local_timestamp, zone_id, snapshot_count FROM read_parquet(?)
      ), availability AS (
        SELECT local_timestamp, zone_id, available_count FROM read_parquet(?)
        UNION ALL SELECT local_timestamp, zone_id, available_count FROM read_parquet(?)
      ), weekly AS (
        SELECT f.local_timestamp, f.zone_id, f.F1, f.F2, count(h.snapshot_count) AS entries,
               avg(h.snapshot_count) AS average_count,
               max(h.snapshot_count) FILTER (WHERE h.local_timestamp = f.local_timestamp - INTERVAL 7 DAY) AS previous_week
        FROM read_parquet(?) f JOIN history h ON f.zone_id=h.zone_id AND h.local_timestamp IN
          (f.local_timestamp - INTERVAL 7 DAY, f.local_timestamp - INTERVAL 14 DAY,
           f.local_timestamp - INTERVAL 21 DAY, f.local_timestamp - INTERVAL 28 DAY)
        GROUP BY 1,2,3,4
      )
      SELECT count(*) AS rows_checked,
             count(*) FILTER (WHERE w.entries != 4 OR abs(w.F2-w.average_count)>1e-9) AS f2_mismatches,
             count(*) FILTER (WHERE w.F1 IS DISTINCT FROM w.previous_week) AS f1_mismatches,
             count(*) FILTER (WHERE h.snapshot_count IS NULL OR
                (h.snapshot_count > 0 AND av.available_count IS NULL) OR
                f.F0 IS DISTINCT FROM coalesce(av.available_count,0)) AS f0_mismatches
      FROM weekly w JOIN read_parquet(?) f USING(local_timestamp,zone_id)
      LEFT JOIN history h ON h.zone_id=f.zone_id AND h.local_timestamp=f.local_timestamp - INTERVAL 1 DAY
      LEFT JOIN availability av ON av.zone_id=f.zone_id AND av.local_timestamp=f.local_timestamp - INTERVAL 1 DAY
    """
    row = c.execute(query, [str(a.historic_panel), str(a.fresh_dir/'panel.parquet'),
                           str(a.historic_availability), str(a.fresh_dir/'availability.parquet'),
                           str(a.forecasts), str(a.forecasts)]).fetchone()
    result = dict(zip(['rows_checked','f2_mismatches','f1_mismatches','f0_mismatches'], map(int,row)))
    result.update({'forecasts_sha256': sha256(a.forecasts), 'code_sha256': sha256(Path(__file__))})
    (a.output/'manifest.json').write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(result, indent=2))
    if result['rows_checked'] != 30*24*263 or any(result[key] for key in ['f0_mismatches','f1_mismatches','f2_mismatches']):
        raise SystemExit('Forecast audit failed')


if __name__ == '__main__':
    main()
