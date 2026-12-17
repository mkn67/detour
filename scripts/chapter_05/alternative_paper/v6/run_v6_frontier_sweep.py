#!/usr/bin/env python3
"""V6 Stage 1: Full 6-Family Pareto Frontier Sweep on HVFHV D2 & Yellow Taxi.

Post-hoc frontier & mechanism audit under PROTOCOL_V6_FRONTIER_FROZEN.md:
  1. Swap-Risk MILP (beta=0.25, M=28) across lam in {0, 0.1, 0.25, 0.5, 0.75, 1.0, 1.5, 2.0}
  2. Pure Diag L1 (beta=1.0, M=28) across lam_diag = lam / (2*sqrt(2))
  3. Pure SAA (beta=0.0, M=28) across lam in {0, 0.1, 0.25, 0.5, 0.75, 1.0, 1.5, 2.0}
  4. ConstCost MILP across gamma in {0, 5, 10, 15, 20, 30, 50, 80}
  5. Proportional ConstCost MILP across kappa in {0.01, 0.02, 0.05, 0.08, 0.12, 0.20}
  6. Simple Baselines: Greedy Cap-1/2/3 & Hysteresis Greedy (tau in {0, 5, 10, 15, 20, 30, 50, 80})

Outputs under data/benchmarks/alternative_pickup_hotspots/v6/frontier_20261217/:
  - v6_frontier_grid.csv
  - v6_matched_churn_contrasts.csv
  - v6_frontier_summary.json
  - schedules_{hvfhv_d2,yellow_taxi}.npz
"""
from __future__ import annotations

import concurrent.futures
import hashlib
import json
import math
import multiprocessing as mp
import os
import sys
import time
from pathlib import Path
from typing import Any

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")

import numpy as np
import pandas as pd
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import coo_matrix

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[3]
V3_SCRIPTS = HERE.parent / "v3"
V4_SCRIPTS = HERE.parent / "v4"
V5_SCRIPTS = HERE.parent / "v5"
sys.path.insert(0, str(V3_SCRIPTS))
sys.path.insert(0, str(V4_SCRIPTS))
sys.path.insert(0, str(V5_SCRIPTS))

import decision_certified  # noqa: E402
from run_wp_a2_estimand2 import (  # noqa: E402
    exact_sign_flip_p,
    make_contiguous_blocks,
    mbb_ci,
)
from run_wp_a3_swap_risk import (  # noqa: E402
    build_f2_residual_history,
    load_complete_daily_panel,
)
from swap_risk_milp import (  # noqa: E402
    _cert_single,
    compute_ex_ante_penalty,
    compute_ex_post_downside,
    is_certified,
    optimize_swap_risk,
)

PROTOCOL_JSON = (
    REPO_ROOT
    / "chapters/05_conclusion_future_work/alternative_paper/v6/protocol_v6_frontier_frozen.json"
)
HVFHV_PANEL = (
    REPO_ROOT
    / "data/benchmarks/alternative_pickup_hotspots/v3/stage_d_panel_20261130_01/panel.parquet"
)
YELLOW_PANEL = REPO_ROOT / "dist/compact_panels/yellow_2026_01_09_panel.parquet"
OUTPUT_ROOT = (
    REPO_ROOT / "data/benchmarks/alternative_pickup_hotspots/v6/frontier_20261217"
)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def hysteresis_greedy(
    weights: np.ndarray,
    k: int,
    cap: int,
    initial: np.ndarray,
    tau: float,
    budget: int | None = None,
) -> np.ndarray:
    """Greedy Cap-c that only executes swap if w[t, add] - w[t, rem] > tau."""
    w = np.asarray(weights, dtype=np.float64)
    horizon, zones = w.shape
    selected = set(np.flatnonzero(initial).tolist())
    remaining = cap * max(0, horizon - 1) if budget is None else int(budget)
    schedule = np.zeros((horizon, zones), dtype=bool)
    schedule[0, list(selected)] = True
    for t in range(1, horizon):
        incoming = sorted(
            (z for z in range(zones) if z not in selected),
            key=lambda z: (-w[t, z], z),
        )
        outgoing = sorted(selected, key=lambda z: (w[t, z], -z))
        for add, remove in list(zip(incoming, outgoing))[: min(cap, remaining)]:
            if w[t, add] - w[t, remove] <= tau:
                break
            selected.remove(remove)
            selected.add(add)
            remaining -= 1
        schedule[t, list(selected)] = True
    return schedule


