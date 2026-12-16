#!/usr/bin/env python3
"""Freeze the corrected June protocol before building or scoring holdout data."""
import argparse
import hashlib
import json
from pathlib import Path
import duckdb
import numpy
import pandas
import scipy
import sklearn

ROOT = Path(__file__).resolve().parents[4]
BASE = ROOT / 'data/benchmarks/alternative_pickup_hotspots'
SCRIPTS = ROOT / 'scripts/chapter_05/alternative_paper'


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
    args = p.parse_args()
    names = ['prepare_fresh_holdout.py', 'fresh_forecast.py', 'fresh_evaluate.py',
             'score_fresh_forecasts.py', 'features.py', 'features_available.py', 'decision.py']
    historical = [BASE / 'panel_audit_20261129_03/panel_snapshot_classified.parquet',
                  BASE / 'completion_audit_20261129_01/available_previous_day_counts.parquet']
    validation = BASE / 'availability_validation_20261129_01/validation_manifest.json'
    info = json.loads(validation.read_text())
    if info['F_ref'] != 'F2' or info['F_best_candidate'] != 'F4':
        raise ValueError('Unexpected April model selection')
    config = {
        'status': 'frozen_before_june_panel_and_forecast',
        'independence': 'June outcomes not inspected; May was previously evaluated and informed the timing correction.',
        'target_month': '2026-06', 'fit_end_exclusive': '2026-06-01',
        'raw_file_sha256': sha256(args.raw),
        'training_input_hashes': {str(path): sha256(path) for path in historical},
        'code_hashes': {str(SCRIPTS / name): sha256(SCRIPTS / name) for name in names},
        'validation_manifest_sha256': sha256(validation),
        'forecast': {'reference': 'F2', 'secondary': 'F4', 'others': ['F0', 'F1', 'F3'],
                     'lag1': 'only trips completed before origin', 'lag_weeks': [7, 14, 21, 28],
                     'availability_assumption': 'completed, filtered trips are received by origin'},
        'models': {'F3': 'PoissonRegressor alpha=1, max_iter=150, tol=0.0001, one-hot zone',
                   'F4': 'HistGradientBoosting Poisson, iterations=60, leaves=31, learning_rate=0.1, l2=1, zone ordinal'},
        'decision': {'K': 10, 'cap': 2, 'reference': 'F2', 'budget': 'daily P2 churn',
                     'P4_init': 'P2 initial top-10', 'MILP_time_limit_seconds_each_stage': 30,
                     'lexicographic_objective_tolerance': 1e-7},
        'uncertainty': {'method': 'paired moving block of 7 consecutive days', 'resamples': 10000, 'seed': 20261129},
        'thresholds': {'churn_reduction_fraction': 0.20, 'max_coverage_loss_pp': 0.10},
        'limitations': ['May was observed before correction', 'public TLC data is monthly with delay',
                        'source snapshot completeness is unverified', 'one independent test month'],
        'libraries': {'duckdb': duckdb.__version__, 'numpy': numpy.__version__, 'pandas': pandas.__version__,
                      'scipy': scipy.__version__, 'sklearn': sklearn.__version__}}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('x') as f:
        json.dump(config, f, indent=2)
        f.write('\n')
    print('Frozen protocol SHA-256:', sha256(args.output))


if __name__ == '__main__':
    main()
