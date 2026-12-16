#!/usr/bin/env python3
"""Exploratory residual dispersion by forecast level and actual top-K changes."""
import argparse,json,hashlib
from pathlib import Path
import numpy as np,pandas as pd

def main():
 p=argparse.ArgumentParser();p.add_argument('--residuals',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=False)
 r=pd.read_parquet(a.residuals);result={};rows=[]
 for month,g in r.groupby('month'):
  # Tie-aware quantile bins can be fewer than four; report realized boundaries/counts.
  g=g.copy();g['forecast_bin']=pd.qcut(g.F2,q=4,duplicates='drop')
  for bin_name,x in g.groupby('forecast_bin',observed=True):
   rows.append({'month':month,'bin':str(bin_name),'n':len(x),'mean_forecast':float(x.F2.mean()),'residual_sd':float(x.residual.std()),'residual_mae':float(x.residual.abs().mean())})
  ordered=g.sort_values(['origin','local_timestamp','snapshot_count','zone_id'],ascending=[True,True,False,True]);ordered['rank']=ordered.groupby(['origin','local_timestamp']).cumcount()+1
  top=ordered[ordered['rank']<=10].groupby(['origin','local_timestamp']).zone_id.agg(set);daily=[]
  for _,v in top.groupby(level=0):
   sets=list(v);daily.append(np.mean([len(sets[i]&sets[i-1])/10 for i in range(1,len(sets))]))
  result[month]={'actual_top10_hourly_overlap_mean':float(np.mean(daily)),'days':len(daily),'interpretation':'descriptive ties broken by zone id; not forecast overlap'}
 pd.DataFrame(rows).to_csv(a.output/'forecast_level_dispersion.csv',index=False)
 (a.output/'manifest.json').write_text(json.dumps({'input_sha256':hashlib.sha256(a.residuals.read_bytes()).hexdigest(),'code_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'results':result},indent=2)+'\n');print(json.dumps(result,indent=2))
if __name__=='__main__':main()
