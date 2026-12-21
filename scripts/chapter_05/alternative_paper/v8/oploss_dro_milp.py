"""Shared V8 MILP solvers for OpLoss-DRO, Error-DRO, ConstCost, PureDiagL1, Nominal.

Does NOT modify v5/, v6/, v7/, or main.tex. Uses additive residuals e_add = y - y_hat
exclusively (no M1/M2 multiplicative shocks). All variables obey locked V8 swap units:
  s_t = sum_z a_{z,t} = sum_z r_{z,t} <= cap
  B_sw = sum_{t=1}^{T-1} sum_z a_{z,t} <= budget
"""
from __future__ import annotations

import math
import time
from typing import Any

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import coo_matrix

from stable_topk.metrics_v8 import compute_sigma_l1


def compute_ex_ante_error_penalty(
    schedule: np.ndarray, residuals: np.ndarray, beta: float
) -> float:
    sched = np.asarray(schedule, dtype=np.float64)
    res = np.asarray(residuals, dtype=np.float64)
    diff = sched[1:] - sched[:-1]
    abs_diff = np.abs(diff)
    xi = np.einsum("mtz,tz->mt", res[:, 1:, :], diff)
    joint = float(np.maximum(0.0, -xi).mean(axis=0).sum())
    sigma = compute_sigma_l1(res)[1:]
    diag = float((sigma * abs_diff).sum())
    return (1.0 - beta) * joint + beta * diag


def compute_ex_ante_oploss_penalty(
    schedule: np.ndarray, forecast: np.ndarray, residuals: np.ndarray, beta: float
) -> float:
    sched = np.asarray(schedule, dtype=np.float64)
    w = np.asarray(forecast, dtype=np.float64)
    res = np.asarray(residuals, dtype=np.float64)
    diff = sched[1:] - sched[:-1]
    abs_diff = np.abs(diff)
    y_scen = w[None, 1:, :] + res[:, 1:, :]
    gain = np.einsum("mtz,tz->mt", y_scen, diff)
    joint = float(np.maximum(0.0, -gain).mean(axis=0).sum())
    sigma = compute_sigma_l1(res)[1:]
    diag = float((sigma * abs_diff).sum())
    return (1.0 - beta) * joint + beta * diag


def _is_certified(res: Any, tol: float = 1e-8, abs_tol: float = 1e-5) -> bool:
    gap = getattr(res, "mip_gap", None)
    bound = getattr(res, "mip_dual_bound", None)
    val = getattr(res, "fun", None)
    return bool(
        res is not None
        and res.status == 0
        and res.x is not None
        and gap is not None
        and bound is not None
        and val is not None
        and np.isfinite([gap, bound, val]).all()
        and float(gap) <= tol
        and abs(float(val) - float(bound)) <= max(abs_tol, tol * abs(float(val)))
    )


