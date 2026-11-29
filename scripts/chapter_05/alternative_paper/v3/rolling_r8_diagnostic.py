#!/usr/bin/env python3
"""Historical marginal residual intervals under a simulated R8 availability rule."""
import argparse, hashlib, json
from pathlib import Path
import numpy as np
import pandas as pd

def digest(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(8*1024*1024),b''):h.update(b)
 return h.hexdigest()

def intervals(origin, history, predictions, window):
 """Only histories with assumed availability <= origin; no target labels read."""
 origin=pd.Timestamp(origin)
 if not isinstance(history.index,pd.DatetimeIndex) or history.index.has_duplicates:raise ValueError('invalid history index')
 legal=history.loc[history.index+pd.Timedelta(days=8)<=origin].sort_index()
 if len(legal)<window:return None
 chosen=legal.tail(window)
 if chosen.isna().any().any() or predictions.isna().any():raise ValueError('incomplete input')
 q=chosen.quantile([.1,.9],axis=0,interpolation='linear')
 return pd.DataFrame({'prediction':predictions,'lower':predictions+q.loc[.1],'upper':predictions+q.loc[.9]}),chosen.index

def main():
 p=argparse.ArgumentParser();p.add_argument('--residuals',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=False)
 data=pd.read_parquet(a.residuals); keys=['origin','hour','zone_id']
 if data.duplicated(keys).any() or (data.feature_max_timestamp>=data.origin).any() or data[['F2','snapshot_count','residual']].isna().any().any():raise ValueError('invalid data')
 histories=data.pivot(index='origin',columns=['hour','zone_id'],values='residual').sort_index(); forecasts=data.pivot(index='origin',columns=['hour','zone_id'],values='F2').sort_index(); actual=data.pivot(index='origin',columns=['hour','zone_id'],values='snapshot_count').sort_index()
 if len(histories.columns)!=24*263 or histories.isna().any().any():raise ValueError('incomplete panel')
 outputs=[];records=[]
 for origin in histories.index:
  for w in (14,21,28):
   res=intervals(origin,histories,forecasts.loc[origin],w)
   if res is None:records.append({'origin':origin,'window':w,'status':'cold_start','history_dates':[]});continue
   frame,used=res;assert (used+pd.Timedelta(days=8)<=origin).all()
   # Only now read target outcome: intervals above do not receive target labels.
   frame['actual']=actual.loc[origin];frame['covered']=(frame.actual>=frame.lower)&(frame.actual<=frame.upper);frame['width']=frame.upper-frame.lower
   frame=frame.reset_index();frame['origin']=origin;frame['window']=w;outputs.append(frame)
   records.append({'origin':origin,'window':w,'status':'scored','history_dates':[str(d.date()) for d in used]})
 out=pd.concat(outputs,ignore_index=True);out.to_parquet(a.output/'intervals_scored_exploratory.parquet',index=False);rec=pd.DataFrame(records);rec.to_json(a.output/'history_manifest.json',orient='records',date_format='iso',indent=2)
 summary={}
 for w,g in out.groupby('window'):
  byday=g.groupby('origin').covered.mean();summary[str(w)]={'scored_origins':int(g.origin.nunique()),'cold_start_origins':int(((rec.window==w)&(rec.status=='cold_start')).sum()),'n_zone_hours':len(g),'pooled_coverage':float(g.covered.mean()),'average_day_coverage':float(byday.mean()),'min_day_coverage':float(byday.min()),'max_day_coverage':float(byday.max()),'mean_width':float(g.width.mean()),'negative_lower_fraction':float((g.lower<0).mean())}
 manifest={'status':'exploratory simulated R8; no proof of feed arrival or coverage beyond observed days','input_sha256':digest(a.residuals),'code_sha256':digest(Path(__file__)),'quantiles':[.1,.9],'windows':[14,21,28],'summary':summary}
 (a.output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n');print(json.dumps(summary,indent=2))
if __name__=='__main__':main()
