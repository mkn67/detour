"""V9.5 Exact Compact TU-LP, DAG Conformal Cycle-Rounding, and Eisner-Severance Solver.

Implements Algorithm 1 from MATH_SPEC_V9.md:
  1. Vectorized CompactTopKModel (built ONCE per day; only objective changes per query).
  2. Dual-simplex TU-LP solver (HiGHS ``highs-ds``) with strict integrality check <= 1e-7.
  3. Eisner-Severance (1976) parametric chord-splitting frontier tracer
     (both ``solve_full_frontier`` and ``solve_single_B``).
  4. Exact Lift-Once map x -> DAG flow (Buchheim & Hugging 2026 hub-arc DAG),
     iterative-DFS conformal simple-unit-cycle decomposition of f+ - f-, and
     shifted 0-1 Cycle Subset-Sum DP over [sum_neg, sum_pos] with backpointers.
  5. Exact weak-duality certificates UB(B) = V_fee(gamma) + gamma * B for every B.
  6. Fair HiGHS MILP benchmark sharing the exact pre-built sparse constraint matrices.
"""
from __future__ import annotations

import time
from collections import defaultdict
from dataclasses import dataclass
from typing import Any

import highspy
import numpy as np
from scipy.optimize import Bounds, LinearConstraint, linprog, milp
from scipy.sparse import coo_matrix, csr_matrix, vstack

LP_INT_TOL = 1e-7
EPS_REL = 1e-8
CYCLE_COST_TOL = 1e-7


def _check_a1(gamma_plus: np.ndarray, gamma_minus: np.ndarray, gamma_hub: np.ndarray) -> None:
    roundtrip = gamma_plus + gamma_minus + gamma_hub[:, None]
    min_rt = float(np.min(roundtrip))
    if min_rt < -1e-12:
        raise ValueError(f"Assumption (A1) violated: min(gamma+ + gamma- + gamma_hub) = {min_rt:.3e}")


def schedule_swaps(schedule: np.ndarray) -> tuple[np.ndarray, int]:
    sched = np.asarray(schedule, dtype=bool)
    swaps_t = np.logical_and(sched[1:], ~sched[:-1]).sum(axis=1).astype(int)
    return swaps_t, int(swaps_t.sum())


def schedule_base_value(
    schedule: np.ndarray,
    reward: np.ndarray,
    gamma_plus: np.ndarray,
    gamma_minus: np.ndarray,
    gamma_hub: np.ndarray,
) -> float:
    """Compute exact base objective V(x) (excluding any scalar Lagrangian gamma)."""
    sched = np.asarray(schedule, dtype=bool)
    a = np.logical_and(sched[1:], ~sched[:-1]).astype(np.float64)
    r = np.logical_and(~sched[1:], sched[:-1]).astype(np.float64)
    val = float(np.sum(reward * sched))
    val -= float(np.sum((gamma_plus + gamma_hub[:, None]) * a + gamma_minus * r))
    return val


def verify_schedule_feasibility(
    schedule: np.ndarray,
    initial: np.ndarray,
    cap: int,
    budget: int | None = None,
) -> None:
    sched = np.asarray(schedule, dtype=bool)
    init = np.asarray(initial, dtype=bool)
    T, Z = sched.shape
    K = int(init.sum())
    if not np.array_equal(sched[0], init):
        raise AssertionError("Schedule violates initial state I at t=0")
    card = sched.sum(axis=1)
    if not np.all(card == K):
        raise AssertionError(f"Cardinality violation: {card.tolist()} != {K}")
    swaps_t, s_tot = schedule_swaps(sched)
    if np.any(swaps_t > cap):
        raise AssertionError(f"Per-hour cap violation: max={int(swaps_t.max())} > cap={cap}")
    if budget is not None and s_tot > budget:
        raise AssertionError(f"Total budget violation: s={s_tot} > B={budget}")


