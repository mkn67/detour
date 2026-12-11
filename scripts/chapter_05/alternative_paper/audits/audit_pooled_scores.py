#!/usr/bin/env python3
"""Recompute pooled policy metrics from the saved per-day sufficient statistics."""
import argparse
import json
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[4]
BASE = ROOT / 'data/benchmarks/alternative_pickup_hotspots'


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, required=False, default=None)
    args = p.parse_args()
    if args.output is not None and args.output.exists():
        raise FileExistsError(args.output)
    result = {}
    for name in ['may_backtest_20261129_01','june_evaluation_20261129_01','june_f4_evaluation_20261129_01']:
        daily = pd.read_csv(BASE/name/'daily_metrics.csv')
        original = pd.read_csv(BASE/name/'metrics.csv').set_index('policy')
        pooled = daily.groupby('policy').agg(covered=('covered','sum'),total=('total','sum'),
                                              churn=('churn','sum'),days=('date','size'))
        pooled['coverage_pct'] = 100*pooled.covered/pooled.total
        pd.testing.assert_frame_equal(pooled.sort_index(),original[pooled.columns].sort_index(),
                                      check_dtype=False,rtol=1e-12,atol=1e-10)
        result[name] = {'policies':len(pooled),'days':int(daily.date.nunique()),'match':True}
    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result,indent=2)+'\n')
    print('Pooled metrics match in three sessions')


if __name__ == '__main__': main()
