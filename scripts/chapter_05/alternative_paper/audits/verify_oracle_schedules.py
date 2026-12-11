#!/usr/bin/env python3
"""Verify stored replay oracle sets independently from the solver implementation."""
import argparse
import json
from pathlib import Path
import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parents[4]
BASE = ROOT / 'data/benchmarks/alternative_pickup_hotspots'


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--oracle', type=Path, default=BASE / 'oracle_replay_audit_20261129_01/oracle_schedules.parquet')
    p.add_argument('--output', type=Path, default=None)
    a = p.parse_args()
    if a.output is not None and a.output.exists():
        raise FileExistsError(a.output)
    c = duckdb.connect(config={'threads':2})
    oracle = c.execute('SELECT * FROM read_parquet(?)', [str(a.oracle)]).df()
    inputs = [('may_backtest_20261129_01','panel_audit_20261129_03/panel_snapshot_classified.parquet','2026-05'),
              ('june_evaluation_20261129_01','june_panel_20261129_01/panel.parquet','2026-06'),
              ('june_f4_evaluation_20261129_01','june_panel_20261129_01/panel.parquet','2026-06')]
    result = {}
    for session, panel, month in inputs:
        begin = pd.Timestamp(month+'-01')
        values = c.execute('SELECT local_timestamp,zone_id,snapshot_count FROM read_parquet(?) WHERE local_timestamp >= ? AND local_timestamp < ?',
                           [str(BASE/panel), begin, begin+pd.offsets.MonthBegin(1)]).df()
        baseline = c.execute("SELECT * FROM read_parquet(?) WHERE policy='P2_c2'",[str(BASE/session/'schedules.parquet')]).df()
        stored = pd.read_csv(BASE/session/'daily_metrics.csv')
        seen = 0
        subset = oracle[oracle.session == session].copy()
        subset['origin'] = pd.to_datetime(subset.local_timestamp).dt.normalize()
        for origin, rows in subset.groupby('origin'):
            times = pd.date_range(origin,periods=24,freq='h')
            greedy = baseline[baseline.origin == origin]
            expected_initial = set(greedy[greedy.local_timestamp == times[0]].zone_id)
            osets = {t:set(g.zone_id) for t,g in rows.groupby('local_timestamp')}
            gsets = {t:set(g.zone_id) for t,g in greedy.groupby('local_timestamp')}
            if len(rows) != 240 or rows.duplicated(['local_timestamp','zone_id']).any() or set(osets)!=set(times) or any(len(v)!=10 for v in osets.values()):
                raise ValueError(f'{session} {origin}: bad oracle cardinality')
            added = [len(osets[times[i]]-osets[times[i-1]]) for i in range(1,24)]
            budget = sum(len(gsets[times[i]]-gsets[times[i-1]]) for i in range(1,24))
            if osets[times[0]] != expected_initial or max(added)>2 or sum(added)>budget:
                raise ValueError(f'{session} {origin}: oracle constraint failure')
            scored = rows.merge(values,on=['local_timestamp','zone_id'],how='left',validate='one_to_one')
            expected = stored[(stored.date==origin.date().isoformat()) & (stored.policy=='O2_constrained')]
            if scored.snapshot_count.isna().any() or len(expected)!=1 or abs(float(scored.snapshot_count.sum())-float(expected.iloc[0].covered))>1e-6:
                raise ValueError(f'{session} {origin}: oracle covered count mismatch')
            seen += 1
        expected_days = 31 if month == '2026-05' else 30
        if seen != expected_days:
            raise ValueError(f'{session}: unexpected number of days')
        result[session] = {'days':seen,'violations':0,'covered_count_mismatches':0}
    if a.output is not None:
        a.output.parent.mkdir(parents=True, exist_ok=True)
        a.output.write_text(json.dumps(result,indent=2)+'\n')
    print('Verified replay oracle sets and scores for 91 days')


if __name__ == '__main__':
    main()
