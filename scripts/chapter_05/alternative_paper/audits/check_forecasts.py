"""Check cutoff isolation, calendar lags and missing propagation on a fixture."""
from pathlib import Path
import sys
import numpy as np
import pandas as pd

LEGACY_V2 = Path(__file__).resolve().parents[1] / 'legacy_v2'
if str(LEGACY_V2) not in sys.path:
    sys.path.insert(0, str(LEGACY_V2))

from seasonal_forecasts import forecast_day

hours = pd.date_range('2026-01-01', '2026-02-01 23:00', freq='h')
panel = pd.MultiIndex.from_product([hours, [1, 2]], names=['local_timestamp', 'zone_id']).to_frame(index=False)
panel['pickup_count'] = np.arange(len(panel), dtype=float)
panel.loc[(panel.local_timestamp == pd.Timestamp('2026-01-04 02:00')) & (panel.zone_id == 1), 'pickup_count'] = np.nan
origin = pd.Timestamp('2026-02-01')
first = forecast_day(panel, origin, [1, 2])
changed = panel.copy()
changed.loc[changed.local_timestamp >= origin, 'pickup_count'] = -999
second = forecast_day(changed, origin, [1, 2])
pd.testing.assert_frame_equal(first, second)
row = first[(first.local_timestamp == origin + pd.Timedelta(hours=2)) & (first.zone_id == 1)].iloc[0]
assert pd.isna(row.F2) and pd.notna(row.F0) and pd.notna(row.F1)
assert len(first) == 48
print('PASS cutoff perturbation, 24-hour forecast shape, and missing weekly lag')
