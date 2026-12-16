#!/usr/bin/env python3
"""Unit tests for WP-R1 non-parametric formal inference helper and summary generator."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np

ANALYSIS_DIR = Path(__file__).resolve().parents[1] / "analysis"
if str(ANALYSIS_DIR) not in sys.path:
    sys.path.insert(0, str(ANALYSIS_DIR))

from compute_formal_inference_tables import (  # noqa: E402
    DEFAULT_REPL_RUNS,
    DEFAULT_S3_RUNS,
    DEFAULT_SUPP_RUNS,
    analyze_replication_32,
    analyze_s3_10block,
    analyze_supplement_96,
    cliff_magnitude,
    cliffs_delta,
    exact_sign_flip_p,
    holm_adjust,
)


class FormalInferenceTests(unittest.TestCase):
    def test_holm_adjust_monotonic_and_bounded(self):
        adj = holm_adjust([0.0078125, 0.0234375, 0.0546875, 0.0078125, 0.0078125, 0.0078125])
        self.assertEqual(len(adj), 6)
        self.assertTrue(np.all((adj >= 0.0) & (adj <= 1.0)))
        self.assertAlmostEqual(float(adj[0]), 0.046875, places=6)
        self.assertAlmostEqual(float(adj[1]), 0.046875, places=6)
        self.assertAlmostEqual(float(adj[2]), 0.0546875, places=6)

    def test_cliffs_delta_and_magnitude_labels(self):
        self.assertAlmostEqual(cliffs_delta([10, 11, 12], [1, 2, 3]), 1.0)
        self.assertAlmostEqual(cliffs_delta([1, 2, 3], [10, 11, 12]), -1.0)
        self.assertAlmostEqual(cliffs_delta([1, 2, 3], [1, 2, 3]), 0.0)
        self.assertEqual(cliff_magnitude(0.05), "negligible")
        self.assertEqual(cliff_magnitude(-0.20), "small")
        self.assertEqual(cliff_magnitude(0.40), "medium")
        self.assertEqual(cliff_magnitude(-0.8125), "large")

    def test_exact_sign_flip_bounds(self):
        p_all_pos = exact_sign_flip_p([1.0] * 8)
        self.assertAlmostEqual(p_all_pos, 2.0 / (2**8), places=9)

    def test_frozen_csv_outputs_if_present(self):
        if DEFAULT_S3_RUNS.exists():
            s3 = analyze_s3_10block(DEFAULT_S3_RUNS)
            self.assertEqual(len(s3), 3)
            self.assertTrue((s3["wilcoxon_ratio_holm_p"] >= s3["wilcoxon_ratio_p_raw"]).all())
            bhj = s3[s3["numerator"] == "Spark_AutoJoin_Reference"].iloc[0]
            self.assertAlmostEqual(float(bhj["cliffs_delta"]), -1.0)
        if DEFAULT_SUPP_RUNS.exists():
            supp = analyze_supplement_96(DEFAULT_SUPP_RUNS)
            self.assertEqual(len(supp), 12)
            self.assertEqual(int(supp["primary_family"].sum()), 6)
            cb_10m = supp[
                (supp["workload_id"] == "skew_split_strong_10m_pilot")
                & (supp["numerator"] == "C_AQE_COALESCE_SKEW")
            ].iloc[0]
            self.assertAlmostEqual(float(cb_10m["wilcoxon_ratio_p_raw"]), 0.0234375, places=6)
            self.assertAlmostEqual(float(cb_10m["wilcoxon_ratio_holm_p"]), 0.046875, places=6)
            self.assertAlmostEqual(float(cb_10m["cliffs_delta"]), -0.8125, places=6)
        if DEFAULT_REPL_RUNS.exists():
            repl = analyze_replication_32(DEFAULT_REPL_RUNS)
            self.assertEqual(len(repl), 3)
            self.assertTrue((repl["wilcoxon_ratio_holm_p"] >= repl["wilcoxon_ratio_p_raw"]).all())


if __name__ == "__main__":
    unittest.main()
