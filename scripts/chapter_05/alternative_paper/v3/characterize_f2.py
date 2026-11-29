#!/usr/bin/env python3
"""Retrospective F2 residual characterization; NOT an availability-valid scenario table."""
import argparse, hashlib, json
from pathlib import Path
import numpy as np
import pandas as pd
import duckdb
ROOT=Path(__file__).resolve().parents[4]
BASE=ROOT/'data/benchmarks/alternative_pickup_hotspots'

def sha(path):
 h=hashlib.sha256()
 with path.open('rb') as f:
  for block in iter(lambda:f.read(8*1024*1024),b''):h.update(block)
 return h.hexdigest()

def bootstrap(values, rng):
 values=np.asarray(values,float);n=len(values); length=7
 blocks=np.array([values[i:i+length] for i in range(n-length+1)])
 result=[]
 for _ in range(1000):
  sample=blocks[rng.integers(len(blocks),size=(n+length-1)//length)].reshape(-1)[:n]
  result.append(float(sample.mean()))
 return [float(x) for x in np.quantile(result,[.025,.975])]

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--output',type=Path,required=True);a=ap.parse_args()
 a.output.mkdir(parents=True,exist_ok=False)
 inputs={'may_forecast':BASE/'may_forecast_20261129_01/may_forecasts_no_labels.parquet','may_panel':BASE/'panel_audit_20261129_03/panel_snapshot_classified.parquet','may_metrics':BASE/'may_backtest_20261129_01/daily_metrics.csv','june_forecast':BASE/'june_forecast_20261129_01/forecasts_no_labels.parquet','june_panel':BASE/'june_panel_20261129_01/panel.parquet','june_metrics':BASE/'june_evaluation_20261129_01/daily_metrics.csv','lookup':ROOT/'data/raw/taxi+_zone_lookup.csv'}
 con=duckdb.connect(config={'threads':2}); lookup=pd.read_csv(inputs['lookup']).rename(columns={'LocationID':'zone_id','Borough':'borough'})[['zone_id','borough']]
 if lookup.zone_id.duplicated().any():raise ValueError('duplicate lookup')
 rng=np.random.default_rng(20261129); reports={}; allres=[]; hours=[]; boroughs=[]; days=[]
 for month in ['may','june']:
  f=con.execute('select origin,local_timestamp,zone_id,feature_max_timestamp,F2 from read_parquet(?)',[str(inputs[month+'_forecast'])]).df()
  panel=con.execute('select local_timestamp,zone_id,snapshot_count,quality_flag from read_parquet(?)',[str(inputs[month+'_panel'])]).df()
  if f.duplicated(['origin','local_timestamp','zone_id']).any() or panel.duplicated(['local_timestamp','zone_id']).any():raise ValueError('duplicate keys')
  if f.feature_max_timestamp.isna().any() or not (f.feature_max_timestamp<f.origin).all():raise ValueError('invalid feature cutoff')
  if not (f.local_timestamp.dt.normalize()==f.origin.dt.normalize()).all():raise ValueError('invalid forecast horizon')
  r=f.merge(panel,on=['local_timestamp','zone_id'],how='left',validate='many_to_one').merge(lookup,on='zone_id',how='left',validate='many_to_one')
  if r[['F2','snapshot_count','borough']].isna().any().any():raise ValueError('missing labels/forecast/borough')
  if not r.groupby(['origin','local_timestamp']).size().eq(263).all() or not r.groupby('origin').size().eq(263*24).all():raise ValueError('incomplete dates')
  r['residual']=r.snapshot_count-r.F2;r['hour']=r.local_timestamp.dt.hour;r['month']=month
  r['label_available_at']=pd.NaT;r['availability_status']='unknown_feed_arrival_no_pit_calibration'
  r['forecast_id']='F2_'+month+'_v2';r['model_hash']=None
  r['forecast_sha256']=sha(inputs[month+'_forecast']);r['panel_sha256']=sha(inputs[month+'_panel'])
  allres.append(r)
  hour=r.groupby('hour').agg(n=('residual','size'),bias=('residual','mean'),mae=('residual',lambda x:np.abs(x).mean())).reset_index();hour['month']=month;hours.append(hour)
  borough=r.groupby('borough').agg(n=('residual','size'),bias=('residual','mean'),mae=('residual',lambda x:np.abs(x).mean())).reset_index();borough['month']=month;boroughs.append(borough)
  counts=r.groupby('origin').residual.mean();ordered=r.sort_values(['origin','local_timestamp','F2','zone_id'],ascending=[True,True,False,True]); ordered['rank']=ordered.groupby(['origin','local_timestamp']).cumcount()+1
  top=ordered[ordered['rank']<=10].groupby(['origin','local_timestamp']).zone_id.agg(set)
  rankings=ordered[ordered['rank'].isin([10,11])].pivot(index=['origin','local_timestamp'],columns='rank',values='F2');margin=(rankings[10]-rankings[11]).groupby('origin').mean()
  daily=[]
  for origin,group in top.groupby(level=0):
   vals=list(group);daily.append((origin,np.mean([len(vals[i]&vals[i-1])/10 for i in range(1,len(vals))])))
  pers=pd.Series(dict(daily),name='persistence');daily=pd.DataFrame({'bias':counts,'persistence':pers,'mean_margin':margin});daily.index.name='origin'
  met=pd.read_csv(inputs[month+'_metrics']); piv=met[met.policy.isin(['P2_c2','P4_matched'])].pivot(index='date',columns='policy',values='covered');tot=met[met.policy=='P2_c2'].set_index('date')['total']; diff=(100*(piv['P4_matched']-piv['P2_c2'])/tot);diff.index=pd.to_datetime(diff.index); daily['p4_minus_p2_daily_coverage_pp']=diff;daily['month']=month;days.append(daily.reset_index())
  r['centered']=r.residual-r.groupby(['zone_id','hour']).residual.transform('mean')
  prev=r[['local_timestamp','zone_id','centered']].copy();prev['local_timestamp']+=pd.Timedelta(days=1);prev=prev.rename(columns={'centered':'previous_centered'})
  pairs=r.merge(prev,on=['local_timestamp','zone_id'],how='inner',validate='one_to_one');temporal=float(pairs.centered.corr(pairs.previous_centered))
  correlations=[]
  for (borough_name,hour_val),g in r.groupby(['borough','hour']):
   matrix=g.pivot(index='origin',columns='zone_id',values='centered');cor=matrix.corr(min_periods=15).to_numpy();idx=np.triu_indices_from(cor,k=1);correlations.extend(cor[idx][np.isfinite(cor[idx])].tolist())
  corr=np.array(correlations)
  reports[month]={'forecast_rows':len(f),'days':len(daily),'unique_zones':int(r.zone_id.nunique()),'matched_label_rows':len(r),'missing_label_rows':0,'feature_cutoff_violations':0,'label_available_at_known_rows':0,'mean_residual':float(r.residual.mean()),'mae':float(r.residual.abs().mean()),'residual_quantiles':{str(q):float(r.residual.quantile(q)) for q in [.05,.5,.95]},'bias_daily_block7_ci95':bootstrap(daily.bias,rng),'top10_hourly_persistence_mean':float(daily.persistence.mean()),'persistence_daily_block7_ci95':bootstrap(daily.persistence,rng),'mean_forecast_rank10_11_margin':float(daily.mean_margin.mean()),'temporal_centered_pooled_pearson':temporal,'temporal_pair_rows':len(pairs),'same_borough_hour_correlations_n':len(corr),'same_borough_hour_correlations_quantiles':{str(q):float(np.quantile(corr,q)) for q in [.1,.5,.9]},'p4_lower_realized_coverage_days':int((daily.p4_minus_p2_daily_coverage_pp < -1e-12).sum()),'p4_higher_realized_coverage_days':int((daily.p4_minus_p2_daily_coverage_pp > 1e-12).sum())}
 pd.concat(allres,ignore_index=True).to_parquet(a.output/'residual_exploratory.parquet',index=False)
 pd.concat(hours).to_csv(a.output/'hourly_summary.csv',index=False);pd.concat(boroughs).to_csv(a.output/'borough_summary.csv',index=False);pd.concat(days).to_csv(a.output/'daily_summary.csv',index=False)
 result={'scope':'exploratory final-snapshot F2; unknown feed arrival; NOT PIT-valid calibration','protocol':'chapters/05_conclusion_future_work/alternative_paper/v3/CHARACTERIZATION_PROTOCOL.md','input_sha256':{k:sha(v) for k,v in inputs.items()},'code_sha256':sha(Path(__file__)),'seed':20261129,'block_days':7,'bootstrap_draws':1000,'months':reports}
 (a.output/'manifest.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(reports,indent=2))
if __name__=='__main__':main()
