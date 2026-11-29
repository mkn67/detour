#!/usr/bin/env python3
"""Compare aggregate swap gains per hour for saved P2 schedules; retrospective only."""
import argparse,hashlib,json
from pathlib import Path
import pandas as pd
ROOT=Path(__file__).resolve().parents[4];BASE=ROOT/'data/benchmarks/alternative_pickup_hotspots'
def hashfile(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for c in iter(lambda:f.read(8388608),b''):h.update(c)
 return h.hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--residuals',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=False)
 data=pd.read_parquet(a.residuals);outs=[]; inputs={'residuals':a.residuals}
 for month,session in [('may','may_backtest_20261129_01'),('june','june_evaluation_20261129_01')]:
  path=BASE/session/'schedules.parquet';inputs[month+'_schedule']=path
  sched=pd.read_parquet(path);sched=sched[sched.policy=='P2_c2'];r=data[data.month==month]
  for origin,grp in sched.groupby('origin'):
   bytime={t:set(g.zone_id) for t,g in grp.groupby('local_timestamp')}; ts=sorted(bytime)
   values=r[r.origin==origin].set_index(['local_timestamp','zone_id'])[['F2','snapshot_count']]
   if len(ts)!=24 or any(len(s)!=10 for s in bytime.values()):raise ValueError('invalid schedule')
   for i in range(1,len(ts)):
    before=bytime[ts[i-1]];after=bytime[ts[i]];adds=after-before;removes=before-after
    if len(adds)!=len(removes):raise ValueError('cardinality mismatch')
    if not adds:continue
    v=values.loc[ts[i]]
    predicted=float(v.loc[list(adds),'F2'].sum()-v.loc[list(removes),'F2'].sum())
    realized=float(v.loc[list(adds),'snapshot_count'].sum()-v.loc[list(removes),'snapshot_count'].sum())
    outs.append({'month':month,'origin':origin,'target':ts[i],'n_swaps':len(adds),'forecast_gain':predicted,'realized_gain':realized})
 df=pd.DataFrame(outs);df.to_csv(a.output/'switch_gains.csv',index=False)
 summary={}
 for month,g in df.groupby('month'):
  summary[month]={'switch_hours':len(g),'swaps':int(g.n_swaps.sum()),'forecast_gain_positive_hours':int((g.forecast_gain>0).sum()),'realized_gain_negative_hours':int((g.realized_gain<0).sum()),'realized_gain_zero_hours':int((g.realized_gain==0).sum()),'mean_forecast_gain':float(g.forecast_gain.mean()),'mean_realized_gain':float(g.realized_gain.mean()),'note':'net gain of sets exchanged for target hour, not causal intervention; no one-to-one swap matching'}
 (a.output/'manifest.json').write_text(json.dumps({'scope':'exploratory; saved P2 schedules; label arrival unknown','input_hashes':{k:hashfile(v) for k,v in inputs.items()},'code_hash':hashfile(Path(__file__)),'results':summary},indent=2)+'\n');print(json.dumps(summary,indent=2))
if __name__=='__main__':main()
