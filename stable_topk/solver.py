"""Constrained Top-K watchlist solvers with Shrinkage Swap-Risk MILP and SLA fallback."""
from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import coo_matrix, vstack


@dataclass(frozen=True)
class SolveResult:
    schedule: np.ndarray
    method_used: str
    certified: bool
    fallback_used: bool
    fallback_reason: str | None
    solve_ms: float
    expected_pickups: float
    predicted_churn: int
    ex_ante_penalty: float | None
    mip_gap: float | None = None


def _validate_weights(weights: np.ndarray, k: int, cap: int) -> np.ndarray:
    w = np.asarray(weights, dtype=np.float64)
    if w.ndim != 2 or not np.isfinite(w).all() or (w < 0.0).any():
        raise ValueError("weights must be a finite, nonnegative 2D matrix (T, Z)")
    if not 1 <= k <= w.shape[1] or not 0 <= cap <= w.shape[1]:
        raise ValueError(f"invalid k={k} or cap={cap} for Z={w.shape[1]}")
    return w


def compute_churn(schedule: np.ndarray) -> int:
    s = np.asarray(schedule, dtype=bool)
    if s.shape[0] <= 1:
        return 0
    return int(np.logical_and(s[1:], ~s[:-1]).sum())


def validate_schedule(
    schedule: np.ndarray,
    initial: np.ndarray,
    k: int,
    cap: int,
    budget: int | None = None,
) -> bool:
    s = np.asarray(schedule, dtype=bool)
    init = np.asarray(initial, dtype=bool)
    if s.ndim != 2 or init.shape != (s.shape[1],):
        return False
    if not np.array_equal(s[0], init) or not np.all(s.sum(axis=1) == k):
        return False
    if s.shape[0] > 1:
        adds = np.logical_and(s[1:], ~s[:-1]).sum(axis=1)
        if np.any(adds > cap):
            return False
        if budget is not None and int(adds.sum()) > int(budget):
            return False
    return True


def compute_sigma_l1(residuals: np.ndarray) -> np.ndarray:
    res = np.asarray(residuals, dtype=np.float64)
    if res.ndim != 3 or res.shape[0] < 1 or not np.isfinite(res).all():
        raise ValueError("residuals must be a finite (M, T, Z) array with M >= 1")
    return np.mean(np.abs(res), axis=0)


def compute_ex_ante_penalty(
    schedule: np.ndarray, residuals: np.ndarray, beta: float
) -> float:
    sched = np.asarray(schedule, dtype=np.float64)
    res = np.asarray(residuals, dtype=np.float64)
    diff = sched[1:] - sched[:-1]
    xi = np.einsum("mtz,tz->mt", res[:, 1:, :], diff)
    joint_downside = float(np.maximum(0.0, -xi).mean(axis=0).sum())
    sigma = compute_sigma_l1(res)[1:]
    diag_floor = float((sigma * np.abs(diff)).sum())
    return (1.0 - beta) * joint_downside + beta * diag_floor


def compute_ex_post_downside(schedule: np.ndarray, real_residual: np.ndarray) -> float:
    sched = np.asarray(schedule, dtype=np.float64)
    e = np.asarray(real_residual, dtype=np.float64)
    diff = sched[1:] - sched[:-1]
    xi_real = (e[1:] * diff).sum(axis=1)
    return float(np.maximum(0.0, -xi_real).sum())


