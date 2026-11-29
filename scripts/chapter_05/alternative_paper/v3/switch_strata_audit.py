#!/usr/bin/env python3
"""Describe observed net P2 switch gains by forecast-gain strata; exploratory only."""
import argparse,hashlib,json
from pathlib import Path
import numpy as np,pandas as pd

def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--input',required=True,type=Path);p.add_argument('--output',required=True,type=Path);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=False)
 d=pd.read_csv(a.input,parse_dates=['origin','target']);keys=['month','origin','target']
 if d.duplicated(keys).any() or not (d.forecast_gain>0).all() or d[['forecast_gain','realized_gain']].isna().any().any():raise ValueError('invalid switch gain input')
 rows=[]
 for month,g in d.groupby('month'):
  g=g.copy();g['gain_bin']=pd.qcut(g.forecast_gain,q=3,duplicates='drop');g['error']=g.realized_gain-g.forecast_gain
  for label,x in g.groupby('gain_bin',observed=True):
   daily=x.assign(negative=x.realized_gain.lt(0)).groupby('origin').negative.mean()
   rows.append({'month':month,'bin':str(label),'hours':len(x),'days':int(x.origin.nunique()),'forecast_gain_mean':float(x.forecast_gain.mean()),'forecast_gain_median':float(x.forecast_gain.median()),'realized_gain_mean':float(x.realized_gain.mean()),'realized_gain_median':float(x.realized_gain.median()),'realized_negative_hours':int((x.realized_gain<0).sum()),'realized_zero_hours':int((x.realized_gain==0).sum()),'negative_fraction':float((x.realized_gain<0).mean()),'daily_negative_fraction_q25_q75':[float(q) for q in daily.quantile([.25,.75])],'mean_gain_error':float(x.error.mean())})
 out=pd.DataFrame(rows);out.to_json(a.output/'strata.json',orient='records',indent=2);result={'input_sha256':digest(a.input),'code_sha256':digest(Path(__file__)),'scope':'post-hoc P2 aggregate-hour; bins estimated per month; no causal inference','results':rows};(a.output/'manifest.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(rows,indent=2))
if __name__=='__main__':main()