class CompactTopKModel:
    """Vectorized pre-built compact LP / MILP formulation of day-ahead Top-K selection."""

    def __init__(
        self,
        reward: np.ndarray,
        initial: np.ndarray,
        cap: int,
        gamma_plus: np.ndarray | None = None,
        gamma_minus: np.ndarray | None = None,
        gamma_hub: np.ndarray | None = None,
    ) -> None:
        t0 = time.perf_counter()
        self.reward = np.asarray(reward, dtype=np.float64)
        if self.reward.ndim != 2 or self.reward.shape[0] < 2:
            raise ValueError("reward must be 2D (T, Z) with T >= 2")
        self.T, self.Z = self.reward.shape
        self.m = self.T - 1
        self.initial = np.asarray(initial, dtype=bool)
        if self.initial.shape != (self.Z,):
            raise ValueError("initial must have shape (Z,)")
        self.K = int(self.initial.sum())
        self.cap = int(cap)
        if self.cap < 0:
            raise ValueError("cap must be nonnegative")

        self.gamma_plus = (
            np.zeros((self.m, self.Z), dtype=np.float64)
            if gamma_plus is None
            else np.asarray(gamma_plus, dtype=np.float64)
        )
        self.gamma_minus = (
            np.zeros((self.m, self.Z), dtype=np.float64)
            if gamma_minus is None
            else np.asarray(gamma_minus, dtype=np.float64)
        )
        self.gamma_hub = (
            np.zeros(self.m, dtype=np.float64)
            if gamma_hub is None
            else np.asarray(gamma_hub, dtype=np.float64)
        )
        if self.gamma_plus.shape != (self.m, self.Z):
            raise ValueError("gamma_plus shape mismatch")
        if self.gamma_minus.shape != (self.m, self.Z):
            raise ValueError("gamma_minus shape mismatch")
        if self.gamma_hub.shape != (self.m,):
            raise ValueError("gamma_hub shape mismatch")
        _check_a1(self.gamma_plus, self.gamma_minus, self.gamma_hub)

        T, Z, m = self.T, self.Z, self.m
        n_x = T * Z
        n_a = m * Z
        n_r = m * Z
        self.n_x = n_x
        self.ia = n_x
        self.ir = n_x + n_a
        self.n_vars = n_x + n_a + n_r

        # Base minimization objective c0 (for max V(x)) and swap indicator c_swap.
        self.c0 = np.zeros(self.n_vars, dtype=np.float64)
        self.c0[:n_x] = -self.reward.ravel()
        self.c0[self.ia : self.ir] = (self.gamma_plus + self.gamma_hub[:, None]).ravel()
        self.c0[self.ir :] = self.gamma_minus.ravel()

        self.c_swap = np.zeros(self.n_vars, dtype=np.float64)
        self.c_swap[self.ia : self.ir] = 1.0

        # Equality constraints:
        #   Rows 0..T-1: sum_z x_{t,z} = K
        #   Rows T..T+m*Z-1: a_{t,z} - r_{t,z} - x_{t,z} + x_{t-1,z} = 0
        t_grid = np.repeat(np.arange(T, dtype=np.int32), Z)
        x_all = np.arange(n_x, dtype=np.int32)

        idx_tr = np.arange(m * Z, dtype=np.int32)
        eq_row_tr = T + idx_tr
        a_col = self.ia + idx_tr
        r_col = self.ir + idx_tr
        x_cur = Z + idx_tr
        x_prev = idx_tr

        eq_rows = np.concatenate([t_grid, eq_row_tr, eq_row_tr, eq_row_tr, eq_row_tr])
        eq_cols = np.concatenate([x_all, a_col, r_col, x_cur, x_prev])
        eq_data = np.concatenate(
            [
                np.ones(n_x, dtype=np.float64),
                np.ones(m * Z, dtype=np.float64),
                -np.ones(m * Z, dtype=np.float64),
                -np.ones(m * Z, dtype=np.float64),
                np.ones(m * Z, dtype=np.float64),
            ]
        )
        self.Aeq: csr_matrix = coo_matrix((eq_data, (eq_rows, eq_cols)), shape=(T + m * Z, self.n_vars)).tocsr()
        self.beq = np.zeros(T + m * Z, dtype=np.float64)
        self.beq[:T] = float(self.K)

        # Inequality constraints (no B_sw):
        #   Rows 0..m*Z-1: a_{t,z} - x_{t,z} <= 0  (exact hold-arc nonnegativity h_{t,z} = x_{t,z} - a_{t,z} >= 0)
        #   Rows m*Z..m*Z+m-1: sum_z a_{t,z} <= cap
        cap_rows = m * Z + np.repeat(np.arange(m, dtype=np.int32), Z)
        ub_rows = np.concatenate([idx_tr, idx_tr, cap_rows])
        ub_cols = np.concatenate([a_col, x_cur, a_col])
        ub_data = np.concatenate(
            [
                np.ones(m * Z, dtype=np.float64),
                -np.ones(m * Z, dtype=np.float64),
                np.ones(m * Z, dtype=np.float64),
            ]
        )
        self.Aub_no_B: csr_matrix = coo_matrix((ub_data, (ub_rows, ub_cols)), shape=(m * Z + m, self.n_vars)).tocsr()
        self.bub_no_B = np.empty(m * Z + m, dtype=np.float64)
        self.bub_no_B[: m * Z] = 0.0
        self.bub_no_B[m * Z :] = float(self.cap)

        self.lb = np.zeros(self.n_vars, dtype=np.float64)
        self.ub = np.ones(self.n_vars, dtype=np.float64)
        self.lb[:Z] = self.initial.astype(np.float64)
        self.ub[:Z] = self.initial.astype(np.float64)
        self.bounds_list = list(zip(self.lb.tolist(), self.ub.tolist()))
        self.bounds_obj = Bounds(self.lb, self.ub)

        self.integrality = np.zeros(self.n_vars, dtype=np.int8)
        self.integrality[:n_x] = 1

        self.c_swap_row = csr_matrix(self.c_swap.reshape(1, -1))
        self.static_schedule = np.broadcast_to(self.initial[None, :], (T, Z)).copy()
        self.static_value = float(np.sum(self.reward * self.static_schedule))
        self.build_s = time.perf_counter() - t0

    def eval_value(self, schedule: np.ndarray) -> float:
        return schedule_base_value(schedule, self.reward, self.gamma_plus, self.gamma_minus, self.gamma_hub)

    def _extract_schedule_and_check_integrality(self, sol_x: np.ndarray) -> tuple[np.ndarray, float]:
        x_rel = sol_x[: self.n_x].reshape(self.T, self.Z)
        frac = float(np.max(np.minimum(np.abs(x_rel), np.abs(1.0 - x_rel))))
        return x_rel, frac

    def solve_tu_lp(self, gamma: float = 0.0, method: str = "highs-ds") -> dict[str, Any]:
        """Solve unbudgeted TU-LP with additional uniform swap fee ``gamma >= 0``."""
        c = self.c0 + float(gamma) * self.c_swap
        t0 = time.perf_counter()
        res = linprog(
            c,
            A_ub=self.Aub_no_B,
            b_ub=self.bub_no_B,
            A_eq=self.Aeq,
            b_eq=self.beq,
            bounds=self.bounds_list,
            method=method,
        )
        if not res.success and method != "highs":
            res = linprog(
                c,
                A_ub=self.Aub_no_B,
                b_ub=self.bub_no_B,
                A_eq=self.Aeq,
                b_eq=self.beq,
                bounds=self.bounds_list,
                method="highs",
            )
        elapsed = time.perf_counter() - t0
        if not res.success or res.x is None:
            raise RuntimeError(f"TU-LP failed at gamma={gamma}: {res.message}")

        x_rel, frac = self._extract_schedule_and_check_integrality(res.x)
        if frac > LP_INT_TOL:
            # Rare degeneracy fallback: re-solve with pure dual simplex / strict crossover.
            if method != "highs-ds":
                return self.solve_tu_lp(gamma=gamma, method="highs-ds")
            raise RuntimeError(f"TU-LP returned fractional vertex at gamma={gamma}: max_frac={frac:.3e}")

        sched = x_rel >= 0.5
        a_rel = res.x[self.ia : self.ir].reshape(self.m, self.Z)
        r_rel = res.x[self.ir :].reshape(self.m, self.Z)
        self_swaps = float(np.sum(np.minimum(a_rel, r_rel)))
        swaps_t, s_tot = schedule_swaps(sched)
        val = self.eval_value(sched)
        lag_val = val - float(gamma) * s_tot
        return {
            "schedule": sched,
            "value": val,
            "swaps": s_tot,
            "swaps_by_t": swaps_t,
            "lagrangian_val": lag_val,
            "max_frac": frac,
            "self_swaps_lp": self_swaps,
            "solve_s": elapsed,
            "lp_fun": -float(res.fun),
        }

    def solve_budgeted_lp(self, b_sw: int) -> dict[str, Any]:
        """Solve direct LP relaxation with total budget constraint sum(a) <= b_sw."""
        Aub = vstack([self.Aub_no_B, self.c_swap_row], format="csr")
        bub = np.append(self.bub_no_B, float(b_sw))
        t0 = time.perf_counter()
        res = linprog(
            self.c0,
            A_ub=Aub,
            b_ub=bub,
            A_eq=self.Aeq,
            b_eq=self.beq,
            bounds=self.bounds_list,
            method="highs-ds",
        )
        elapsed = time.perf_counter() - t0
        if not res.success or res.x is None:
            raise RuntimeError(f"Budgeted LP failed at B={b_sw}: {res.message}")
        x_rel, frac = self._extract_schedule_and_check_integrality(res.x)
        return {
            "value": -float(res.fun),
            "schedule_relax": x_rel,
            "fractional": bool(frac > LP_INT_TOL),
            "max_frac": frac,
            "solve_s": elapsed,
        }

    def solve_budgeted_milp(
        self,
        b_sw: int,
        time_limit: float = 60.0,
    ) -> dict[str, Any]:
        """Solve exact budgeted MILP via HiGHS using the same pre-built matrices."""
        Aub = vstack([self.Aub_no_B, self.c_swap_row], format="csr")
        bub = np.append(self.bub_no_B, float(b_sw))
        constraints = [
            LinearConstraint(self.Aeq, self.beq, self.beq),
            LinearConstraint(Aub, -np.inf, bub),
        ]
        t0 = time.perf_counter()
        opts: dict[str, Any] = {"time_limit": float(time_limit), "mip_rel_gap": 0.0}
        if int(b_sw) == 1:
            # Avoid HiGHS 1.16.1 GUB+VUB clique presolve stall on a_{t,z} <= x_{t,z} at B=1.
            opts["presolve"] = False
        res = milp(
            self.c0,
            integrality=self.integrality,
            bounds=self.bounds_obj,
            constraints=constraints,
            options=opts,
        )
        elapsed = time.perf_counter() - t0
        if res.x is None or res.fun is None:
            raise RuntimeError(f"MILP produced no incumbent at B={b_sw}: status={res.status} {res.message}")
        sched = res.x[: self.n_x].reshape(self.T, self.Z) >= 0.5
        swaps_t, s_tot = schedule_swaps(sched)
        val = self.eval_value(sched)
        dual_obj = -float(res.mip_dual_bound) if getattr(res, "mip_dual_bound", None) is not None else float("nan")
        gap = float(res.mip_gap) if getattr(res, "mip_gap", None) is not None else float("nan")
        nodes = int(getattr(res, "mip_node_count", 0) or 0)
        return {
            "schedule": sched,
            "value": val,
            "swaps": s_tot,
            "swaps_by_t": swaps_t,
            "dual_bound": dual_obj,
            "mip_gap": gap,
            "nodes": nodes,
            "solve_s": elapsed,
            "status": int(res.status),
        }

    def make_persistent_lp(self) -> "HighsPersistentLP":
        return HighsPersistentLP(self)

    def make_persistent_milp(self, time_limit: float = 60.0) -> "HighsPersistentMILP":
        return HighsPersistentMILP(self, time_limit=time_limit)