def solve_risk_milp(
    w: np.ndarray,
    res: np.ndarray,
    k: int,
    cap: int,
    budget: int,
    init: np.ndarray,
    *,
    mode: str,  # "nominal" | "const_cost" | "error_dro" | "oploss_dro"
    lam: float = 0.0,
    beta: float = 0.25,
    gamma: float = 0.0,
    time_limit: float = 45.0,
    mip_rel_gap: float = 0.0,
    lex_churn_eps: float = 1e-6,
    active_top_n: int | None = None,
    allow_incumbent_on_timeout: bool = True,
) -> dict[str, Any]:
    """Solve any of the full-horizon V8 MILP variants on additive residuals.

    When `active_top_n` is set (e.g., 25 for fast Tuning grid screening), restricts
    binary variables to the union of `init` and the hourly top-N forecast zones,
    then lifts the schedule back to (T, Z). Benchmark runs use `active_top_n=None`.
    """
    w_full = np.asarray(w, dtype=np.float64)
    res_full = np.asarray(res, dtype=np.float64)
    init_full = np.asarray(init, dtype=bool)
    horizon_full, zones_full = w_full.shape
    if active_top_n is not None and active_top_n < zones_full:
        act_set = set(np.flatnonzero(init_full).tolist())
        for t in range(horizon_full):
            act_set.update(np.argsort(-w_full[t], kind="stable")[:active_top_n].tolist())
        act = np.array(sorted(act_set), dtype=int)
        sub = solve_risk_milp(
            w_full[:, act],
            res_full[:, :, act],
            k,
            cap,
            budget,
            init_full[act],
            mode=mode,
            lam=lam,
            beta=beta,
            gamma=gamma,
            time_limit=time_limit,
            mip_rel_gap=mip_rel_gap,
            lex_churn_eps=lex_churn_eps,
            active_top_n=None,
            allow_incumbent_on_timeout=allow_incumbent_on_timeout,
        )
        if sub["schedule"] is not None:
            full_sched = np.zeros((horizon_full, zones_full), dtype=bool)
            full_sched[:, act] = sub["schedule"]
            sub["schedule"] = full_sched
        sub["active_zones"] = int(len(act))
        return sub

    w_arr = w_full
    res_arr = res_full
    init_arr = init_full
    horizon, zones = w_arr.shape
    m_scen = res_arr.shape[0]
    sigma = compute_sigma_l1(res_arr)

    if mode not in {"nominal", "const_cost", "error_dro", "oploss_dro"}:
        raise ValueError(f"Unknown mode={mode}")

    nx = horizon * zones
    na = (horizon - 1) * zones
    use_u = mode in {"error_dro", "oploss_dro"} and lam > 0.0 and beta < 1.0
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
        bx = t * zones
        px = (t - 1) * zones
        ba = nx + (t - 1) * zones
        for z in range(zones):
            add_row([(ba + z, 1.0), (bx + z, -1.0), (px + z, 1.0)], 0.0, np.inf)
            add_row([(ba + z, 1.0), (bx + z, -1.0)], -np.inf, 0.0)
            add_row([(ba + z, 1.0), (px + z, 1.0)], -np.inf, 1.0)
        add_row([(ba + z, 1.0) for z in range(zones)], -np.inf, float(cap))

    add_row([(nx + i, 1.0) for i in range(na)], -np.inf, float(budget))

    if use_u:
        r_cursor = len(lower)
        row_blocks, col_blocks, val_blocks = [], [], []
        for s in range(m_scen):
            for t_idx in range(horizon - 1):
                t = t_idx + 1
                g_vec = res_arr[s, t, :] if mode == "error_dro" else (w_arr[t, :] + res_arr[s, t, :])
                nz = np.flatnonzero(g_vec)
                u_col = nx + na + s * (horizon - 1) + t_idx
                c_arr = np.empty(1 + 2 * len(nz), dtype=np.int64)
                v_arr = np.empty(1 + 2 * len(nz), dtype=np.float64)
                c_arr[0] = u_col
                v_arr[0] = 1.0
                if len(nz) > 0:
                    c_arr[1 : 1 + len(nz)] = t * zones + nz
                    v_arr[1 : 1 + len(nz)] = g_vec[nz]
                    c_arr[1 + len(nz) :] = (t - 1) * zones + nz
                    v_arr[1 + len(nz) :] = -g_vec[nz]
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
    lb[:zones] = init_arr.astype(np.float64)
    ub[:zones] = init_arr.astype(np.float64)
    if use_u:
        ub[nx + na :] = np.inf

    integrality = np.ones(nvar, dtype=np.int8)
    if use_u:
        integrality[nx + na :] = 0

    c_x = -w_arr.copy()
    c_a = np.zeros((horizon - 1, zones), dtype=np.float64)
    if mode == "const_cost" and gamma > 0.0:
        c_a += float(gamma)
    elif mode in {"error_dro", "oploss_dro"} and lam > 0.0 and beta > 0.0:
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
    solve_obj = objective.copy()
    if lex_churn_eps > 0.0:
        solve_obj[nx : nx + na] += float(lex_churn_eps)

    t0 = time.perf_counter()
    result = milp(
        solve_obj,
        integrality=integrality,
        bounds=Bounds(lb, ub),
        constraints=LinearConstraint(matrix, lower, upper),
        options={"time_limit": float(time_limit), "mip_rel_gap": float(mip_rel_gap)},
    )
    elapsed = time.perf_counter() - t0
    certified = _is_certified(result)
    has_incumbent = result.x is not None and result.fun is not None
    if not has_incumbent:
        return {
            "schedule": None,
            "certified": False,
            "timed_out": bool(result.status == 1),
            "status": int(result.status),
            "gap": float("nan"),
            "runtime": elapsed,
            "nodes": int(getattr(result, "mip_node_count", 0) or 0),
        }
    if not certified and not allow_incumbent_on_timeout:
        raise RuntimeError(f"Uncertified MILP mode={mode}: status={result.status} gap={getattr(result,'mip_gap',None)}")

    x_mat = np.asarray(result.x[:nx], dtype=np.float64).reshape(horizon, zones)
    sched = x_mat >= 0.5
    gap = getattr(result, "mip_gap", None)
    return {
        "schedule": sched,
        "certified": bool(certified),
        "timed_out": bool(not certified),
        "status": int(result.status),
        "gap": float(gap) if gap is not None and math.isfinite(float(gap)) else float("nan"),
        "runtime": elapsed,
        "nodes": int(getattr(result, "mip_node_count", 0) or 0),
    }


