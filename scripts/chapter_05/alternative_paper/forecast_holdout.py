#!/usr/bin/env python3
"""Refit fixed forecast models on Jan–Apr and forecast May one origin at a time."""
import argparse
import hashlib
import json
import os
from pathlib import Path
os.environ.setdefault('OMP_NUM_THREADS','2')
os.environ.setdefault('OPENBLAS_NUM_THREADS','2')
os.environ.setdefault('MKL_NUM_THREADS','2')
import duckdb
import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import PoissonRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from features import FEATURES, build_features


def sha256(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for c in iter(lambda:f.read(8*1024*1024),b''):h.update(c)
    return h.hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--panel',required=True,type=Path)
    p.add_argument('--output',required=True,type=Path)
    p.add_argument('--freeze',required=True,type=Path)
    a=p.parse_args()
    frozen=json.loads(a.freeze.read_text())
    for path,digest in frozen['code_hashes'].items():
        if sha256(Path(path))!=digest: raise ValueError(f'Frozen code changed: {path}')
    if sha256(a.panel)!=frozen['panel_sha256']: raise ValueError('Panel mismatch')
    a.output.mkdir(parents=True,exist_ok=False)
    (a.output/'frozen_protocol_sha256.txt').write_text(sha256(a.freeze)+'\n')
    con=duckdb.connect(config={'threads':2})
    train_panel=con.execute("SELECT local_timestamp,zone_id,snapshot_count FROM read_parquet(?) WHERE local_timestamp < TIMESTAMP '2026-05-01'",[str(a.panel)]).df()
    data=build_features(train_panel)
    data['complete']=data[FEATURES+['y']].notna().all(axis=1)
    days=data.groupby('origin').agg(rows=('complete','size'),valid=('complete','sum'))
    eligible=days.index[(days.rows==263*24)&(days.valid==263*24)]
    train=data[data.origin.isin(eligible)]
    numeric=[x for x in FEATURES if x!='zone_id']
    transform=ColumnTransformer([('zone',OneHotEncoder(handle_unknown='ignore'),['zone_id']),('numeric',StandardScaler(),numeric)],sparse_threshold=1.0)
    models={'F3':make_pipeline(transform,PoissonRegressor(alpha=1.0,max_iter=150,tol=.0001)),
            'F4':HistGradientBoostingRegressor(loss='poisson',max_iter=60,max_leaf_nodes=31,learning_rate=.1,
                                                l2_regularization=1.,early_stopping=False,random_state=20261129)}
    for name,model in models.items():
        model.fit(train[FEATURES],train.y.astype(float))
        joblib.dump(model,a.output/f'{name}_jan_apr.joblib')
    (a.output/'refit_manifest.json').write_text(json.dumps({'train_cutoff':'2026-05-01','days':int(train.origin.nunique()),
        'rows':len(train),'model_sha256':{name:sha256(a.output/f'{name}_jan_apr.joblib') for name in models}},indent=2)+'\n')
    # Each SELECT accesses May history strictly before that day's origin. Target
    # rows are synthetic keys with null labels; no current/future y is loaded.
    outputs=[]; skipped=[]
    for origin in pd.date_range('2026-05-01','2026-05-31',freq='D'):
        start=origin-pd.Timedelta(days=28)
        history=con.execute('SELECT local_timestamp,zone_id,snapshot_count FROM read_parquet(?) WHERE local_timestamp >= ? AND local_timestamp < ?',
                            [str(a.panel),start.to_pydatetime(),origin.to_pydatetime()]).df()
        target=pd.MultiIndex.from_product([pd.date_range(origin,periods=24,freq='h'),range(1,264)],names=['local_timestamp','zone_id']).to_frame(index=False)
        target['snapshot_count']=np.nan
        merged=pd.concat([history,target],ignore_index=True)
        features=build_features(merged)
        day=features[features.origin==origin].copy()
        if len(day)!=263*24 or day[FEATURES].isna().any().any():
            skipped.append(str(origin.date())); continue
        day['F0']=day.lag_1; day['F1']=day.lag_7; day['F2']=day.weekly_mean
        for name,model in models.items(): day[name]=model.predict(day[FEATURES])
        outputs.append(day[['origin','local_timestamp','zone_id','feature_max_timestamp','F0','F1','F2','F3','F4']])
    forecasts=pd.concat(outputs,ignore_index=True)
    if not np.isfinite(forecasts[['F0','F1','F2','F3','F4']].to_numpy()).all() or (forecasts[['F0','F1','F2','F3','F4']]<0).any().any():
        raise ValueError('Invalid forecasts')
    con.register('forecast',forecasts)
    target=str((a.output/'may_forecasts_no_labels.parquet').resolve()).replace("'","''")
    con.execute(f"COPY forecast TO '{target}' (FORMAT PARQUET, COMPRESSION ZSTD)")
    manifest={'freeze_sha256':sha256(a.freeze),'forecast_sha256':sha256(a.output/'may_forecasts_no_labels.parquet'),
              'eligible_days':len(outputs),'skipped_days':skipped,'forecast_cutoff':'each origin 00:00 local',
              'actual_y_in_forecast_file':False}
    (a.output/'forecast_manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print(json.dumps(manifest,indent=2))


if __name__=='__main__':main()