def _schedule_to_full_var_vector(model: CompactTopKModel, schedule: np.ndarray) -> np.ndarray:
    """Build exact feasible (x, a, r) vector from a binary schedule for HiGHS warm-start."""
    sched = np.asarray(schedule, dtype=bool)
    vec = np.zeros(model.n_vars, dtype=np.float64)
    vec[: model.n_x] = sched.ravel().astype(np.float64)
    vec[model.ia : model.ir] = np.logical_and(sched[1:], ~sched[:-1]).ravel().astype(np.float64)
    vec[model.ir :] = np.logical_and(~sched[1:], sched[:-1]).ravel().astype(np.float64)
    return vec


class HighsPersistentLP:
    """Persistent HiGHS C++ dual-simplex LP instance with exact basis warm-starting."""

    def __init__(self, model: CompactTopKModel) -> None:
        t0 = time.perf_counter()
        self.model = model
        self.h = highspy.Highs()
        self.h.setOptionValue("output_flag", False)
        self.h.setOptionValue("threads", 1)
        self.h.setOptionValue("solver", "simplex")
        self.h.setOptionValue("simplex_strategy", 1)  # dual simplex
        self.h.setOptionValue("presolve", "off")  # preserve basis across cost updates

        n_vars = model.n_vars
        self.h.addCols(
            n_vars,
            model.c0,
            model.lb,
            model.ub,
            0,
            np.zeros(n_vars + 1, dtype=np.int32),
            np.empty(0, dtype=np.int32),
            np.empty(0, dtype=np.float64),
        )
        A_csr = vstack([model.Aeq, model.Aub_no_B], format="csr")
        row_lower = np.concatenate([model.beq, np.full(len(model.bub_no_B), -highspy.kHighsInf, dtype=np.float64)])
        row_upper = np.concatenate([model.beq, model.bub_no_B])
        self.h.addRows(
            A_csr.shape[0],
            row_lower,
            row_upper,
            A_csr.nnz,
            A_csr.indptr.astype(np.int32),
            A_csr.indices.astype(np.int32),
            A_csr.data,
        )
        self._a_idx = np.arange(model.ia, model.ir, dtype=np.int32)
        self._a_base_cost = model.c0[model.ia : model.ir].copy()
        self.setup_s = time.perf_counter() - t0

    def solve(self, gamma: float = 0.0) -> dict[str, Any]:
        m = self.model
        new_a_cost = self._a_base_cost + float(gamma)
        t0 = time.perf_counter()
        self.h.changeColsCost(len(self._a_idx), self._a_idx, new_a_cost)
        status = self.h.run()
        elapsed = time.perf_counter() - t0
        if status != highspy.HighsStatus.kOk or self.h.getModelStatus() != highspy.HighsModelStatus.kOptimal:
            raise RuntimeError(f"Persistent HiGHS LP failed at gamma={gamma}: status={status}, model_status={self.h.getModelStatus()}")

        info = self.h.getInfo()
        sol_vec = np.asarray(self.h.getSolution().col_value, dtype=np.float64)
        x_rel = sol_vec[: m.n_x].reshape(m.T, m.Z)
        frac = float(np.max(np.minimum(np.abs(x_rel), np.abs(1.0 - x_rel))))
        if frac > LP_INT_TOL:
            raise RuntimeError(f"Persistent HiGHS TU-LP returned fractional vertex at gamma={gamma}: max_frac={frac:.3e}")

        sched = x_rel >= 0.5
        a_rel = sol_vec[m.ia : m.ir].reshape(m.m, m.Z)
        r_rel = sol_vec[m.ir :].reshape(m.m, m.Z)
        self_swaps = float(np.sum(np.minimum(a_rel, r_rel)))
        swaps_t, s_tot = schedule_swaps(sched)
        val = m.eval_value(sched)
        lag_val = val - float(gamma) * s_tot
        return {
            "schedule": sched,
            "value": val,
            "swaps": s_tot,
            "swaps_by_t": swaps_t,
            "lagrangian_val": lag_val,
            "max_frac": frac,
            "self_swaps_lp": self_swaps,
            "simplex_iters": int(info.simplex_iteration_count),
            "solve_s": elapsed,
            "lp_fun": -float(info.objective_function_value),
        }