def negative_gain_metrics(
    schedule: np.ndarray, actual: np.ndarray
) -> dict[str, float]:
    """Compute hourly swap transitions where realized pickups dropped vs keeping previous hour."""
    s = np.asarray(schedule, dtype=bool)
    y = np.asarray(actual, dtype=np.float64)
    neg_hours = 0
    trans_hours = 0
    neg_pickup_loss = 0.0
    for t in range(1, s.shape[0]):
        if np.array_equal(s[t], s[t - 1]):
            continue
        trans_hours += 1
        delta = float((y[t] * s[t]).sum() - (y[t] * s[t - 1]).sum())
        if delta < -1e-12:
            neg_hours += 1
            neg_pickup_loss += -delta
    return {
        "negative_hours": float(neg_hours),
        "transition_hours": float(trans_hours),
        "total_slots": float(max(0, s.shape[0] - 1)),
        "negative_fraction": float(neg_hours / trans_hours) if trans_hours else 0.0,
        "negative_fraction_given_swap": float(neg_hours / trans_hours) if trans_hours else 0.0,
        "negative_fraction_all_slots": float(neg_hours / (s.shape[0] - 1)) if s.shape[0] > 1 else 0.0,
        "negative_swap_pickups": float(neg_pickup_loss),
    }


def solve_greedy_cap(
    weights: np.ndarray,
    k: int,
    cap: int,
    *,
    budget: int | None = None,
    initial: np.ndarray | None = None,
    min_gain: float = 0.0,
) -> np.ndarray:
    """Greedy Cap-c with optional hysteresis threshold `min_gain` (> 0 suppresses noisy churn)."""
    w = _validate_weights(weights, k, cap)
    horizon, zones = w.shape
    if initial is None:
        selected = set(np.argsort(-w[0], kind="stable")[:k].tolist())
    else:
        init = np.asarray(initial, dtype=bool)
        if init.shape != (zones,) or int(init.sum()) != k:
            raise ValueError("invalid initial set")
        selected = set(np.flatnonzero(init).tolist())
    remaining = cap * max(0, horizon - 1) if budget is None else int(budget)
    if remaining < 0:
        raise ValueError("budget must be >= 0")

    schedule = np.zeros((horizon, zones), dtype=bool)
    schedule[0, sorted(selected)] = True
    for t in range(1, horizon):
        row = w[t]
        swaps = min(cap, remaining)
        if swaps > 0:
            incoming = sorted(
                (z for z in range(zones) if z not in selected),
                key=lambda z: (-row[z], z),
            )
            outgoing = sorted(selected, key=lambda z: (row[z], -z))
            for z_in, z_out in zip(incoming[:swaps], outgoing[:swaps]):
                if float(row[z_in] - row[z_out]) > float(min_gain):
                    selected.remove(z_out)
                    selected.add(z_in)
                    remaining -= 1
                else:
                    break
        schedule[t, sorted(selected)] = True
    return schedule


def solve_hysteresis_for_target_churn(
    weights: np.ndarray,
    k: int,
    cap: int,
    target_churn: int,
    *,
    initial: np.ndarray | None = None,
) -> tuple[np.ndarray, float]:
    """Find smallest threshold `tau >= 0` whose Hysteresis Greedy churn is `<= target_churn`."""
    w = _validate_weights(weights, k, cap)
    base = solve_greedy_cap(w, k, cap, initial=initial, min_gain=0.0)
    if compute_churn(base) <= target_churn:
        return base, 0.0
    hi = float(np.max(w) - np.min(w)) + 1.0
    lo = 0.0
    for _ in range(36):
        mid = 0.5 * (lo + hi)
        cand = solve_greedy_cap(w, k, cap, initial=initial, min_gain=mid)
        if compute_churn(cand) <= target_churn:
            hi = mid
        else:
            lo = mid
    final_sched = solve_greedy_cap(w, k, cap, initial=initial, min_gain=hi)
    return final_sched, hi


def _cert_single(r: Any, tol: float = 1e-8, abs_tol: float = 1e-5) -> bool:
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


