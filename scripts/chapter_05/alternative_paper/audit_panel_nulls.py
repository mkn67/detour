#!/usr/bin/env python3
"""Audit zero counts within the local snapshot and quarantine DST records."""
import argparse
import hashlib
import json
from pathlib import Path
import duckdb

ROOT = Path(__file__).resolve().parents[3]


def sha256(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(8 * 1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', required=True, type=Path)
    p.add_argument('--panel', required=True, type=Path)
    p.add_argument('--audit', required=True, type=Path)
    a = p.parse_args()
    panel_manifest = json.loads((a.panel / 'panel_manifest.json').read_text())
    audit = json.loads((a.audit / 'audit_manifest.json').read_text())
    if sha256(a.panel / 'panel.parquet') != panel_manifest['panel_sha256']:
        raise ValueError('Panel hash does not match manifest')
    if not audit['all_zone_hours_match']:
        raise ValueError('Raw–Silver aggregate audit did not pass')
    # Verify that the files audited are the same Silver snapshot used to build the panel.
    for entry in panel_manifest['source_files']:
        path = ROOT / entry['path']
        if sha256(path) != entry['sha256']:
            raise ValueError(f'Silver snapshot changed: {path}')
    panel_hashes = {e['path']: e['sha256'] for e in panel_manifest['source_files']}
    audit_hashes = {e['path']: e['sha256'] for e in audit.get('silver_sources', [])}
    if panel_hashes != audit_hashes:
        raise ValueError('Audit does not certify this exact Silver file set')
    for entry in audit['raw_sources']:
        if sha256(ROOT / entry['path']) != entry['sha256']:
            raise ValueError(f'Raw snapshot changed: {entry["path"]}')
    a.output.mkdir(parents=True, exist_ok=False)
    con = duckdb.connect(config={'threads': 2})
    panel_path = str(a.panel / 'panel.parquet').replace("'", "''")
    lookup_path = str(ROOT / 'data/raw/taxi+_zone_lookup.csv').replace("'", "''")
    con.execute(f"CREATE TEMP VIEW panel AS SELECT * FROM read_parquet('{panel_path}')")
    con.execute(f"CREATE TEMP VIEW lookup AS SELECT * FROM read_csv_auto('{lookup_path}')")
    # A snapshot zero means absence from the exact audited file set, not assurance
    # that the data publisher captured every real-world trip.
    classified = """
      WITH hourly AS (SELECT local_timestamp, count(pickup_count) n FROM panel GROUP BY 1)
      SELECT p.*, l.Borough AS borough,
        CASE WHEN p.pickup_count IS NOT NULL THEN 'observed'
             WHEN h.n > 0 THEN 'zero_in_audited_snapshot'
             ELSE 'source_hour_unobserved' END AS snapshot_status,
        CASE WHEN p.pickup_count IS NOT NULL THEN p.pickup_count
             WHEN h.n > 0 THEN 0 ELSE NULL END AS snapshot_count
      FROM panel p JOIN hourly h USING (local_timestamp)
      JOIN lookup l ON p.zone_id = l.LocationID
    """
    con.execute('CREATE TEMP VIEW classified AS ' + classified)
    counts = dict(con.execute('SELECT snapshot_status, count(*) FROM classified GROUP BY 1').fetchall())
    for name, group in [('zone', 'zone_id, borough'), ('hour', 'local_hour'), ('borough', 'borough'),
                        ('month', "strftime(local_timestamp, '%Y-%m') AS month")]:
        sql = f"SELECT {group}, count(*) FILTER (WHERE snapshot_status='zero_in_audited_snapshot') AS zero_cells, count(*) FILTER (WHERE snapshot_status='source_hour_unobserved') AS missing_cells, count(*) AS total_cells FROM classified GROUP BY ALL ORDER BY 1"
        target = str((a.output / f'nulls_by_{name}.csv').resolve()).replace("'", "''")
        con.execute(f"COPY ({sql}) TO '{target}' (HEADER, DELIMITER ',')")
    target = str((a.output / 'panel_snapshot_classified.parquet').resolve()).replace("'", "''")
    con.execute(f"COPY (SELECT * FROM classified) TO '{target}' (FORMAT PARQUET, COMPRESSION ZSTD)")
    sources = [str(ROOT / e['path']) for e in panel_manifest['source_files']]
    quarantine = str((a.output / 'quarantine_dst_20260308_02.parquet').resolve()).replace("'", "''")
    con.execute(f"COPY (SELECT * FROM read_parquet(?) WHERE pickup_datetime >= TIMESTAMP '2026-03-08 02:00:00' AND pickup_datetime < TIMESTAMP '2026-03-08 03:00:00' AND PULocationID BETWEEN 1 AND 263) TO '{quarantine}' (FORMAT PARQUET)", [sources])
    n = con.execute('SELECT count(*) FROM read_parquet(?)', [quarantine]).fetchone()[0]
    if n != panel_manifest['rows_by_exclusive_category'].get('nonexistent_dst_hour', 0):
        raise ValueError('Quarantine row count does not match panel exclusion')
    output = {'classification': counts, 'quarantine_rows': n,
        'snapshot_zero_scope': 'zero recorded qualifying Silver rows in this audited local file snapshot',
        'upstream_completeness': 'not verified; an observed hour is not proof of complete upstream feed',
        'source_hour_unobserved_policy': 'NULL, excluded from primary evaluation',
        'panel_sha256': sha256(a.panel / 'panel.parquet'),
        'lookup_sha256': sha256(ROOT / 'data/raw/taxi+_zone_lookup.csv'),
        'classified_panel_sha256': sha256(a.output / 'panel_snapshot_classified.parquet'),
        'quarantine_sha256': sha256(a.output / 'quarantine_dst_20260308_02.parquet'),
        'code_sha256': sha256(Path(__file__)), 'duckdb_version': duckdb.__version__}
    (a.output / 'manifest.json').write_text(json.dumps(output, indent=2) + '\n')
    print(json.dumps(output, indent=2))


if __name__ == '__main__':
    main()