class HighsPersistentMILP:
    """Persistent HiGHS C++ MILP instance sharing the exact constraint matrix across B."""

    def __init__(self, model: CompactTopKModel, time_limit: float = 60.0) -> None:
        t0 = time.perf_counter()
        self.model = model
        self.h = highspy.Highs()
        self.h.setOptionValue("output_flag", False)
        self.h.setOptionValue("threads", 1)
        self.h.setOptionValue("mip_rel_gap", 0.0)
        self.h.setOptionValue("mip_abs_gap", 1e-8)
        self.h.setOptionValue("time_limit", float(time_limit))

        n_vars = model.n_vars
        self.h.addCols(
            n_vars,
            model.c0,
            model.lb,
            model.ub,
            0,
            np.zeros(n_vars + 1, dtype=np.int32),
            np.empty(0, dtype=np.int32),
            np.empty(0, dtype=np.float64),
        )
        # Mark x variables as integer (matching SciPy milp integrality).
        x_idx = np.arange(model.n_x, dtype=np.int32)
        x_types = np.full(model.n_x, highspy.HighsVarType.kInteger, dtype=np.int32)
        self.h.changeColsIntegrality(model.n_x, x_idx, x_types)

        A_csr = vstack([model.Aeq, model.Aub_no_B, model.c_swap_row], format="csr")
        row_lower = np.concatenate(
            [model.beq, np.full(len(model.bub_no_B) + 1, -highspy.kHighsInf, dtype=np.float64)]
        )
        row_upper = np.concatenate([model.beq, model.bub_no_B, np.array([float(model.m * model.cap)])])
        self.h.addRows(
            A_csr.shape[0],
            row_lower,
            row_upper,
            A_csr.nnz,
            A_csr.indptr.astype(np.int32),
            A_csr.indices.astype(np.int32),
            A_csr.data,
        )
        self.budget_row_idx = int(A_csr.shape[0] - 1)
        self.setup_s = time.perf_counter() - t0

    def solve(self, b_sw: int, warm_start_schedule: np.ndarray | None = None) -> dict[str, Any]:
        m = self.model
        t0 = time.perf_counter()
        self.h.clearSolver()
        # Avoid HiGHS 1.16.1 GUB+VUB clique presolve stall on a_{t,z} <= x_{t,z} at B=1.
        self.h.setOptionValue("presolve", "off" if int(b_sw) == 1 else "on")
        self.h.changeRowBounds(self.budget_row_idx, -highspy.kHighsInf, float(b_sw))
        if warm_start_schedule is not None:
            sol = highspy.HighsSolution()
            sol.col_value = _schedule_to_full_var_vector(m, warm_start_schedule)
            self.h.setSolution(sol)
        status = self.h.run()
        elapsed = time.perf_counter() - t0
        mstatus = self.h.getModelStatus()
        info = self.h.getInfo()
        sol_obj = self.h.getSolution()
        if sol_obj is None or len(sol_obj.col_value) == 0:
            raise RuntimeError(f"Persistent HiGHS MILP no incumbent at B={b_sw}: status={status}, model_status={mstatus}")
        col_val = np.asarray(sol_obj.col_value, dtype=np.float64)
        sched = col_val[: m.n_x].reshape(m.T, m.Z) >= 0.5
        swaps_t, s_tot = schedule_swaps(sched)
        val = m.eval_value(sched)
        dual_obj = -float(info.mip_dual_bound) if np.isfinite(info.mip_dual_bound) else float("nan")
        gap = float(info.mip_gap) if np.isfinite(info.mip_gap) else float("nan")
        nodes = int(info.mip_node_count)
        return {
            "schedule": sched,
            "value": val,
            "swaps": s_tot,
            "swaps_by_t": swaps_t,
            "dual_bound": dual_obj,
            "mip_gap": gap,
            "nodes": nodes,
            "solve_s": elapsed,
            "optimal": bool(mstatus == highspy.HighsModelStatus.kOptimal),
            "model_status": int(mstatus),
        }


# ---------------------------------------------------------------------------
# DAG Lifting, Conformal Simple Unit-Cycle Decomposition & Cycle Subset-Sum DP
# ---------------------------------------------------------------------------

def _dag_node_ids(T: int, Z: int) -> dict[str, Any]:
    """Return compact integer node layout matching Buchheim & Hugging (2026)."""
    # 0 = S, 1 = Q
    # vin(t, z) = 2 + 2*(t*Z + z)
    # vout(t, z) = 3 + 2*(t*Z + z)
    # hin(t) = 2 + 2*T*Z + 2*(t-1)   for t in 1..T-1
    # hout(t) = 3 + 2*T*Z + 2*(t-1)  for t in 1..T-1
    base_h = 2 + 2 * T * Z
    return {
        "base_h": base_h,
        "n_nodes": base_h + 2 * (T - 1),
    }


