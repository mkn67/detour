#!/usr/bin/env python3
"""Unit tests for WP-A2 Estimand 2 statistical helpers and protocol guards."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_wp_a2_estimand2 import (
    compute_pooled_rho,
    exact_sign_flip_p,
    holm_adjust,
    load_frozen_protocol,
    make_contiguous_blocks,
)


class TestWpA2Estimand2(unittest.TestCase):
    def test_frozen_protocol_hash_matches(self):
        spec = load_frozen_protocol(verify_hash=True)
        self.assertEqual(spec["protocol_id"], "V5-WP-A2-A3-FROZEN-20261210")
        self.assertEqual(spec["wp_a2_estimand2"]["primary_holm_family_size"], 2)
        self.assertTrue(spec["non_blind_disclosure"]["threshold_set_after_3b"])

    def test_d2_block_rule_92_days(self):
        blocks = make_contiguous_blocks(92, d2_mode=True)
        self.assertEqual(len(blocks), 13)
        self.assertEqual([e - s for s, e in blocks], [7] * 12 + [8])
        self.assertEqual(blocks[0][0], 0)
        self.assertEqual(blocks[-1][1], 92)

    def test_dataset2_remainder_day_rule(self):
        b_merge = make_contiguous_blocks(30, d2_mode=False)
        self.assertEqual([e - s for s, e in b_merge], [7, 7, 7, 9])
        b_sep = make_contiguous_blocks(33, d2_mode=False)
        self.assertEqual([e - s for s, e in b_sep], [7, 7, 7, 7, 5])

    def test_rho_denominator_guard(self):
        self.assertAlmostEqual(compute_pooled_rho(0.05, 0.50, min_gap_pp=0.01), 0.10)
        self.assertIsNone(compute_pooled_rho(0.005, 0.009, min_gap_pp=0.01))
        self.assertIsNone(compute_pooled_rho(0.0, 0.0, min_gap_pp=0.01))

    def test_holm_family_size_2(self):
        adj1 = holm_adjust([0.001, 0.03])
        self.assertAlmostEqual(adj1[0], 0.002)
        self.assertAlmostEqual(adj1[1], 0.03)
        adj2 = holm_adjust([0.04, 0.04])
        self.assertAlmostEqual(adj2[0], 0.08)
        self.assertAlmostEqual(adj2[1], 0.08)

    def test_exact_sign_flip_all_positive_13_blocks(self):
        eff = np.ones(13)
        w = np.ones(13)
        self.assertAlmostEqual(exact_sign_flip_p(eff, w), 2.0 / 8192.0)


if __name__ == "__main__":
    unittest.main()
