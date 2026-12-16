#!/usr/bin/env python3
"""Exploratory April A+B versus A+B+C ablation after the June holdout."""
import argparse
import hashlib
import json
import os
import sys
from pathlib import Path
os.environ.setdefault('OMP_NUM_THREADS', '2')
os.environ.setdefault('OPENBLAS_NUM_THREADS', '2')
import duckdb
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor

ALT_DIR = Path(__file__).resolve().parents[1]
if str(ALT_DIR) not in sys.path:
    sys.path.insert(0, str(ALT_DIR))

from features import FEATURES
from features_available import build_available_features


def sha256(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(8 * 1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def add_context(panel, availability):
    base = panel[['local_timestamp', 'zone_id', 'snapshot_count']].copy()
    base['local_timestamp'] = pd.to_datetime(base.local_timestamp)
    availability = availability[['local_timestamp', 'zone_id', 'available_count']].copy()
    availability['local_timestamp'] = pd.to_datetime(availability.local_timestamp)
    base = base.merge(availability, on=['local_timestamp', 'zone_id'], how='left', validate='one_to_one')
    missing = base.snapshot_count.gt(0) & base.available_count.isna()
    if missing.any():
        raise ValueError('Missing availability for positive snapshot counts')
    base.loc[base.snapshot_count.eq(0) & base.available_count.isna(), 'available_count'] = 0
    if (base.available_count.dropna() < 0).any() or (base.available_count > base.snapshot_count).any():
        raise ValueError('Invalid available count')
    base['day'] = base.local_timestamp.dt.normalize()
    daily = base.groupby(['day', 'zone_id'], as_index=False).agg(
        hours=('local_timestamp', 'size'), nonmissing=('snapshot_count', 'count'),
        actual=('snapshot_count', 'sum'), available=('available_count', lambda x: x.sum(min_count=24)))
    daily.loc[(daily.hours != 24) | (daily.nonmissing != 24), ['actual', 'available']] = np.nan
    targets = daily[['day', 'zone_id']].copy().rename(columns={'day': 'origin'})
    previous = daily[['day', 'zone_id', 'available']].copy()
    previous['origin'] = previous.day + pd.Timedelta(days=1)
    targets = targets.merge(previous[['origin', 'zone_id', 'available']], on=['origin', 'zone_id'], how='left', validate='one_to_one')
    targets = targets.rename(columns={'available': 'previous_day_available_total'})
    for lag in range(2, 9):
        past = daily[['day', 'zone_id', 'actual']].copy()
        past['origin'] = past.day + pd.Timedelta(days=lag)
        targets = targets.merge(past[['origin', 'zone_id', 'actual']].rename(columns={'actual': f'daily_lag_{lag}'}),
                                on=['origin', 'zone_id'], how='left', validate='one_to_one')
    targets['daily_mean_7'] = targets[[f'daily_lag_{lag}' for lag in range(2, 9)]].astype(float).mean(axis=1, skipna=False)
    return targets[['origin', 'zone_id', 'previous_day_available_total', 'daily_mean_7']]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--panel', required=True, type=Path)
    p.add_argument('--availability', required=True, type=Path)
    p.add_argument('--output', required=True, type=Path)
    a = p.parse_args()
    a.output.mkdir(parents=True, exist_ok=False)
    config = {'status': 'post_june_holdout_exploratory_april_only',
              'scope': 'Jan–Mar fit, April validation, common eligible days',
              'A_plus_B_features': FEATURES,
              'C_features': ['previous_day_available_total', 'daily_mean_7'],
              'C_timing': 'previous-day completed-only count; D-2 through D-8 complete daily counts',
              'warning': 'June already observed; results must not be used to claim a fresh June holdout.',
              'panel_sha256': sha256(a.panel), 'availability_sha256': sha256(a.availability),
              'code_sha256': sha256(Path(__file__)), 'seed': 20261129}
    (a.output / 'config.json').write_text(json.dumps(config, indent=2) + '\n')
    con = duckdb.connect(config={'threads': 2})
    panel = con.execute("SELECT local_timestamp,zone_id,snapshot_count FROM read_parquet(?) WHERE local_timestamp < TIMESTAMP '2026-05-01'", [str(a.panel)]).df()
    available = con.execute("SELECT local_timestamp,zone_id,available_count FROM read_parquet(?) WHERE local_timestamp < TIMESTAMP '2026-05-01'", [str(a.availability)]).df()
    context = add_context(panel, available)
    frame = build_available_features(panel, available).merge(context, on=['origin','zone_id'], how='left', validate='many_to_one')
    all_features = FEATURES + ['previous_day_available_total', 'daily_mean_7']
    frame['valid'] = frame[all_features + ['y']].notna().all(axis=1)
    days = frame.groupby('origin').agg(rows=('valid', 'size'), good=('valid', 'sum'))
    valid = days.index[(days.rows == 263*24) & (days.good == 263*24)]
    train = frame[(frame.origin < '2026-04-01') & frame.origin.isin(valid)]
    val = frame[(frame.origin >= '2026-04-01') & frame.origin.isin(valid)]
    if train.empty or val.empty:
        raise ValueError('Insufficient eligible days')
    metrics = []
    for name, features in [('A+B', FEATURES), ('A+B+C', all_features)]:
        model = HistGradientBoostingRegressor(loss='poisson', max_iter=60, max_leaf_nodes=31,
            learning_rate=.1, l2_regularization=1, early_stopping=False, random_state=20261129)
        model.fit(train[features], train.y.astype(float))
        predicted = model.predict(val[features])
        error = np.abs(val.y.to_numpy(dtype=float) - predicted)
        metrics.append({'feature_group': name, 'MAE': float(error.mean()),
                        'WAPE': float(error.sum() / val.y.sum()),
                        'train_days': int(train.origin.nunique()), 'validation_days': int(val.origin.nunique())})
    pd.DataFrame(metrics).to_csv(a.output / 'metrics.csv', index=False)
    print(json.dumps(metrics, indent=2))


if __name__ == '__main__':
    main()
