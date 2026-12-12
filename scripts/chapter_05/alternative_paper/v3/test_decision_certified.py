import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import decision_certified


class TestCertifiedStages(unittest.TestCase):
    def test_uncertified_primary_does_not_run_tie_break(self):
        bad = SimpleNamespace(status=0, x=np.ones(6), fun=-1.0,
                              mip_dual_bound=-1.001, mip_gap=0.001)
        with patch('decision_certified.milp', return_value=bad) as solver:
            result, schedule = decision_certified.optimize(np.ones((2, 2)), 1, 1, 1, [True, False])
        self.assertEqual(solver.call_count, 1)
        self.assertIsNone(schedule)
        self.assertIsNone(result.secondary)

    def test_missing_bound_fails_closed(self):
        bad = SimpleNamespace(status=0, x=np.ones(6), fun=-1.0, mip_gap=0.0)
        with patch('decision_certified.milp', return_value=bad) as solver:
            _, schedule = decision_certified.optimize(np.ones((2, 2)), 1, 1, 1, [True, False])
        self.assertEqual(solver.call_count, 1)
        self.assertIsNone(schedule)
