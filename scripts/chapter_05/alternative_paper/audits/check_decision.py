"""Exhaustively check lexicographic MILP and matched-budget policy feasibility."""
from itertools import combinations, product
from pathlib import Path
import sys
import numpy as np

ALT_DIR = Path(__file__).resolve().parents[1]
if str(ALT_DIR) not in sys.path:
    sys.path.insert(0, str(ALT_DIR))

from decision import churn, greedy, optimize


def check(weights, k, cap):
    baseline = greedy(weights, k, cap)
    budget = churn(baseline)
    lookahead = greedy(weights, k, cap, budget=budget, initial=baseline[0], lookahead=3)
    result, solved = optimize(weights, k, cap, budget, baseline[0], objective_tolerance=1e-8)
    assert result.status == 0 and result.secondary is not None and result.secondary.status == 0
    assert solved is not None
    subsets = list(combinations(range(weights.shape[1]), k))
    candidates = []
    for trajectory in product(subsets, repeat=weights.shape[0] - 1):
        schedule = np.zeros(weights.shape, dtype=bool)
        schedule[0] = baseline[0]
        for t, selected in enumerate(trajectory, 1):
            schedule[t, list(selected)] = True
        additions = np.logical_and(schedule[1:], ~schedule[:-1]).sum(axis=1)
        if np.all(additions <= cap) and additions.sum() <= budget:
            candidates.append((float((schedule * weights).sum()), churn(schedule)))
    best = max(item[0] for item in candidates)
    least_churn = min(ch for score, ch in candidates if abs(score - best) <= 1e-8)
    assert np.isclose((solved * weights).sum(), best)
    assert churn(solved) == least_churn
    for schedule in (baseline, lookahead, solved):
        assert np.array_equal(schedule[0], baseline[0])
        assert np.all(schedule.sum(axis=1) == k)
        assert np.all(np.logical_and(schedule[1:], ~schedule[:-1]).sum(axis=1) <= cap)
        assert churn(schedule) <= budget
    assert (solved * weights).sum() + 1e-8 >= (baseline * weights).sum()
    return len(candidates)


fixtures = [np.array([[9, 8, 2, 1], [1, 5, 9, 3], [1, 2, 3, 10]], dtype=float),
            np.array([[5, 4, 0, 0], [1, 1, 2, 2], [1, 1, 2, 2]], dtype=float),
            np.ones((3, 4))]
for weights in fixtures:
    n = check(weights, 2, 1)
    print(f'PASS lexicographic brute force and matched policy constraints, feasible={n}')