def _solve_milp_core(
    w: np.ndarray,
    res: np.ndarray,
    k: int,
    cap: int,
    budget: int,
    init: np.ndarray,
    *,
    lam: float,
    beta: float,
    time_limit_s: float,
    objective_tolerance: float,
    mip_rel_gap: float,
    lex_churn_eps: float | None = 1e-6,
):
    horizon, zones = w.shape
    m_scen = res.shape[0]
    sigma = compute_sigma_l1(res)

    nx = horizon * zones
    na = (horizon - 1) * zones
    use_u = (lam > 0.0) and (beta < 1.0)
    nu = (m_scen * (horizon - 1)) if use_u else 0
    nvar = nx + na + nu

    rows, cols, vals, lower, upper = [], [], [], [], []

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
        row_blocks, col_blocks, val_blocks = [], [], []
        r_cursor = base_row
        for s in range(m_scen):
            for t_idx, t in enumerate(range(1, horizon)):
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
                row_blocks.append(np.full(len(c_arr), r_cursor, dtype=np.int64))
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
    solve_obj = objective
    if lex_churn_eps is not None and lex_churn_eps > 0.0:
        solve_obj = objective.copy()
        solve_obj[nx : nx + na] += float(lex_churn_eps)

    t_start = time.perf_counter()
    result = milp(
        solve_obj,
        integrality=integrality,
        bounds=Bounds(lb, ub),
        constraints=LinearConstraint(matrix, lower, upper),
        options={"time_limit": float(time_limit_s), "mip_rel_gap": float(mip_rel_gap)},
    )
    elapsed_s = time.perf_counter() - t_start
    remaining_s = float(time_limit_s) - elapsed_s

    schedule = None
    certified = False
    sec_gap = getattr(result, "mip_gap", None)
    if _cert_single(result):
        if lex_churn_eps is not None and lex_churn_eps > 0.0:
            x_val = result.x[:nx].reshape(horizon, zones)
            if np.max(np.abs(x_val - np.rint(x_val))) <= 1e-5:
                cand = np.rint(x_val).astype(bool)
                if validate_schedule(cand, init, k, cap, budget):
                    schedule = cand
                    certified = True
        elif remaining_s > 0.002:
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
                options={"time_limit": max(0.001, remaining_s), "mip_rel_gap": float(mip_rel_gap)},
            )
            if _cert_single(secondary):
                sec_gap = getattr(secondary, "mip_gap", sec_gap)
                x_val = secondary.x[:nx].reshape(horizon, zones)
                if np.max(np.abs(x_val - np.rint(x_val))) <= 1e-5:
                    cand = np.rint(x_val).astype(bool)
                    if validate_schedule(cand, init, k, cap, budget):
                        schedule = cand
                        certified = True

    return schedule, certified, (None if sec_gap is None else float(sec_gap)), getattr(result, "message", "")


