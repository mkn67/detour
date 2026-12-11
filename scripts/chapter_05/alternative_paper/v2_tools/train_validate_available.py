#!/usr/bin/env python3
"""Fit fixed development models and select by April, never reading May labels."""
import argparse
import hashlib
import json
import os
import sys
import warnings
from pathlib import Path

os.environ.setdefault('OMP_NUM_THREADS', '2')
os.environ.setdefault('OPENBLAS_NUM_THREADS', '2')
os.environ.setdefault('MKL_NUM_THREADS', '2')
ALT_DIR = Path(__file__).resolve().parents[1]
if str(ALT_DIR) not in sys.path:
    sys.path.insert(0, str(ALT_DIR))

import duckdb
import joblib
import numpy as np
import pandas as pd
import scipy
import sklearn
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.exceptions import ConvergenceWarning
from sklearn.linear_model import PoissonRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from features import FEATURES
from features_available import build_available_features


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(8 * 1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--audit-dir', required=True, type=Path)
    p.add_argument('--output', required=True, type=Path)
    p.add_argument('--availability', required=True, type=Path)
    a = p.parse_args()
    panel_path = a.audit_dir / 'panel_snapshot_classified.parquet'
    audit = json.loads((a.audit_dir / 'manifest.json').read_text())
    if digest(panel_path) != audit['classified_panel_sha256']:
        raise ValueError('Panel hash mismatch')
    a.output.mkdir(parents=True, exist_ok=False)
    config = {'status': 'post_holdout_protocol_correction_development_validation_only', 'train_end_exclusive': '2026-04-01',
        'validation_end_exclusive': '2026-05-01', 'seed': 20261129,
        'features': FEATURES, 'validity': 'all 263 zones x 24 hours and all common features non-null per day',
        'zero_policy': 'zero in verified local snapshot; upstream completeness unverified',
        'F3': {'model': 'PoissonRegressor', 'alpha': 1.0, 'max_iter': 150, 'tol': 0.0001,
               'zone': 'one-hot, fitted on Jan-Mar', 'scaling': 'numeric standard scaler fitted on Jan-Mar'},
        'F4': {'model': 'HistGradientBoostingRegressor', 'loss': 'poisson', 'max_iter': 60,
               'max_leaf_nodes': 31, 'learning_rate': 0.1, 'l2_regularization': 1.0,
               'zone': 'integer ordinal', 'early_stopping': False},
        'selection': 'April WAPE, then MAE, then model ID; compare F0-F2 and F3-F4 separately',
        'panel_sha256': digest(panel_path), 'availability_sha256': digest(a.availability), 'availability_code_sha256': digest(ALT_DIR / 'features_available.py'), 'audit_manifest_sha256': digest(a.audit_dir / 'manifest.json'),
        'feature_code_sha256': digest(ALT_DIR / 'features.py'),
        'script_sha256': digest(Path(__file__)), 'sklearn': sklearn.__version__, 'scipy': scipy.__version__,
        'pandas': pd.__version__, 'duckdb': duckdb.__version__}
    config_path = a.output / 'config_before_training.json'
    config_path.write_text(json.dumps(config, ensure_ascii=False, indent=2) + '\n')
    config_hash = digest(config_path)
    print('Config frozen before data load:', config_hash, flush=True)
    con = duckdb.connect(config={'threads': 2})
    panel = con.execute("""SELECT local_timestamp, zone_id, snapshot_count FROM read_parquet(?)
                           WHERE local_timestamp < TIMESTAMP '2026-05-01'""", [str(panel_path)]).df()
    availability = con.execute("SELECT local_timestamp,zone_id,available_count FROM read_parquet(?) WHERE local_timestamp < TIMESTAMP '2026-05-01'", [str(a.availability)]).df()
    frame = build_available_features(panel, availability)
    frame = frame[frame.origin < pd.Timestamp('2026-05-01')].copy()
    frame['row_ok'] = frame[FEATURES + ['y']].notna().all(axis=1)
    day_qc = frame.groupby('origin').agg(rows=('row_ok', 'size'), valid_rows=('row_ok', 'sum'))
    good_days = day_qc.index[(day_qc.rows == 263 * 24) & (day_qc.valid_rows == 263 * 24)]
    train = frame[(frame.origin < '2026-04-01') & frame.origin.isin(good_days)].copy()
    val = frame[(frame.origin >= '2026-04-01') & frame.origin.isin(good_days)].copy()
    if train.empty or val.empty or len(train) != train.origin.nunique() * 263 * 24:
        raise ValueError('Insufficient valid train/validation data')
    day_qc.to_csv(a.output / 'day_quality.csv')
    print(f'train={len(train)} rows ({train.origin.nunique()} days), validation={len(val)} rows ({val.origin.nunique()} days)', flush=True)
    numerical = [name for name in FEATURES if name != 'zone_id']
    transform = ColumnTransformer([('zone', OneHotEncoder(handle_unknown='ignore'), ['zone_id']),
                                   ('numeric', StandardScaler(), numerical)], sparse_threshold=1.0)
    models = {'F3': make_pipeline(transform, PoissonRegressor(alpha=1.0, max_iter=150, tol=0.0001)),
              'F4': HistGradientBoostingRegressor(loss='poisson', max_iter=60, max_leaf_nodes=31,
                        learning_rate=0.1, l2_regularization=1.0, early_stopping=False, random_state=20261129)}
    predictions = {'F0': val.lag_1.to_numpy(dtype=float), 'F1': val.lag_7.to_numpy(dtype=float),
                   'F2': val.weekly_mean.to_numpy(dtype=float)}
    model_warnings = []
    for name, model in models.items():
        print('Fitting', name, flush=True)
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter('always', ConvergenceWarning)
            model.fit(train[FEATURES], train.y.astype(float))
        model_warnings.extend(f'{name}: {w.message}' for w in caught)
        predictions[name] = model.predict(val[FEATURES])
        joblib.dump(model, a.output / f'{name}_jan_mar.joblib')
    actual = val.y.to_numpy(dtype=float)
    rows = []
    output = val[['origin', 'local_timestamp', 'zone_id', 'feature_max_timestamp']].copy()
    for name, yhat in predictions.items():
        if not np.isfinite(yhat).all() or (yhat < 0).any():
            raise ValueError(f'{name}: invalid forecast')
        error = np.abs(actual - yhat)
        rows.append({'forecast_id': name, 'MAE': float(error.mean()),
                     'WAPE': float(error.sum() / actual.sum()) if actual.sum() else None})
        output[name] = yhat
    results = pd.DataFrame(rows).sort_values(['WAPE', 'MAE', 'forecast_id'])
    results.to_csv(a.output / 'april_validation_metrics.csv', index=False)
    con.register('prediction_output', output)
    target = str((a.output / 'april_predictions_no_labels.parquet').resolve()).replace("'", "''")
    con.execute(f"COPY prediction_output TO '{target}' (FORMAT PARQUET, COMPRESSION ZSTD)")
    f_ref = results[results.forecast_id.isin(['F0', 'F1', 'F2'])].iloc[0]
    f_best = results[results.forecast_id.isin(['F3', 'F4'])].iloc[0]
    summary = {'config_sha256': config_hash, 'train_days': int(train.origin.nunique()),
               'validation_days': int(val.origin.nunique()), 'train_rows': len(train), 'validation_rows': len(val),
               'F_ref': f_ref.forecast_id, 'F_best_candidate': f_best.forecast_id,
               'policy_primary_forecast': f_ref.forecast_id, 'policy_secondary_forecast': f_best.forecast_id,
               'warnings': model_warnings,
               'limits': 'Post-holdout methodological correction using April validation only; no new untouched May holdout remains.'}
    (a.output / 'validation_manifest.json').write_text(json.dumps(summary, indent=2) + '\n')
    print(results.to_string(index=False), flush=True)
    print(json.dumps(summary, indent=2), flush=True)


if __name__ == '__main__':
    main()
