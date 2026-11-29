"""Causal day-ahead seasonal baselines over a zone/local-hour count panel."""
import datetime as dt
import numpy as np
import pandas as pd
from zoneinfo import ZoneInfo


def forecast_day(panel, target_date, zone_ids):
    """Forecast F0/F1/F2 using only counts before local midnight on target_date.

    Null history remains null. F2 requires all four weekly observations. Callers
    select a common complete evaluation panel before comparing forecasts.
    """
    target_date = pd.Timestamp(target_date).normalize()
    history = panel.loc[panel['local_timestamp'] < target_date,
                        ['local_timestamp', 'zone_id', 'pickup_count']].copy()
    if history.duplicated(['local_timestamp', 'zone_id']).any():
        raise ValueError('duplicate zone-hour in input')
    zones = sorted(zone_ids)
    if not zones or len(zones) != len(set(zones)):
        raise ValueError('zone_ids must be a nonempty fixed universe without duplicates')
    target_hours = pd.date_range(target_date, periods=24, freq='h')
    tz = ZoneInfo('America/New_York')
    for hour in target_hours.to_pydatetime():
        local = hour.replace(tzinfo=tz)
        if local.astimezone(dt.timezone.utc).astimezone(tz).replace(tzinfo=None) != hour:
            raise ValueError('target day contains a nonexistent local hour')
    result = pd.MultiIndex.from_product([target_hours, zones], names=['local_timestamp', 'zone_id']).to_frame(index=False)
    for days in (1, 7, 14, 21, 28):
        lagged = history.copy()
        lagged['local_timestamp'] = lagged['local_timestamp'] + dt.timedelta(days=days)
        lagged = lagged.rename(columns={'pickup_count': f'lag_{days}'})
        result = result.merge(lagged, on=['local_timestamp', 'zone_id'], how='left', validate='one_to_one')
    result['F0'] = result['lag_1']
    result['F1'] = result['lag_7']
    weekly = result[['lag_7', 'lag_14', 'lag_21', 'lag_28']].astype(float)
    result['F2'] = weekly.mean(axis=1, skipna=False)
    return result[['local_timestamp', 'zone_id', 'F0', 'F1', 'F2']]