class SwapRiskOptimizer:
    """Scikit-learn style Shrinkage Swap-Risk MILP Optimizer with active-set pruning and Greedy fallback."""

    def __init__(
        self,
        *,
        k: int = 10,
        cap: int = 2,
        lam: float = 0.5,
        beta: float = 0.25,
        window: int = 28,
        time_limit_ms: float = 5000.0,
        active_top_n: int | None = 30,
        fallback_on_timeout: bool = True,
        mip_rel_gap: float = 0.0,
        lex_churn_eps: float | None = 1e-6,
    ) -> None:
        if k < 1 or cap < 0 or lam < 0.0 or not (0.0 <= beta <= 1.0) or window < 1:
            raise ValueError("invalid optimizer hyperparameters")
        if time_limit_ms <= 0.0:
            raise ValueError("time_limit_ms must be > 0")
        self.k = int(k)
        self.cap = int(cap)
        self.lam = float(lam)
        self.beta = float(beta)
        self.window = int(window)
        self.time_limit_ms = float(time_limit_ms)
        self.active_top_n = active_top_n
        self.fallback_on_timeout = bool(fallback_on_timeout)
        self.mip_rel_gap = float(mip_rel_gap)
        self.lex_churn_eps = lex_churn_eps
        self.residuals_: np.ndarray | None = None

    def fit(self, residuals: np.ndarray) -> "SwapRiskOptimizer":
        res = np.asarray(residuals, dtype=np.float64)
        if res.ndim != 3 or res.shape[0] < 1 or not np.isfinite(res).all():
            raise ValueError("residuals must be a finite (M, T, Z) array")
        if res.shape[0] > self.window:
            res = res[-self.window :]
        self.residuals_ = res
        return self

    def solve(
        self,
        forecast: np.ndarray,
        *,
        initial: np.ndarray | None = None,
        budget: int | None = None,
    ) -> SolveResult:
        t0 = time.perf_counter()
        w = _validate_weights(forecast, self.k, self.cap)
        horizon, zones = w.shape
        if self.residuals_ is None:
            raise RuntimeError("SwapRiskOptimizer must call fit(residuals) before solve().")
        if self.residuals_.shape[1:] != (horizon, zones):
            raise ValueError(
                f"residual shape {self.residuals_.shape[1:]} does not match forecast {(horizon, zones)}"
            )

        greedy_sched = solve_greedy_cap(
            w, self.k, self.cap, budget=budget, initial=initial, min_gain=0.0
        )
        init_mask = greedy_sched[0].copy()
        eff_budget = compute_churn(greedy_sched) if budget is None else int(budget)

        if self.lam == 0.0:
            res_use = np.zeros((1, horizon, zones), dtype=np.float64)
        else:
            res_use = self.residuals_

        if self.active_top_n is not None and self.active_top_n < zones:
            act_set = set(np.flatnonzero(init_mask).tolist())
            for t in range(horizon):
                act_set.update(np.argsort(-w[t], kind="stable")[: self.active_top_n].tolist())
            act = np.array(sorted(act_set), dtype=int)
            sub_sched, certified, gap, msg = _solve_milp_core(
                w[:, act],
                res_use[:, :, act],
                self.k,
                self.cap,
                eff_budget,
                init_mask[act],
                lam=self.lam,
                beta=self.beta,
                time_limit_s=self.time_limit_ms / 1000.0,
                objective_tolerance=1e-7,
                mip_rel_gap=self.mip_rel_gap,
                lex_churn_eps=self.lex_churn_eps,
            )
            sched = None
            if certified and sub_sched is not None:
                sched = np.zeros((horizon, zones), dtype=bool)
                sched[:, act] = sub_sched
        else:
            sched, certified, gap, msg = _solve_milp_core(
                w,
                res_use,
                self.k,
                self.cap,
                eff_budget,
                init_mask,
                lam=self.lam,
                beta=self.beta,
                time_limit_s=self.time_limit_ms / 1000.0,
                objective_tolerance=1e-7,
                mip_rel_gap=self.mip_rel_gap,
                lex_churn_eps=self.lex_churn_eps,
            )

        solve_ms = (time.perf_counter() - t0) * 1000.0
        if certified and sched is not None:
            return SolveResult(
                schedule=sched,
                method_used="swap_risk_milp" if self.lam > 0 else "nominal_milp",
                certified=True,
                fallback_used=False,
                fallback_reason=None,
                solve_ms=solve_ms,
                expected_pickups=float((w * sched).sum()),
                predicted_churn=compute_churn(sched),
                ex_ante_penalty=compute_ex_ante_penalty(sched, self.residuals_, self.beta),
                mip_gap=gap,
            )

        if not self.fallback_on_timeout:
            raise RuntimeError(f"SwapRiskOptimizer failed certification within SLA ({self.time_limit_ms} ms): {msg}")

        return SolveResult(
            schedule=greedy_sched,
            method_used="greedy_cap_fallback",
            certified=False,
            fallback_used=True,
            fallback_reason=msg or f"solver_uncertified_within_{self.time_limit_ms:.1f}ms",
            solve_ms=(time.perf_counter() - t0) * 1000.0,
            expected_pickups=float((w * greedy_sched).sum()),
            predicted_churn=compute_churn(greedy_sched),
            ex_ante_penalty=compute_ex_ante_penalty(greedy_sched, self.residuals_, self.beta),
            mip_gap=gap,
        )
