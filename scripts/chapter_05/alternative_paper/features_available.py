"""Point-in-time correction for previous-day pickup counts in Silver."""
import pandas as pd
from features import build_features


def build_available_features(panel, previous_day_availability):
    """Replace lag-1 final counts by counts with dropoff before the origin.

    Counts in the auxiliary input are keyed by the original pickup hour. Their
    collection/publication availability is an additional assumption. Missing
    source hours stay null; snapshot zero remains zero.
    """
    frame = build_features(panel)
    available = previous_day_availability[['local_timestamp','zone_id','available_count']].copy()
    available['local_timestamp'] = pd.to_datetime(available.local_timestamp) + pd.Timedelta(days=1)
    if available.duplicated(['local_timestamp','zone_id']).any():
        raise ValueError('duplicate available count key')
    frame = frame.merge(available, on=['local_timestamp','zone_id'], how='left', validate='one_to_one')
    previous_observed = frame.lag_1.notna()
    missing_positive = previous_observed & frame.lag_1.gt(0) & frame.available_count.isna()
    if missing_positive.any():
        raise ValueError('availability data is missing for a nonzero previous-hour count')
    invalid = previous_observed & frame.available_count.notna() & (
        frame.available_count.lt(0) | frame.available_count.gt(frame.lag_1)
    )
    if invalid.any():
        raise ValueError('available counts must be between zero and the final snapshot count')
    frame.loc[previous_observed, 'lag_1'] = frame.loc[previous_observed, 'available_count'].fillna(0)
    frame.loc[~previous_observed, 'lag_1'] = float('nan')
    return frame.drop(columns=['available_count'])
