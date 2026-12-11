#!/usr/bin/env python3
"""Audit post-origin trip completion in Silver pickup-hour features."""
import argparse
import hashlib
import json
from pathlib import Path
import duckdb

ROOT=Path(__file__).resolve().parents[4]
def sha(path):
 h=hashlib.sha256()
 with path.open('rb') as f:
  for c in iter(lambda:f.read(8*1024*1024),b''):h.update(c)
 return h.hexdigest()


def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',required=True,type=Path);a=p.parse_args()
 files=[]
 for m in range(1,6):
  parts=sorted((ROOT/f'data/silver/fhvhv_2026_{m:02d}_clean.parquet').glob('*.parquet'))
  if not parts:raise FileNotFoundError(str(m))
  files.extend(parts)
 a.output.mkdir(parents=True,exist_ok=False)
 con=duckdb.connect(config={'threads':2})
 monthly=con.execute("""SELECT strftime(pickup_datetime,'%Y-%m') AS month_id,count(*) AS total,
  count(*) FILTER(WHERE dropoff_datetime>=date_trunc('day',pickup_datetime)+INTERVAL 1 DAY) AS pending_at_next_midnight,
  count(*) FILTER(WHERE dropoff_datetime>=date_trunc('day',pickup_datetime)+INTERVAL 7 DAY) AS pending_at_week_midnight,
  max(date_diff('second',pickup_datetime,dropoff_datetime)) AS max_duration_seconds
  FROM read_parquet(?) WHERE pickup_datetime>=TIMESTAMP '2026-01-01' AND pickup_datetime<TIMESTAMP '2026-06-01'
  GROUP BY 1 ORDER BY 1""",[[str(x) for x in files]]).df()
 monthly.to_csv(a.output/'pending_by_month.csv',index=False)
 target=str((a.output/'available_previous_day_counts.parquet').resolve()).replace("'","''")
 con.execute(f"""COPY (SELECT date_trunc('hour',pickup_datetime) AS local_timestamp,CAST(PULocationID AS INTEGER) zone_id,
 count(*) FILTER (WHERE dropoff_datetime<date_trunc('day',pickup_datetime)+INTERVAL 1 DAY) AS available_count,
 count(*) AS final_snapshot_count
 FROM read_parquet(?) WHERE pickup_datetime>=TIMESTAMP '2026-01-01' AND pickup_datetime<TIMESTAMP '2026-06-01'
 AND PULocationID BETWEEN 1 AND 263 GROUP BY 1,2) TO '{target}' (FORMAT PARQUET,COMPRESSION ZSTD)""",[[str(x) for x in files]])
 result={'total_pending_next_midnight':int(monthly.pending_at_next_midnight.sum()),
  'total_pending_week_midnight':int(monthly.pending_at_week_midnight.sum()),
  'max_timestamp_duration_seconds':int(monthly.max_duration_seconds.max()),
  'scope':'Silver snapshot; completion timestamp is an availability lower bound, publication timing still unknown',
  'consequence':'lag1 final snapshot overstates information available at origin; lag7 and older have no observed post-origin completion',
  'artifact_sha256':sha(a.output/'available_previous_day_counts.parquet'),'code_sha256':sha(Path(__file__)),
  'source_sha256':{str(x.relative_to(ROOT)):sha(x) for x in files}}
 (a.output/'manifest.json').write_text(json.dumps(result,indent=2)+'\n')
 print(monthly.to_string(index=False));print(json.dumps({k:v for k,v in result.items() if k!='source_sha256'},indent=2))

if __name__=='__main__':main()
