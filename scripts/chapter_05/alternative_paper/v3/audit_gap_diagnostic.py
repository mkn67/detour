import sys,json,argparse
from pathlib import Path
import numpy as np,pandas as pd
p=Path('scripts/chapter_05/alternative_paper/v3').resolve();sys.path.insert(0,str(p))
from r8_development import available_history,_scale_fit_calibrate
parser=argparse.ArgumentParser(); parser.add_argument('--run-id', required=True); args=parser.parse_args()
old=Path('data/benchmarks/alternative_pickup_hotspots/v3/r8_development_20261129_01'); out=old.parent/args.run_id
def cubes(file,col):
 d=pd.read_parquet(old/file);return {pd.Timestamp(k):v.sort_values(['hour','zone_id'])[col].to_numpy().reshape(24,263) for k,v in d.groupby('origin')}
meta=json.loads((out/'manifest.json').read_text()); day=pd.Timestamp(meta['origin']); seed=int(meta['seed'])
f=cubes('forecasts_no_labels.parquet','F2_R8'); r=cubes('scored_residuals.parquet','residual'); dates,h=available_history(day,r); adj,ratio=_scale_fit_calibrate(h[:21],h[21:]); idx=np.random.default_rng(seed).integers(0,21,size=20);raw=f[day][None,:,:]+adj[idx]; clipped=np.maximum(raw,0)
def stats(a):
 agg=a.sum(axis=2); c=np.corrcoef(agg[:, :-1].ravel(),agg[:,1:].ravel())[0,1]
 spatial=[]
 for h in range(24):
  x=a[:,h,:]; valid=x.std(axis=0)>1e-12
  if valid.sum()<2: continue
  corr=np.corrcoef(x[:,valid],rowvar=False); spatial.extend(corr[np.triu_indices(corr.shape[0],1)].tolist())
 return {'mean':float(a.mean()),'variance':float(a.var()),'mean_cell_p10_p90_width':float(np.mean(np.quantile(a,.9,axis=0)-np.quantile(a,.1,axis=0))),'hourly_total_lag1_correlation':float(c),'mean_zone_pair_correlation_within_hour_across_scenarios':float(np.mean(spatial)) if spatial else None,'spatial_pair_hour_count':len(spatial)}
report={'same_samples':True,'origin':str(day),'scenario_count':20,'clipped_cell_fraction':float((raw<0).mean()),'raw':stats(raw),'clipped':stats(clipped),'scope':'one development origin scale21, pooled within-scenario hourly total lag1, descriptive; no calibration claim','schedule_objective_effect':'unavailable: raw negative counts violate scenario model domain; no matched raw policy run'}
(out/'raw_clipped_diagnostic.json').write_text(json.dumps(report,indent=2))
s=pd.read_parquet(out/'schedules.parquet'); init=set(np.argsort(-f[day][0],kind='stable')[:10]+1); rows=[]
budget=int(json.loads((out/'result.json').read_text())['context']['daily_addition_budget'])
for policy,g in s.groupby('policy'):
 sets=[set(g.loc[g.hour.eq(i),'zone_id']) for i in range(24)]; adds=[len(sets[i]-sets[i-1]) for i in range(1,24)]; actual=f[day]+r[day]; cov=sum(actual[t,list(np.array(sorted(sets[t]))-1)].sum() for t in range(24))/actual.sum(); constrained=policy!='hourly_top10_unconstrained'; rows.append({'policy':policy,'hours':len(sets),'k_valid':all(len(x)==10 for x in sets),'initial_match':sets[0]==init,'max_additions':max(adds),'total_additions':sum(adds),'daily_budget':budget,'constrained_feasible':(sets[0]==init and all(len(x)==10 for x in sets) and max(adds)<=2 and sum(adds)<=budget) if constrained else None,'actual_coverage':cov})
pd.DataFrame(rows).to_csv(out/'independent_feasibility_coverage.csv',index=False);print(json.dumps(report)); print(pd.DataFrame(rows).to_string(index=False))
