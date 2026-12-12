import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from scenario_milp import ScenarioSolveError, solve, _is_proven_optimal, _solver_record
from tiny_scenario_reference import analyze,tail


class TestMILP(unittest.TestCase):
    def test_certificate_requires_bound_incumbent_and_both_gaps(self):
        good = SimpleNamespace(status=0, x=np.array([1.0]), fun=-0.1,
                               mip_dual_bound=-0.100000001, mip_gap=1e-8)
        self.assertTrue(_is_proven_optimal(good, 1e-8))
        for change in ({"status": 1}, {"mip_dual_bound": None},
                       {"fun": None}, {"mip_gap": 1e-5},
                       {"mip_dual_bound": -0.10001}):
            candidate = SimpleNamespace(**{**vars(good), **change})
            self.assertFalse(_is_proven_optimal(candidate, 1e-8))
        self.assertAlmostEqual(_solver_record(good)["absolute_gap"], 1e-9)

    def test_against_exhaustive_fixed_seeds_and_weighted_probabilities(self):
        rng = np.random.default_rng(173)
        probabilities = np.array([0.2, 0.3, 0.5])
        initial = np.array([True, False, False])
        for _ in range(4):
            scenarios = rng.integers(1, 12, size=(3, 3, 3)).astype(float)
            for alpha in (0.4, 1):
                for lam in (0, 0.65, 1):
                    reference = analyze(
                        scenarios, probabilities, 1, [0], 1, 1, alpha, lam
                    )
                    for objective in ("coverage", "regret"):
                        result = solve(
                            scenarios,
                            probabilities,
                            1,
                            initial,
                            1,
                            1,
                            alpha,
                            lam,
                            objective,
                        )
                        coverage = (
                            scenarios * result["schedule"][None, :, :]
                        ).sum(axis=(1, 2)) / scenarios.sum(axis=(1, 2))
                        if objective == "coverage":
                            actual = (1 - lam) * (coverage @ probabilities) + (
                                lam * tail(coverage, probabilities, alpha)
                            )
                            expected = reference["coverage_objective"].max()
                        else:
                            regret = reference["oracle"] - coverage
                            actual = (1 - lam) * (regret @ probabilities) + (
                                lam * tail(regret, probabilities, alpha, upper=True)
                            )
                            expected = reference["regret_objective"].min()
                        self.assertAlmostEqual(actual, expected, places=7)
                        self.assertEqual(result["main_milp_calls"], 3)
                        self.assertEqual(
                            [stage["status"] for stage in result["main_solver_stages"]],
                            [0, 0, 0],
                        )

    def test_small_positive_alpha_against_exhaustive_reference(self):
        rng = np.random.default_rng(842)
        scenarios = rng.integers(1, 20, size=(3, 3, 3)).astype(float)
        probabilities = np.array([0.2, 0.3, 0.5])
        initial = np.array([True, False, False])

        for alpha in (1e-4, 1e-6):
            reference = analyze(scenarios, probabilities, 1, [0], 1, 1, alpha, 1.0)
            for objective in ("coverage", "regret"):
                with self.subTest(alpha=alpha, objective=objective):
                    result = solve(
                        scenarios,
                        probabilities,
                        1,
                        initial,
                        1,
                        1,
                        alpha,
                        1.0,
                        objective,
                    )
                    coverage = (
                        scenarios * result["schedule"][None, :, :]
                    ).sum(axis=(1, 2)) / scenarios.sum(axis=(1, 2))
                    if objective == "coverage":
                        actual = tail(coverage, probabilities, alpha)
                        expected = reference["coverage_objective"].max()
                    else:
                        regret = reference["oracle"] - coverage
                        actual = tail(regret, probabilities, alpha, upper=True)
                        expected = reference["regret_objective"].min()
                    self.assertAlmostEqual(actual, expected, places=7)
                    self.assertEqual(result["status"], 0)
                    self.assertEqual(result["mip_gap"], 0.0)

    def test_stability_and_zone_rank_tie_breaks(self):
        scenarios = np.ones((1, 2, 3))
        initial = np.array([True, False, False])
        stay = solve(scenarios, [1.0], 1, initial, 1, 1, 0.5, 0.0)
        np.testing.assert_array_equal(stay["schedule"], [[1, 0, 0], [1, 0, 0]])
        self.assertEqual(stay["tie_break"]["minimum_additions"], 0)

        tied_switches = np.array([[[1, 0, 0], [0, 10, 10]]], dtype=float)
        ranked = solve(tied_switches, [1.0], 1, initial, 1, 1, 0.5, 0.0)
        np.testing.assert_array_equal(
            ranked["schedule"], [[1, 0, 0], [0, 1, 0]]
        )
        self.assertEqual(ranked["tie_break"]["minimum_additions"], 1)

    def test_fail_closed_for_undefined_or_missing_inputs(self):
        valid = np.ones((2, 2, 2))
        invalid_cases = [
            (np.zeros_like(valid), [0.5, 0.5]),
            (np.full_like(valid, np.nan), [0.5, 0.5]),
            (valid, [0.1, 0.1]),
            (valid, [1.0, 0.0]),
        ]
        for scenarios, probabilities in invalid_cases:
            with self.subTest(probabilities=probabilities):
                with self.assertRaises(ValueError):
                    solve(
                        scenarios,
                        probabilities,
                        1,
                        [True, False],
                        1,
                        1,
                        0.2,
                        0.5,
                    )
        for kwargs in (
            {"k": 1.5},
            {"cap": 1.5},
            {"budget": -1},
            {"alpha": 0},
            {"lam": 1.1},
        ):
            arguments = {
                "k": 1,
                "initial": [True, False],
                "cap": 1,
                "budget": 1,
                "alpha": 0.2,
                "lam": 0.5,
            }
            arguments.update(kwargs)
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(ValueError):
                    solve(valid, [0.5, 0.5], **arguments)

    def test_main_solver_timeout_and_gap_fail_closed_with_diagnostics(self):
        timeout = SimpleNamespace(
            status=1, x=None, mip_gap=0.5, message="time limit"
        )
        with patch("scenario_milp.milp", return_value=timeout):
            with self.assertRaises(ScenarioSolveError) as caught:
                solve(
                    np.ones((2, 2, 2)),
                    [0.5, 0.5],
                    1,
                    [True, False],
                    1,
                    1,
                    0.5,
                    0.5,
                )
        self.assertEqual(caught.exception.diagnostics["main_solver_calls"], 1)
        self.assertEqual(caught.exception.diagnostics["failure"]["mip_gap"], 0.5)

        nonzero_gap = SimpleNamespace(
            status=0, x=np.zeros(8), mip_gap=0.1, message="gap not closed"
        )
        with patch("scenario_milp.milp", return_value=nonzero_gap):
            with self.assertRaisesRegex(ScenarioSolveError, "not proven optimal"):
                solve(
                    np.ones((2, 2, 2)),
                    [0.5, 0.5],
                    1,
                    [True, False],
                    1,
                    1,
                    0.5,
                    0.5,
                )

    def test_solver_exception_is_returned_as_auditable_failure(self):
        with patch("scenario_milp.milp", side_effect=ValueError("infeasible model")):
            with self.assertRaisesRegex(ScenarioSolveError, "raised an error") as caught:
                solve(
                    np.ones((2, 2, 2)),
                    [0.5, 0.5],
                    1,
                    [True, False],
                    1,
                    1,
                    0.5,
                    0.5,
                )
        failure = caught.exception.diagnostics["failure"]
        self.assertEqual(failure["status"], "ERROR")
        self.assertIsNone(failure["mip_gap"])
        self.assertEqual(failure["message"], "infeasible model")

    def test_infeasible_solver_status_fails_closed(self):
        infeasible = SimpleNamespace(
            status=2, x=None, mip_gap=None, message="infeasible"
        )
        with patch("scenario_milp.milp", return_value=infeasible):
            with self.assertRaisesRegex(ScenarioSolveError, "not proven optimal") as caught:
                solve(
                    np.ones((2, 2, 2)),
                    [0.5, 0.5],
                    1,
                    [True, False],
                    1,
                    1,
                    0.5,
                    0.5,
                )
        self.assertEqual(caught.exception.diagnostics["failure"]["status"], 2)
        self.assertIsNone(caught.exception.diagnostics["failure"]["mip_gap"])


if __name__=='__main__':unittest.main()
