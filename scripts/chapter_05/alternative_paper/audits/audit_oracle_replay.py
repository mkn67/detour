#!/usr/bin/env python3
"""Re-solve hindsight constrained oracle using existing labels and policy schedules."""
import argparse
import hashlib
import json
import sys
import time
from pathlib import Path
import duckdb
import numpy as np
import pandas as pd

ALT_DIR = Path(__file__).resolve().parents[1]
ROOT = Path(__file__).resolve().parents[4]
if str(ALT_DIR) not in sys.path:
    sys.path.insert(0, str(ALT_DIR))

from decision import churn, optimize

BASE = ROOT / 'data/benchmarks/alternative_pickup_hotspots'


def sha256(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda: f.read(8 * 1024 * 1024), b''):
            h.update(b)
    return h.hexdigest()


def verify_saved(replay_dir: Path) -> None:
    manifest = json.loads((replay_dir / 'manifest.json').read_text())
    sched_path = replay_dir / 'oracle_schedules.parquet'
    if sha256(sched_path) != manifest['schedules_sha256']:
        raise AssertionError('oracle_schedules.parquet SHA-256 mismatch')
    if sha256(ALT_DIR / 'decision.py') != manifest['decision_sha256']:
        raise AssertionError('decision.py SHA-256 mismatch')
    df = pd.read_csv(replay_dir / 'oracle_replay.csv')
    if len(df) != manifest['records'] or (df['primary_status'] != 0).any() or (df['secondary_status'] != 0).any():
        raise AssertionError('Non-optimal or incomplete saved oracle replay rows')
    if (df['churn'] > df['budget']).any() or (df['mip_gap'] > 1e-8).any():
        raise AssertionError('Saved oracle replay violates budget or mip_gap <= 1e-8')
    print(f'Verified saved oracle replay ({len(df)} days across {df["session"].nunique()} sessions): PASS')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=False, default=None, type=Path)
    parser.add_argument(
        '--verify-only',
        action='store_true',
        help='Verify saved oracle_replay_audit_20261129_01 artifacts read-only instead of re-solving 91 MILPs.',
    )
    args = parser.parse_args()
    if args.verify_only or args.output is None:
        verify_saved(BASE / 'oracle_replay_audit_20261129_01')
        return
    args.output.mkdir(parents=True, exist_ok=False)
    con = duckdb.connect(config={'threads': 2})
    sessions = [
        ('may_backtest_20261129_01', BASE/'panel_audit_20261129_03/panel_snapshot_classified.parquet', '2026-05'),
        ('june_evaluation_20261129_01', BASE/'june_panel_20261129_01/panel.parquet', '2026-06'),
        ('june_f4_evaluation_20261129_01', BASE/'june_panel_20261129_01/panel.parquet', '2026-06')]
    records, selected_rows = [], []
    for name, panel, month in sessions:
        folder = BASE/name
        schedule = con.execute("SELECT * FROM read_parquet(?) WHERE policy='P2_c2'", [str(folder/'schedules.parquet')]).df()
        start = pd.Timestamp(month+'-01')
        labels = con.execute('SELECT local_timestamp,zone_id,snapshot_count FROM read_parquet(?) WHERE local_timestamp >= ? AND local_timestamp < ?',
                             [str(panel), start, start+pd.offsets.MonthBegin(1)]).df()
        previous = pd.read_csv(folder/'daily_metrics.csv')
        for origin, group in schedule.groupby('origin'):
            times = pd.date_range(origin, periods=24, freq='h')
            actual = labels[labels.local_timestamp.isin(times)].pivot(index='local_timestamp',columns='zone_id',values='snapshot_count').reindex(index=times,columns=range(1,264))
            if actual.isna().any().any():
                raise ValueError(f'{name}: missing actuals')
            greedy = np.zeros((24,263),dtype=bool)
            greedy[times.get_indexer(group.local_timestamp), group.zone_id.to_numpy()-1] = True
            budget = churn(greedy)
            t0 = time.monotonic()
            result, oracle = optimize(actual.to_numpy(dtype=float),10,2,budget,greedy[0],time_limit=30)
            elapsed = time.monotonic()-t0
            if result.status != 0 or result.secondary is None or result.secondary.status != 0 or oracle is None:
                raise ValueError(f'{name}: oracle solver did not reach both optima')
            value = float((oracle * actual.to_numpy(dtype=float)).sum())
            row = previous[(previous.date == origin.date().isoformat()) & (previous.policy == 'O2_constrained')]
            if len(row) != 1 or abs(float(row.iloc[0].covered)-value) > 1e-6:
                raise ValueError(f'{name} {origin}: oracle replay mismatch')
            records.append({'session':name,'date':str(origin.date()),'covered':value,'budget':budget,
                            'churn':churn(oracle),'primary_status':result.status,'secondary_status':result.secondary.status,
                            'mip_gap':float(result.mip_gap),'elapsed_seconds':elapsed})
            ti, zi = np.nonzero(oracle)
            selected_rows.extend({'session':name,'local_timestamp':times[t], 'zone_id':int(z+1)} for t,z in zip(ti,zi))
        print(name, 'oracle replay passed',flush=True)
    con.register('selected',pd.DataFrame(selected_rows))
    target = str((args.output/'oracle_schedules.parquet').resolve()).replace("'","''")
    con.execute(f"COPY selected TO '{target}' (FORMAT PARQUET, COMPRESSION ZSTD)")
    pd.DataFrame(records).to_csv(args.output/'oracle_replay.csv',index=False)
    (args.output/'manifest.json').write_text(json.dumps({'records':len(records),'code_sha256':sha256(Path(__file__)),
        'decision_sha256':sha256(ALT_DIR / 'decision.py'),
        'schedules_sha256':sha256(args.output/'oracle_schedules.parquet'),
        'note':'post-hoc audit replay, original oracle schedules were not saved'},indent=2)+'\n')


if __name__ == '__main__':
    main()
