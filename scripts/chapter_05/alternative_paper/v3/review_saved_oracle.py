"""Read-only replay of stored hindsight schedules and policy coverage."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
ROOT=Path(__file__).resolve().parents[4]
BASE=ROOT/'data/benchmarks/alternative_pickup_hotspots/v3'
OUT=BASE/'r8_hindsight_oracle_20261130_01'
labels=pd.read_parquet(BASE/'r8_development_20261129_01/scored_residuals.parquet')
oracle=pd.read_csv(OUT/'oracle_schedules.csv')
metrics=pd.read_csv(OUT/'constrained_regret.csv')
for day,run in [('2026-05-11','r8_exploratory_20261129_01'),('2026-05-21','r8_exploratory_20261129_02')]:
 ctx=json.loads((BASE/run/'result.json').read_text())['context']; result=json.loads((OUT/f'{day}_result.json').read_text())
 data=labels[labels.origin.eq(pd.Timestamp(day))].sort_values(['hour','zone_id']); actual=data.snapshot_count.to_numpy().reshape(24,263)
 init=set(ctx['initial_zone_ids']);budget=ctx['daily_addition_budget']
 def score(frame):
  if frame.duplicated(['hour','zone_id']).any(): raise ValueError('duplicate key')
  groups=[set(frame.loc[frame.hour.eq(h),'zone_id']) for h in range(24)]
  adds=[len(groups[i]-groups[i-1]) for i in range(1,24)]
  assert groups[0]==init and all(len(g)==10 and min(g)>=1 and max(g)<=263 for g in groups)
  assert max(adds)<=2 and sum(adds)<=budget
  return sum(float(actual[h,np.array(sorted(groups[h]))-1].sum()) for h in range(24))
 oracle_score=score(oracle[oracle.origin.eq(day)]);assert abs(oracle_score-result['oracle_pickups_recomputed'])<1e-6
 for key in ('primary','tie_break'):
  x=result[key];assert x['status']==0 and x['absolute_gap']<=1e-8 and x['relative_gap']<=1e-8
 policies=pd.read_parquet(BASE/run/'schedules.parquet')
 for row in metrics[metrics.origin.eq(day)].itertuples():
  actual_score=score(policies[policies.policy.eq(row.policy)])
  assert abs(actual_score-row.actual_pickups)<1e-6 and abs(100*(oracle_score-actual_score)/actual.sum()-row.regret_percentage_points)<1e-9
 print(day,'oracle and 7 policies: saved schedules and metrics match')
