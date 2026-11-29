"""Calendar-keyed, point-in-time feature construction for day-ahead forecasts."""
import numpy as np
import pandas as pd

LAGS = (1, 7, 14, 21, 28)
FEATURES = ['zone_id', 'hour', 'weekday', 'is_weekend', 'hour_sin', 'hour_cos',
            'weekday_sin', 'weekday_cos', 'lag_1', 'lag_7', 'lag_14', 'lag_21', 'lag_28', 'weekly_mean']


def build_features(panel):
    """Return features and labels; lag lookups are local-calendar-day keyed.

    Input must be a fixed, already audited universe. No target-day data is used
    to derive any feature. Missing history stays null, including the DST gap.
    """
    columns = ['local_timestamp', 'zone_id', 'snapshot_count']
    data = panel[columns].copy()
    data['local_timestamp'] = pd.to_datetime(data['local_timestamp'])
    if data.duplicated(['local_timestamp', 'zone_id']).any():
        raise ValueError('duplicate zone-hour')
    frame = data.rename(columns={'snapshot_count': 'y'}).copy()
    frame['origin'] = frame.local_timestamp.dt.normalize()
    frame['hour'] = frame.local_timestamp.dt.hour
    frame['weekday'] = frame.local_timestamp.dt.weekday
    frame['is_weekend'] = (frame.weekday >= 5).astype(int)
    frame['hour_sin'] = np.sin(2 * np.pi * frame.hour / 24)
    frame['hour_cos'] = np.cos(2 * np.pi * frame.hour / 24)
    frame['weekday_sin'] = np.sin(2 * np.pi * frame.weekday / 7)
    frame['weekday_cos'] = np.cos(2 * np.pi * frame.weekday / 7)
    for days in LAGS:
        previous = data.rename(columns={'snapshot_count': f'lag_{days}'}).copy()
        previous['local_timestamp'] += pd.Timedelta(days=days)
        frame = frame.merge(previous, on=['local_timestamp', 'zone_id'], how='left', validate='one_to_one')
    frame['weekly_mean'] = frame[['lag_7', 'lag_14', 'lag_21', 'lag_28']].astype(float).mean(axis=1, skipna=False)
    frame['feature_max_timestamp'] = frame.local_timestamp - pd.Timedelta(days=1)
    if not (frame.feature_max_timestamp < frame.origin).all():
        raise AssertionError('Feature timestamp crossed the forecast origin')
    return frame
