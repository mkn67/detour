#!/usr/bin/env python3
"""Shrinkage Joint Downside Swap-Error MILP (WP-A3).

Implements the exact locked formulation from PROTOCOL_WP_A2_A3_FROZEN.md:
  a_{z,t} - r_{z,t} == x_{z,t} - x_{z,t-1}
  a_{z,t} + r_{z,t} == 2*a_{z,t} - x_{z,t} + x_{z,t-1}
  u_{s,t} >= -sum_z e^{(s)}_{z,t} * (x_{z,t} - x_{z,t-1}), u_{s,t} >= 0
  P_t(x; beta) = (1 - beta) * (1/M) * sum_s u_{s,t}
                 + beta * sum_z sigma_{z,t} * (a_{z,t} + r_{z,t})
where sigma_{z,t} = (1/M) * sum_s |e^{(s)}_{z,t}| (L1 residual scale).
"""
from __future__ import annotations

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import coo_matrix, vstack


def compute_sigma_l1(residuals: np.ndarray) -> np.ndarray:
    """Compute per-(hour, zone) L1 residual scale (MAD from zero): shape (T, Z)."""
    res = np.asarray(residuals, dtype=np.float64)
    if res.ndim != 3 or res.shape[0] < 1 or not np.isfinite(res).all():
        raise ValueError("residuals must be a finite (M, T, Z) array with M >= 1")
    return np.mean(np.abs(res), axis=0)


def compute_ex_ante_penalty(
    schedule: np.ndarray, residuals: np.ndarray, beta: float
) -> float:
    """Recompute exact sum_{t>=1} P_t(x; beta) directly from boolean schedule."""
    sched = np.asarray(schedule, dtype=np.float64)
    res = np.asarray(residuals, dtype=np.float64)
    diff = sched[1:] - sched[:-1]  # (T-1, Z) in {-1, 0, +1}
    abs_diff = np.abs(diff)        # equals a + r
    xi = np.einsum("mtz,tz->mt", res[:, 1:, :], diff)
    joint_downside = float(np.maximum(0.0, -xi).mean(axis=0).sum())
    sigma = compute_sigma_l1(res)[1:]
    diag_floor = float((sigma * abs_diff).sum())
    return (1.0 - beta) * joint_downside + beta * diag_floor


def compute_ex_post_downside(schedule: np.ndarray, real_residual: np.ndarray) -> float:
    """Compute realized downside swap error sum_{t>=1} max(0, -sum_z e_real*(x_t - x_{t-1}))."""
    sched = np.asarray(schedule, dtype=np.float64)
    e = np.asarray(real_residual, dtype=np.float64)
    diff = sched[1:] - sched[:-1]
    xi_real = (e[1:] * diff).sum(axis=1)
    return float(np.maximum(0.0, -xi_real).sum())


def _cert_single(r, tol: float = 1e-8, abs_tol: float = 1e-5) -> bool:
    gap = getattr(r, "mip_gap", None)
    bound = getattr(r, "mip_dual_bound", None)
    val = getattr(r, "fun", None)
    return bool(
        r is not None
        and r.status == 0
        and r.x is not None
        and gap is not None
        and bound is not None
        and val is not None
        and np.isfinite([gap, bound, val]).all()
        and gap <= tol
        and abs(float(val) - float(bound)) <= max(abs_tol, tol * abs(float(val)))
    )


def is_certified(res, schedule: np.ndarray | None, tol: float = 1e-8) -> bool:
    if schedule is None or not _cert_single(res, tol=tol):
        return False
    sec = getattr(res, "secondary", None)
    if sec is not None:
        return _cert_single(sec, tol=tol)
    return True


