#!/usr/bin/env python3
"""Score saved June forecasts with MAE, WAPE and hourly top-10 coverage."""
import argparse
import hashlib
import json
from pathlib import Path
import duckdb


def digest(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for c in iter(lambda:f.read(8*1024*1024),b''):h.update(c)
 return h.hexdigest()


def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('--forecasts',type=Path,required=True);p.add_argument('--panel',type=Path,required=True);p.add_argument('--schedule-manifest',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 schedule=json.loads(a.schedule_manifest.read_text())
 if schedule['forecast_sha256']!=digest(a.forecasts):raise ValueError('Schedule/forecast hash mismatch')
 a.output.mkdir(parents=True,exist_ok=False)
 con=duckdb.connect()
 result=con.execute("""
 WITH f AS (UNPIVOT (SELECT local_timestamp,zone_id,F0,F1,F2,F3,F4 FROM read_parquet(?)) ON F0,F1,F2,F3,F4 INTO NAME method VALUE score),
 ranked AS (SELECT *,row_number() OVER(PARTITION BY method,local_timestamp ORDER BY score DESC,zone_id) AS r FROM f),
 y AS (SELECT local_timestamp,zone_id,snapshot_count FROM read_parquet(?) WHERE local_timestamp>=TIMESTAMP '2026-06-01' AND local_timestamp<TIMESTAMP '2026-07-01')
 SELECT method,count(*) AS row_count,count(snapshot_count) AS labels,avg(abs(score-snapshot_count)) MAE,
 sum(abs(score-snapshot_count))/nullif(sum(snapshot_count),0) WAPE,
 100.0*sum(snapshot_count) FILTER(WHERE r<=10)/nullif(sum(snapshot_count),0) coverage_pct
 FROM ranked JOIN y USING(local_timestamp,zone_id) GROUP BY method ORDER BY method
 """,[str(a.forecasts),str(a.panel)]).df()
 if len(result)!=5 or result.row_count.nunique()!=1 or not (result.row_count==result.labels).all():raise ValueError('Missing labels or unequal panels')
 result.to_csv(a.output/'forecast_metrics.csv',index=False)
 (a.output/'manifest.json').write_text(json.dumps({'forecast_sha256':digest(a.forecasts),'schedule_manifest_sha256':digest(a.schedule_manifest),'code_sha256':digest(Path(__file__)),'scope':'June saved forecasts, common panel'},indent=2)+'\n')
 print(result.to_string(index=False))

if __name__=='__main__':main()
