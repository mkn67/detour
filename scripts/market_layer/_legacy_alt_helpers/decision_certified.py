"""Predicted-only daily hotspot selection with a matched switching budget."""
import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import coo_matrix, vstack


def _validate(weights, k, cap):
    weights = np.asarray(weights, dtype=float)
    if weights.ndim != 2 or not np.isfinite(weights).all() or (weights < 0).any():
        raise ValueError('weights must be a finite, nonnegative time-by-zone matrix')
    if not 1 <= k <= weights.shape[1] or not 0 <= cap <= k:
        raise ValueError('k or cap out of range')
    return weights


def greedy(weights, k, cap, budget=None, initial=None, lookahead=1):
    """Apply greedy swaps with fixed initial set, cap and optional total budget."""
    weights = _validate(weights, k, cap)
    if lookahead < 1 or (budget is not None and budget < 0):
        raise ValueError('invalid lookahead or budget')
    if initial is None:
        selected = set(np.argsort(-weights[0], kind='stable')[:k])
    else:
        initial = np.asarray(initial, dtype=bool)
        if initial.shape != (weights.shape[1],) or initial.sum() != k:
            raise ValueError('invalid initial set')
        selected = set(np.flatnonzero(initial))
    remaining = cap * max(0, len(weights) - 1) if budget is None else int(budget)
    schedule = np.zeros(weights.shape, dtype=bool)
    schedule[0, list(selected)] = True
    for t in range(1, len(weights)):
        score = weights[t:min(t + lookahead, len(weights))].mean(axis=0)
        incoming = sorted((z for z in range(weights.shape[1]) if z not in selected),
                          key=lambda z: (-score[z], z))
        outgoing = sorted(selected, key=lambda z: (score[z], -z))
        for add, remove in list(zip(incoming, outgoing))[:min(cap, remaining)]:
            if score[add] <= score[remove]:
                break
            selected.remove(remove)
            selected.add(add)
            remaining -= 1
        schedule[t, list(selected)] = True
    return schedule


def churn(schedule):
    schedule = np.asarray(schedule, dtype=bool)
    return int(np.logical_and(schedule[1:], ~schedule[:-1]).sum())


def optimize(weights, k, cap, budget, initial, time_limit=60, objective_tolerance=1e-7):
    """MILP matched to a specified initial selection and total additions budget.

    Returns the solver result and a feasible schedule only after independent checks.
    A nonoptimal incumbent is never labeled optimal.
    """
    weights = _validate(weights, k, cap)
    horizon, zones = weights.shape
    initial = np.asarray(initial, dtype=bool)
    if initial.shape != (zones,) or initial.sum() != k or budget < 0:
        raise ValueError('invalid initial set or budget')
    nx = horizon * zones
    nvar = nx + (horizon - 1) * zones
    row, col, data, lower, upper = [], [], [], [], []

    def constraint(entries, lo, hi):
        index = len(lower)
        for column, value in entries:
            row.append(index)
            col.append(column)
            data.append(value)
        lower.append(lo)
        upper.append(hi)

    for t in range(horizon):
        constraint([(t * zones + z, 1) for z in range(zones)], k, k)
    for t in range(1, horizon):
        for z in range(zones):
            x = t * zones + z
            previous = (t - 1) * zones + z
            add = nx + (t - 1) * zones + z
            constraint([(add, 1), (x, -1), (previous, 1)], 0, np.inf)
            constraint([(add, 1), (x, -1)], -np.inf, 0)
            constraint([(add, 1), (previous, 1)], -np.inf, 1)
        constraint([(nx + (t - 1) * zones + z, 1) for z in range(zones)], -np.inf, cap)
    constraint([(i, 1) for i in range(nx, nvar)], -np.inf, budget)
    matrix = coo_matrix((data, (row, col)), shape=(len(lower), nvar)).tocsc()
    lb = np.zeros(nvar)
    ub = np.ones(nvar)
    lb[:zones] = initial.astype(int)
    ub[:zones] = initial.astype(int)
    objective = np.concatenate((-weights.ravel(), np.zeros(nvar - nx)))
    result = milp(objective, integrality=np.ones(nvar), bounds=Bounds(lb, ub),
                  constraints=LinearConstraint(matrix, lower, upper),
                  options={'time_limit': time_limit, 'mip_rel_gap': 0.0})
    # Reject uncertified incumbents before executing the secondary solve.
    def certified(res):
        gap = getattr(res, 'mip_gap', None)
        bound = getattr(res, 'mip_dual_bound', None)
        value = getattr(res, 'fun', None)
        return (res.status == 0 and res.x is not None and gap is not None
                and bound is not None and value is not None
                and np.isfinite([gap, bound, value]).all()
                and gap <= 1e-8 and abs(value - bound) <= 1e-8)

    # The second solve is only meaningful after a proven primary optimum.
    # Preserve the primary score within a declared absolute tolerance.
    result.secondary = None
    if certified(result):
        if objective_tolerance < 0:
            raise ValueError('objective_tolerance must be nonnegative')
        best = -result.fun
        weighted_row = coo_matrix((weights.ravel(), (np.zeros(nx, dtype=int), np.arange(nx))),
                                  shape=(1, nvar)).tocsc()
        secondary_matrix = vstack([matrix, weighted_row], format='csc')
        secondary_objective = np.concatenate((np.zeros(nx), np.ones(nvar - nx)))
        secondary = milp(secondary_objective, integrality=np.ones(nvar), bounds=Bounds(lb, ub),
                         constraints=LinearConstraint(secondary_matrix, np.r_[lower, best-objective_tolerance],
                                                      np.r_[upper, np.inf]),
                         options={'time_limit': time_limit, 'mip_rel_gap': 0.0})
        result.secondary = secondary
        if certified(secondary):
            result.x = secondary.x
        else:
            result.x = None
    else:
        result.x = None
    schedule = None
    if result.x is not None:
        x = result.x[:nx].reshape(horizon, zones)
        if np.max(np.abs(x - np.rint(x))) > 1e-5:
            raise RuntimeError('Solver incumbent is fractional')
        schedule = np.rint(x).astype(bool)
        additions = np.logical_and(schedule[1:], ~schedule[:-1]).sum(axis=1)
        if (not np.array_equal(schedule[0], initial) or not np.all(schedule.sum(axis=1) == k)
                or np.any(additions > cap) or additions.sum() > budget):
            raise RuntimeError('Solver incumbent violates schedule constraints')
    return result, schedule