def _solve_core(
    w: np.ndarray,
    res: np.ndarray,
    k: int,
    cap: int,
    budget: int,
    init: np.ndarray,
    *,
    lam: float,
    beta: float,
    time_limit: float,
    objective_tolerance: float,
    mip_rel_gap: float,
    lex_churn_eps: float | None,
    allow_incumbent_on_timeout: bool = False,
):
    horizon, zones = w.shape
    m_scen = res.shape[0]
    sigma = compute_sigma_l1(res)

    nx = horizon * zones
    na = (horizon - 1) * zones
    use_u = (lam > 0.0) and (beta < 1.0)
    nu = (m_scen * (horizon - 1)) if use_u else 0
    nvar = nx + na + nu

    rows: list[int] = []
    cols: list[int] = []
    vals: list[float] = []
    lower: list[float] = []
    upper: list[float] = []

    def add_row(entries: list[tuple[int, float]], lo: float, hi: float) -> None:
        ridx = len(lower)
        for cidx, v in entries:
            if v != 0.0:
                rows.append(ridx)
                cols.append(cidx)
                vals.append(float(v))
        lower.append(lo)
        upper.append(hi)

    for t in range(horizon):
        add_row([(t * zones + z, 1.0) for z in range(zones)], float(k), float(k))

    for t in range(1, horizon):
        base_x = t * zones
        prev_x = (t - 1) * zones
        base_a = nx + (t - 1) * zones
        for z in range(zones):
            x_idx = base_x + z
            p_idx = prev_x + z
            a_idx = base_a + z
            add_row([(a_idx, 1.0), (x_idx, -1.0), (p_idx, 1.0)], 0.0, np.inf)
            add_row([(a_idx, 1.0), (x_idx, -1.0)], -np.inf, 0.0)
            add_row([(a_idx, 1.0), (p_idx, 1.0)], -np.inf, 1.0)
        add_row([(base_a + z, 1.0) for z in range(zones)], -np.inf, float(cap))

    add_row([(nx + i, 1.0) for i in range(na)], -np.inf, float(budget))

    if use_u:
        base_row = len(lower)
        t_list = np.arange(1, horizon)
        row_blocks, col_blocks, val_blocks = [], [], []
        r_cursor = base_row
        for s in range(m_scen):
            for t_idx, t in enumerate(t_list):
                e_vec = res[s, t, :]
                nz = np.flatnonzero(e_vec)
                u_col = nx + na + s * (horizon - 1) + t_idx
                c_arr = np.empty(1 + 2 * len(nz), dtype=np.int64)
                v_arr = np.empty(1 + 2 * len(nz), dtype=np.float64)
                c_arr[0] = u_col
                v_arr[0] = 1.0
                if len(nz) > 0:
                    c_arr[1 : 1 + len(nz)] = t * zones + nz
                    v_arr[1 : 1 + len(nz)] = e_vec[nz]
                    c_arr[1 + len(nz) :] = (t - 1) * zones + nz
                    v_arr[1 + len(nz) :] = -e_vec[nz]
                r_arr = np.full(len(c_arr), r_cursor, dtype=np.int64)
                row_blocks.append(r_arr)
                col_blocks.append(c_arr)
                val_blocks.append(v_arr)
                lower.append(0.0)
                upper.append(np.inf)
                r_cursor += 1
        all_rows = np.concatenate([np.asarray(rows, dtype=np.int64), *row_blocks])
        all_cols = np.concatenate([np.asarray(cols, dtype=np.int64), *col_blocks])
        all_vals = np.concatenate([np.asarray(vals, dtype=np.float64), *val_blocks])
    else:
        all_rows = np.asarray(rows, dtype=np.int64)
        all_cols = np.asarray(cols, dtype=np.int64)
        all_vals = np.asarray(vals, dtype=np.float64)

    matrix = coo_matrix((all_vals, (all_rows, all_cols)), shape=(len(lower), nvar)).tocsc()

    lb = np.zeros(nvar, dtype=np.float64)
    ub = np.ones(nvar, dtype=np.float64)
    lb[:zones] = init.astype(np.float64)
    ub[:zones] = init.astype(np.float64)
    if use_u:
        ub[nx + na :] = np.inf

    integrality = np.ones(nvar, dtype=np.int8)
    if use_u:
        integrality[nx + na :] = 0

    c_x = -w.copy()
    c_a = np.zeros((horizon - 1, zones), dtype=np.float64)
    if lam > 0.0 and beta > 0.0:
        coeff = lam * beta * sigma[1:, :]
        c_x[1:, :] -= coeff
        c_x[:-1, :] += coeff
        c_a += 2.0 * coeff

    c_u = (
        np.full(nu, lam * (1.0 - beta) / float(m_scen), dtype=np.float64)
        if use_u
        else np.empty(0, dtype=np.float64)
    )
    objective = np.concatenate([c_x.ravel(), c_a.ravel(), c_u])
    if lex_churn_eps is not None and lex_churn_eps > 0.0:
        solve_obj = objective.copy()
        solve_obj[nx : nx + na] += float(lex_churn_eps)
    else:
        solve_obj = objective

    result = milp(
        solve_obj,
        integrality=integrality,
        bounds=Bounds(lb, ub),
        constraints=LinearConstraint(matrix, lower, upper),
        options={"time_limit": time_limit, "mip_rel_gap": mip_rel_gap},
    )

    result.secondary = None
    if lex_churn_eps is None:
        if _cert_single(result):
            best_j1 = -float(result.fun)
            j1_row = coo_matrix(
                (-objective, (np.zeros(nvar, dtype=np.int64), np.arange(nvar, dtype=np.int64))),
                shape=(1, nvar),
            ).tocsc()
            sec_matrix = vstack([matrix, j1_row], format="csc")
            sec_obj = np.zeros(nvar, dtype=np.float64)
            sec_obj[nx : nx + na] = 1.0
            secondary = milp(
                sec_obj,
                integrality=integrality,
                bounds=Bounds(lb, ub),
                constraints=LinearConstraint(
                    sec_matrix,
                    np.r_[lower, best_j1 - objective_tolerance],
                    np.r_[upper, np.inf],
                ),
                options={"time_limit": time_limit, "mip_rel_gap": mip_rel_gap},
            )
            result.secondary = secondary
            result.x = secondary.x if _cert_single(secondary) else None
        else:
            result.x = None
    else:
        if not _cert_single(result) and not allow_incumbent_on_timeout:
            result.x = None

    schedule = None
    if result.x is not None:
        x_val = result.x[:nx].reshape(horizon, zones)
        if np.max(np.abs(x_val - np.rint(x_val))) > 1e-5:
            raise RuntimeError("Swap-Risk MILP incumbent is fractional")
        schedule = np.rint(x_val).astype(bool)
        adds = np.logical_and(schedule[1:], ~schedule[:-1]).sum(axis=1)
        if (
            not np.array_equal(schedule[0], init)
            or not np.all(schedule.sum(axis=1) == k)
            or np.any(adds > cap)
            or int(adds.sum()) > budget
        ):
            raise RuntimeError("Swap-Risk MILP incumbent violates schedule constraints")
    return result, schedule


