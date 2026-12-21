#!/usr/bin/env python3
"""Clean-room checks for every numeric claim in manuscript Tables 2--5.
Reads the saved G1/G2/G4/London outputs only; never runs an experiment.
"""
from __future__ import annotations
import argparse, json, re, sys
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[4]
TEX = ROOT / 'chapters/05_conclusion_future_work/alternative_paper/publication_fcds/main_fcds.tex'
MATH = ROOT / 'chapters/05_conclusion_future_work/alternative_paper/v8/MATH_AUDIT_V8.md'
DATA = ROOT / 'data/benchmarks/alternative_pickup_hotspots/v8'

def fmt(x, n=4): return f'{float(x):.{n}f}'
def table_region(full: str, label: str) -> str:
    tag=f'\\label{{{label}}}'; pos=full.index(tag); start=full.rfind('\\begin{table}',0,pos); end=full.index('\\end{table}',pos)+len('\\end{table}'); return full[start:end]
def check(token: str, label: str, text: str, failures: list[str]):
    if token not in text:
        failures.append(f'FAIL {label}: expected LaTeX token {token!r} absent')
    else:
        print(f'PASS {label}: {token}')
def close_token(value, digits, label, text, failures):
    check(fmt(value, digits), label, text, failures)

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--tex',type=Path,default=TEX); args=ap.parse_args()
    text=args.tex.read_text(encoding='utf8'); math=MATH.read_text(encoding='utf8'); failures=[]; n=0
    table2=table_region(text,'tab:solver'); table3=table_region(text,'tab:transfer'); table4=table_region(text,'tab:risk'); table5=table_region(text,'tab:regimes')
    g1=pd.read_csv(DATA/'g1_mcf_lp_audit/g1_mcf_lp_summary.csv')
    q=g1[(g1.K==10)&(g1.c_swaps_per_hour==2)&(g1.B_mode=='infinite')]
    for svc, label in [('HVFHV','HVFHV'),('Yellow','Yellow')]:
        r=q[q.dataset.eq(svc)].iloc[0]
        vals=[('DAG median',r.dag_runtime_median_s,3),('DAG P95',r.dag_runtime_p95_s,3),('LP median',r.lp_runtime_median_s,3),('MILP median',r.milp_runtime_median_s,3),('MCF/MILP max error',r.max_abs_V_mcf_minus_milp,2)]
        for name,v,d in vals:
            tok=(f'{v:.2e}'.replace('e-','\\times10^{-').replace('e+','\\times10^{')+'}') if name.endswith('error') else fmt(v,d)
            check(tok,f'Table 2 {label} {name}',table2,failures); n+=1
    finite1=g1[g1.B_mode.eq('finite')]
    frac=100*(finite1.lp_fractional_days_pct*finite1.n_days/100).sum()/finite1.n_days.sum()
    close_token(frac,2,'Table 2 finite-budget fractional LP share',table2,failures); n+=1
    for marker,label in [('B_5','B5 submatrix'),('1+(-1)^4=2','B5 determinant derivation'),('V^{\\mathrm{LP}}=3/2','LP value'),('V^{\\mathrm{IP}}=1','IP value')]:
        if marker not in math: failures.append(f'FAIL MATH_AUDIT source {label}: {marker!r} absent')
        else: print(f'PASS MATH_AUDIT source {label}: {marker}')
    for v,label in [(1.5,'LP value'),(1,'IP value'),(.5,'absolute gap'),(2,'determinant')]:
        token={1.5:'1.5',1:'1',.5:'0.5',2:'2'}[v]
        check(token,f'Table 2 B5 {label}',table2,failures);n+=1

    g4dir=DATA/'g4_transfer_and_regimes'
    q3=pd.read_csv(g4dir/'g4_q3_2025_results.csv')
    for svc,pol in [('HVFHV','Greedy-Cap2'),('HVFHV','24h-Full-Horizon'),('HVFHV','MCF-ConstCost'),('HVFHV','MCF-PureDiagL1'),('Yellow','Greedy-Cap2'),('Yellow','24h-Full-Horizon'),('Yellow','MCF-ConstCost'),('Yellow','MCF-PureDiagL1')]:
        d=q3[(q3.service==svc)&(q3.policy==pol)]
        vals=[100*d.selected_pickups.sum()/d.total_pickups.sum(),d.D_d.mean(),d.swaps_total.mean()]
        for name,v,dig in zip(['pooled coverage','mean D','swaps/day'],vals,[4,4,3]): close_token(v,dig,f'Table 3 {svc}/{pol} {name}',table3,failures);n+=1
    g2=pd.read_csv(DATA/'g2_oploss_dro/g2_master_results.csv')
    for svc in ['HVFHV','Yellow']:
        d=g2[(g2.eval_mode=='matched_per_service')&(g2.service==svc)&(g2.policy=='MCF-PureDiagL1')].iloc[0]
        for name,col in [('2026 pooled coverage','pooled_cov_pct'),('2026 mean D','mean_D_d_all23'),('2026 swaps/day','mean_swaps_per_day')]: close_token(d[col],4 if 'swaps' not in name else 3,f'Table 3 {svc} {name}',table3,failures);n+=1
    london=json.load(open(DATA/'g4_london_stress/london_2025_summary.json'))
    by={x['policy']:x for x in london['summaries']}
    for pol,texpol in [('Greedy-Cap2','Greedy Cap-2'),('24h-Full-Horizon','24h Full-Horizon'),('MCF-PureDiagL1','PureDiagL1')]:
        r=by[pol]
        close_token(r['pooled_cov_pct'],4,f'Table 3 London {texpol} coverage',table3,failures);n+=1
        close_token(r['mean_D_d'],4,f'Table 3 London {texpol} D',table3,failures);n+=1
        close_token(r['mean_swaps_per_day'],3,f'Table 3 London {texpol} swaps',table3,failures);n+=1
    check('810 IDs','Table 3 London station count',table3,failures);check('zero-shot','Table 3 zero-shot status',table3,failures)
    if '810' not in london['station_universe'] or 'lambda=0.3' not in london['method'] or 'zero-shot' not in london['method'] or float(by['MCF-PureDiagL1']['lambda_diag']) != 0.3:
        failures.append('FAIL Table 3 London station universe / zero-shot lambda mismatch against source JSON')
    else: print('PASS Table 3 London source JSON station universe=810 and zero-shot lambda_diag=0.3')

    con=pd.read_csv(DATA/'g2_oploss_dro/g2_holm8_contrasts.csv')
    for _,r in con.iterrows():
        for name,col,dig in [('downside difference','mean_diff_D_1_91',4),('pooled coverage difference','pooled_cov_diff_pp_all92',4),('Holm-8 p','p_holm8',4)]:
            close_token(r[col],dig,f'Table 4 {r.service}/{r.opponent} {name}',table4,failures);n+=1
    op=g2[(g2.eval_mode=='matched_per_service')&(g2.policy=='OpLoss-DRO')]
    for _,r in op.iterrows(): close_token(r.CalRatio_op_vs_loss,2,f'Table 4 {r.service} CalRatio_op',table4,failures);n+=1
    outer=pd.read_csv(DATA/'g2_oploss_dro/g2_outer_bound_audit.csv')
    o=outer[outer.policy.eq('OpLoss-DRO')]
    inf=int((o.feasible==0).sum());total=len(o);check(f'{inf:,}/{total:,}','Table 4 rho infeasibility count',table4,failures);n+=1
    master=g2[g2.eval_mode.eq('matched_per_service')]
    b0=master[master.policy.eq('OpLoss-b0')]
    for _,r in b0.iterrows(): check(f'{int(r.n_certified)}/92',f'Table 4 {r.service} OpLoss-b0 certified days',table4,failures);n+=1

    lo=pd.read_csv(g4dir/'g4_leave_one_zone_out.csv')
    for _,r in lo[lo.removed_zone_id.eq(231)].iterrows():
        close_token(r.delta_coverage_pooled_pp,4,f'Table 5 LOZO {r.service} c{int(r.c)} coverage',table5,failures);n+=1
        close_token(r.delta_D_full_minus_greedy,4,f'Table 5 LOZO {r.service} c{int(r.c)} D',table5,failures);n+=1
    f=pd.read_csv(g4dir/'g4_c2_finite_bsw_lookahead.csv')
    day=f[f.record_type.eq('daily')]
    infrows=f[(f.record_type.eq('inference'))&(f.period.eq('1..91'))&(f.method.eq('MBB-b7'))]
    for svc in ['HVFHV','Yellow']:
        for c in [1,2]:
            a=day[(day.service==svc)&(day.c==c)&(day.policy=='1h-Myopic')]
            b=day[(day.service==svc)&(day.c==c)&(day.policy=='24h-Full-Horizon')]
            close_token(a.B_sw.mean(),2,f'Table 5 finite {svc} c{c} mean B_sw',table5,failures);n+=1
            cov=100*(b.selected_pickups.sum()/b.total_pickups.sum()-a.selected_pickups.sum()/a.total_pickups.sum())
            close_token(cov,4,f'Table 5 finite {svc} c{c} pooled coverage contrast',table5,failures);n+=1
            close_token(b.D_d.mean()-a.D_d.mean(),4,f'Table 5 finite {svc} c{c} D contrast',table5,failures);n+=1
            for metric,lo_col,hi_col in [('coverage_pct','ci95_lo','ci95_hi'),('D_d','ci95_lo','ci95_hi')]:
                ir=infrows[(infrows.service==svc)&(infrows.c==c)&(infrows.metric==metric)].iloc[0]
                close_token(ir[lo_col],4,f'Table 5 finite {svc} c{c} {metric} CI lower',table5,failures);n+=1
                close_token(ir[hi_col],4,f'Table 5 finite {svc} c{c} {metric} CI upper',table5,failures);n+=1
    # Unbounded-budget C2 primary K=10,c=2 values and paired MBB intervals.
    mbb=pd.read_csv(g4dir/'g4_c2_mbb_sensitivity.csv')
    un=mbb[(mbb.K==10)&(mbb.c==2)&(mbb.period=='1..91')&(mbb.MBB_b==7)]
    for _,r in un.iterrows():
        for col,name in [('cov_ci95_lo','coverage CI lower'),('cov_ci95_hi','coverage CI upper'),('D_ci95_lo','D CI lower'),('D_ci95_hi','D CI upper')]:
            close_token(r[col],4,f'Table 5 unbounded {r.service} {name}',table5,failures);n+=1
    fs=pd.read_csv(g4dir/'g4_f1_f2_f4_summary.csv')
    for _,r in fs.iterrows():
        if float(r.E1_certified_pct)!=100 or float(r.E2_certified_pct)!=100: failures.append(f'FAIL Table 5 {r.service}/{r.forecaster} E1/E2 not fully certified')
        for name,col in [('WAPE','WAPE_pct'),('E1 pooled coverage','E1_pooled_cov_pct'),('E2 pooled coverage','E2_pooled_cov_pct'),('E1 D','E1_mean_D_d'),('E2 D','E2_mean_D_d')]:
            close_token(r[col],4,f'Table 5 {r.service}/{r.forecaster} {name}',table5,failures);n+=1
    e=pd.read_csv(g4dir/'g4_f1_f2_f4_estimands.csv')
    hashes=e.groupby(['service','origin','forecaster']).initial_hash.nunique()
    if not hashes.eq(1).all(): failures.append('FAIL source initial_hash values do not match within a service/day/forecaster group')
    else: print('PASS source initial_hash equality: every group has one hash')
    check(f'{len(hashes)}/{len(hashes)} hashes match','Table 5 initial-state hashes',table5,failures);n+=1
    print(f'\nSUMMARY numeric_checks={n} failures={len(failures)}')
    if failures:
        print('\n'.join(failures)); return 1
    return 0
if __name__=='__main__': raise SystemExit(main())
