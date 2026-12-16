#!/usr/bin/env python3
"""Paired daily moving-block bootstrap sensitivity for prespecified contrasts."""
import argparse
import json
from pathlib import Path
import numpy as np
import pandas as pd


def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--daily',required=True,type=Path);p.add_argument('--output',required=True,type=Path);a=p.parse_args()
 a.output.mkdir(parents=True,exist_ok=False)
 d=pd.read_csv(a.daily);wide=d.pivot(index='date',columns='policy',values=['covered','total','churn']).sort_index();dates=pd.to_datetime(wide.index)
 names=['P2_minus_P1_coverage_pp','P2_churn_reduction_fraction','P4_minus_P2_coverage_pp']
 result={}
 for block in (1,3,7):
  starts=np.array([i for i in range(len(dates)-block+1) if (dates[i+block-1]-dates[i]).days==block-1])
  if len(starts)==0:result[str(block)]={'status':'unavailable'};continue
  rng=np.random.default_rng(20261129);chosen=rng.choice(starts,size=(10000,int(np.ceil(len(dates)/block))))
  idx=(chosen[:,:,None]+np.arange(block)).reshape(10000,-1)[:,:len(dates)]
  def sums(field,policy):return wide[(field,policy)].to_numpy()[idx].sum(axis=1)
  def cov(policy):return sums('covered',policy)/sums('total',policy)
  base=sums('churn','P1_hourly');reduction=np.divide(sums('churn','P2_c2'),base,out=np.full(len(base),np.nan),where=base!=0)
  vals=np.stack([100*(cov('P2_c2')-cov('P1_hourly')),1-reduction,100*(cov('P4_matched')-cov('P2_c2'))],axis=1)
  result[str(block)]={'eligible_blocks':len(starts),'intervals':{n:{'low':float(np.nanpercentile(vals[:,i],2.5)),'high':float(np.nanpercentile(vals[:,i],97.5))} for i,n in enumerate(names)}}
 (a.output/'bootstrap_sensitivity.json').write_text(json.dumps({'replicates':10000,'seed':20261129,'results':result},indent=2)+'\n')
 print(json.dumps(result,indent=2))

if __name__=='__main__':main()
