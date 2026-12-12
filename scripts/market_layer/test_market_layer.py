"""Unit tests for market_layer methodology safeguards (anti-leakage in WP-AS1)."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from run_wp_as1_intraday_r0_replay import build_causal_day_ahead_features  # noqa: E402


class MarketLayerMethodologyTests(unittest.TestCase):
    def test_wp_as1_day_ahead_features_have_zero_same_day_future_leakage(self) -> None:
        idx = pd.date_range("2026-01-01 00:00:00", "2026-02-15 23:00:00", freq="1h")
        rng = np.random.default_rng(123)
        y = rng.poisson(20.0, size=(len(idx), 5)).astype(np.float64)
        feats_before = build_causal_day_ahead_features(y, idx)

        # Mutate labels ONLY on target day 2026-02-10 (>= 00:00) and later days
        y_mut = y.copy()
        target_mask = idx >= pd.Timestamp("2026-02-10 00:00:00")
        y_mut[target_mask] += 9999.0
        feats_after = build_causal_day_ahead_features(y_mut, idx)

        day_mask = (idx >= pd.Timestamp("2026-02-10 00:00:00")) & (idx <= pd.Timestamp("2026-02-10 23:00:00"))
        np.testing.assert_allclose(
            feats_before[day_mask],
            feats_after[day_mask],
            equal_nan=True,
            err_msg="Day-ahead R0-D1 features leaked same-day labels!",
        )


if __name__ == "__main__":
    unittest.main()
