#!/usr/bin/env python3
"""Compare finite-sample temporal bootstrap estimators; synthetic AR1 and observed F2."""
import argparse,hashlib,json
from pathlib import Path
import numpy as np,pandas as pd

def digest(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(8*1024*1024),b''):h.update(b)
 return h.hexdigest()
def corr(a,b):
 x=a.ravel();y=b.ravel();x=x-x.mean();y=y-y.mean();return float((x@y)/np.sqrt((x@x)*(y@y)))
def estimate(a):
 c=a-a.mean(axis=0);return corr(c[:-1],c[1:])
def boot(a,rng,draws):
 n=len(a); mean=a.mean(axis=0);num=(n+6)//7; old=[];fixed=[]
 for _ in range(draws):
  starts=rng.integers(0,n-6,size=num); blocks=np.stack([a[t:t+7] for t in starts]);flat=blocks.reshape(-1,*a.shape[1:]);recenter=flat-flat.mean(0);fixedcenter=flat-mean
  for store,arr in ((old,recenter),(fixed,fixedcenter)):
   v=arr.reshape(num,7,*a.shape[1:]);store.append(corr(v[:,:-1],v[:,1:]))
 return np.asarray(old),np.asarray(fixed)
def summary(obs,x):return {'median':float(np.median(x)),'median_minus_observed':float(np.median(x)-obs),'quantiles_025_975':[float(v) for v in np.quantile(x,[.025,.975])]}
def main():
 p=argparse.ArgumentParser();p.add_argument('--residuals',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=False);rng=np.random.default_rng(20261129);df=pd.read_parquet(a.residuals);out={}
 for month,g in df.groupby('month'):
  n=g.origin.nunique();arr=g.sort_values(['origin','hour','zone_id']).residual.to_numpy().reshape(n,24,263);o=estimate(arr);old,fixed=boot(arr,rng,500);out[month]={'observed':o,'recenter_each_resample':summary(o,old),'center_fixed_to_observed_month':summary(o,fixed)}
 rho=.15;runs=200;estim=[];cover_old=0;cover_fixed=0;med_old=[];med_fixed=[]
 for _ in range(runs):
  x=np.empty((30,48));x[0]=rng.normal(size=48)
  for i in range(1,30):x[i]=rho*x[i-1]+np.sqrt(1-rho*rho)*rng.normal(size=48)
  o=estimate(x);estim.append(o);old,fix=boot(x,rng,100);lo,hi=np.quantile(old,[.025,.975]);cover_old+=lo<=rho<=hi;lo,hi=np.quantile(fix,[.025,.975]);cover_fixed+=lo<=rho<=hi;med_old.append(np.median(old)-o);med_fixed.append(np.median(fix)-o)
 sim={'rho':rho,'series_per_dataset':48,'days':30,'datasets':runs,'bootstrap_per_dataset':100,'mean_point_estimate':float(np.mean(estim)),'mean_bias_point':float(np.mean(estim)-rho),'recenter_coverage':cover_old/runs,'fixed_center_coverage':cover_fixed/runs,'coverage_monte_carlo_se_max':float(.5/np.sqrt(runs)),'median_boot_minus_point_recenter_mean':float(np.mean(med_old)),'median_boot_minus_point_fixed_mean':float(np.mean(med_fixed))}
 result={'source_hash':digest(a.residuals),'code_hash':digest(Path(__file__)),'seed':20261129,'observed':out,'synthetic':sim,'interpretation':'exploratory; synthetic AR1 is not a validity proof under spatiotemporal dependence'};(a.output/'manifest.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
if __name__=='__main__':main()
