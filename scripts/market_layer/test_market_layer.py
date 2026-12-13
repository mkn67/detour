"""Unit tests for market_layer methodology safeguards (anti-leakage in WP-AS1)."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path
import json
import tempfile
import threading
import time

import numpy as np
import pandas as pd

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from run_wp_as1_intraday_r0_replay import build_causal_day_ahead_features  # noqa: E402
from run_wp_m3_out_of_core_breakpoint import extract_spark_event_spill, sample_peak_directory_bytes  # noqa: E402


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

    def test_wp_m3_temp_sampler_captures_inflight_peak_bytes(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            holder = {"peak_bytes": 0}
            stop = threading.Event()
            t = threading.Thread(
                target=sample_peak_directory_bytes,
                args=(tmp, stop, holder, 0.01),
                daemon=True,
            )
            t.start()
            blob = tmp / "duckdb_spill.tmp"
            blob.write_bytes(b"x" * 65536)
            time.sleep(0.06)
            blob.unlink()
            stop.set()
            t.join(timeout=2.0)
            self.assertGreaterEqual(holder["peak_bytes"], 65536)

    def test_wp_m3_extract_spark_event_spill_reads_task_metrics(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            log = Path(tmpdir) / "app-test-0001"
            events = [
                {"Event": "SparkListenerApplicationStart", "App ID": "app-test-0001", "App Name": "WP_M3", "Timestamp": 1000},
                {
                    "Event": "SparkListenerTaskEnd",
                    "Task Metrics": {
                        "Memory Bytes Spilled": 2048,
                        "Disk Bytes Spilled": 512,
                        "Executor CPU Time": 1_500_000_000,
                        "Executor Run Time": 2000,
                        "Shuffle Write Metrics": {"Shuffle Bytes Written": 4096},
                        "Shuffle Read Metrics": {"Remote Bytes Read": 1000, "Local Bytes Read": 500},
                    },
                },
                {"Event": "SparkListenerApplicationEnd", "Timestamp": 5500},
            ]
            log.write_text("\n".join(json.dumps(e) for e in events) + "\n")
            parsed = extract_spark_event_spill(log)
            self.assertEqual(parsed["memory_bytes_spilled"], 2048)
            self.assertEqual(parsed["disk_bytes_spilled"], 512)
            self.assertEqual(parsed["shuffle_write_bytes"], 4096)
            self.assertEqual(parsed["shuffle_read_bytes"], 1500)
            self.assertAlmostEqual(parsed["spark_app_seconds"], 4.5)


if __name__ == "__main__":
    unittest.main()
