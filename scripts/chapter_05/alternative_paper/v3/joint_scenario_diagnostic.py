"""Post-hoc joint vs independent residual scenarios under simulated R8."""
import argparse,hashlib,json
from pathlib import Path
import numpy as np,pandas as pd

def h(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def generate(origin,history,prediction,n,seed,window=28):
 if not isinstance(history.index,pd.DatetimeIndex) or history.index.has_duplicates or n<2 or window<2:raise ValueError('invalid history')
 legal=history.loc[history.index+pd.Timedelta(days=8)<=pd.Timestamp(origin)].sort_index().tail(window)
 if len(legal)<window:raise ValueError('cold start')
 if legal.isna().any().any() or prediction.isna().any() or not legal.columns.equals(prediction.index):raise ValueError('missing or misaligned input')
 rng=np.random.default_rng(seed);a=legal.to_numpy();p=prediction.to_numpy();days=rng.integers(window,size=n);idx=rng.integers(window,size=(n,len(p)))
 raw_joint=p+a[days];raw_i=p+a[idx,np.arange(len(p))[None,:]]
 return np.maximum(raw_joint,0),np.maximum(raw_i,0),legal.index,{'joint':float((raw_joint<0).mean()),'independent':float((raw_i<0).mean())}
def energy(s,y):
 # exact finite-ensemble energy score, includes ordered pairs and diagonals.
 a=np.linalg.norm(s-y,axis=1).mean();b=sum(np.linalg.norm(s-s[i],axis=1).sum() for i in range(len(s)))/(2*len(s)**2)
 return float((a-b)/np.sqrt(s.shape[1]))
def main():
 p=argparse.ArgumentParser();p.add_argument('--residuals',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=False)
 df=pd.read_parquet(a.residuals)
 if df.duplicated(['origin','hour','zone_id']).any() or (df.feature_max_timestamp>=df.origin).any():raise ValueError('keys/cutoff invalid')
 history=df.pivot(index='origin',columns=['hour','zone_id'],values='residual').sort_index();pred=df.pivot(index='origin',columns=['hour','zone_id'],values='F2').sort_index();actual=df.pivot(index='origin',columns=['hour','zone_id'],values='snapshot_count').sort_index()
 if history.shape[1]!=6312 or history.isna().any().any() or actual.isna().any().any():raise ValueError('incomplete input')
 records=[];cold=0
 for i,origin in enumerate(history.index):
  if len(history.loc[history.index+pd.Timedelta(days=8)<=origin])<28:cold+=1;continue
  joint,ind,used,clips=generate(origin,history,pred.loc[origin],100,20261129+i);assert (used+pd.Timedelta(days=8)<=origin).all()
  y=actual.loc[origin].to_numpy()
  for name,s in [('joint',joint),('independent',ind)]:
   q=np.quantile(s,[.1,.9],axis=0);qsum=np.quantile(s.sum(axis=1),[.1,.9]);records.append({'origin':str(origin.date()),'method':name,'history_dates':[str(x.date()) for x in used],'coverage_cells':float(((y>=q[0])&(y<=q[1])).mean()),'coverage_daily_total':bool(qsum[0]<=y.sum()<=qsum[1]),'daily_total_interval_width':float(qsum[1]-qsum[0]),'energy_score_normalized':energy(s,y),'clip_fraction':clips[name]})
 summary={}
 for name in ('joint','independent'):
  x=[r for r in records if r['method']==name];summary[name]={'origins':len(x),'mean_cell_coverage':float(np.mean([r['coverage_cells'] for r in x])),'daily_total_covered_days':sum(r['coverage_daily_total'] for r in x),'mean_total_interval_width':float(np.mean([r['daily_total_interval_width'] for r in x])),'mean_energy_score':float(np.mean([r['energy_score_normalized'] for r in x])),'mean_clip_fraction':float(np.mean([r['clip_fraction'] for r in x]))}
 result={'scope':'exploratory R8 simulated; May/June seen; not real-time or validated joint calibration','input_sha256':h(a.residuals),'code_sha256':h(Path(__file__)),'window':28,'n_scenarios':100,'seed_rule':'20261129+origin index','cold_start_origins':cold,'summary':summary,'per_origin':records}
 (a.output/'manifest.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({'cold_start':cold,'summary':summary},indent=2))
if __name__=='__main__':main()
