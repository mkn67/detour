#!/usr/bin/env python3
"""Refit availability-corrected models and forecast June before scoring labels."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import warnings

os.environ.setdefault('OMP_NUM_THREADS', '2')
os.environ.setdefault('OPENBLAS_NUM_THREADS', '2')
os.environ.setdefault('MKL_NUM_THREADS', '2')
import duckdb
import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.exceptions import ConvergenceWarning
from sklearn.linear_model import PoissonRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from features import FEATURES
from features_available import build_available_features


def sha256(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(8 * 1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def verify_frozen(protocol):
    for filename, expected in protocol['code_hashes'].items():
        if sha256(Path(filename)) != expected:
            raise ValueError(f'Frozen code changed: {filename}')
    for filename, expected in protocol['training_input_hashes'].items():
        if sha256(Path(filename)) != expected:
            raise ValueError(f'Frozen training input changed: {filename}')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--protocol', required=True, type=Path)
    p.add_argument('--history', required=True, type=Path)
    p.add_argument('--availability', required=True, type=Path)
    p.add_argument('--fresh-dir', required=True, type=Path)
    p.add_argument('--output', required=True, type=Path)
    args = p.parse_args()
    protocol = json.loads(args.protocol.read_text())
    verify_frozen(protocol)
    if sha256(args.history) != protocol['training_input_hashes'].get(str(args.history)):
        raise ValueError('Unexpected training panel')
    if sha256(args.availability) != protocol['training_input_hashes'].get(str(args.availability)):
        raise ValueError('Unexpected training availability')
    fresh = json.loads((args.fresh_dir / 'manifest.json').read_text())
    if fresh['raw_sha256'] != protocol['raw_file_sha256']:
        raise ValueError('Holdout raw file does not match the frozen input')
    if fresh['script_sha256'] != protocol['code_hashes'].get('scripts/chapter_05/alternative_paper/prepare_fresh_holdout.py'):
        raise ValueError('Holdout panel was prepared by different code')
    for filename, key in [('panel.parquet', 'panel_sha256'), ('availability.parquet', 'availability_sha256')]:
        if sha256(args.fresh_dir / filename) != fresh[key]:
            raise ValueError(f'Holdout file hash mismatch: {filename}')
    if fresh['month'] != '2026-06' or fresh['unobserved_hours']:
        raise ValueError('Holdout month or source-hour QA failed')
    args.output.mkdir(parents=True, exist_ok=False)
    con = duckdb.connect(config={'threads': 2})
    history = con.execute("SELECT local_timestamp, zone_id, snapshot_count FROM read_parquet(?) WHERE local_timestamp < TIMESTAMP '2026-06-01'", [str(args.history)]).df()
    availability = con.execute("SELECT local_timestamp, zone_id, available_count FROM read_parquet(?) WHERE local_timestamp < TIMESTAMP '2026-06-01'", [str(args.availability)]).df()
    frame = build_available_features(history, availability)
    frame['valid'] = frame[FEATURES + ['y']].notna().all(axis=1)
    days = frame.groupby('origin').agg(rows=('valid', 'size'), valid_rows=('valid', 'sum'))
    valid_days = days.index[(days.rows == 263 * 24) & (days.valid_rows == 263 * 24)]
    train = frame[frame.origin.isin(valid_days)].copy()
    if train.empty:
        raise ValueError('No valid training data')
    numeric = [name for name in FEATURES if name != 'zone_id']
    transform = ColumnTransformer([('zone', OneHotEncoder(handle_unknown='ignore'), ['zone_id']),
                                   ('numeric', StandardScaler(), numeric)], sparse_threshold=1.0)
    models = {'F3': make_pipeline(transform, PoissonRegressor(alpha=1, max_iter=150, tol=0.0001)),
              'F4': HistGradientBoostingRegressor(loss='poisson', max_iter=60, max_leaf_nodes=31,
                       learning_rate=0.1, l2_regularization=1, early_stopping=False, random_state=20261129)}
    for name, model in models.items():
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter('always', ConvergenceWarning)
            model.fit(train[FEATURES], train.y.astype(float))
        if any(issubclass(w.category, ConvergenceWarning) for w in caught):
            raise RuntimeError(f'{name} did not converge')
        joblib.dump(model, args.output / f'{name}_jan_may.joblib')
    # Log fitted model state before accessing any June history for prediction.
    model_manifest = {'protocol_sha256': sha256(args.protocol), 'train_days': int(train.origin.nunique()),
                      'train_rows': len(train), 'train_end_exclusive': '2026-06-01',
                      'model_hashes': {name: sha256(args.output / f'{name}_jan_may.joblib') for name in models}}
    (args.output / 'refit_manifest.json').write_text(json.dumps(model_manifest, indent=2) + '\n')
    results, skipped = [], []
    for origin in pd.date_range('2026-06-01', '2026-06-30', freq='D'):
        start = origin - pd.Timedelta(days=28)
        # Only June rows earlier than the origin are loaded. Current-day target keys are synthetic.
        june_history = con.execute('SELECT local_timestamp, zone_id, snapshot_count FROM read_parquet(?) WHERE local_timestamp >= ? AND local_timestamp < ?',
                                   [str(args.fresh_dir / 'panel.parquet'), start, origin]).df()
        june_available = con.execute('SELECT local_timestamp, zone_id, available_count FROM read_parquet(?) WHERE local_timestamp >= ? AND local_timestamp < ?',
                                     [str(args.fresh_dir / 'availability.parquet'), start, origin]).df()
        old_history = history[(history.local_timestamp >= start) & (history.local_timestamp < origin)]
        old_available = availability[(availability.local_timestamp >= start) & (availability.local_timestamp < origin)]
        target = pd.MultiIndex.from_product([pd.date_range(origin, periods=24, freq='h'), range(1, 264)],
                                             names=['local_timestamp', 'zone_id']).to_frame(index=False)
        target['snapshot_count'] = np.nan
        past = pd.concat([old_history, june_history, target], ignore_index=True)
        avail = pd.concat([old_available, june_available], ignore_index=True)
        day = build_available_features(past, avail)
        day = day[day.origin == origin].copy()
        if len(day) != 263 * 24 or day[FEATURES].isna().any().any():
            skipped.append(str(origin.date()))
            continue
        day['F0'], day['F1'], day['F2'] = day.lag_1, day.lag_7, day.weekly_mean
        for name, model in models.items():
            day[name] = model.predict(day[FEATURES])
        if not np.isfinite(day[['F0','F1','F2','F3','F4']].to_numpy()).all() or (day[['F0','F1','F2','F3','F4']] < 0).any().any():
            raise ValueError(f'Invalid forecast for {origin}')
        results.append(day[['origin', 'local_timestamp', 'zone_id', 'feature_max_timestamp', 'F0', 'F1', 'F2', 'F3', 'F4']])
    if skipped or len(results) != 30:
        raise ValueError(f'Incomplete holdout forecasts; skipped={skipped}')
    con.register('forecast_output', pd.concat(results, ignore_index=True))
    target = str((args.output / 'forecasts_no_labels.parquet').resolve()).replace("'", "''")
    con.execute(f"COPY forecast_output TO '{target}' (FORMAT PARQUET, COMPRESSION ZSTD)")
    manifest = {'protocol_sha256': sha256(args.protocol), 'fresh_panel_sha256': fresh['panel_sha256'],
                'forecast_sha256': sha256(args.output / 'forecasts_no_labels.parquet'),
                'days': len(results), 'skipped': skipped, 'test_labels_in_forecast': False}
    (args.output / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print(json.dumps(manifest, indent=2))


if __name__ == '__main__':
    main()
