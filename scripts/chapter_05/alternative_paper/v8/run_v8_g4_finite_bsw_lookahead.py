#!/usr/bin/env python3
"""Ceteris-paribus Q3/2025 lookahead comparison under a shared finite B_sw."""
from __future__ import annotations
import json,sys,time
from pathlib import Path
import numpy as np,pandas as pd
ROOT=Path(__file__).resolve().parents[4]
sys.path.insert(0,str(ROOT));sys.path.insert(0,str(Path(__file__).resolve().parent));sys.path.insert(0,str(ROOT/"scripts/chapter_05/alternative_paper/v3"))
from run_v8_g4_transfer_and_regimes import load_daily  # noqa:E402
from run_v8_mcf_and_lp_audit import solve_lp  # noqa:E402
import decision_certified  # noqa:E402
from stable_topk import metrics_v8 as m8  # noqa:E402
OUT=ROOT/"data/benchmarks/alternative_pickup_hotspots/v8/g4_transfer_and_regimes/g4_c2_finite_bsw_lookahead.csv"
K=10;CAPS=(1,2);TIME_LIMIT=60.;LP_TOL=1e-7
DAYS=(("1..91",slice(0,91)),("1..92",slice(0,92)),("2..92",slice(1,92)))

def solve(w,initial,cap,budget):
    z=w.shape[1];zero=np.zeros((23,z));hub=np.zeros(23);t0=time.perf_counter()
    lp=solve_lp(w,initial,cap,zero,zero,hub,b_sw=budget);x=np.asarray(lp['schedule_relax'],float)
    frac=float(np.max(np.minimum(np.abs(x),np.abs(1-x))));elapsed=time.perf_counter()-t0
    if frac<=LP_TOL:
        return {'schedule':np.rint(x).astype(bool),'T_comp_s':elapsed,'g_opt':np.nan,'certified':1,'timed_out':0,
                'lp_integral_optimum':1,'solver':'HiGHS LP integral optimum; primal equals LP bound','lp_integrality_distance':frac}
    t0=time.perf_counter();res,sched=decision_certified.optimize(w,K,cap,budget,initial,time_limit=TIME_LIMIT,objective_tolerance=1e-8);elapsed+=time.perf_counter()-t0
    sec=getattr(res,'secondary',None);gaps=[getattr(res,'mip_gap',np.nan),getattr(sec,'mip_gap',np.nan)] if sec is not None else [getattr(res,'mip_gap',np.nan)]
    gaps=[float(g) for g in gaps if g is not None and np.isfinite(g)];gap=max(gaps) if gaps else np.nan
    cert=int(sched is not None and res.status==0 and sec is not None and sec.status==0 and gap<=1e-8)
    return {'schedule':sched if cert else None,'T_comp_s':elapsed,'g_opt':gap,'certified':cert,'timed_out':int(not cert),
            'lp_integral_optimum':0,'solver':'HiGHS MILP after fractional LP relaxation','lp_integrality_distance':frac}

