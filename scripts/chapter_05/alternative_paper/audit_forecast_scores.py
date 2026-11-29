#!/usr/bin/env python3
"""Independently recompute forecast scores and top-10 coverage with pandas."""
import argparse
import json
from pathlib import Path
import duckdb
import pandas as pd


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--forecasts', type=Path, required=True)
    p.add_argument('--panel', type=Path, required=True)
    p.add_argument('--scores', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    if a.output.exists():
        raise FileExistsError(a.output)
    c = duckdb.connect()
    forecasts = c.execute('SELECT * FROM read_parquet(?)', [str(a.forecasts)]).df()
    labels = c.execute('SELECT local_timestamp,zone_id,snapshot_count FROM read_parquet(?)', [str(a.panel)]).df()
    frame = forecasts.merge(labels, on=['local_timestamp','zone_id'], how='left', validate='one_to_one')
    if frame.snapshot_count.isna().any() or frame.snapshot_count.sum() == 0:
        raise ValueError('Missing or zero-total labels')
    original = pd.read_csv(a.scores).set_index('method')
    results = []
    for model in ['F0','F1','F2','F3','F4']:
        ranked = frame.sort_values(['local_timestamp',model,'zone_id'], ascending=[True,False,True])
        selected = ranked.groupby('local_timestamp',sort=False).head(10)
        error = (frame[model] - frame.snapshot_count).abs()
        metrics = {'MAE':float(error.mean()), 'WAPE':float(error.sum()/frame.snapshot_count.sum()),
                   'coverage_pct':float(100*selected.snapshot_count.sum()/frame.snapshot_count.sum())}
        for key, value in metrics.items():
            if abs(float(original.loc[model,key])-value) > 1e-9:
                raise ValueError(f'{model} {key} mismatch')
        results.append({'model':model,**metrics})
    a.output.write_text(json.dumps(results,indent=2)+'\n')
    print('Five forecast scores match on',len(frame),'zone-hours')


if __name__ == '__main__':
    main()