def _arc_cost_and_hub(
    u: int,
    v: int,
    model: CompactTopKModel,
    gamma: float,
) -> tuple[float, int]:
    """Return (minimization Lagrangian arc cost, delta_hub in {0, 1}) for forward DAG arc (u, v)."""
    T, Z = model.T, model.Z
    base_h = 2 + 2 * T * Z
    if u == 0 or v == 1:
        return 0.0, 0
    # Selection arc: vin(t,z) -> vout(t,z)
    if u >= 2 and u < base_h and v == u + 1 and (u % 2 == 0):
        idx = (u - 2) // 2
        t, z = divmod(idx, Z)
        return -float(model.reward[t, z]), 0
    # Hub arc: hin(t) -> hout(t)
    if u >= base_h and v == u + 1 and ((u - base_h) % 2 == 0):
        t_idx = (u - base_h) // 2
        return float(model.gamma_hub[t_idx] + gamma), 1
    # Remove arc: vout(t-1,z) -> hin(t)
    if u >= 2 and u < base_h and (u % 2 == 1) and v >= base_h and ((v - base_h) % 2 == 0):
        idx = (u - 2) // 2
        t_prev, z = divmod(idx, Z)
        return float(model.gamma_minus[t_prev, z]), 0
    # Add arc: hout(t) -> vin(t,z)
    if u >= base_h and ((u - base_h) % 2 == 1) and v >= 2 and v < base_h and (v % 2 == 0):
        idx = (v - 2) // 2
        t, z = divmod(idx, Z)
        return float(model.gamma_plus[t - 1, z]), 0
    # Hold arc: vout(t-1,z) -> vin(t,z)
    return 0.0, 0


def lift_schedule_to_dag_flow(schedule: np.ndarray) -> dict[tuple[int, int], int]:
    """Lift a zero-self-swap binary Top-K schedule x to its unique integer K-unit DAG flow."""
    sched = np.asarray(schedule, dtype=bool)
    T, Z = sched.shape
    base_h = 2 + 2 * T * Z
    flow: dict[tuple[int, int], int] = {}

    for z in np.flatnonzero(sched[0]):
        zi = int(z)
        flow[(0, 2 + 2 * zi)] = 1
    for t in range(T):
        off = 2 + 2 * t * Z
        for z in np.flatnonzero(sched[t]):
            zi = int(z)
            flow[(off + 2 * zi, off + 2 * zi + 1)] = 1
    for t in range(1, T):
        prev_off = 2 + 2 * (t - 1) * Z
        cur_off = 2 + 2 * t * Z
        hin = base_h + 2 * (t - 1)
        hout = hin + 1
        prev_row = sched[t - 1]
        cur_row = sched[t]
        held = np.flatnonzero(prev_row & cur_row)
        added = np.flatnonzero(cur_row & ~prev_row)
        removed = np.flatnonzero(prev_row & ~cur_row)
        if added.size != removed.size:
            raise ValueError(f"Cardinality mismatch at t={t}: added={added.size} removed={removed.size}")
        for z in held:
            zi = int(z)
            flow[(prev_off + 2 * zi + 1, cur_off + 2 * zi)] = 1
        for z in removed:
            zi = int(z)
            flow[(prev_off + 2 * zi + 1, hin)] = 1
        if added.size > 0:
            flow[(hin, hout)] = int(added.size)
        for z in added:
            zi = int(z)
            flow[(hout, cur_off + 2 * zi)] = 1
    last_off = 2 + 2 * (T - 1) * Z
    for z in np.flatnonzero(sched[T - 1]):
        zi = int(z)
        flow[(last_off + 2 * zi + 1, 1)] = 1
    return flow


def _verify_flow_conservation(flow: dict[tuple[int, int], int], K: int) -> None:
    bal: dict[int, int] = defaultdict(int)
    for (u, v), f in flow.items():
        if f < 0:
            raise AssertionError(f"Negative flow {f} on arc {(u, v)}")
        if f == 0:
            continue
        bal[u] += f
        bal[v] -= f
    for node, b in bal.items():
        if node == 0:
            if b != K:
                raise AssertionError(f"Source balance {b} != K={K}")
        elif node == 1:
            if b != -K:
                raise AssertionError(f"Sink balance {b} != -K={-K}")
        elif b != 0:
            raise AssertionError(f"Node {node} imbalance {b}")


def flow_to_schedule(flow: dict[tuple[int, int], int], T: int, Z: int) -> tuple[np.ndarray, int]:
    """Extract binary schedule and count any self-swaps directly from a DAG flow."""
    sched = np.zeros((T, Z), dtype=bool)
    base_h = 2 + 2 * T * Z
    for t in range(T):
        off = 2 + 2 * t * Z
        for z in range(Z):
            if flow.get((off + 2 * z, off + 2 * z + 1), 0) > 0:
                sched[t, z] = True
    self_swaps = 0
    for t in range(1, T):
        prev_off = 2 + 2 * (t - 1) * Z
        cur_off = 2 + 2 * t * Z
        hin = base_h + 2 * (t - 1)
        hout = hin + 1
        for z in range(Z):
            if flow.get((prev_off + 2 * z + 1, hin), 0) > 0 and flow.get((hout, cur_off + 2 * z), 0) > 0:
                self_swaps += 1
    return sched, self_swaps


@dataclass
class UnitCycle:
    edges: list[tuple[int, int, int]]  # (u, v, direction=+1 if fwd DAG arc, -1 if backward)
    delta_s: int
    delta_lag_cost: float


