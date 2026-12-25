"""Finite-scenario mean/CVaR MILP for small, independently validated scenarios."""
import numbers
import sys
import time
from pathlib import Path

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import coo_matrix, lil_matrix, vstack

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from decision_certified import optimize


class ScenarioSolveError(RuntimeError):
    """Solver failure with diagnostics retained for an audit log."""

    def __init__(self, message, diagnostics):
        super().__init__(message)
        self.diagnostics = diagnostics


def _integer(value, name, minimum):
    if isinstance(value, (bool, np.bool_)) or not isinstance(value, numbers.Integral):
        raise ValueError(f"{name} must be an integer")
    value = int(value)
    if value < minimum:
        raise ValueError(f"{name} must be >= {minimum}")
    return value


def _finite_float(value, name):
    try:
        value = float(value)
    except (TypeError, ValueError) as error:
        raise ValueError(f"{name} must be a finite number") from error
    if not np.isfinite(value):
        raise ValueError(f"{name} must be a finite number")
    return value


def _probability_tail(values, probabilities, alpha, upper=False):
    values = np.asarray(values, dtype=float)
    probabilities = np.asarray(probabilities, dtype=float)
    order = np.argsort(values, kind="stable")
    if upper:
        order = order[::-1]
    mass_left = alpha
    weighted_sum = 0.0
    for index in order:
        mass = min(mass_left, probabilities[index])
        weighted_sum += mass * values[index]
        mass_left -= mass
        if mass_left <= 1e-14:
            break
    if mass_left > 1e-10:
        raise ValueError("scenario probability mass does not cover alpha")
    return float(weighted_sum / alpha)


def _solver_record(result):
    fun = getattr(result, "fun", None)
    fun = float(fun) if fun is not None and np.isfinite(fun) else None
    gap = getattr(result, "mip_gap", None)
    if gap is not None and not np.isfinite(gap):
        gap = None
    dual_bound = getattr(result, "mip_dual_bound", None)
    if dual_bound is not None and not np.isfinite(dual_bound):
        dual_bound = None
    return {
        "status": int(result.status),
        "message": str(getattr(result, "message", "")),
        "mip_gap": None if gap is None else float(gap),
        "mip_dual_bound": None if dual_bound is None else float(dual_bound),
        "incumbent_objective": fun,
        "absolute_gap": (None if fun is None or dual_bound is None else float(abs(fun - dual_bound))),
        "mip_node_count": (
            None
            if getattr(result, "mip_node_count", None) is None
            else int(result.mip_node_count)
        ),
    }


def _is_proven_optimal(result, gap_tolerance):
    gap = getattr(result, "mip_gap", None)
    fun = getattr(result, "fun", None)
    bound = getattr(result, "mip_dual_bound", None)
    return (
        result.status == 0
        and result.x is not None
        and gap is not None
        and np.isfinite(gap)
        and gap <= gap_tolerance
        and fun is not None and np.isfinite(fun)
        and bound is not None and np.isfinite(bound)
        and abs(fun - bound) <= gap_tolerance
    )


def _append_constraint(matrix, lower, upper, entries, row_lower, row_upper):
    row = lil_matrix((1, matrix.shape[1]), dtype=float)
    for column, value in entries:
        row[0, column] = value
    return (
        vstack([matrix, row.tocsc()], format="csc"),
        np.append(lower, row_lower),
        np.append(upper, row_upper),
    )