def optimize_weighted_cost_milp(
    w: np.ndarray,
    k: int,
    cap: int,
    budget: int,
    init: np.ndarray,
    add_cost_matrix: np.ndarray,
    *,
    time_limit: float = 30.0,
    mip_rel_gap: float = 0.0,
    lex_churn_eps: float = 1e-6,
    active_top_n: int | None = None,
) -> tuple[Any, np.ndarray | None]:
    """Solve max sum w*x - sum(add_cost * a) over X(I, k, cap, budget) with lex churn tie-break."""
    w_arr = np.asarray(w, dtype=np.float64)
    c_mat = np.asarray(add_cost_matrix, dtype=np.float64)
    horizon, zones = w_arr.shape
    assert c_mat.shape == (horizon - 1, zones)

    if active_top_n is not None and active_top_n < zones:
        act_set = set(np.flatnonzero(init).tolist())
        for t in range(horizon):
            act_set.update(np.argsort(-w_arr[t], kind="stable")[:active_top_n].tolist())
        act = np.array(sorted(act_set), dtype=int)
        r, sub = optimize_weighted_cost_milp(
            w_arr[:, act],
            k,
            cap,
            budget,
            init[act],
            c_mat[:, act],
            time_limit=time_limit,
            mip_rel_gap=mip_rel_gap,
            lex_churn_eps=lex_churn_eps,
            active_top_n=None,
        )
        if sub is None:
            return r, None
        full = np.zeros((horizon, zones), dtype=bool)
        full[:, act] = sub
        return r, full

    nx = horizon * zones
    na = (horizon - 1) * zones
    nvar = nx + na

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
    matrix = coo_matrix(
        (np.asarray(vals, dtype=np.float64), (np.asarray(rows, dtype=np.int64), np.asarray(cols, dtype=np.int64))),
        shape=(len(lower), nvar),
    ).tocsc()

    lb = np.zeros(nvar, dtype=np.float64)
    ub = np.ones(nvar, dtype=np.float64)
    lb[:zones] = init.astype(np.float64)
    ub[:zones] = init.astype(np.float64)
    integrality = np.ones(nvar, dtype=np.int8)

    c_x = -w_arr.ravel()
    c_a = c_mat.ravel() + float(lex_churn_eps)
    obj = np.concatenate([c_x, c_a])

    res = milp(
        obj,
        integrality=integrality,
        bounds=Bounds(lb, ub),
        constraints=LinearConstraint(matrix, lower, upper),
        options={"time_limit": time_limit, "mip_rel_gap": mip_rel_gap},
    )
    if not _cert_single(res):
        return res, None
    x_val = res.x[:nx].reshape(horizon, zones)
    sched = np.rint(x_val).astype(bool)
    return res, sched


