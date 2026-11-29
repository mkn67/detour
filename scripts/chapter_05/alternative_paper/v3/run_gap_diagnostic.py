"""One-origin bounded replay using retained R8 forecast and residual artifacts."""
import argparse, hashlib, json, time, traceback
from pathlib import Path
import pandas as pd
from r8_development import _run_policy_origin, available_history, sha256

ROOT = Path(__file__).resolve().parents[4]
OLD = ROOT / 'data/benchmarks/alternative_pickup_hotspots/v3/r8_development_20261129_01'
parser = argparse.ArgumentParser()
parser.add_argument('--run-id', required=True)
parser.add_argument('--protocol', type=Path, required=True)
parser.add_argument('--origin', default='2026-05-01')
parser.add_argument('--seed', type=int, default=20261129)
args = parser.parse_args()
if not args.run_id.replace('_', '').isalnum():
    parser.error('run-id must be alphanumeric with optional underscores')
OUT = OLD.parent / args.run_id
PROTOCOL = args.protocol.resolve(strict=True)
origin = pd.Timestamp(args.origin)
OUT.mkdir(parents=True, exist_ok=False)
inputs = {name: sha256(OLD / name) for name in ('forecasts_no_labels.parquet', 'scored_residuals.parquet')}
inputs['protocol_sha256'] = sha256(PROTOCOL)
inputs['scenario_milp_sha256'] = sha256(Path(__file__).with_name('scenario_milp.py'))
inputs['runner_sha256'] = sha256(Path(__file__).with_name('r8_development.py'))
inputs['decision_certified_sha256'] = sha256(Path(__file__).with_name('decision_certified.py'))
inputs['diagnostic_runner_sha256'] = sha256(Path(__file__))
(OUT / 'protocol_snapshot.md').write_bytes(PROTOCOL.read_bytes())
(OUT / 'manifest.json').write_text(json.dumps({'input_sha256': inputs, 'origin': str(origin), 'seed': args.seed, 'scenario_count': 20, 'deadline_seconds': 600, 'acceptance': 'status 0 and finite rel/abs gap <= 1e-8', 'scope': 'exploratory development; R8 simulated'}, indent=2))

def cubes(filename, value):
    df = pd.read_parquet(OLD / filename)
    return {pd.Timestamp(day): frame.sort_values(['hour','zone_id'])[value].to_numpy().reshape(24,263) for day, frame in df.groupby('origin')}

forecasts = cubes('forecasts_no_labels.parquet', 'F2_R8')
residuals = cubes('scored_residuals.parquet', 'residual')
_, history = available_history(origin, residuals)
t = time.monotonic()
try:
    rows, solvers, context = _run_policy_origin(origin, forecasts[origin], history, 20, args.seed, deadline=time.perf_counter()+600)
    pd.DataFrame(rows).to_parquet(OUT/'schedules.parquet', index=False)
    pd.DataFrame(solvers).to_json(OUT/'solvers.json', orient='records', indent=2, date_format='iso')
    status = {'status':'completed', 'elapsed_seconds':time.monotonic()-t, 'context':context}
except Exception as e:
    status = {'status':'failed', 'elapsed_seconds':time.monotonic()-t, 'error_type':type(e).__name__, 'error':str(e), 'diagnostics':getattr(e,'diagnostics',None), 'traceback':traceback.format_exc()}
(OUT/'result.json').write_text(json.dumps(status, default=str, indent=2, allow_nan=False))
print(json.dumps(status, default=str, indent=2))
if status['status'] != 'completed':
    raise SystemExit(1)