def conformal_cycle_decomposition(
    flow_minus: dict[tuple[int, int], int],
    flow_plus: dict[tuple[int, int], int],
    model: CompactTopKModel,
    gamma: float,
    scale_ref: float = 1.0,
) -> list[UnitCycle]:
    """Decompose d = f+ - f- into conformal simple directed unit cycles (iterative DFS)."""
    all_arcs = set(flow_minus.keys()) | set(flow_plus.keys())
    # residual directed edge multiplicity: (src, dst) -> (rem_mult, orig_u, orig_v, dir_sign)
    # Since f+ and f- are integer, each original arc appears in ONLY ONE direction (conformal!).
    adj: dict[int, list[list[Any]]] = defaultdict(list)
    seen_dir: dict[tuple[int, int], int] = {}
    for (u, v) in all_arcs:
        d = flow_plus.get((u, v), 0) - flow_minus.get((u, v), 0)
        if d > 0:
            adj[u].append([v, d, u, v, 1])
            seen_dir[(u, v)] = 1
        elif d < 0:
            adj[v].append([u, -d, u, v, -1])
            seen_dir[(u, v)] = -1

    cycles: list[UnitCycle] = []
    # Maintain active start nodes with remaining outgoing edges.
    active_nodes = [u for u, lst in adj.items() if lst]

    def _has_out(u: int) -> int:
        lst = adj.get(u)
        if not lst:
            return -1
        for i in range(len(lst) - 1, -1, -1):
            if lst[i][1] > 0:
                return i
            lst.pop(i)
        return -1

    for start in active_nodes:
        while True:
            first_idx = _has_out(start)
            if first_idx < 0:
                break
            # Iterative walk until revisiting a node on the current path.
            path_nodes = [start]
            node_pos = {start: 0}
            path_refs: list[list[Any]] = []
            cur = start
            while True:
                ei = _has_out(cur)
                if ei < 0:
                    raise RuntimeError(f"Broken circulation at node {cur} during cycle decomposition")
                ref = adj[cur][ei]
                nxt = ref[0]
                path_refs.append(ref)
                if nxt in node_pos:
                    pos = node_pos[nxt]
                    cyc_refs = path_refs[pos:]
                    edges: list[tuple[int, int, int]] = []
                    ds = 0
                    dcost = 0.0
                    for r in cyc_refs:
                        r[1] -= 1
                        ou, ov, sgn = r[2], r[3], r[4]
                        edges.append((ou, ov, sgn))
                        c_arc, h_arc = _arc_cost_and_hub(ou, ov, model, gamma)
                        ds += sgn * h_arc
                        dcost += sgn * c_arc
                    if abs(ds) > model.m:
                        raise AssertionError(f"Cycle |delta_s|={abs(ds)} exceeds m={model.m}")
                    # Verify conformality: never use same original arc in both directions.
                    for (ou, ov, sgn) in edges:
                        if seen_dir[(ou, ov)] != sgn:
                            raise AssertionError("Non-conformal cycle detected")
                    tol = CYCLE_COST_TOL * max(1.0, abs(scale_ref))
                    if abs(dcost) > tol:
                        raise AssertionError(
                            f"Cycle has non-zero Lagrangian cost {dcost:.3e} (tol={tol:.3e}) at gamma={gamma:.6g}"
                        )
                    cycles.append(UnitCycle(edges=edges, delta_s=ds, delta_lag_cost=dcost))
                    break
                node_pos[nxt] = len(path_nodes)
                path_nodes.append(nxt)
                cur = nxt
    return cycles


def _apply_cycles_to_flow(
    base_flow: dict[tuple[int, int], int],
    cycles: list[UnitCycle],
    chosen_indices: list[int],
) -> dict[tuple[int, int], int]:
    out = dict(base_flow)
    for idx in chosen_indices:
        for (ou, ov, sgn) in cycles[idx].edges:
            nv = out.get((ou, ov), 0) + sgn
            if nv < 0:
                raise AssertionError(f"Negative flow after applying cycle {idx} on arc {(ou, ov)}")
            if nv == 0:
                out.pop((ou, ov), None)
            else:
                out[(ou, ov)] = nv
    return out


def build_cycle_subset_sum_table(cycles: list[UnitCycle]) -> dict[str, Any]:
    """Exact shifted 0-1 subset-sum DP over all reachable sum(delta_s_j).

    Handles both positive and negative delta_s_j without clipping!
    Returns a dict mapping every reachable delta_s -> list of cycle indices.
    """
    # Use compact int -> (prev_sum, cycle_idx) parent table for O(Q * range) speed.
    # For Q cycles with |delta_s| <= m, we keep only nonzero-delta_s cycles.
    nz_indices = [i for i, c in enumerate(cycles) if c.delta_s != 0]
    reachable: dict[int, tuple[int, int] | None] = {0: None}
    for ci in nz_indices:
        ds = cycles[ci].delta_s
        # Snapshot keys to avoid reusing same cycle twice (0-1 knapsack).
        new_entries: list[tuple[int, int]] = []
        for s_val in reachable:
            ns = s_val + ds
            if ns not in reachable:
                new_entries.append((ns, s_val))
        for ns, prev_s in new_entries:
            reachable[ns] = (prev_s, ci)
    sorted_deltas = sorted(reachable.keys())
    return {
        "reachable": reachable,
        "sorted_deltas": sorted_deltas,
        "max_abs_ds": max((abs(c.delta_s) for c in cycles), default=0),
        "max_pos_ds": max((c.delta_s for c in cycles if c.delta_s > 0), default=0),
        "n_cycles": len(cycles),
        "n_nonzero_cycles": len(nz_indices),
    }


def reconstruct_subset(dp_table: dict[str, Any], delta_target: int) -> list[int]:
    reachable = dp_table["reachable"]
    if delta_target not in reachable:
        raise KeyError(f"Delta {delta_target} not reachable in DP table")
    chosen: list[int] = []
    cur = delta_target
    while reachable[cur] is not None:
        prev_s, ci = reachable[cur]
        chosen.append(ci)
        cur = prev_s
    return chosen