def _build_configs(spec: dict[str, Any]) -> list[dict[str, Any]]:
    g = spec["grids"]
    cfgs: list[dict[str, Any]] = []
    # Shared Nominal MILP anchor
    cfgs.append({"config_id": "Nominal_MILP", "family": "Nominal", "param_name": "lam", "param_val": 0.0})

    for lam in g["swap_risk_beta025_lam"]:
        if lam == 0.0:
            continue
        cfgs.append({"config_id": f"SwapRisk_lam{lam:g}", "family": "SwapRisk_b025", "param_name": "lam", "param_val": float(lam)})

    sqrt8 = 2.0 * math.sqrt(2.0)
    for lam in g["pure_diag_l1_beta100_lam_equiv"]:
        if lam == 0.0:
            continue
        cfgs.append({
            "config_id": f"PureDiagL1_lam{lam:g}",
            "family": "PureDiagL1_b100",
            "param_name": "lam_equiv",
            "param_val": float(lam),
            "lam_diag": float(lam) / sqrt8,
        })

    for lam in g["pure_saa_beta000_lam"]:
        if lam == 0.0:
            continue
        cfgs.append({"config_id": f"PureSAA_lam{lam:g}", "family": "PureSAA_b000", "param_name": "lam", "param_val": float(lam)})

    for gamma in g["const_cost_gamma"]:
        if gamma == 0.0:
            continue
        cfgs.append({"config_id": f"ConstCost_g{gamma:g}", "family": "ConstCost", "param_name": "gamma", "param_val": float(gamma)})

    for kappa in g["proportional_const_cost_kappa"]:
        cfgs.append({"config_id": f"PropCost_k{kappa:g}", "family": "PropConstCost", "param_name": "kappa", "param_val": float(kappa)})

    for cap in g["greedy_caps"]:
        cfgs.append({"config_id": f"Greedy_Cap{cap}", "family": "GreedyCap", "param_name": "cap", "param_val": float(cap)})

    for tau in g["hysteresis_tau"]:
        if tau == 0.0:
            continue
        cfgs.append({"config_id": f"Hysteresis_t{tau:g}", "family": "Hysteresis", "param_name": "tau", "param_val": float(tau)})

    return cfgs


def _eval_schedule_metrics(sched: np.ndarray, w: np.ndarray, y: np.ndarray) -> dict[str, Any]:
    added = np.logical_and(sched[1:], ~sched[:-1])
    removed = np.logical_and(~sched[1:], sched[:-1])
    diff = added.astype(np.int32) - removed.astype(np.int32)
    sw_hr = added.any(axis=1)
    eg = (w[1:] * diff).sum(axis=1)
    rg = (y[1:] * diff).sum(axis=1)
    neg_hours = int(np.logical_and(sw_hr, rg < 0).sum())
    return {
        "covered_pickups": float((y * sched).sum()),
        "total_pickups": float(y.sum()),
        "churn": int(added.sum()),
        "swap_hours": int(sw_hr.sum()),
        "neg_hours": neg_hours,
        "exp_gain_sum": float(eg[sw_hr].sum()),
        "real_gain_sum": float(rg[sw_hr].sum()),
    }