def load_panel_strict_window(
    panel_path: str,
    start_date: str,
    end_date_exclusive: str,
    zones: tuple[int, ...] = tuple(range(1, 264)),
) -> dict[Any, np.ndarray]:
    """Load complete 24x263 daily matrices with pushdown filter strictly < end_date_exclusive."""
    import pandas as pd
    import pyarrow.parquet as pq

    end_ts = pd.Timestamp(end_date_exclusive)
    start_ts = pd.Timestamp(start_date)
    tbl = pq.read_table(
        panel_path,
        columns=["local_timestamp", "zone_id", "snapshot_count"],
        filters=[
            ("local_timestamp", ">=", start_ts),
            ("local_timestamp", "<", end_ts),
        ],
    )
    df = tbl.to_pandas()
    df["local_timestamp"] = pd.to_datetime(df["local_timestamp"])
    assert df["local_timestamp"].max() < end_ts, "Filter leak detected!"
    df["day"] = df["local_timestamp"].dt.normalize()
    df["hour"] = df["local_timestamp"].dt.hour
    daily: dict[pd.Timestamp, np.ndarray] = {}
    for d, g in df.groupby("day", sort=True):
        mat = g.pivot(index="hour", columns="zone_id", values="snapshot_count").reindex(
            index=range(24), columns=list(zones)
        )
        if mat.shape != (24, len(zones)) or mat.isna().any().any():
            continue
        daily[pd.Timestamp(d).normalize()] = mat.to_numpy(dtype=np.float64)
    return daily


def build_f2_bundles(
    daily: dict[Any, np.ndarray],
    origins: list[Any],
    *,
    m_windows: tuple[int, ...] = (28,),
    r8_lags: tuple[int, ...] = (14, 21, 28, 35),
    r8_cutoff_days: int = 8,
) -> list[dict[str, Any]]:
    """Build strictly causal R8 F2 forecasts and trailing cross-sectional residual banks."""
    import pandas as pd

    # Precompute F2-R8 residuals for all eligible days present in `daily`
    res_map: dict[pd.Timestamp, np.ndarray] = {}
    for s in sorted(daily):
        lags = [s - pd.Timedelta(days=L) for L in r8_lags]
        if all(L in daily for L in lags):
            f2_s = np.mean([daily[L] for L in lags], axis=0)
            res_map[s] = daily[s] - f2_s
    sorted_res_days = sorted(res_map)

    bundles = []
    for d in origins:
        ts = pd.Timestamp(d).normalize()
        lags = [ts - pd.Timedelta(days=L) for L in r8_lags]
        if not all(L in daily for L in lags):
            raise RuntimeError(f"Missing F2-R8 lag for origin {ts.date()}")
        w = np.mean([daily[L] for L in lags], axis=0)
        cutoff = ts - pd.Timedelta(days=r8_cutoff_days)
        eligible = [s for s in sorted_res_days if s <= cutoff]
        if len(eligible) < max(m_windows):
            raise RuntimeError(f"Insufficient R8 residual days for {ts.date()}: {len(eligible)}")
        assert all(s + pd.Timedelta(days=r8_cutoff_days) <= ts for s in eligible), "R8 leak!"
        res_by_m = {m: np.stack([res_map[s] for s in eligible[-m:]], axis=0) for m in m_windows}
        bundles.append(
            {
                "origin": ts.date().isoformat(),
                "w": w,
                "y": daily[ts],
                "res_by_m": res_by_m,
            }
        )
    return bundles
