"""Retrospective certified oracle for two fixed R8 development schedules."""
import hashlib, json, time, sys
from pathlib import Path
import numpy as np
import pandas as pd
from decision_certified import optimize

ROOT = Path(__file__).resolve().parents[4]
BASE = ROOT / 'data/benchmarks/alternative_pickup_hotspots/v3'
OLD = BASE / 'r8_development_20261129_01'
OUT = BASE / 'r8_hindsight_oracle_20261130_01'
PROTOCOL = ROOT / 'chapters/05_conclusion_future_work/alternative_paper/v3/SCENARIO_GATE_DECISION.md'
RUNS = [('2026-05-11', 'r8_exploratory_20261129_01'), ('2026-05-21', 'r8_exploratory_20261129_02')]

def digest(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1024*1024), b''): h.update(chunk)
    return h.hexdigest()

def record(r):
    if r is None: return None
    def finite(name):
        x = getattr(r, name, None)
        return float(x) if x is not None and np.isfinite(x) else None
    fun, bound, gap = finite('fun'), finite('mip_dual_bound'), finite('mip_gap')
    return {'status': int(r.status), 'message': str(r.message), 'incumbent_minimized': fun,
            'dual_bound_minimized': bound, 'relative_gap': gap,
            'absolute_gap': abs(fun-bound) if fun is not None and bound is not None else None}

def feasible(schedule, initial, budget):
    if schedule.shape != (24, 263) or not np.isin(schedule, (0, 1)).all(): return False
    adds = np.logical_and(schedule[1:], ~schedule[:-1]).sum(axis=1)
    return bool(np.array_equal(schedule[0], initial) and np.all(schedule.sum(axis=1)==10)
                and np.all(adds <= 2) and adds.sum() <= budget)

OUT.mkdir(parents=True, exist_ok=False)
inputs=[OLD/'scored_residuals.parquet', PROTOCOL, Path(__file__), Path(__file__).with_name('decision_certified.py')]
for _,run in RUNS: inputs.extend(BASE/run/name for name in ('manifest.json','result.json','schedules.parquet'))
manifest={'scope':'retrospective development; simulated R8; not holdout','origins':[x[0] for x in RUNS], 'time_limit_per_stage_seconds':30, 'relative_gap_limit':1e-8, 'absolute_gap_limit_pickups':1e-8,'policy_excess_tolerance_pickups':1e-6,'inputs_sha256':{str(p.relative_to(ROOT)):digest(p) for p in inputs}}
(OUT/'manifest.json').write_text(json.dumps(manifest,indent=2))
(OUT/'protocol_snapshot.md').write_bytes(PROTOCOL.read_bytes())
labels=pd.read_parquet(OLD/'scored_residuals.parquet',columns=['origin','hour','zone_id','snapshot_count'])
metrics=[]; results=[]; schedules=[]
for date, run in RUNS:
    start=time.perf_counter(); info={'origin':date,'source_run':run}; directory=BASE/run
    try:
        meta=json.loads((directory/'manifest.json').read_text()); context=json.loads((directory/'result.json').read_text())['context']
        if digest(OLD/'scored_residuals.parquet') != meta['input_sha256']['scored_residuals.parquet']: raise ValueError('labels hash differs from pilot input')
        day=labels.loc[labels.origin.eq(pd.Timestamp(date))].sort_values(['hour','zone_id'])
        expected=pd.MultiIndex.from_product([range(24),range(1,264)],names=['hour','zone_id'])
        if not pd.MultiIndex.from_frame(day[['hour','zone_id']]).equals(expected): raise ValueError('missing/duplicate zone-hour')
        actual=day.snapshot_count.to_numpy(dtype=float).reshape(24,263)
        if not np.isfinite(actual).all() or (actual<0).any() or actual.sum()<=0: raise ValueError('invalid labels')
        initial=np.zeros(263,dtype=bool); initial[np.array(context['initial_zone_ids'])-1]=True; budget=int(context['daily_addition_budget'])
        t=time.perf_counter(); result, sched=optimize(actual,10,2,budget,initial,time_limit=30,objective_tolerance=1e-8); info['solve_seconds']=time.perf_counter()-t
        info['primary']=record(result); info['tie_break']=record(result.secondary)
        if sched is None or not feasible(sched,initial,budget): raise ValueError('no certified feasible oracle schedule')
        score=float((actual*sched).sum()); incumbent=-float(result.fun); bound=-float(result.mip_dual_bound)
        if abs(score-incumbent)>1e-6 or score>bound+1e-6: raise ValueError('oracle schedule disagrees with certificate')
        policy=pd.read_parquet(directory/'schedules.parquet'); day_metrics=[]
        for name, g in policy.groupby('policy'):
            if name=='hourly_top10_unconstrained': continue
            if g.duplicated(['hour','zone_id']).any() or not g.hour.between(0,23).all() or not g.zone_id.between(1,263).all(): raise ValueError('invalid policy keys')
            mask=np.zeros((24,263),dtype=bool); mask[g.hour.to_numpy(int),g.zone_id.to_numpy(int)-1]=True
            if not feasible(mask,initial,budget): raise ValueError(f'policy {name} infeasible')
            val=float((actual*mask).sum());
            if val>bound+1e-6 or val>score+1e-6: raise ValueError(f'policy {name} exceeds certified oracle')
            day_metrics.append({'origin':date,'policy':name,'actual_pickups':val,'oracle_pickups':score,'daily_pickups':float(actual.sum()),'policy_coverage':val/actual.sum(),'oracle_coverage':score/actual.sum(),'regret_percentage_points':100*(score-val)/actual.sum(),'churn':int(np.logical_and(mask[1:],~mask[:-1]).sum())})
        metrics.extend(day_metrics)
        for h,z in np.argwhere(sched): schedules.append({'origin':date,'hour':int(h),'zone_id':int(z+1)})
        info.update({'status':'certified','oracle_pickups_recomputed':score,'oracle_coverage':score/actual.sum(),'daily_pickups':float(actual.sum()),'budget':budget,'policies_audited':len(day_metrics),'feasibility':'pass','regret':'computed'})
    except Exception as exc:
        info.update({'status':'failed','error_type':type(exc).__name__,'error':str(exc),'regret':'NA'})
    info['elapsed_seconds']=time.perf_counter()-start; results.append(info)
    (OUT/f'{date}_result.json').write_text(json.dumps(info,indent=2,allow_nan=False))
pd.DataFrame(metrics).to_csv(OUT/'constrained_regret.csv',index=False)
pd.DataFrame(schedules,columns=['origin','hour','zone_id']).to_csv(OUT/'oracle_schedules.csv',index=False)
outputs={p.name:digest(p) for p in OUT.iterdir() if p.is_file() and p.name!='output_hashes.json'}
(OUT/'output_hashes.json').write_text(json.dumps(outputs,indent=2)); print(json.dumps(results,indent=2))
if any(x['status']!='certified' for x in results): sys.exit(1)
