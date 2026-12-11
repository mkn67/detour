#!/usr/bin/env python3
"""Check rounded numeric rows in paper forecast and policy tables against CSV artifacts."""
import argparse
import json
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[4]
BASE = ROOT / 'data/benchmarks/alternative_pickup_hotspots'
PAPER = ROOT / 'chapters/05_conclusion_future_work/alternative_paper/v2/PAPER_DRAFT.md'


def value(text):
    text=text.strip().replace('%','').replace(' ','')
    if ',' in text:
        return float(text.replace('.','').replace(',','.'))
    return float(text.replace('.',''))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',required=False,default=None,type=Path)
    args=p.parse_args()
    if args.output is not None and args.output.exists():raise FileExistsError(args.output)
    lines=PAPER.read_text().splitlines()
    sources={
      '4.1': ('forecast',BASE/'may_forecast_scores_20261129_02/forecast_metrics.csv'),
      '4.2': ('policy',BASE/'may_backtest_20261129_01/metrics.csv'),
      '4.4_forecast': ('forecast',BASE/'june_scores_20261129_01/forecast_metrics.csv'),
      '4.4_policy': ('policy',BASE/'june_evaluation_20261129_01/metrics.csv')}
    tables={k:pd.read_csv(path).set_index('method' if kind=='forecast' else 'policy') for k,(kind,path) in sources.items()}
    mapping={'P0 static':'P0_static','P1 hourly':'P1_hourly','P2 Cap-2':'P2_c2','P3 Lookahead-3':'P3_lookahead3',
             'P4 matched':'P4_matched','O1 unrestricted':'O1_unrestricted','O2 constrained':'O2_constrained'}
    section=None; checks=0; matched={k:0 for k in sources}
    for line in lines:
        if line.startswith('### 4.1 '):section='4.1'
        elif line.startswith('### 4.2 '):section='4.2'
        elif line.startswith('### 4.4 '):section='4.4'
        elif line.startswith('### ') or line.startswith('## '):section=None
        if not section or not line.startswith('| '):continue
        cells=[x.strip() for x in line.strip().strip('|').split('|')]
        label=cells[0]
        if label in mapping:
            key='4.4_policy' if section=='4.4' else section
            if key not in tables:continue
            source=tables[key].loc[mapping[label]]
            if abs(value(cells[1])-float(source.coverage_pct))>0.000051 or int(value(cells[2]))!=int(source.churn):
                raise AssertionError(f'{key}: policy row mismatch {label}')
            checks+=2;matched[key]+=1
        elif label.split(',')[0] in ['F0','F1','F2','F3','F4']:
            key='4.4_forecast' if section=='4.4' else section
            if key not in tables:continue
            source=tables[key].loc[label.split(',')[0]]
            if (abs(value(cells[1])-float(source.MAE))>0.000051 or
                abs(value(cells[2])-100*float(source.WAPE))>0.000051 or
                abs(value(cells[3])-float(source.coverage_pct))>0.000051):
                raise AssertionError(f'{key}: forecast row mismatch {label}')
            checks+=3;matched[key]+=1
    expected={'4.1':5,'4.2':7,'4.4_forecast':5,'4.4_policy':5}
    if matched!=expected:raise AssertionError(f'Table coverage mismatch: {matched}')
    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps({'checks':checks,'rows':matched,'status':'matched within four-decimal rounding'},indent=2)+'\n')
    print('Paper main tables:',checks,'values match artifacts')


if __name__=='__main__':main()