def _solve_day_worker(task: tuple) -> dict[str, Any]:
    origin, w, y, res_28, configs = task
    k, cap = 10, 2
    init = np.zeros(w.shape[1], dtype=bool)
    init[np.argsort(-w[0], kind="stable")[:k]] = True
    g2_sched = decision_certified.greedy(w, k, cap, initial=init)
    budget = decision_certified.churn(g2_sched)

    day_metrics: dict[str, Any] = {}
    day_scheds: dict[str, np.ndarray] = {}

    for cfg in configs:
        cid = cfg["config_id"]
        fam = cfg["family"]
        cert = True
        timed_out = False
        pred_p, real_d = 0.0, 0.0

        if fam == "Nominal":
            r, sched = optimize_weighted_cost_milp(
                w, k, cap, budget, init, np.zeros((w.shape[0] - 1, w.shape[1])),
                time_limit=30.0, lex_churn_eps=1e-6, active_top_n=None,
            )
            cert = is_certified(r, sched)
        elif fam == "SwapRisk_b025":
            lam = cfg["param_val"]
            r, sched = optimize_swap_risk(
                w, res_28, k, cap, budget, init,
                lam=lam, beta=0.25, time_limit=45.0, lex_churn_eps=1e-6,
                active_top_n=35, allow_incumbent_on_timeout=True,
            )
            cert = is_certified(r, sched)
            if sched is None:
                raise RuntimeError(f"{cid} returned no incumbent on {origin}")
            timed_out = not cert
            pred_p = compute_ex_ante_penalty(sched, res_28, 0.25)
            real_d = compute_ex_post_downside(sched, y - w)
        elif fam == "PureDiagL1_b100":
            lam_d = cfg["lam_diag"]
            r, sched = optimize_swap_risk(
                w, res_28, k, cap, budget, init,
                lam=lam_d, beta=1.0, time_limit=30.0, lex_churn_eps=1e-6,
                active_top_n=None,
            )
            cert = is_certified(r, sched)
            pred_p = compute_ex_ante_penalty(sched, res_28, 1.0)
            real_d = compute_ex_post_downside(sched, y - w)
        elif fam == "PureSAA_b000":
            lam = cfg["param_val"]
            r, sched = optimize_swap_risk(
                w, res_28, k, cap, budget, init,
                lam=lam, beta=0.0, time_limit=20.0, lex_churn_eps=1e-6,
                active_top_n=35, allow_incumbent_on_timeout=True,
            )
            cert = is_certified(r, sched)
            if sched is None:
                # Fallback to Nominal if HiGHS found no integer feasible within 20s
                sched = day_scheds["Nominal_MILP"]
                cert = False
            timed_out = not cert
            pred_p = compute_ex_ante_penalty(sched, res_28, 0.0)
            real_d = compute_ex_post_downside(sched, y - w)
        elif fam == "ConstCost":
            gamma = cfg["param_val"]
            cost_mat = np.full((w.shape[0] - 1, w.shape[1]), gamma, dtype=np.float64)
            r, sched = optimize_weighted_cost_milp(
                w, k, cap, budget, init, cost_mat,
                time_limit=30.0, lex_churn_eps=1e-6, active_top_n=None,
            )
            cert = is_certified(r, sched)
        elif fam == "PropConstCost":
            kappa = cfg["param_val"]
            cost_mat = kappa * w[1:, :]
            r, sched = optimize_weighted_cost_milp(
                w, k, cap, budget, init, cost_mat,
                time_limit=30.0, lex_churn_eps=1e-6, active_top_n=None,
            )
            cert = is_certified(r, sched)
        elif fam == "GreedyCap":
            c_val = int(cfg["param_val"])
            sched = g2_sched if c_val == 2 else decision_certified.greedy(w, k, c_val, initial=init)
        elif fam == "Hysteresis":
            tau = cfg["param_val"]
            sched = hysteresis_greedy(w, k, cap, init, tau=tau)
        else:
            raise ValueError(fam)

        if sched is None:
            raise RuntimeError(f"Null schedule for {cid} on {origin}")

        m = _eval_schedule_metrics(sched, w, y)
        m["certified"] = int(cert)
        m["timed_out"] = int(timed_out)
        m["ex_ante_penalty"] = float(pred_p)
        m["ex_post_downside"] = float(real_d)
        day_metrics[cid] = m
        day_scheds[cid] = sched.astype(np.uint8)

    return {
        "origin": origin,
        "total_pickups": float(y.sum()),
        "metrics": day_metrics,
        "scheds": day_scheds,
    }


