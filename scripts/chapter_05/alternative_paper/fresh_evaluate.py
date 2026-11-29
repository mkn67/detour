#!/usr/bin/env python3
"""Evaluate a frozen month with forecast-only schedules and constrained oracle."""
import argparse
import hashlib
import json
import time
from pathlib import Path
import duckdb
import numpy as np
import pandas as pd
from decision import churn, greedy, optimize


def sha256(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for c in iter(lambda: f.read(8*1024*1024), b''):
            h.update(c)
    return h.hexdigest()


def top_k(weights, k):
    out = np.zeros_like(weights, dtype=bool)
    for t, row in enumerate(weights):
        out[t, np.argsort(-row, kind='stable')[:k]] = True
    return out


def solve(w, k, cap, budget, initial):
    start = time.monotonic()
    result, selected = optimize(w, k, cap, budget, initial, time_limit=30)
    seconds = time.monotonic()-start
    optimal = result.status == 0 and result.secondary is not None and result.secondary.status == 0
    if not optimal or selected is None:
        raise RuntimeError(f'MILP gate failed: {result.message}; secondary={getattr(result.secondary, "status", None)}')
    return selected, {'seconds':seconds, 'primary_status':int(result.status),
                      'secondary_status':int(result.secondary.status), 'mip_gap':float(result.mip_gap)}


def build_schedules(w):
    k = 10
    primary = greedy(w, k, 2)
    budget = churn(primary)
    initial = primary[0]
    static = np.zeros_like(primary)
    static[:, np.argsort(-w.sum(axis=0), kind='stable')[:k]] = True
    policies = {'P0_static':static, 'P1_hourly':top_k(w,k), 'P2_c2':primary,
                'P3_lookahead3':greedy(w,k,2,budget=budget,initial=initial,lookahead=3)}
    for cap in (0, 1, 4, 10):
        policies[f'P2_c{cap}'] = greedy(w,k,cap,initial=initial)
    policies['P4_matched'], diagnostics = solve(w,k,2,budget,initial)
    if (w*policies['P4_matched']).sum()+1e-6 < (w*primary).sum():
        raise AssertionError('MILP objective below feasible greedy')
    return policies, budget, diagnostics


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--forecasts',required=True,type=Path)
    p.add_argument('--month', required=True, choices=['2026-06'])
    p.add_argument('--protocol', required=True, type=Path)
    p.add_argument('--panel',required=True,type=Path)
    p.add_argument('--output',required=True,type=Path)
    a=p.parse_args()
    protocol = json.loads(a.protocol.read_text())
    for filename, expected in protocol['code_hashes'].items():
        if sha256(Path(filename)) != expected:
            raise ValueError(f'Frozen code changed: {filename}')
    forecast_manifest = json.loads((a.forecasts.parent / 'manifest.json').read_text())
    panel_manifest = json.loads((a.panel.parent / 'manifest.json').read_text())
    if forecast_manifest['protocol_sha256'] != sha256(a.protocol) or forecast_manifest['forecast_sha256'] != sha256(a.forecasts):
        raise ValueError('Forecast provenance mismatch')
    if forecast_manifest['fresh_panel_sha256'] != sha256(a.panel) or panel_manifest['panel_sha256'] != sha256(a.panel):
        raise ValueError('Panel provenance mismatch')
    a.output.mkdir(parents=True,exist_ok=False)
    pred_path=a.forecasts
    start=pd.Timestamp(a.month+'-01')
    end=start+pd.offsets.MonthBegin(1)
    config={'period':a.month,'forecast':'F2','K':10,'cap':2,'budget':'P2 predicted schedule churn',
            'MILP_time_limit_seconds_per_stage':30,'objective_tolerance':1e-7,'bootstrap':'moving 7 consecutive calendar days, 10000 paired samples',
            'seed':20261129,'forecast_sha256':sha256(pred_path),'panel_sha256':sha256(a.panel),
            'code_sha256':sha256(Path(__file__)),'decision_sha256':sha256(Path(__file__).with_name('decision.py'))}
    (a.output/'config.json').write_text(json.dumps(config,indent=2)+'\n')
    con=duckdb.connect(config={'threads':2})
    pred=con.execute("SELECT origin,local_timestamp,zone_id,F2 FROM read_parquet(?) WHERE origin >= ? AND origin < ? ORDER BY origin,local_timestamp,zone_id",[str(pred_path),start.to_pydatetime(),end.to_pydatetime()]).df()
    schedules=[]; diagnostics=[]
    for origin,day in pred.groupby('origin'):
        w=day.pivot(index='local_timestamp',columns='zone_id',values='F2')
        if w.shape!=(24,263) or list(w.columns)!=list(range(1,264)) or w.isna().any().any():
            raise ValueError('Invalid prediction matrix')
        policies,budget,diag=build_schedules(w.to_numpy())
        for policy,selected in policies.items():
            t,z=np.nonzero(selected)
            schedules.extend({'origin':origin,'local_timestamp':w.index[i], 'zone_id':int(w.columns[j]),
                              'policy':policy,'budget':budget} for i,j in zip(t,z))
        diagnostics.append({'origin':str(origin.date()),'policy':'P4_matched',**diag})
    schedule_df=pd.DataFrame(schedules)
    con.register('schedules',schedule_df)
    path=str((a.output/'schedules.parquet').resolve()).replace("'","''")
    con.execute(f"COPY schedules TO '{path}' (FORMAT PARQUET, COMPRESSION ZSTD)")
    schedule_hash=sha256(a.output/'schedules.parquet')
    (a.output/'schedule_manifest.json').write_text(json.dumps({'schedules_sha256':schedule_hash,'dates':len(diagnostics),'forecast_sha256':sha256(pred_path)},indent=2)+'\n')
    # Read labels only after all forecast-only schedules have been saved and hashed.
    labels=con.execute("SELECT local_timestamp,zone_id,snapshot_count FROM read_parquet(?) WHERE local_timestamp >= ? AND local_timestamp < ?",[str(a.panel),start.to_pydatetime(),end.to_pydatetime()]).df()
    daily=[]
    for origin,day in pred.groupby('origin'):
        w=day.pivot(index='local_timestamp',columns='zone_id',values='F2')
        y=labels[labels.local_timestamp.isin(w.index)].pivot(index='local_timestamp',columns='zone_id',values='snapshot_count').reindex(index=w.index,columns=w.columns)
        if y.isna().any().any(): raise ValueError('Missing actual count on evaluation panel')
        actual=y.to_numpy(dtype=float)
        selected_day=schedule_df[schedule_df.origin==origin]
        sets={}
        for name,rows in selected_day.groupby('policy'):
            s=np.zeros(actual.shape,dtype=bool)
            ti=w.index.get_indexer(rows.local_timestamp); zi=w.columns.get_indexer(rows.zone_id)
            s[ti,zi]=True
            if not np.all(s.sum(axis=1)==10): raise AssertionError('Invalid selected count')
            sets[name]=s
        budget=churn(sets['P2_c2']); initial=sets['P2_c2'][0]
        sets['O1_unrestricted']=top_k(actual,10)
        sets['O2_constrained'],diag=solve(actual,10,2,budget,initial)
        diagnostics.append({'origin':str(origin.date()),'policy':'O2_constrained',**diag})
        o2=(actual*sets['O2_constrained']).sum()
        for name,selected in sets.items():
            covered=float((actual*selected).sum())
            if name in ('P2_c2','P3_lookahead3','P4_matched') and covered>o2+1e-6:
                raise AssertionError('Constrained oracle below feasible policy')
            daily.append({'date':str(origin.date()),'policy':name,'covered':covered,'total':float(actual.sum()),
                          'churn':churn(selected),'predicted':float((w.to_numpy()*selected).sum()),'budget':budget})
        print(str(origin.date()),'processed',flush=True)
    d=pd.DataFrame(daily)
    d.to_csv(a.output/'daily_metrics.csv',index=False)
    summaries=d.groupby('policy').agg(covered=('covered','sum'),total=('total','sum'),churn=('churn','sum'),days=('date','size'))
    summaries['coverage_pct']=100*summaries.covered/summaries.total
    summaries.to_csv(a.output/'metrics.csv')
    # Consecutive calendar blocks prevent bridging the excluded April 5.
    wide=d.pivot(index='date',columns='policy',values=['covered','total','churn']).sort_index()
    dates=pd.to_datetime(wide.index)
    starts=[i for i in range(len(dates)-6) if (dates[i+6]-dates[i]).days==6]
    if not starts: raise ValueError('No complete seven-day bootstrap blocks')
    rng=np.random.default_rng(20261129)
    bootstrap=[]
    for _ in range(10000):
        idx=np.concatenate([np.arange(i,i+7) for i in rng.choice(starts,size=int(np.ceil(len(dates)/7)))])[:len(dates)]
        sampled=wide.iloc[idx]
        cov=lambda name:sampled[('covered',name)].sum()/sampled[('total',name)].sum()
        base=sampled[('churn','P1_hourly')].sum()
        bootstrap.append([100*(cov('P2_c2')-cov('P1_hourly')),
                          1-sampled[('churn','P2_c2')].sum()/base if base else np.nan,
                          100*(cov('P4_matched')-cov('P2_c2'))])
    arr=np.asarray(bootstrap)
    ci={name:{'low':float(np.nanpercentile(arr[:,i],2.5)), 'high':float(np.nanpercentile(arr[:,i],97.5))}
        for i,name in enumerate(['P2_minus_P1_coverage_pp','P2_churn_reduction_fraction','P4_minus_P2_coverage_pp'])}
    (a.output/'bootstrap_ci.json').write_text(json.dumps({'block_days':7,'samples':10000,'seed':20261129,'eligible_blocks':len(starts),'intervals':ci},indent=2)+'\n')
    (a.output/'solver_diagnostics.json').write_text(json.dumps(diagnostics,indent=2)+'\n')
    print(summaries[['coverage_pct','churn','days']].to_string(),flush=True)
    print(json.dumps(ci,indent=2),flush=True)


if __name__=='__main__': main()