def optimize_swap_risk(
    weights: np.ndarray,
    residuals: np.ndarray,
    k: int,
    cap: int,
    budget: int,
    initial: np.ndarray,
    *,
    lam: float = 0.5,
    beta: float = 0.5,
    time_limit: float = 60.0,
    objective_tolerance: float = 1e-7,
    mip_rel_gap: float = 0.0,
    lex_churn_eps: float | None = None,
    active_top_n: int | None = None,
    allow_incumbent_on_timeout: bool = False,
):
    """Solve certified Shrinkage Swap-Risk MILP over X(I, K, c, B).

    When `active_top_n` is set (e.g. 30), restricts binary variables to the union of
    `initial` and the top-`active_top_n` zones by `weights[t]` at each hour t, then
    lifts the certified schedule back to full (T, Z) shape.
    """
    w = np.asarray(weights, dtype=np.float64)
    res = np.asarray(residuals, dtype=np.float64)
    if w.ndim != 2 or not np.isfinite(w).all() or (w < 0).any():
        raise ValueError("weights must be finite, nonnegative (T, Z)")
    horizon, zones = w.shape
    if res.ndim != 3 or res.shape[1:] != (horizon, zones) or res.shape[0] < 1:
        raise ValueError("residuals must have shape (M, T, Z) with M >= 1")
    if not np.isfinite(res).all():
        raise ValueError("residuals contain non-finite entries")
    init = np.asarray(initial, dtype=bool)
    if init.shape != (zones,) or int(init.sum()) != k or budget < 0:
        raise ValueError("invalid initial set or budget")
    if lam < 0.0 or not (0.0 <= beta <= 1.0):
        raise ValueError("lam must be >= 0 and beta in [0, 1]")

    if active_top_n is not None and active_top_n < zones:
        act_set = set(np.flatnonzero(init).tolist())
        for t in range(horizon):
            act_set.update(np.argsort(-w[t], kind="stable")[:active_top_n].tolist())
        act = np.array(sorted(act_set), dtype=int)
        result, sub_sched = _solve_core(
            w[:, act],
            res[:, :, act],
            k,
            cap,
            budget,
            init[act],
            lam=lam,
            beta=beta,
            time_limit=time_limit,
            objective_tolerance=objective_tolerance,
            mip_rel_gap=mip_rel_gap,
            lex_churn_eps=lex_churn_eps,
            allow_incumbent_on_timeout=allow_incumbent_on_timeout,
        )
        if sub_sched is None:
            return result, None
        full_sched = np.zeros((horizon, zones), dtype=bool)
        full_sched[:, act] = sub_sched
        return result, full_sched

    return _solve_core(
        w,
        res,
        k,
        cap,
        budget,
        init,
        lam=lam,
        beta=beta,
        time_limit=time_limit,
        objective_tolerance=objective_tolerance,
        mip_rel_gap=mip_rel_gap,
        lex_churn_eps=lex_churn_eps,
        allow_incumbent_on_timeout=allow_incumbent_on_timeout,
    )