def _run_dataset(
    ds_name: str,
    panel_path: Path,
    configs: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    t0 = time.perf_counter()
    print(f"[V6 Stage 1] Loading panel for {ds_name}...", flush=True)
    daily = load_complete_daily_panel(panel_path)
    res_map = build_f2_residual_history(daily)
    d2_days = [
        d for d in sorted(daily)
        if pd.Timestamp("2026-07-01") <= d <= pd.Timestamp("2026-09-30")
    ]
    assert len(d2_days) == 92, f"Expected 92 days in {ds_name}, got {len(d2_days)}"

    tasks = []
    for d in d2_days:
        w = np.mean([daily[d - pd.Timedelta(days=L)] for L in (14, 21, 28, 35)], axis=0)
        y = daily[d]
        elig = [s for s in sorted(res_map) if s <= d - pd.Timedelta(days=8)][-28:]
        assert len(elig) == 28
        res_28 = np.stack([res_map[s] for s in elig], axis=0)
        tasks.append((d.strftime("%Y-%m-%d"), w, y, res_28, configs))

    ctx = mp.get_context("spawn")
    print(f"[V6 Stage 1] Solving {len(configs)} configs x 92 days on {ds_name} (12 workers)...", flush=True)
    with concurrent.futures.ProcessPoolExecutor(max_workers=12, mp_context=ctx) as pool:
        day_results = list(pool.map(_solve_day_worker, tasks))
    day_results.sort(key=lambda r: r["origin"])
    elapsed = time.perf_counter() - t0
    print(f"[V6 Stage 1] {ds_name} finished in {elapsed:.1f}s", flush=True)

    # Save compact schedule archive
    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    cfg_ids = [c["config_id"] for c in configs]
    origins = [r["origin"] for r in day_results]
    sched_tensor = np.stack(
        [np.stack([r["scheds"][cid] for r in day_results], axis=0) for cid in cfg_ids],
        axis=0,
    )  # (C, 92, 24, 263) uint8
    np.savez_compressed(
        OUTPUT_ROOT / f"schedules_{ds_name.lower()}.npz",
        config_ids=np.array(cfg_ids),
        origins=np.array(origins),
        schedules=sched_tensor,
    )

    # Aggregate grid rows
    tot_pickups = sum(r["total_pickups"] for r in day_results)
    grid_rows: list[dict[str, Any]] = []
    for cfg in configs:
        cid = cfg["config_id"]
        cov_sum = sum(r["metrics"][cid]["covered_pickups"] for r in day_results)
        ch_sum = sum(r["metrics"][cid]["churn"] for r in day_results)
        sw_hr_sum = sum(r["metrics"][cid]["swap_hours"] for r in day_results)
        neg_sum = sum(r["metrics"][cid]["neg_hours"] for r in day_results)
        exp_sum = sum(r["metrics"][cid]["exp_gain_sum"] for r in day_results)
        real_sum = sum(r["metrics"][cid]["real_gain_sum"] for r in day_results)
        ex_ante = sum(r["metrics"][cid]["ex_ante_penalty"] for r in day_results)
        ex_post = sum(r["metrics"][cid]["ex_post_downside"] for r in day_results)
        n_cert = sum(r["metrics"][cid]["certified"] for r in day_results)
        n_to = sum(r["metrics"][cid]["timed_out"] for r in day_results)
        grid_rows.append({
            "dataset": ds_name,
            "config_id": cid,
            "family": cfg["family"],
            "param_name": cfg["param_name"],
            "param_val": cfg["param_val"],
            "n_days": len(day_results),
            "n_certified": n_cert,
            "n_timeout": n_to,
            "pooled_cov_pp": cov_sum / tot_pickups * 100.0,
            "mean_churn": ch_sum / len(day_results),
            "total_swaps": ch_sum,
            "neg_gain_all23_pct": neg_sum / (len(day_results) * 23) * 100.0,
            "neg_gain_cond_pct": (neg_sum / sw_hr_sum * 100.0) if sw_hr_sum > 0 else 0.0,
            "exp_gain_per_swap": (exp_sum / ch_sum) if ch_sum > 0 else 0.0,
            "real_gain_per_swap": (real_sum / ch_sum) if ch_sum > 0 else 0.0,
            "shortfall_pct": (1.0 - real_sum / exp_sum) * 100.0 if exp_sum > 0 else 0.0,
            "cal_ratio": (ex_ante / ex_post) if ex_post > 0 else None,
        })

    return day_results, grid_rows


def _paired_contrast(
    ds_name: str,
    target_churn: float,
    lhs_id: str,
    rhs_id: str,
    day_results: list[dict[str, Any]],
    grid_map: dict[str, dict[str, Any]],
    seed: int,
) -> dict[str, Any]:
    blocks = make_contiguous_blocks(len(day_results), d2_mode=True)
    day_w = np.array([r["total_pickups"] for r in day_results], dtype=np.float64)
    tot_p = float(day_w.sum())

    lhs_cov_d = np.array([r["metrics"][lhs_id]["covered_pickups"] / r["total_pickups"] * 100.0 for r in day_results])
    rhs_cov_d = np.array([r["metrics"][rhs_id]["covered_pickups"] / r["total_pickups"] * 100.0 for r in day_results])
    cov_delta_d = lhs_cov_d - rhs_cov_d

    lhs_neg_d = np.array([r["metrics"][lhs_id]["neg_hours"] / 23.0 * 100.0 for r in day_results])
    rhs_neg_d = np.array([r["metrics"][rhs_id]["neg_hours"] / 23.0 * 100.0 for r in day_results])
    neg_delta_d = lhs_neg_d - rhs_neg_d

    # Daily realized gain per swap (where swaps > 0; weighted by swaps)
    lhs_gain_d = np.array([
        r["metrics"][lhs_id]["real_gain_sum"] / max(1, r["metrics"][lhs_id]["churn"])
        for r in day_results
    ])
    rhs_gain_d = np.array([
        r["metrics"][rhs_id]["real_gain_sum"] / max(1, r["metrics"][rhs_id]["churn"])
        for r in day_results
    ])
    gain_delta_d = lhs_gain_d - rhs_gain_d

    # Block deltas for exact sign-flip test
    b_cov, b_neg, b_w = [], [], []
    for s_idx, e_idx in blocks:
        den = sum(day_results[i]["total_pickups"] for i in range(s_idx, e_idx))
        num_l = sum(day_results[i]["metrics"][lhs_id]["covered_pickups"] for i in range(s_idx, e_idx))
        num_r = sum(day_results[i]["metrics"][rhs_id]["covered_pickups"] for i in range(s_idx, e_idx))
        b_cov.append((num_l - num_r) / den * 100.0)
        n_tr = (e_idx - s_idx) * 23.0
        neg_l = sum(day_results[i]["metrics"][lhs_id]["neg_hours"] for i in range(s_idx, e_idx)) / n_tr * 100.0
        neg_r = sum(day_results[i]["metrics"][rhs_id]["neg_hours"] for i in range(s_idx, e_idx)) / n_tr * 100.0
        b_neg.append(neg_l - neg_r)
        b_w.append(den)

    cov_lo, cov_hi = mbb_ci(cov_delta_d, weights=day_w, block_len=7, replicates=10000, seed=seed)
    neg_lo, neg_hi = mbb_ci(neg_delta_d, weights=None, block_len=7, replicates=10000, seed=seed)
    gain_lo, gain_hi = mbb_ci(gain_delta_d, weights=None, block_len=7, replicates=10000, seed=seed)

    gl, gr = grid_map[lhs_id], grid_map[rhs_id]
    return {
        "dataset": ds_name,
        "target_churn": target_churn,
        "contrast": f"{lhs_id} - {rhs_id}",
        "lhs_id": lhs_id,
        "rhs_id": rhs_id,
        "lhs_churn": gl["mean_churn"],
        "rhs_churn": gr["mean_churn"],
        "churn_gap": gl["mean_churn"] - gr["mean_churn"],
        "cov_delta_pp": gl["pooled_cov_pp"] - gr["pooled_cov_pp"],
        "cov_mbb95_lo": cov_lo,
        "cov_mbb95_hi": cov_hi,
        "cov_signflip_p": exact_sign_flip_p(np.array(b_cov), np.array(b_w)),
        "neg_delta_pp": gl["neg_gain_all23_pct"] - gr["neg_gain_all23_pct"],
        "neg_mbb95_lo": neg_lo,
        "neg_mbb95_hi": neg_hi,
        "neg_signflip_p": exact_sign_flip_p(np.array(b_neg), np.ones(len(blocks))),
        "real_gain_swap_delta": gl["real_gain_per_swap"] - gr["real_gain_per_swap"],
        "gain_mbb95_lo": gain_lo,
        "gain_mbb95_hi": gain_hi,
    }


def _linear_interp_at_churn(rows: list[dict[str, Any]], target_churn: float) -> dict[str, float] | None:
    pts = sorted(rows, key=lambda r: r["mean_churn"])
    for i in range(len(pts) - 1):
        c0, c1 = pts[i]["mean_churn"], pts[i + 1]["mean_churn"]
        if (c0 <= target_churn <= c1) or (c1 <= target_churn <= c0):
            if abs(c1 - c0) < 1e-9:
                w = 0.0
            else:
                w = (target_churn - c0) / (c1 - c0)
            return {
                "cov_pp": pts[i]["pooled_cov_pp"] + w * (pts[i + 1]["pooled_cov_pp"] - pts[i]["pooled_cov_pp"]),
                "neg_pct": pts[i]["neg_gain_all23_pct"] + w * (pts[i + 1]["neg_gain_all23_pct"] - pts[i]["neg_gain_all23_pct"]),
                "gain_swap": pts[i]["real_gain_per_swap"] + w * (pts[i + 1]["real_gain_per_swap"] - pts[i]["real_gain_per_swap"]),
            }
    return None


def main() -> int:
    spec = json.loads(PROTOCOL_JSON.read_text(encoding="utf-8"))
    configs = _build_configs(spec)
    seed = int(spec["bootstrap"]["seed"])

    all_grid: list[dict[str, Any]] = []
    all_contrasts: list[dict[str, Any]] = []
    interp_summary: dict[str, Any] = {}

    v5_anchors = {
        "HVFHV_D2": {
            "Nominal_MILP": (14.0587, 35.78),
            "ConstCost_g15": (14.0643, 27.90),
            "SwapRisk_lam0.5": (14.0657, 28.15),
        },
        "Yellow_Taxi": {
            "Nominal_MILP": (37.7969, 36.41),
            "ConstCost_g15": (37.7927, 26.64),
            "SwapRisk_lam0.5": (37.7940, 28.80),
        },
    }

    for ds_name, ppath in (("HVFHV_D2", HVFHV_PANEL), ("Yellow_Taxi", YELLOW_PANEL)):
        day_results, grid_rows = _run_dataset(ds_name, ppath, configs)
        all_grid.extend(grid_rows)
        gmap = {r["config_id"]: r for r in grid_rows}

        # Sanity check against V5 anchors
        for cid, (exp_cov, exp_ch) in v5_anchors[ds_name].items():
            got_cov, got_ch = gmap[cid]["pooled_cov_pp"], gmap[cid]["mean_churn"]
            print(
                f"  [Check {ds_name} {cid}] cov={got_cov:.4f}% (V5={exp_cov:.4f}%), "
                f"churn={got_ch:.2f} (V5={exp_ch:.2f}), cert={gmap[cid]['n_certified']}/92",
                flush=True,
            )
            if abs(got_cov - exp_cov) > 0.005 or abs(got_ch - exp_ch) > 0.25:
                raise RuntimeError(f"Anchor mismatch for {ds_name} {cid}")

        # Matched-churn paired tests at anchors {25, 28, 32}
        # Include Nominal_MILP (lam=0) as part of each MILP penalty curve for matching/interpolation
        fam_rows = {
            f: [r for r in grid_rows if r["family"] in (f, "Nominal")]
            for f in ("SwapRisk_b025", "PureDiagL1_b100", "ConstCost", "PropConstCost")
        }
        ds_interp: dict[str, Any] = {}
        for anchor in spec["matched_churn_anchors"]:
            closest = {}
            for fam, rows in fam_rows.items():
                non_nom = [r for r in rows if r["family"] == fam]
                best = min(non_nom, key=lambda r: (abs(r["mean_churn"] - anchor), -r["pooled_cov_pp"]))
                closest[fam] = best["config_id"]
            for rhs_fam in ("ConstCost", "PropConstCost", "PureDiagL1_b100"):
                all_contrasts.append(
                    _paired_contrast(
                        ds_name, float(anchor), closest["SwapRisk_b025"], closest[rhs_fam],
                        day_results, gmap, seed,
                    )
                )
            ds_interp[str(anchor)] = {
                fam: _linear_interp_at_churn(rows, float(anchor))
                for fam, rows in fam_rows.items()
            }
        interp_summary[ds_name] = ds_interp

    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(all_grid).to_csv(OUTPUT_ROOT / "v6_frontier_grid.csv", index=False)
    pd.DataFrame(all_contrasts).to_csv(OUTPUT_ROOT / "v6_matched_churn_contrasts.csv", index=False)

    summary = {
        "protocol_id": spec["protocol_id"],
        "protocol_sha256": sha256_file(PROTOCOL_JSON),
        "scientific_status": spec["scientific_status"],
        "n_configs_per_dataset": len(configs),
        "grid_summary": all_grid,
        "matched_churn_contrasts": all_contrasts,
        "linear_frontier_interpolation": interp_summary,
    }
    (OUTPUT_ROOT / "v6_frontier_summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    print(f"[V6 Stage 1] Saved outputs to {OUTPUT_ROOT}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
