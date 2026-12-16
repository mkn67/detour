"""Point-in-time and local-calendar lag checks on synthetic data."""
from pathlib import Path
import sys
import numpy as np
import pandas as pd

ALT_DIR = Path(__file__).resolve().parents[1]
for p in (ALT_DIR, ALT_DIR / 'legacy_v2'):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from features import FEATURES, build_features
from seasonal_forecasts import forecast_day

hours = pd.date_range('2026-01-01', '2026-03-10 23:00', freq='h')
hours = hours[hours != pd.Timestamp('2026-03-08 02:00')]
panel = pd.MultiIndex.from_product([hours, [1, 2]], names=['local_timestamp', 'zone_id']).to_frame(index=False)
panel['snapshot_count'] = np.arange(len(panel), dtype=float)
origin = pd.Timestamp('2026-03-09')
first = build_features(panel)
poisoned = panel.copy()
poisoned.loc[poisoned.local_timestamp >= origin, 'snapshot_count'] = 999999
second = build_features(poisoned)
a = first.loc[first.origin == origin, FEATURES].reset_index(drop=True)
b = second.loc[second.origin == origin, FEATURES].reset_index(drop=True)
pd.testing.assert_frame_equal(a, b)
row = first.loc[(first.local_timestamp == origin + pd.Timedelta(hours=2)) & (first.zone_id == 1)].iloc[0]
assert pd.isna(row.lag_1) and pd.notna(row.lag_7)
seasonal = panel.rename(columns={'snapshot_count': 'pickup_count'})
f1 = forecast_day(seasonal, origin, [1, 2])
f2 = forecast_day(poisoned.rename(columns={'snapshot_count': 'pickup_count'}), origin, [1, 2])
pd.testing.assert_frame_equal(f1, f2)
joined = first[first.origin == origin].merge(f1, on=['local_timestamp', 'zone_id'])
np.testing.assert_allclose(joined.lag_1, joined.F0, equal_nan=True)
np.testing.assert_allclose(joined.lag_7, joined.F1, equal_nan=True)
np.testing.assert_allclose(joined.weekly_mean, joined.F2, equal_nan=True)
try:
    forecast_day(seasonal, '2026-03-08', [1, 2])
except ValueError:
    pass
else:
    raise AssertionError('DST spring-forward day must not be treated as 24 hours')
print('PASS causal cutoff, all seasonal baselines, calendar lags, DST gap')
