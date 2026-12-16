#!/usr/bin/env python3
"""Unit tests for DETOUR Chapter 3 WP-D2/WP-D3 advisor, cost model, and Spark UI proxy bypass."""
from __future__ import annotations

import http.server
import json
import os
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

CH3_DIR = Path(__file__).resolve().parents[1]
V5_DIR = CH3_DIR / "v5_zero_scan"
for path_entry in (V5_DIR, CH3_DIR):
    if str(path_entry) not in sys.path:
        sys.path.insert(0, str(path_entry))

from fit_wp_d3_breakeven_cost_model import fit_ols, parse_cell_features
from fit_wp_d3_network_aware import (
    broadcast_network_seconds,
    network_seconds,
    smj_network_seconds,
    torrent_broadcast_fanout_factor,
)
from zero_scan_metadata_advisor import decide_zero_scan, zero_scan_profile


class _OkHandler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        body = json.dumps({"status": "ok"}).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):  # noqa: A002
        return


class Chapter03ZeroScanTests(unittest.TestCase):
    def test_zero_scan_profile_and_regime_decision(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fact_path = root / "fact.parquet"
            small_dim = root / "dim_small.parquet"
            large_dim = root / "dim_large.parquet"

            pq.write_table(pa.table({"k": [1, 2, 3], "v": [10.0, 20.0, 30.0]}), fact_path)
            pq.write_table(pa.table({"k": list(range(10)), "pad": ["a" * 32] * 10}), small_dim)
            pq.write_table(
                pa.table({"k": list(range(5000)), "pad": [f"{i:064d}" for i in range(5000)]}),
                large_dim,
            )

            prof_small = zero_scan_profile(fact_path, small_dim)
            self.assertEqual(prof_small["fact_rows_from_footers"], 3)
            self.assertEqual(prof_small["dimension_rows_from_footers"], 10)
            self.assertEqual(prof_small["profile_method"], "zero_scan_parquet_footer_metadata_only")

            threshold = int(prof_small["dimension_parquet_bytes"] * 10 + 1000)
            dec_small = decide_zero_scan(
                prof_small, slope=5.0, intercept=100.0, effective_safe_limit_bytes=threshold
            )
            self.assertEqual(dec_small["chosen_strategy"], "Forced-Broadcast")

            prof_large = zero_scan_profile(fact_path, large_dim)
            dec_large = decide_zero_scan(
                prof_large, slope=10.0, intercept=100.0, effective_safe_limit_bytes=threshold
            )
            self.assertEqual(dec_large["chosen_strategy"], "AQE-Skew")

    def test_zero_scan_missing_file_raises(self):
        with self.assertRaises(FileNotFoundError):
            zero_scan_profile(Path("/nonexistent/fact.parquet"), Path("/nonexistent/dim.parquet"))

    def test_wp_d3_cost_model_helpers(self):
        zipf, dim_mib, fact_m = parse_cell_features("new_z1_6_40mib_5m")
        self.assertAlmostEqual(zipf, 1.6)
        self.assertAlmostEqual(dim_mib, 40.0)
        self.assertAlmostEqual(fact_m, 5.0)
        with self.assertRaises(ValueError):
            parse_cell_features("invalid_cell_name")

        X = np.array([[1.0, 1.0], [1.0, 2.0], [1.0, 3.0]])
        y = np.array([3.0, 5.0, 7.0])
        fit = fit_ols(X, y)
        self.assertAlmostEqual(fit["r_squared"], 1.0, places=9)
        self.assertAlmostEqual(fit["mae_seconds"], 0.0, places=9)
        self.assertEqual(fit["n_points"], 3)

    def test_wp_d3_network_aware_formulas(self):
        self.assertAlmostEqual(network_seconds(1_000_000_000, 1.0), 8.0)
        self.assertAlmostEqual(
            smj_network_seconds(100.0, 10.0, parallelism=4, bandwidth_gbps=1.0),
            0.00000023,
        )
        self.assertAlmostEqual(
            broadcast_network_seconds(100.0, parallelism=4, bandwidth_gbps=1.0),
            0.0000012,
        )
        self.assertAlmostEqual(torrent_broadcast_fanout_factor(4), 1.5)
        with self.assertRaises(ValueError):
            network_seconds(-1.0, 1.0)

    def test_urlopen_bypasses_http_proxy(self):
        try:
            from benchmark_engine import _urlopen_no_proxy
        except ModuleNotFoundError:
            self.skipTest("pyspark not installed in minimal CI environment")
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _OkHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            port = server.server_address[1]
            with patch.dict(os.environ, {"http_proxy": "http://127.0.0.1:9", "HTTP_PROXY": "http://127.0.0.1:9"}):
                with _urlopen_no_proxy(f"http://127.0.0.1:{port}/api/v1/applications", timeout=3) as resp:
                    payload = json.loads(resp.read().decode("utf-8"))
            self.assertEqual(payload, {"status": "ok"})
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    unittest.main()
