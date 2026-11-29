#!/usr/bin/env python3
"""Create descriptive held-out coverage strata and policy trade-off chart."""
import argparse
from pathlib import Path
import duckdb
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt


def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--backtest',required=True,type=Path);p.add_argument('--panel',required=True,type=Path);p.add_argument('--output',required=True,type=Path);a=p.parse_args()
 a.output.mkdir(parents=True,exist_ok=False)
 con=duckdb.connect()
 d=con.execute("""
 WITH eligible AS (SELECT DISTINCT local_timestamp FROM read_parquet(?)),
 y AS (SELECT y.local_timestamp,y.zone_id,y.snapshot_count,
 CASE WHEN dayofweek(y.local_timestamp) IN (0,6) THEN 'weekend' ELSE 'weekday' END AS day_type,
 CASE WHEN hour(y.local_timestamp) BETWEEN 7 AND 10 THEN 'morning_07_10'
      WHEN hour(y.local_timestamp) BETWEEN 16 AND 19 THEN 'evening_16_19' ELSE 'other' END AS period
 FROM read_parquet(?) y JOIN eligible e USING(local_timestamp)),
 denom AS (SELECT day_type,period,sum(snapshot_count) AS total FROM y GROUP BY 1,2),
 covered AS (SELECT y.day_type,y.period,s.policy,sum(y.snapshot_count) AS covered
 FROM y JOIN read_parquet(?) s USING(local_timestamp,zone_id)
 WHERE s.policy IN ('P1_hourly','P2_c2','P4_matched') GROUP BY 1,2,3)
 SELECT c.*,d.total,100.0*c.covered/nullif(d.total,0) AS coverage_pct FROM covered c JOIN denom d USING(day_type,period) ORDER BY 1,2,3
 """,[str(a.backtest/'schedules.parquet'),str(a.panel),str(a.backtest/'schedules.parquet')]).df()
 d.to_csv(a.output/'descriptive_strata.csv',index=False)
 m=pd.read_csv(a.backtest/'metrics.csv').set_index('policy')
 names=['P0_static','P2_c0','P2_c1','P2_c2','P2_c4','P2_c10','P4_matched']
 fig,ax=plt.subplots(figsize=(8,5),layout='constrained')
 for n in names:
  r=m.loc[n];ax.scatter(r.churn/31,r.coverage_pct,s=45);ax.annotate(n,(r.churn/31,r.coverage_pct),xytext=(5,4),textcoords='offset points',fontsize=8)
 ax.set_xlabel('Vùng thay mới trung bình / ngày');ax.set_ylabel('Coverage (%)');ax.set_title('Coverage và số lần đổi vùng — May holdout')
 fig.savefig(a.output/'coverage_churn.png',dpi=180);plt.close(fig)
 print(d.to_string(index=False))

if __name__=='__main__':main()