def round_facet_for_budgets(
    model: CompactTopKModel,
    left_pt: dict[str, Any],
    right_pt: dict[str, Any],
    gamma: float,
    budgets: list[int],
    scale_ref: float = 1.0,
) -> dict[int, dict[str, Any]]:
    """Lift-Once conformal cycle decomposition + Cycle Subset-Sum DP for a facet (L, R)."""
    s_L = int(left_pt["swaps"])
    s_R = int(right_pt["swaps"])
    if not budgets:
        return {}

    t0 = time.perf_counter()
    f_minus = lift_schedule_to_dag_flow(left_pt["schedule"])
    f_plus = lift_schedule_to_dag_flow(right_pt["schedule"])
    _verify_flow_conservation(f_minus, model.K)
    _verify_flow_conservation(f_plus, model.K)

    cycles = conformal_cycle_decomposition(f_minus, f_plus, model, gamma=gamma, scale_ref=scale_ref)
    dp = build_cycle_subset_sum_table(cycles)
    sorted_s = [s_L + d for d in dp["sorted_deltas"]]
    # Ensure endpoints s_L and s_R are always present.
    assert s_L in sorted_s and s_R in sorted_s, f"Endpoints ({s_L}, {s_R}) missing from DP reachable set"
    v_fee_gamma = float(left_pt["value"]) - float(gamma) * s_L

    results: dict[int, dict[str, Any]] = {}
    schedule_cache: dict[int, tuple[np.ndarray, float, int]] = {}

    for B in budgets:
        # Largest reachable s_le <= B and smallest reachable s_ge >= B.
        s_le = max(s for s in sorted_s if s <= B)
        s_ge = min(s for s in sorted_s if s >= B)
        if s_le not in schedule_cache:
            idxs = reconstruct_subset(dp, s_le - s_L)
            f_sel = _apply_cycles_to_flow(f_minus, cycles, idxs)
            _verify_flow_conservation(f_sel, model.K)
            sched, self_sw = flow_to_schedule(f_sel, model.T, model.Z)
            if gamma > 0 and self_sw > 0:
                raise AssertionError(f"Rounded schedule has {self_sw} self-swaps at gamma={gamma} > 0")
            verify_schedule_feasibility(sched, model.initial, model.cap, budget=B)
            val = model.eval_value(sched)
            schedule_cache[s_le] = (sched, val, self_sw)
        else:
            sched, val, self_sw = schedule_cache[s_le]
            if s_le > B:
                raise AssertionError("Budget violation")

        ub = v_fee_gamma + float(gamma) * B
        gap = max(0.0, ub - val)
        results[B] = {
            "B": int(B),
            "schedule": sched,
            "value": val,
            "swaps": int(s_le),
            "s_ge": int(s_ge),
            "soft_budget_dev": int(min(B - s_le, s_ge - B)),
            "ub_weak_dual": ub,
            "certified_gap": gap,
            "gamma_left": float(gamma),
            "self_swaps": int(self_sw),
            "max_pos_ds": int(dp["max_pos_ds"]),
            "max_abs_ds": int(dp["max_abs_ds"]),
            "n_cycles": int(dp["n_cycles"]),
            "facet_lift_dp_s": 0.0,
        }
    elapsed = time.perf_counter() - t0
    if budgets:
        results[budgets[0]]["facet_lift_dp_s"] = elapsed
    return results


# ---------------------------------------------------------------------------
# Eisner-Severance Full-Frontier & Single-B Algorithms (Algorithm 1)
# ---------------------------------------------------------------------------

def solve_full_frontier(
    model: CompactTopKModel,
    eps_rel: float = EPS_REL,
    round_all_B: bool = True,
    backend: str = "highspy",
) -> dict[str, Any]:
    """Trace the exact concave frontier V_LP(B) via Eisner-Severance + Lift-Once DP."""
    t_total0 = time.perf_counter()
    lp_solve_s = 0.0
    lp_setup_s = 0.0
    total_lp_iters = 0
    n_lp_solves = 0

    if backend == "highspy":
        plp = model.make_persistent_lp()
        lp_setup_s = plp.setup_s
        _solve_lp = plp.solve
    elif backend == "scipy":
        _solve_lp = model.solve_tu_lp
    else:
        raise ValueError(f"Unknown backend: {backend!r}")

    left0 = {
        "schedule": model.static_schedule,
        "value": model.static_value,
        "swaps": 0,
    }
    right0 = _solve_lp(gamma=0.0)
    lp_solve_s += right0["solve_s"]
    total_lp_iters += int(right0.get("simplex_iters", 0))
    n_lp_solves += 1

    scale_ref = max(1.0, abs(right0["value"]))
    eps_tol = eps_rel * scale_ref

    breakpoints: dict[int, dict[str, Any]] = {0: left0}
    max_b = model.m * model.cap

    if right0["swaps"] > 0 and (right0["value"] - left0["value"]) > eps_tol:
        breakpoints[int(right0["swaps"])] = right0
        stack: list[tuple[int, int]] = [(0, int(right0["swaps"]))]
        exact_facets: list[tuple[int, int, float]] = []

        while stack:
            s_L, s_R = stack.pop()
            p_L = breakpoints[s_L]
            p_R = breakpoints[s_R]
            if s_R - s_L <= 1:
                slope = (p_R["value"] - p_L["value"]) / float(s_R - s_L)
                exact_facets.append((s_L, s_R, slope))
                continue
            gamma_mid = (p_R["value"] - p_L["value"]) / float(s_R - s_L)
            if gamma_mid <= 0.0:
                exact_facets.append((s_L, s_R, 0.0))
                continue
            p_M = _solve_lp(gamma=gamma_mid)
            lp_solve_s += p_M["solve_s"]
            total_lp_iters += int(p_M.get("simplex_iters", 0))
            n_lp_solves += 1

            gain = (p_M["value"] - gamma_mid * p_M["swaps"]) - (p_L["value"] - gamma_mid * s_L)
            s_M = int(p_M["swaps"])
            if gain > eps_tol and s_L < s_M < s_R:
                breakpoints[s_M] = p_M
                stack.append((s_M, s_R))
                stack.append((s_L, s_M))
            else:
                exact_facets.append((s_L, s_R, gamma_mid))
        exact_facets.sort(key=lambda x: x[0])
    else:
        exact_facets = []

    bp_keys = sorted(breakpoints.keys())
    s_max = bp_keys[-1]

    # Exact V_LP(B) and left-derivative shadow price gamma^-_left(B) for all B in [0, max_b].
    v_lp = np.empty(max_b + 1, dtype=np.float64)
    gamma_left = np.zeros(max_b + 1, dtype=np.float64)
    v_lp[0] = breakpoints[0]["value"]
    gamma_left[0] = float("nan")  # undefined at B=0 (no 0th swap)
    for (s_L, s_R, slope) in exact_facets:
        p_L = breakpoints[s_L]
        for B in range(s_L + 1, s_R + 1):
            v_lp[B] = p_L["value"] + slope * (B - s_L)
            gamma_left[B] = slope
    for B in range(s_max + 1, max_b + 1):
        v_lp[B] = breakpoints[s_max]["value"]
        gamma_left[B] = 0.0

    # Lift-Once rounding across every exact facet with interior integer budgets.
    rounded: dict[int, dict[str, Any]] = {}
    lift_dp_s = 0.0
    max_cycle_ds = 0
    max_soft_dev = 0
    t_dp0 = time.perf_counter()

    # Exact breakpoint entries (gap == 0 directly).
    for s_bp in bp_keys:
        p = breakpoints[s_bp]
        rounded[s_bp] = {
            "B": int(s_bp),
            "schedule": p["schedule"],
            "value": float(p["value"]),
            "swaps": int(s_bp),
            "s_ge": int(s_bp),
            "soft_budget_dev": 0,
            "ub_weak_dual": float(p["value"]),
            "certified_gap": 0.0,
            "gamma_left": float(gamma_left[s_bp]) if s_bp > 0 else float("nan"),
            "self_swaps": 0,
            "max_pos_ds": 0,
            "max_abs_ds": 0,
            "n_cycles": 0,
        }

    if round_all_B:
        for (s_L, s_R, slope) in exact_facets:
            interior = list(range(s_L + 1, s_R))
            if not interior:
                continue
            facet_res = round_facet_for_budgets(
                model,
                breakpoints[s_L],
                breakpoints[s_R],
                gamma=slope,
                budgets=interior,
                scale_ref=scale_ref,
            )
            for B, entry in facet_res.items():
                rounded[B] = entry
                if entry["max_pos_ds"] > max_cycle_ds:
                    max_cycle_ds = entry["max_pos_ds"]
                if entry["soft_budget_dev"] > max_soft_dev:
                    max_soft_dev = entry["soft_budget_dev"]
        # Budgets above s_max reuse s_max optimal schedule (gap == 0).
        p_max = breakpoints[s_max]
        for B in range(s_max + 1, max_b + 1):
            rounded[B] = {
                "B": int(B),
                "schedule": p_max["schedule"],
                "value": float(p_max["value"]),
                "swaps": int(s_max),
                "s_ge": int(s_max),
                "soft_budget_dev": 0,
                "ub_weak_dual": float(p_max["value"]),
                "certified_gap": 0.0,
                "gamma_left": 0.0,
                "self_swaps": 0,
                "max_pos_ds": 0,
                "max_abs_ds": 0,
                "n_cycles": 0,
            }

    lift_dp_s = time.perf_counter() - t_dp0
    total_s = time.perf_counter() - t_total0
    return {
        "breakpoints": [(s, float(breakpoints[s]["value"]), breakpoints[s]["schedule"]) for s in bp_keys],
        "facets": exact_facets,
        "v_lp": v_lp,
        "gamma_left": gamma_left,
        "rounded": rounded,
        "s_max": int(s_max),
        "n_breakpoints": len(bp_keys),
        "n_lp_solves": int(n_lp_solves),
        "total_lp_iters": int(total_lp_iters),
        "mean_lp_iters": float(total_lp_iters / n_lp_solves) if n_lp_solves > 0 else 0.0,
        "build_s": float(model.build_s),
        "lp_setup_s": float(lp_setup_s),
        "lp_solve_s": float(lp_solve_s),
        "lift_dp_s": float(lift_dp_s),
        "total_s": float(total_s),
        "max_cycle_ds": int(max_cycle_ds),
        "max_soft_dev": int(max_soft_dev),
        "backend": backend,
    }


