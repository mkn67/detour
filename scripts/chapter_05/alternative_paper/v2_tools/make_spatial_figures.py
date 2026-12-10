#!/usr/bin/env python3
"""Map selection frequency from saved schedules for a selected evaluation month."""
import argparse
import hashlib
import json
from pathlib import Path
import duckdb
import geopandas as gpd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT=Path(__file__).resolve().parents[3]

def sha(path):
 h=hashlib.sha256()
 with path.open('rb') as f:
  for c in iter(lambda:f.read(8*1024*1024),b''):h.update(c)
 return h.hexdigest()


def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('--schedules',required=True,type=Path)
 p.add_argument('--month',required=True,choices=['2026-05','2026-06'],help='Evaluation month represented by the schedules')
 p.add_argument('--output',required=True,type=Path)
 a=p.parse_args()
 a.output.mkdir(parents=True,exist_ok=False)
 g=gpd.read_file(ROOT/'data/zones/shp/taxi_zones.shp')
 if g.crs is None or g.LocationID.duplicated().any():raise ValueError('Invalid polygon CRS or duplicate ID')
 data=duckdb.connect().execute("SELECT zone_id,policy,count(*) AS selected_hours FROM read_parquet(?) WHERE policy IN ('P2_c2','P4_matched') GROUP BY 1,2",[str(a.schedules)]).df()
 total=duckdb.connect().execute("SELECT count(DISTINCT local_timestamp) FROM read_parquet(?)",[str(a.schedules)]).fetchone()[0]
 wide=data.pivot(index='zone_id',columns='policy',values='selected_hours').fillna(0)
 for name in ('P2_c2','P4_matched'):
  if name not in wide:wide[name]=0
 wide=wide.reset_index();wide['p2_pct']=100*wide.P2_c2/total;wide['p4_pct']=100*wide.P4_matched/total;wide['difference_pp']=wide.p4_pct-wide.p2_pct
 merged=g.merge(wide,left_on='LocationID',right_on='zone_id',how='left')
 merged[['p2_pct','p4_pct','difference_pp']]=merged[['p2_pct','p4_pct','difference_pp']].fillna(0)
 missing=sorted(set(wide.zone_id)-set(g.LocationID))
 limit=max(float(merged[['p2_pct','p4_pct']].max().max()),1)
 fig,axes=plt.subplots(1,2,figsize=(14,8),layout='constrained')
 for ax,col,title in zip(axes,['p2_pct','p4_pct'],['Greedy Cap-2','MILP matched budget']):
  merged.plot(column=col,ax=ax,cmap='viridis',vmin=0,vmax=limit,edgecolor='white',linewidth=.08,legend=True,legend_kwds={'label':'% giờ được chọn','shrink':.55})
  ax.set_title(title);ax.set_axis_off()
 month_label = a.month[-2:]
 fig.suptitle(f'Tần suất chọn pickup zone trong kỳ đánh giá tháng {month_label}')
 fig.savefig(a.output/'selection_frequency.png',dpi=180);plt.close(fig)
 fig,ax=plt.subplots(figsize=(8,8),layout='constrained')
 bound=max(abs(merged.difference_pp.min()),abs(merged.difference_pp.max()),.01)
 merged.plot(column='difference_pp',ax=ax,cmap='coolwarm',vmin=-bound,vmax=bound,edgecolor='white',linewidth=.08,legend=True,legend_kwds={'label':'P4 − P2, điểm phần trăm giờ','shrink':.55})
 ax.set_title('Chênh lệch tần suất chọn giữa P4 và P2');ax.set_axis_off();fig.savefig(a.output/'selection_difference.png',dpi=180);plt.close(fig)
 wide.to_csv(a.output/'selection_frequency.csv',index=False)
 (a.output/'manifest.json').write_text(json.dumps({'schedule_sha256':sha(a.schedules),'hours':total,'polygon_crs':str(g.crs),'polygon_rows':len(g),'missing_geometry_ids':missing,'geometry_null_count':int(g.geometry.isna().sum()),'purpose':'selection frequency, not actual demand density'},indent=2)+'\n')
 print(json.dumps({'hours':total,'missing_geometry_ids':missing,'polygon_crs':str(g.crs)}))

if __name__=='__main__':main()
