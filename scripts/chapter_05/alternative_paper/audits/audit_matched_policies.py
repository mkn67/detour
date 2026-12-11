#!/usr/bin/env python3
"""Audit matching constraints and solver diagnostics on all eligible April validation days."""
import argparse
import hashlib
import json
import sys
from pathlib import Path
import duckdb
import numpy as np

ALT_DIR = Path(__file__).resolve().parents[1]
ROOT = Path(__file__).resolve().parents[4]
if str(ALT_DIR) not in sys.path:
    sys.path.insert(0, str(ALT_DIR))

from decision import churn, greedy, optimize


def sha256(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(8 * 1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--validation', default=ROOT / 'data/benchmarks/alternative_pickup_hotspots/validation_20261129_02', type=Path)
    p.add_argument('--output', required=False, default=None, type=Path)
    a = p.parse_args()
    manifest = json.loads((a.validation / 'validation_manifest.json').read_text())
    reference = manifest['policy_primary_forecast']
    if reference not in ('F0', 'F1', 'F2'):
        raise ValueError('Primary reference must be seasonal')
    if a.output is not None:
        a.output.mkdir(parents=True, exist_ok=False)
    forecast_file = a.validation / 'april_predictions_no_labels.parquet'
    frame = duckdb.connect().execute("""SELECT * FROM read_parquet(?) WHERE origin >= TIMESTAMP '2026-04-01'
        AND origin < TIMESTAMP '2026-05-01' ORDER BY origin, local_timestamp, zone_id""", [str(forecast_file)]).df()
    rows = []
    for origin, day in frame.groupby('origin'):
        pivot = day.pivot(index='local_timestamp', columns='zone_id', values=reference)
        if pivot.shape != (24, 263) or list(pivot.columns) != list(range(1, 264)) or pivot.isna().any().any():
            raise ValueError(f'incomplete forecast panel on {origin}')
        weights = pivot.to_numpy()
        k, cap = 10, 2
        baseline = greedy(weights, k, cap)
        budget = churn(baseline)
        lookahead = greedy(weights, k, cap, budget=budget, initial=baseline[0], lookahead=3)
        result, optimum = optimize(weights, k, cap, budget, baseline[0], time_limit=30)
        if optimum is None:
            raise RuntimeError(f'No MILP incumbent for {origin}: {result.message}')
        for name, schedule in [('greedy', baseline), ('lookahead3', lookahead), ('milp', optimum)]:
            additions = np.logical_and(schedule[1:], ~schedule[:-1]).sum(axis=1)
            if (not np.array_equal(schedule[0], baseline[0]) or not np.all(schedule.sum(axis=1) == k)
                    or np.any(additions > cap) or churn(schedule) > budget):
                raise AssertionError(f'{name} violates matched constraints')
            rows.append({'date': str(origin.date()), 'policy': name, 'forecast': reference, 'K': k,
                         'cap': cap, 'budget': budget, 'churn': churn(schedule),
                         'predicted_objective': float((weights * schedule).sum()),
                         'primary_status': int(result.status) if name == 'milp' else None,
                         'secondary_status': int(result.secondary.status) if name == 'milp' and result.secondary is not None else None,
                         'mip_gap': float(result.mip_gap) if name == 'milp' and result.mip_gap is not None else None})
        print(str(origin.date()), 'primary_status', result.status, 'secondary_status',
              result.secondary.status if result.secondary is not None else None, flush=True)
        if result.status == 0 and (weights * optimum).sum() + 1e-6 < (weights * baseline).sum():
            raise AssertionError('Optimal MILP is worse than feasible greedy objective')
    if len(rows) != 3 * int(manifest['validation_days']):
        raise ValueError('Missing eligible validation days')
    output = {'status': 'validation_feasibility_diagnostic', 'forecasts_sha256': sha256(forecast_file),
              'validation_manifest_sha256': sha256(a.validation / 'validation_manifest.json'),
              'script_sha256': sha256(Path(__file__)), 'decision_code_sha256': sha256(ALT_DIR / 'decision.py'),
              'objective_tolerance': 1e-7, 'results': rows,
              'note': 'Predicted objective only; no actual labels used.'}
    if a.output is not None:
        (a.output / 'matched_policy_audit.json').write_text(json.dumps(output, indent=2) + '\n')
    print(json.dumps(output, indent=2))


if __name__ == '__main__':
    main()