def solve_single_B(
    model: CompactTopKModel,
    b_sw: int,
    eps_rel: float = EPS_REL,
    backend: str = "highspy",
) -> dict[str, Any]:
    """Targeted Eisner-Severance chord-splitting for a single integer budget b_sw."""
    t0 = time.perf_counter()
    lp_solve_s = 0.0
    n_lp_solves = 0
    B = int(b_sw)
    if B <= 0:
        return {
            "B": 0,
            "schedule": model.static_schedule,
            "value": model.static_value,
            "swaps": 0,
            "ub_weak_dual": model.static_value,
            "certified_gap": 0.0,
            "gamma_left": float("nan"),
            "n_lp_solves": 0,
            "total_s": time.perf_counter() - t0,
        }

    if backend == "highspy":
        _solve_lp = model.make_persistent_lp().solve
    elif backend == "scipy":
        _solve_lp = model.solve_tu_lp
    else:
        raise ValueError(f"Unknown backend: {backend!r}")

    p_L = {"schedule": model.static_schedule, "value": model.static_value, "swaps": 0}
    p_R = _solve_lp(gamma=0.0)
    lp_solve_s += p_R["solve_s"]
    n_lp_solves += 1

    scale_ref = max(1.0, abs(p_R["value"]))
    eps_tol = eps_rel * scale_ref

    if B >= int(p_R["swaps"]) or (p_R["value"] - p_L["value"]) <= eps_tol:
        return {
            "B": B,
            "schedule": p_R["schedule"],
            "value": float(p_R["value"]),
            "swaps": int(p_R["swaps"]),
            "ub_weak_dual": float(p_R["value"]),
            "certified_gap": 0.0,
            "gamma_left": 0.0,
            "n_lp_solves": n_lp_solves,
            "lp_solve_s": lp_solve_s,
            "total_s": time.perf_counter() - t0,
        }

    while True:
        s_L, s_R = int(p_L["swaps"]), int(p_R["swaps"])
        gamma_mid = (p_R["value"] - p_L["value"]) / float(s_R - s_L)
        p_M = _solve_lp(gamma=gamma_mid)
        lp_solve_s += p_M["solve_s"]
        n_lp_solves += 1
        s_M = int(p_M["swaps"])
        gain = (p_M["value"] - gamma_mid * s_M) - (p_L["value"] - gamma_mid * s_L)
        if gain <= eps_tol or not (s_L < s_M < s_R):
            res = round_facet_for_budgets(model, p_L, p_R, gamma=gamma_mid, budgets=[B], scale_ref=scale_ref)[B]
            res["n_lp_solves"] = n_lp_solves
            res["lp_solve_s"] = lp_solve_s
            res["total_s"] = time.perf_counter() - t0
            return res
        if s_M == B:
            return {
                "B": B,
                "schedule": p_M["schedule"],
                "value": float(p_M["value"]),
                "swaps": s_M,
                "ub_weak_dual": float(p_M["value"]),
                "certified_gap": 0.0,
                "gamma_left": float(gamma_mid),
                "n_lp_solves": n_lp_solves,
                "lp_solve_s": lp_solve_s,
                "total_s": time.perf_counter() - t0,
            }
        if s_M < B:
            p_L = p_M
        else:
            p_R = p_M