def solve(
    scenarios,
    prob,
    k,
    initial,
    cap,
    budget,
    alpha,
    lam,
    objective="coverage",
    time_limit=60,
    objective_tolerance=1e-8,
    mip_gap_tolerance=1e-8,
):
    """Optimize one day-ahead schedule shared by all finite scenarios.

    ``alpha`` is tail probability. Zero-total scenarios are rejected because
    their normalized coverage is undefined. After the primary objective, ties
    are broken by fewer additions and then lower aggregate zone rank.
    """
    scenario_array = np.asarray(scenarios, dtype=float)
    probabilities = np.asarray(prob, dtype=float)
    if (
        scenario_array.ndim != 3
        or min(scenario_array.shape) < 1
        or not np.isfinite(scenario_array).all()
        or (scenario_array < 0).any()
    ):
        raise ValueError("scenarios must be a nonempty finite nonnegative S-by-T-by-Z array")

    scenario_count, horizon, zones = scenario_array.shape
    k = _integer(k, "k", 1)
    cap = _integer(cap, "cap", 0)
    budget = _integer(budget, "budget", 0)
    if k > zones or cap > k:
        raise ValueError("k or cap out of range")

    initial_raw = np.asarray(initial)
    if initial_raw.shape != (zones,):
        raise ValueError("initial must be a binary vector with one entry per zone")
    if initial_raw.dtype != np.bool_:
        if (
            not np.issubdtype(initial_raw.dtype, np.number)
            or not np.isfinite(initial_raw).all()
            or not np.isin(initial_raw, (0, 1)).all()
        ):
            raise ValueError("initial must contain only booleans or 0/1")
    initial = initial_raw.astype(bool)
    if int(initial.sum()) != k:
        raise ValueError("initial must contain exactly k selected zones")

    if (
        probabilities.shape != (scenario_count,)
        or not np.isfinite(probabilities).all()
        or (probabilities <= 0).any()
        or not np.isclose(probabilities.sum(), 1.0, rtol=1e-10, atol=1e-12)
    ):
        raise ValueError("probabilities must be positive, finite, and sum to one")
    alpha = _finite_float(alpha, "alpha")
    lam = _finite_float(lam, "lambda")
    time_limit = _finite_float(time_limit, "time_limit")
    objective_tolerance = _finite_float(
        objective_tolerance, "objective_tolerance"
    )
    mip_gap_tolerance = _finite_float(mip_gap_tolerance, "mip_gap_tolerance")
    if not 0 < alpha <= 1:
        raise ValueError("alpha must be a finite tail probability in (0, 1]")
    if not 0 <= lam <= 1:
        raise ValueError("lambda must be finite and in [0, 1]")
    if objective not in ("coverage", "regret"):
        raise ValueError("objective must be 'coverage' or 'regret'")
    if time_limit <= 0:
        raise ValueError("time_limit must be finite and positive")
    if objective_tolerance < 0 or mip_gap_tolerance < 0:
        raise ValueError("objective and gap tolerances must be finite and nonnegative")

    totals = scenario_array.sum(axis=(1, 2))
    if (totals <= 0).any():
        raise ValueError("zero-total scenario makes normalized coverage undefined")
    coefficients = (scenario_array / totals[:, None, None]).reshape(
        scenario_count, horizon * zones
    )

    diagnostics = {
        "objective": objective,
        "scenario_count": scenario_count,
        "horizon": horizon,
        "zones": zones,
        "alpha_tail_probability": float(alpha),
        "lambda_risk_weight": float(lam),
        "time_limit_per_milp_seconds": float(time_limit),
        "objective_tolerance": float(objective_tolerance),
        "mip_gap_tolerance": float(mip_gap_tolerance),
        "absolute_gap_tolerance": float(mip_gap_tolerance),
        "main_solver_options": {"time_limit": float(time_limit), "mip_rel_gap": 0.0, "mip_abs_gap": 1e-10, "primary_objective_scale": 1000.0},
        "oracle_scenario_calls": 0,
        "oracle_milp_calls": 0,
        "oracle_seconds": 0.0,
        "oracle_solver_stages": [],
        "main_seconds": 0.0,
        "main_solver_calls": 0,
        "main_solver_stages": [],
    }

    oracle = None
    if objective == "regret":
        oracle = []
        oracle_start = time.perf_counter()
        for scenario_index, coefficient in enumerate(coefficients):
            try:
                oracle_result, oracle_schedule = optimize(
                    coefficient.reshape(horizon, zones),
                    k,
                    cap,
                    budget,
                    initial,
                    time_limit=time_limit,
                    objective_tolerance=objective_tolerance,
                )
            except (RuntimeError, ValueError) as error:
                diagnostics["oracle_seconds"] = time.perf_counter() - oracle_start
                diagnostics["failure"] = {
                    "stage": "oracle",
                    "scenario_index": scenario_index,
                    "status": "ERROR",
                    "mip_gap": None,
                    "message": str(error),
                }
                raise ScenarioSolveError(
                    f"scenario oracle failed at index {scenario_index}", diagnostics
                ) from error

            primary = _solver_record(oracle_result)
            secondary_result = getattr(oracle_result, "secondary", None)
            secondary = (
                None if secondary_result is None else _solver_record(secondary_result)
            )
            calls = 1 + int(secondary_result is not None)
            diagnostics["oracle_scenario_calls"] += 1
            diagnostics["oracle_milp_calls"] += calls
            diagnostics["oracle_solver_stages"].append(
                {
                    "scenario_index": scenario_index,
                    "primary": primary,
                    "secondary": secondary,
                    "milp_calls": calls,
                }
            )
            if (
                not _is_proven_optimal(oracle_result, mip_gap_tolerance)
                or secondary_result is None
                or not _is_proven_optimal(secondary_result, mip_gap_tolerance)
                or oracle_schedule is None
            ):
                diagnostics["oracle_seconds"] = time.perf_counter() - oracle_start
                diagnostics["failure"] = {
                    "stage": "oracle",
                    "scenario_index": scenario_index,
                    "primary": primary,
                    "secondary": secondary,
                }
                raise ScenarioSolveError(
                    f"scenario oracle not proven optimal at index {scenario_index}",
                    diagnostics,
                )
            primary_oracle_objective = getattr(oracle_result, "fun", None)
            if primary_oracle_objective is None or not np.isfinite(
                primary_oracle_objective
            ):
                diagnostics["oracle_seconds"] = time.perf_counter() - oracle_start
                diagnostics["failure"] = {
                    "stage": "oracle",
                    "scenario_index": scenario_index,
                    "status": int(oracle_result.status),
                    "mip_gap": primary["mip_gap"],
                    "message": "optimal objective value unavailable",
                }
                raise ScenarioSolveError(
                    f"scenario oracle objective unavailable at index {scenario_index}",
                    diagnostics,
                )
            oracle_value = -float(primary_oracle_objective)
            schedule_value = float(
                np.dot(coefficient, oracle_schedule.ravel())
            )
            if abs(oracle_value - schedule_value) > objective_tolerance + 1e-8:
                diagnostics["oracle_seconds"] = time.perf_counter() - oracle_start
                diagnostics["failure"] = {
                    "stage": "oracle",
                    "scenario_index": scenario_index,
                    "status": int(oracle_result.status),
                    "mip_gap": primary["mip_gap"],
                    "objective_value": oracle_value,
                    "schedule_value": schedule_value,
                    "message": "oracle tie-break schedule exceeds objective tolerance",
                }
                raise ScenarioSolveError(
                    f"scenario oracle schedule outside objective tolerance at index {scenario_index}",
                    diagnostics,
                )
            diagnostics["oracle_solver_stages"][-1][
                "objective_value"
            ] = oracle_value
            diagnostics["oracle_solver_stages"][-1][
                "schedule_value"
            ] = schedule_value
            oracle.append(oracle_value)
        diagnostics["oracle_seconds"] = time.perf_counter() - oracle_start
        oracle = np.asarray(oracle)

    nx = horizon * zones
    n_add = (horizon - 1) * zones
    eta = nx + n_add
    slack_start = eta + 1
    nvar = slack_start + scenario_count
    matrix = lil_matrix(
        (horizon + 3 * n_add + (horizon - 1) + 1 + scenario_count, nvar)
    )
    lower_rows, upper_rows = [], []
    row_index = 0

    def constraint(entries, row_lower, row_upper):
        nonlocal row_index
        for column, value in entries:
            matrix[row_index, column] = value
        lower_rows.append(row_lower)
        upper_rows.append(row_upper)
        row_index += 1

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
        constraint(
            [(nx + (t - 1) * zones + z, 1) for z in range(zones)],
            -np.inf,
            cap,
        )
    constraint([(i, 1) for i in range(nx, nx + n_add)], -np.inf, budget)
    for scenario_index in range(scenario_count):
        slack = slack_start + scenario_index
        if objective == "coverage":
            # slack >= eta - coverage_s(x)
            constraint(
                [(j, coefficients[scenario_index, j]) for j in range(nx)]
                + [(eta, -1), (slack, 1)],
                0,
                np.inf,
            )
        else:
            # slack >= oracle_s - coverage_s(x) - eta
            constraint(
                [(j, coefficients[scenario_index, j]) for j in range(nx)]
                + [(eta, 1), (slack, 1)],
                float(oracle[scenario_index]),
                np.inf,
            )

    if row_index != matrix.shape[0]:
        raise RuntimeError("internal constraint matrix row count mismatch")
    base_matrix = matrix.tocsc()
    base_lower = np.asarray(lower_rows, dtype=float)
    base_upper = np.asarray(upper_rows, dtype=float)
    lower_bounds = np.zeros(nvar)
    upper_bounds = np.ones(nvar)
    upper_bounds[slack_start:] = np.inf
    lower_bounds[:zones] = initial.astype(int)
    upper_bounds[:zones] = initial.astype(int)
    integrality = np.zeros(nvar)
    integrality[: nx + n_add] = 1

    primary_objective = np.zeros(nvar)
    primary_objective[:nx] = -(1 - lam) * (probabilities @ coefficients)
    if objective == "coverage":
        primary_objective[eta] = -lam
        primary_objective[slack_start:] = lam * probabilities / alpha
    else:
        primary_objective[eta] = lam
        primary_objective[slack_start:] = lam * probabilities / alpha

    main_start = time.perf_counter()

    def run_stage(name, stage_objective, stage_matrix, stage_lower, stage_upper):
        scale = 1000.0 if name == "primary" else 1.0
        try:
            result = milp(
                stage_objective * scale,
                integrality=integrality,
                bounds=Bounds(lower_bounds, upper_bounds),
                constraints=LinearConstraint(stage_matrix, stage_lower, stage_upper),
                options={"time_limit": float(time_limit), "mip_rel_gap": 0.0, "mip_abs_gap": 1e-10},
            )
        except (RuntimeError, ValueError) as error:
            diagnostics["main_seconds"] = time.perf_counter() - main_start
            diagnostics["main_solver_calls"] += 1
            failure = {
                "name": name,
                "status": "ERROR",
                "mip_gap": None,
                "message": str(error),
            }
            diagnostics["main_solver_stages"].append(failure)
            diagnostics["failure"] = {"stage": name, **failure}
            raise ScenarioSolveError(
                f"main solver raised an error at stage {name}", diagnostics
            ) from error
        # Positive scaling preserves the argmin; certificates are reported in
        # original objective units, while relative gap is scale invariant.
        for field in ("fun", "mip_dual_bound"):
            value = getattr(result, field, None)
            if value is not None:
                setattr(result, field, float(value) / scale)
        diagnostics["main_solver_calls"] += 1
        record = {"name": name, **_solver_record(result)}
        record["objective_scale"] = scale
        diagnostics["main_solver_stages"].append(record)
        if not _is_proven_optimal(result, mip_gap_tolerance):
            diagnostics["main_seconds"] = time.perf_counter() - main_start
            diagnostics["failure"] = {"stage": name, **record}
            raise ScenarioSolveError(
                f"main solver not proven optimal at stage {name}", diagnostics
            )
        return result

    primary_result = run_stage(
        "primary", primary_objective, base_matrix, base_lower, base_upper
    )
    best_primary = float(primary_objective @ primary_result.x)
    matrix_with_primary, lower_with_primary, upper_with_primary = _append_constraint(
        base_matrix,
        base_lower,
        base_upper,
        list(enumerate(primary_objective)),
        -np.inf,
        best_primary + objective_tolerance,
    )

    churn_objective = np.zeros(nvar)
    churn_objective[nx : nx + n_add] = 1
    churn_result = run_stage(
        "minimize_additions",
        churn_objective,
        matrix_with_primary,
        lower_with_primary,
        upper_with_primary,
    )
    minimum_additions = int(round(churn_objective @ churn_result.x))
    matrix_with_churn, lower_with_churn, upper_with_churn = _append_constraint(
        matrix_with_primary,
        lower_with_primary,
        upper_with_primary,
        list(enumerate(churn_objective)),
        minimum_additions,
        minimum_additions,
    )

    rank_objective = np.zeros(nvar)
    rank_objective[:nx] = np.tile(np.arange(1, zones + 1, dtype=float), horizon)
    rank_result = run_stage(
        "minimize_zone_rank_sum",
        rank_objective,
        matrix_with_churn,
        lower_with_churn,
        upper_with_churn,
    )
    diagnostics["main_seconds"] = time.perf_counter() - main_start

    raw_schedule = rank_result.x[:nx].reshape(horizon, zones)
    if not np.isfinite(raw_schedule).all() or np.max(
        np.abs(raw_schedule - np.rint(raw_schedule))
    ) > 1e-5:
        diagnostics["failure"] = {
            "stage": "schedule_validation",
            "message": "solver returned a fractional schedule",
        }
        raise ScenarioSolveError("solver returned a fractional schedule", diagnostics)
    schedule = np.rint(raw_schedule).astype(bool)
    additions = np.logical_and(schedule[1:], ~schedule[:-1]).sum(axis=1)
    if (
        not np.array_equal(schedule[0], initial)
        or not np.all(schedule.sum(axis=1) == k)
        or np.any(additions > cap)
        or additions.sum() > budget
        or int(additions.sum()) != minimum_additions
    ):
        diagnostics["failure"] = {
            "stage": "schedule_validation",
            "message": "solver schedule violates the feasible set or tie-break",
        }
        raise ScenarioSolveError(
            "solver schedule violates the feasible set or tie-break", diagnostics
        )

    coverage = (scenario_array * schedule[None, :, :]).sum(axis=(1, 2)) / totals
    mean_coverage = float(probabilities @ coverage)
    lower_tail_coverage = _probability_tail(coverage, probabilities, alpha)
    expected_regret = None
    upper_tail_regret = None
    regret_objective_value = None
    if objective == "regret":
        regret = oracle - coverage
        expected_regret = float(probabilities @ regret)
        upper_tail_regret = _probability_tail(
            regret, probabilities, alpha, upper=True
        )
        regret_objective_value = float(
            (1 - lam) * expected_regret + lam * upper_tail_regret
        )

    # Convert the research objective to the minimized solver representation.
    # Expected regret omits its schedule-independent oracle constant in MILP.
    research_value = ((1 - lam) * mean_coverage + lam * lower_tail_coverage
                      if objective == "coverage" else regret_objective_value)
    omitted_constant = 0.0 if objective == "coverage" else float((1 - lam) * (probabilities @ oracle))
    recomputed_solver_value = (-research_value if objective == "coverage"
                               else research_value - omitted_constant)
    diagnostics["objective_recomputation"] = {
        "research_objective": float(research_value),
        "omitted_oracle_constant": omitted_constant,
        "solver_value_from_schedule": float(recomputed_solver_value),
        "primary_incumbent": float(primary_result.fun),
        "primary_dual_bound": float(primary_result.mip_dual_bound),
    }
    if recomputed_solver_value > float(primary_result.fun) + objective_tolerance + 1e-8:
        diagnostics["failure"] = {"stage": "objective_recomputation", "message": "tie-break schedule violates primary objective tolerance"}
        raise ScenarioSolveError("recomputed objective exceeds tie-break tolerance", diagnostics)

    return {
        "schedule": schedule,
        "status": int(primary_result.status),
        "mip_gap": diagnostics["main_solver_stages"][0]["mip_gap"],
        "oracle_status": diagnostics["oracle_solver_stages"],
        "oracle_count": diagnostics["oracle_scenario_calls"],
        "oracle_milp_calls": diagnostics["oracle_milp_calls"],
        "oracle_seconds": diagnostics["oracle_seconds"],
        "main_seconds": diagnostics["main_seconds"],
        "main_milp_calls": diagnostics["main_solver_calls"],
        "main_solver_stages": diagnostics["main_solver_stages"],
        "primary_objective_value": (
            (1 - lam) * mean_coverage + lam * lower_tail_coverage
            if objective == "coverage"
            else None
        ),
        "mean_coverage": mean_coverage,
        "lower_tail_coverage": lower_tail_coverage,
        "expected_regret": expected_regret,
        "upper_tail_regret": upper_tail_regret,
        "regret_objective_value": regret_objective_value,
        "scenario_coverage": coverage,
        "oracle": oracle,
        "tie_break": {
            "minimum_additions": minimum_additions,
            "zone_rank_sum": int(rank_objective @ rank_result.x),
            "objective_tolerance": float(objective_tolerance),
            "remaining_exact_ties": (
                "solver-selected; not a canonical schedule across solver versions"
            ),
        },
        "diagnostics": diagnostics,
    }
