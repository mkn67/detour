import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from analyze_d2_diagnostics import _block_indices, _exact_sign_flip_p, _holm_adjust


class D2DiagnosticHelperTests(unittest.TestCase):
    def test_exact_sign_flip_enumerates_all_assignments(self):
        equal_positive = np.ones(13, dtype=np.float64)
        unit_weights = np.ones(13, dtype=np.float64)
        self.assertAlmostEqual(
            _exact_sign_flip_p(equal_positive, unit_weights),
            2 / 8192,
        )
        self.assertEqual(_exact_sign_flip_p(np.zeros(13), unit_weights), 1.0)

    def test_holm_adjustment_preserves_original_order_and_monotonicity(self):
        self.assertEqual(_holm_adjust([0.01, 0.04, 0.03]), [0.03, 0.06, 0.06])

    def test_circular_moving_blocks_are_contiguous_and_bounded(self):
        indices = _block_indices(
            n=13,
            length=3,
            replicates=100,
            rng=np.random.default_rng(42),
        )
        self.assertEqual(indices.shape, (100, 13))
        self.assertTrue(np.all((indices >= 0) & (indices < 13)))
        for sample in indices:
            for position in range(len(sample) - 1):
                if (position + 1) % 3:
                    self.assertEqual(
                        (int(sample[position + 1]) - int(sample[position])) % 13,
                        1,
                    )


if __name__ == "__main__":
    unittest.main()
