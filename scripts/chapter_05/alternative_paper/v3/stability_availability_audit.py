#!/usr/bin/env python3
"""Exploratory block stability and assumed R8 availability; no observed receipt claims."""
import argparse,hashlib,json
from pathlib import Path
import numpy as np,pandas as pd

def digest(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for block in iter(lambda:f.read(8*1024*1024),b''):h.update(block)
 return h.hexdigest()
def pooled(a,b):
 x=a.ravel();y=b.ravel();x=x-x.mean();y=y-y.mean();d=np.sqrt(x@x*(y@y));return float(x@y/d) if d else float('nan')
def spstat(a,pairs):
 # Input day × hour × zone, independently center each pair series on sampled days.
 x=a[:,:,pairs[:,0]];y=a[:,:,pairs[:,1]];x=x-x.mean(0);y=y-y.mean(0)
 d=np.sqrt((x*x).sum(0)*(y*y).sum(0));c=np.divide((x*y).sum(0),d,out=np.full_like(d,np.nan),where=d>0)
 return float(np.nanmedian(c)),int(np.isfinite(c).sum())
def quant(x):return [float(v) for v in np.quantile(x,[.025,.5,.975])]
def main():
 p=argparse.ArgumentParser();p.add_argument('--residuals',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=False)
 data=pd.read_parquet(a.residuals);rng=np.random.default_rng(20261129);reports={};dates={}
 for month,g in data.groupby('month'):
  zones=np.sort(g.zone_id.unique()); origins=np.sort(g.origin.unique()); dates[month]=pd.to_datetime(origins)
  if len(zones)!=263 or len(g)!=len(origins)*24*263:raise ValueError('incomplete panel')
  o=g.sort_values(['origin','hour','zone_id']); arr=o.residual.to_numpy().reshape(len(origins),24,len(zones)); borough=o.groupby('zone_id').borough.first().reindex(zones).to_numpy();n=len(arr)
  allpairs=np.array([(i,j) for i in range(263) for j in range(i+1,263) if borough[i]==borough[j]])
  pair=allpairs[rng.choice(len(allpairs),size=300,replace=False)];center=arr-arr.mean(0); temporal=pooled(center[:-1],center[1:]); spatial,nvalid=spstat(center,pair)
  tboot=[];sboot=[];tnull=[];snull=[]
  for k in range(500):
   starts=rng.integers(0,n-7+1,size=(n+6)//7);blocks=np.stack([arr[t:t+7] for t in starts]);bb=blocks.reshape(-1,24,263);bb=bb-bb.mean(0);bb=bb.reshape(len(starts),7,24,263)
   tboot.append(pooled(bb[:,:-1],bb[:,1:]));sboot.append(spstat(bb.reshape(-1,24,263),pair)[0])
   temp=np.empty_like(arr);sp=np.empty_like(arr)
   for z in range(263):
    temp[:,:,z]=arr[rng.permutation(n),:,z];sp[:,:,z]=np.roll(arr[:,:,z],int(rng.integers(n)),axis=0)
   temp-=temp.mean(0);tnull.append(pooled(temp[:-1],temp[1:]));snull.append(spstat(sp,pair)[0])
  reports[month]={'days':n,'temporal_observed':temporal,'temporal_block7_ci95_median':quant(tboot),'temporal_shuffle_null_quantiles':quant(tnull),'spatial_pair_sample':len(pair),'spatial_finite_pair_hour_stats':nvalid,'spatial_observed_median':spatial,'spatial_block7_ci95_median':quant(sboot),'spatial_circular_shift_null_quantiles':quant(snull)}
  pd.DataFrame({'zone_i':zones[pair[:,0]],'zone_j':zones[pair[:,1]]}).to_csv(a.output/(month+'_sampled_pairs.csv'),index=False)
 allorigins=sorted(pd.Timestamp(d) for ds in dates.values() for d in ds); eligibility=[]; summaries=[]
 for origin in allorigins:
  eligible=[pd.Timestamp(d) for d in allorigins if pd.Timestamp(d)+pd.Timedelta(days=8)<=origin]
  for source in eligible:eligibility.append({'origin':origin,'residual_origin':source,'assumed_available_at':source+pd.Timedelta(days=8),'assumption':'R8_simulated_not_observed'})
  summaries.append({'origin':origin,'available_residual_days':len(eligible),'ge_14':len(eligible)>=14,'ge_21':len(eligible)>=21,'ge_28':len(eligible)>=28})
 elig=pd.DataFrame(eligibility);assert (elig.assumed_available_at<=elig.origin).all() and (elig.residual_origin<elig.origin).all()
 elig.to_csv(a.output/'r8_eligible_pairs.csv',index=False);summ=pd.DataFrame(summaries);summ.to_csv(a.output/'r8_inventory.csv',index=False)
 res={'source_sha256':digest(a.residuals),'code_sha256':digest(Path(__file__)),'bootstrap_and_null_draws':500,'seed':20261129,'block_days':7,'results':reports,'availability':{'rule':'R8_simulated_not_observed','n_origins':len(summ),'ge14_origins':int(summ.ge_14.sum()),'ge21_origins':int(summ.ge_21.sum()),'ge28_origins':int(summ.ge_28.sum()),'earliest_origin':str(summ.origin.min()),'latest_origin':str(summ.origin.max()),'observed_receipt_timestamps':0}}
 (a.output/'manifest.json').write_text(json.dumps(res,indent=2)+'\n');print(json.dumps(res['results'],indent=2));print(json.dumps(res['availability'],indent=2))
if __name__=='__main__':main()
