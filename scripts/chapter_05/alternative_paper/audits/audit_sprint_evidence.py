#!/usr/bin/env python3
"""Independently recompute per-day coverage and switching from saved schedules."""
import argparse
import hashlib
import json
from pathlib import Path
import duckdb
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[4]
BASE = ROOT / 'data/benchmarks/alternative_pickup_hotspots'


def sha256(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(8 * 1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def audit_session(con, name, panel, test_month):
    folder = BASE / name
    schedules_path = folder / 'schedules.parquet'
    schedule_manifest = json.loads((folder / 'schedule_manifest.json').read_text())
    if sha256(schedules_path) != schedule_manifest['schedules_sha256']:
        raise ValueError(f'{name}: schedule hash mismatch')
    schedules = con.execute('SELECT * FROM read_parquet(?) ORDER BY origin, policy, local_timestamp, zone_id', [str(schedules_path)]).df()
    labels = con.execute('SELECT local_timestamp,zone_id,snapshot_count FROM read_parquet(?) WHERE local_timestamp >= ? AND local_timestamp < ? ORDER BY 1,2',
                         [str(panel), pd.Timestamp(test_month+'-01'), pd.Timestamp(test_month+'-01') + pd.offsets.MonthBegin(1)]).df()
    stored = pd.read_csv(folder / 'daily_metrics.csv')
    mismatches = []
    counts = {'dates': 0, 'policy_days': 0, 'constraint_failures': 0}
    for origin, groups in schedules.groupby('origin'):
        date = pd.Timestamp(origin).date().isoformat()
        times = pd.date_range(origin, periods=24, freq='h')
        values = labels[labels.local_timestamp.isin(times)]
        if len(values) != 24 * 263 or values.snapshot_count.isna().any():
            raise ValueError(f'{name}: incomplete labels for {date}')
        total = float(values.snapshot_count.sum())
        daily = {}
        for policy, selected in groups.groupby('policy'):
            if len(selected) != 240 or selected.duplicated(['local_timestamp', 'zone_id']).any():
                raise ValueError(f'{name}: invalid selection keys {date} {policy}')
            by_hour = {hour: set(frame.zone_id) for hour, frame in selected.groupby('local_timestamp')}
            if set(by_hour) != set(times) or any(len(v) != 10 for v in by_hour.values()):
                raise ValueError(f'{name}: wrong selection cardinality {date} {policy}')
            changes = [len(by_hour[times[i]] - by_hour[times[i-1]]) for i in range(1, 24)]
            actual = selected.merge(values, on=['local_timestamp','zone_id'], how='left', validate='many_to_one')
            if actual.snapshot_count.isna().any():
                raise ValueError('selected zone missing actual')
            daily[policy] = (by_hour, changes)
            expected = stored[(stored.date == date) & (stored.policy == policy)]
            if len(expected) != 1 or abs(float(expected.iloc[0].covered)-float(actual.snapshot_count.sum())) > 1e-6 or abs(float(expected.iloc[0].total)-total) > 1e-6 or int(expected.iloc[0].churn) != sum(changes):
                mismatches.append(f'{date}:{policy}')
            counts['policy_days'] += 1
        initial = daily['P2_c2'][0][times[0]]
        budget = sum(daily['P2_c2'][1])
        for name2 in ('P2_c2', 'P3_lookahead3', 'P4_matched'):
            sets, changes = daily[name2]
            if sets[times[0]] != initial or max(changes) > 2 or sum(changes) > budget:
                counts['constraint_failures'] += 1
        counts['dates'] += 1
    solver = json.loads((folder / 'solver_diagnostics.json').read_text())
    counts.update({'metric_mismatches': mismatches, 'solver_records': len(solver),
                   'nonoptimal_records': sum(row['primary_status'] != 0 or row['secondary_status'] != 0 for row in solver),
                   'schedule_sha256': sha256(schedules_path), 'daily_metrics_sha256': sha256(folder/'daily_metrics.csv'),
                   'panel_sha256': sha256(panel)})
    if mismatches or counts['constraint_failures'] or counts['nonoptimal_records'] or len(solver) != 2*counts['dates']:
        raise ValueError(f'{name}: audit failed: {counts}')
    return counts


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', required=False, default=None, type=Path)
    args = p.parse_args()
    if args.output is not None:
        args.output.mkdir(parents=True, exist_ok=False)
    con = duckdb.connect(config={'threads': 2})
    sessions = [
      ('may_backtest_20261129_01', BASE/'panel_audit_20261129_03/panel_snapshot_classified.parquet', '2026-05'),
      ('june_evaluation_20261129_01', BASE/'june_panel_20261129_01/panel.parquet', '2026-06'),
      ('june_f4_evaluation_20261129_01', BASE/'june_panel_20261129_01/panel.parquet', '2026-06')]
    result = {}
    for name, panel, month in sessions:
        result[name] = audit_session(con, name, panel, month)
        print(name, result[name]['dates'], 'days audited', flush=True)
    result['code_sha256'] = sha256(Path(__file__))
    if args.output is not None:
        (args.output/'audit.json').write_text(json.dumps(result, indent=2)+'\n')


if __name__ == '__main__':
    main()
