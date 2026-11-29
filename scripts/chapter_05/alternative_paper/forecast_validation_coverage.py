#!/usr/bin/env python3
"""Measure April hourly top-10 realized coverage for each forecast on a common panel."""
import argparse
import hashlib
import json
from pathlib import Path
import duckdb


def sha(path):
 h=hashlib.sha256()
 with path.open('rb') as f:
  for c in iter(lambda:f.read(8*1024*1024),b''):h.update(c)
 return h.hexdigest()


def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--forecasts',required=True,type=Path);p.add_argument('--panel',required=True,type=Path);p.add_argument('--output',required=True,type=Path);a=p.parse_args()
 a.output.mkdir(parents=True,exist_ok=False)
 con=duckdb.connect()
 result=con.execute("""
 WITH forecasts AS (UNPIVOT (SELECT local_timestamp,zone_id,F0,F1,F2,F3,F4 FROM read_parquet(?)) ON F0,F1,F2,F3,F4 INTO NAME method VALUE score),
 ranked AS (SELECT *,row_number() OVER (PARTITION BY method,local_timestamp ORDER BY score DESC,zone_id) rank FROM forecasts),
 actual AS (SELECT local_timestamp,zone_id,snapshot_count FROM read_parquet(?) WHERE local_timestamp >= TIMESTAMP '2026-04-01' AND local_timestamp < TIMESTAMP '2026-05-01')
 SELECT method,count(*) AS zone_hours,sum(snapshot_count) AS total,sum(snapshot_count) FILTER (WHERE rank<=10) AS covered,
  100.0*sum(snapshot_count) FILTER (WHERE rank<=10)/nullif(sum(snapshot_count),0) AS coverage_pct
 FROM ranked JOIN actual USING (local_timestamp,zone_id) GROUP BY method ORDER BY method
 """,[str(a.forecasts),str(a.panel)]).df()
 if len(result)!=5 or result.zone_hours.nunique()!=1:raise ValueError('Incomplete common panel')
 result.to_csv(a.output/'forecast_coverage.csv',index=False)
 (a.output/'manifest.json').write_text(json.dumps({'forecasts_sha256':sha(a.forecasts),'panel_sha256':sha(a.panel),'script_sha256':sha(Path(__file__)),'scope':'April validation, P1 hourly top10'},indent=2)+'\n')
 print(result.to_string(index=False))

if __name__=='__main__':main()