def main():
    daily_rows=[];infer_rows=[]
    for service in ('HVFHV','Yellow'):
        daily=load_daily(service);dates=[d for d in sorted(daily) if pd.Timestamp('2025-07-01')<=d<pd.Timestamp('2025-10-01')]
        if len(dates)!=92:raise RuntimeError(f'{service} expected 92 Q3 days')
        for day in dates:
            y=daily[day];w=np.mean([daily[day-pd.Timedelta(days=l)] for l in (14,21,28,35)],axis=0);initial=m8.select_topk_stable(w[0],K)
            ih=''.join([]) if False else __import__('hashlib').sha256(initial.astype(np.uint8).tobytes()).hexdigest()
            for cap in CAPS:
                t0=time.perf_counter();g=decision_certified.greedy(w,K,cap,initial=initial);tg=time.perf_counter()-t0
                budget=int(m8.transition_counts(g)['b_sw_total'])
                g_budgeted=decision_certified.greedy(w,K,cap,budget=budget,initial=initial)
                if not np.array_equal(g,g_budgeted):raise AssertionError('myopic finite-budget schedule differs from reference Greedy Cap-c')
                full=solve(w,initial,cap,budget)
                for policy,sched,rt,cert,timeout,gap,solver,lpint,frac in (
                    ('1h-Myopic',g,tg,np.nan,0,np.nan,'Greedy deterministic policy',0,np.nan),
                    ('24h-Full-Horizon',full['schedule'],full['T_comp_s'],full['certified'],full['timed_out'],full['g_opt'],full['solver'],full['lp_integral_optimum'],full['lp_integrality_distance'])):
                    row={'record_type':'daily','service':service,'origin':day.date().isoformat(),'K':K,'c':cap,'policy':policy,
                         'initial_hash':ih,'B_sw':budget,'B_sw_constraint':'finite: Greedy Cap-c B_sw',
                         'T_comp_s':rt,'g_opt':gap,'certified':cert,'timed_out':timeout,'lp_integral_optimum':lpint,
                         'tu_integrality_ok':0,'lp_integrality_distance':frac,'solver':solver}
                    if sched is None:row.update({'swaps_total':np.nan,'symmetric_difference_churn':np.nan,'coverage_pct':np.nan,'D_d':np.nan,'selected_pickups':np.nan,'total_pickups':float(y.sum())})
                    else:
                        row.update(m8.daily_metrics(sched,y,forecast=w));cnt=m8.transition_counts(sched);row['swaps_total']=cnt['b_sw_total'];row['symmetric_difference_churn']=cnt['sym_diff_total']
                    daily_rows.append(row)
        raw=pd.DataFrame([r for r in daily_rows if r['service']==service])
        for cap in CAPS:
            g=raw[(raw.c==cap)&(raw.policy=='1h-Myopic')].set_index('origin').sort_index();f=raw[(raw.c==cap)&(raw.policy=='24h-Full-Horizon')].set_index('origin').sort_index()
            if not f.certified.eq(1).all():
                infer_rows.append({'record_type':'inference','service':service,'c':cap,'status':'withheld: uncertified full-horizon day'});continue
            for window,slc in DAYS:
                gd,fd=g.iloc[slc],f.iloc[slc]
                for metric in ('D_d','coverage_pct','swaps_total'):
                    diff=(fd[metric]-gd[metric]).to_numpy(float)
                    for block in ((5,7,10,14) if window=='1..91' else (7,)):
                        st=m8.mbb_paired_stats(diff,block_length=block,n_boot=10000,seed=20261221)
                        infer_rows.append({'record_type':'inference','service':service,'c':cap,'period':window,'metric':metric,'method':f'MBB-b{block}',
                                           'mean':st['mean'],'ci95_lo':st['ci95_lo'],'ci95_hi':st['ci95_hi'],'p_lt0':st['p_lt0'],'p_gt0':st['p_gt0'],'p_two_sided':st['p_two_sided'],
                                           'n_days':st['n_days'],'pooled_cov_greedy':100*g.iloc[:92].selected_pickups.sum()/g.iloc[:92].total_pickups.sum(),
                                           'pooled_cov_full':100*f.iloc[:92].selected_pickups.sum()/f.iloc[:92].total_pickups.sum(),
                                           'delta_pooled_cov_pp':100*f.iloc[:92].selected_pickups.sum()/f.iloc[:92].total_pickups.sum()-100*g.iloc[:92].selected_pickups.sum()/g.iloc[:92].total_pickups.sum()})
                if window=='1..91':
                    for metric in ('D_d','coverage_pct','swaps_total'):
                        st=m8.weekly_sign_flip_p((f.iloc[:91][metric]-g.iloc[:91][metric]).to_numpy(float),n_full_weeks=13)
                        infer_rows.append({'record_type':'inference','service':service,'c':cap,'period':window,'metric':metric,'method':'13-week sign-flip',**st})
    pd.DataFrame(daily_rows+infer_rows).to_csv(OUT,index=False)
    d=pd.DataFrame(daily_rows);print('daily rows',len(d),'inference rows',len(infer_rows),'certified full',int(d[(d.policy=='24h-Full-Horizon')].certified.sum()),'timeouts',int(d.timed_out.sum()))

if __name__=='__main__':main()
