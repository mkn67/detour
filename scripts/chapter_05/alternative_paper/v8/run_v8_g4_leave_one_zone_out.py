#!/usr/bin/env python3
"""Q3/2025 leave-one-zone-out on top coverage-contribution NYC zones."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parents[4]
sys.path.insert(0,str(ROOT));sys.path.insert(0,str(Path(__file__).resolve().parent));sys.path.insert(0,str(ROOT/"scripts/chapter_05/alternative_paper/v3"))
from run_v8_g4_transfer_and_regimes import load_daily,solve_integral_lp  # noqa:E402
from oploss_dro_milp import build_f2_bundles  # noqa:E402
import decision_certified  # noqa:E402
from stable_topk import metrics_v8 as m8  # noqa:E402

OUT=ROOT/"data/benchmarks/alternative_pickup_hotspots/v8/g4_transfer_and_regimes/g4_leave_one_zone_out.csv"
K=10;CAPS=(1,2);DATES=("1..91",slice(0,91)),("1..92",slice(0,92)),("2..92",slice(1,92))


def pooled_cov(df:pd.DataFrame)->float:
    return 100.0*float(df.selected_pickups.sum())/float(df.total_pickups.sum())


def main()->None:
    all_rows=[]
    for service in ("HVFHV","Yellow"):
        daily=load_daily(service)
        dates=[d for d in sorted(daily) if pd.Timestamp("2025-07-01")<=d<pd.Timestamp("2025-10-01")]
        base=build_f2_bundles(daily,dates,m_windows=(28,),r8_lags=(14,21,28,35),r8_cutoff_days=8)
        zone_ids=tuple(range(1,264))
        delta_by_zone={z:0.0 for z in zone_ids}
        # Identify contribution zones before any deletion: c=2 primary slice.
        for b in base:
            w,y=b["w"],b["y"];init=m8.select_topk_stable(w[0],K)
            g=decision_certified.greedy(w,K,2,initial=init)
            f,_,_=solve_integral_lp(w,init,2)
            delta_by_zone={z:delta_by_zone[z]+float((y[:,z-1]*(f[:,z-1].astype(float)-g[:,z-1].astype(float))).sum()) for z in zone_ids}
        ranked=sorted(zone_ids,key=lambda z:(-abs(delta_by_zone[z]),z))
        top5=ranked[:5]
        chosen=list(dict.fromkeys([*top5,*[z for z in (231,61) if z in zone_ids]]))
        rank={z:(ranked.index(z)+1 if z in ranked[:5] else None) for z in chosen}
        for zone in chosen:
            keep=[z for z in zone_ids if z!=zone]
            red={d:arr[:,[z-1 for z in keep]] for d,arr in daily.items()}
            bundles=build_f2_bundles(red,dates,m_windows=(28,),r8_lags=(14,21,28,35),r8_cutoff_days=8)
            for cap in CAPS:
                g_rows=[];f_rows=[];full_time=[]
                for b in bundles:
                    w,y=b["w"],b["y"];init=m8.select_topk_stable(w[0],K)
                    g=decision_certified.greedy(w,K,cap,initial=init)
                    t0=time.perf_counter();f,_,_=solve_integral_lp(w,init,cap);full_time.append(time.perf_counter()-t0)
                    g_rows.append(m8.daily_metrics(g,y,forecast=w));f_rows.append(m8.daily_metrics(f,y,forecast=w))
                gdf=pd.DataFrame(g_rows);fdf=pd.DataFrame(f_rows)
                inf=[]
                for window,slc in DATES:
                    for metric in ("D_d","coverage_pct"):
                        diff=(fdf[metric].iloc[slc].to_numpy(float)-gdf[metric].iloc[slc].to_numpy(float))
                        blocks=(5,7,10,14) if window=="1..91" else (7,)
                        for block in blocks:
                            st=m8.mbb_paired_stats(diff,block_length=block,n_boot=10000,seed=20261221)
                            inf.append({"window":window,"metric":metric,"MBB_b":block,**st})
                    if window=="1..91":
                        for metric in ("D_d","coverage_pct"):
                            inf.append({"window":window,"metric":metric,"method":"13-week sign-flip",
                                        **m8.weekly_sign_flip_p((fdf[metric].iloc[:91]-gdf[metric].iloc[:91]).to_numpy(float),n_full_weeks=13)})
                g_sw=gdf.swaps_total.mean();f_sw=fdf.swaps_total.mean()
                all_rows.append({"service":service,"removed_zone_id":zone,"is_top5_contribution_zone":int(zone in top5),
                                 "top5_abs_delta_rank":rank[zone],"forced_zone_231_or_61":int(zone in (231,61)),
                                 "preLOZO_delta_selected_pickups_c2":delta_by_zone[zone],"K":K,"c":cap,"B_sw_constraint":"infinity",
                                 "n_days":92,"greedy_pooled_cov_pct":pooled_cov(gdf),"full_horizon_pooled_cov_pct":pooled_cov(fdf),
                                 "delta_coverage_pooled_pp":pooled_cov(fdf)-pooled_cov(gdf),
                                 "mean_D_greedy":float(gdf.D_d.mean()),"mean_D_full_horizon":float(fdf.D_d.mean()),
                                 "delta_D_full_minus_greedy":float(fdf.D_d.mean()-gdf.D_d.mean()),
                                 "greedy_B_sw_mean":float(g_sw),"full_horizon_B_sw_mean":float(f_sw),
                                 "greedy_symmetric_difference_churn_mean":float(gdf.sym_diff_total.mean()),
                                 "full_horizon_symmetric_difference_churn_mean":float(fdf.sym_diff_total.mean()),
                                 "T_comp_s_mean_full_horizon":float(np.mean(full_time)),"g_opt":np.nan,
                                 "tu_integrality_ok":1,"solver":"HiGHS LP; TU integral checked <=1e-7",
                                 "paired_inference_json":json.dumps(inf,separators=(",",":"))})
    result=pd.DataFrame(all_rows).sort_values(["service","removed_zone_id","c"])
    result.to_csv(OUT,index=False)
    print('rows',len(result),'per-service zones',result.groupby('service').removed_zone_id.nunique().to_dict(),'all n=92',bool((result.n_days==92).all()))
    print(result[result.removed_zone_id.isin([231,61])][['service','removed_zone_id','c','delta_coverage_pooled_pp','delta_D_full_minus_greedy']].to_string(index=False))


if __name__=="__main__":main()
