#!/usr/bin/env python3
"""WP-A6 (Post-Hoc Ablations C2 & C5):
1. C2 Ablation: Isolate Shrinkage Joint Downside Swap-Risk MILP (lam=0.5, beta=0.25, M=28)
   against:
   (a) Pure SAA (beta=0.0, no L1 diagonal floor)
   (b) Pure Diagonal L1 (beta=1.0, zone-wise sigma switching cost only)
   (c) Constant Switching-Cost MILP (gamma * sum a_{z,t}, gamma tuned on HVFHV Dev to match Swap-Risk churn)
   Evaluated on HVFHV D2 and Yellow Taxi (explicitly labeled post-hoc ablation).
2. C5 Concentration Audit: Per-zone contribution to Nominal-Greedy and Swap-Risk-Greedy
   on HVFHV D2 and Yellow Taxi.
"""
from __future__ import annotations

import concurrent.futures
import json
import multiprocessing as mp
import os
import pickle
import sys
import time
from pathlib import Path
from typing import Any

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import coo_matrix, vstack

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[3]
V3_SCRIPTS = HERE.parent / "v3"
V4_SCRIPTS = HERE.parent / "v4"
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(V3_SCRIPTS))
sys.path.insert(0, str(V4_SCRIPTS))

import decision_certified  # noqa: E402
import stage_d_runner as stage_d  # noqa: E402
from r8_forecast_grid import f2_r8_forecast  # noqa: E402
from run_wp_a2_estimand2 import (  # noqa: E402
    exact_sign_flip_p,
    make_contiguous_blocks,
    mbb_ci,
    negative_gain_hours,
)
from run_wp_a3_swap_risk import (  # noqa: E402
    build_f2_residual_history,
    load_cached_f2,
    load_complete_daily_panel,
)
from swap_risk_milp import (  # noqa: E402
    _cert_single,
    compute_ex_ante_penalty,
    compute_ex_post_downside,
    is_certified,
    optimize_swap_risk,
)

HVFHV_PANEL = (
    REPO_ROOT
    / "data/benchmarks/alternative_pickup_hotspots/v3/stage_d_panel_20261130_01/panel.parquet"
)
YELLOW_PANEL = REPO_ROOT / "dist/compact_panels/yellow_2026_01_09_panel.parquet"
OUTPUT_ROOT = (
    REPO_ROOT
    / "data/benchmarks/alternative_pickup_hotspots/v5/wp_a6_posthoc_ablations"
)
ZONE_IDS = stage_d.EXPECTED_ZONES


def optimize_const_cost_milp(
    w: np.ndarray,
    k: int,
    cap: int,
    budget: int,
    init: np.ndarray,
    *,
    gamma: float,
    time_limit: float = 60.0,
    objective_tolerance: float = 1e-7,
    mip_rel_gap: float = 0.0,
) -> tuple[Any, np.ndarray | None]:
    """Solve max sum w*x - gamma * sum a_{z,t} over X(I, k, cap, budget) + Stage-2 churn tie-break."""
    horizon, zones = w.shape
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

    objective = np.concatenate([-w.ravel(), np.full(na, float(gamma), dtype=np.float64)])
    result = milp(
        objective,
        integrality=integrality,
        bounds=Bounds(lb, ub),
        constraints=LinearConstraint(matrix, lower, upper),
        options={"time_limit": time_limit, "mip_rel_gap": mip_rel_gap},
    )
    result.secondary = None
    if _cert_single(result):
        best_j1 = -float(result.fun)
        j1_row = coo_matrix(
            (-objective, (np.zeros(nvar, dtype=np.int64), np.arange(nvar, dtype=np.int64))),
            shape=(1, nvar),
        ).tocsc()
        sec_matrix = vstack([matrix, j1_row], format="csc")
        sec_obj = np.zeros(nvar, dtype=np.float64)
        sec_obj[nx:] = 1.0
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

    sched = None
    if result.x is not None:
        x_val = result.x[:nx].reshape(horizon, zones)
        sched = np.rint(x_val).astype(bool)
    return result, sched


def _neg_gain_metrics(sched: np.ndarray, actuals: np.ndarray) -> tuple[int, int, int]:
    """Return (neg_hours, swap_hours, total_transitions=23)."""
    added = np.logical_and(sched[1:], ~sched[:-1])
    removed = np.logical_and(~sched[1:], sched[:-1])
    add_y = (actuals[1:] * added).sum(axis=1)
    rem_y = (actuals[1:] * removed).sum(axis=1)
    swapped = added.any(axis=1)
    neg = int(np.logical_and(swapped, add_y < rem_y).sum())
    return neg, int(swapped.sum()), int(sched.shape[0] - 1)


def _solve_day_bundle(task: tuple) -> dict[str, Any]:
    origin, w, y, res_28, res_56, policies = task
    k, cap = 10, 2
    init = np.zeros(w.shape[1], dtype=bool)
    init[np.argsort(-w[0], kind="stable")[:k]] = True
    g_sched = decision_certified.greedy(w, k, cap, initial=init)
    budget = decision_certified.churn(g_sched)

    out: dict[str, Any] = {
        "origin": origin,
        "total_pickups": float(y.sum()),
        "schedules": {},
        "zone_pickups": {},
    }

    for pname, spec in policies.items():
        kind = spec["kind"]
        if kind == "greedy":
            sched = g_sched
            cert = True
            pred_p, real_d = 0.0, 0.0
        elif kind == "nominal":
            r, sched = decision_certified.optimize(w, k, cap, budget, init, time_limit=60, objective_tolerance=1e-7)
            cert = is_certified(r, sched)
            pred_p, real_d = 0.0, 0.0
        elif kind == "swap_risk":
            res_m = res_56 if spec["win_m"] == 56 else res_28
            r, sched = optimize_swap_risk(
                w,
                res_m,
                k,
                cap,
                budget,
                init,
                lam=spec["lam"],
                beta=spec["beta"],
                time_limit=240.0,
                objective_tolerance=1e-7,
                lex_churn_eps=1e-6,
                active_top_n=None,
            )
            cert = is_certified(r, sched)
            if not cert or sched is None:
                raise RuntimeError(f"Uncertified {pname} on {origin} (status={getattr(r, 'status', None)})")
            pred_p = compute_ex_ante_penalty(sched, res_m, spec["beta"])
            real_d = compute_ex_post_downside(sched, y - w)
        elif kind == "const_cost":
            r, sched = optimize_const_cost_milp(w, k, cap, budget, init, gamma=spec["gamma"])
            cert = is_certified(r, sched)
            pred_p, real_d = 0.0, 0.0
        else:
            raise ValueError(kind)

        if not cert or sched is None:
            raise RuntimeError(f"Uncertified {pname} on {origin}")

        cov_p = float((y * sched).sum())
        ch = decision_certified.churn(sched)
        neg, swp, ntr = _neg_gain_metrics(sched, y)
        out[pname] = {
            "covered_pickups": cov_p,
            "churn": ch,
            "neg_hours": neg,
            "swap_hours": swp,
            "transition_hours": ntr,
            "ex_ante_penalty": pred_p,
            "ex_post_downside": real_d,
            "certified": int(cert),
        }
        out["zone_pickups"][pname] = (y * sched).sum(axis=0)  # shape (263,)
    return out


def _summarize_period(
    dataset_name: str,
    results: list[dict[str, Any]],
    policies: dict[str, dict[str, Any]],
    *,
    compute_zone_concentration: bool = True,
) -> dict[str, Any]:
    tot_pickups = sum(r["total_pickups"] for r in results)
    blocks = make_contiguous_blocks(len(results), d2_mode=True)
    day_weights = np.array([r["total_pickups"] for r in results], dtype=np.float64)

    policy_summaries = {}
    for pname in policies:
        cov_sum = sum(r[pname]["covered_pickups"] for r in results)
        ch_sum = sum(r[pname]["churn"] for r in results)
        neg_sum = sum(r[pname]["neg_hours"] for r in results)
        swp_sum = sum(r[pname]["swap_hours"] for r in results)
        ntr_sum = sum(r[pname]["transition_hours"] for r in results)
        ex_ante = sum(r[pname]["ex_ante_penalty"] for r in results)
        ex_post = sum(r[pname]["ex_post_downside"] for r in results)
        p_cov_d = np.array([r[pname]["covered_pickups"] / r["total_pickups"] * 100.0 for r in results])

        # 13-block pooled deltas vs Greedy, Nominal, and Swap-Risk
        def _contrast(other_key: str) -> dict[str, Any]:
            b_deltas = []
            b_weights = []
            for s_idx, e_idx in blocks:
                num_p = sum(results[i][pname]["covered_pickups"] for i in range(s_idx, e_idx))
                num_o = sum(results[i][other_key]["covered_pickups"] for i in range(s_idx, e_idx))
                den = sum(results[i]["total_pickups"] for i in range(s_idx, e_idx))
                b_deltas.append((num_p - num_o) / den * 100.0)
                b_weights.append(den)
            b_arr = np.asarray(b_deltas, dtype=np.float64)
            b_w = np.asarray(b_weights, dtype=np.float64)
            o_cov_sum = sum(r[other_key]["covered_pickups"] for r in results)
            o_cov_d = np.array([r[other_key]["covered_pickups"] / r["total_pickups"] * 100.0 for r in results])
            lo, hi = mbb_ci(p_cov_d - o_cov_d, weights=day_weights, block_len=7, replicates=10000, seed=20261213)
            return {
                "pooled_delta_pp": (cov_sum - o_cov_sum) / tot_pickups * 100.0,
                "mbb95_lo_pp": lo,
                "mbb95_hi_pp": hi,
                "pos_blocks_out_of_13": int((b_arr > 0).sum()),
                "p_sign_flip_raw": exact_sign_flip_p(b_arr, b_w),
            }

        policy_summaries[pname] = {
            "n_days": len(results),
            "n_certified": sum(r[pname]["certified"] for r in results),
            "pooled_cov_pp": cov_sum / tot_pickups * 100.0,
            "covered_pickups_sum": cov_sum,
            "mean_churn": ch_sum / len(results),
            "neg_gain_all23_pct": neg_sum / ntr_sum * 100.0,
            "neg_gain_given_swap_pct": neg_sum / swp_sum * 100.0,
            "calibration_ratio": (ex_ante / ex_post) if ex_post > 0 else None,
            "vs_greedy_cap2": _contrast("Greedy_Cap2") if pname != "Greedy_Cap2" else None,
            "vs_nominal_milp": _contrast("Nominal_MILP") if pname != "Nominal_MILP" else None,
            "vs_swap_risk": _contrast("Swap_Risk_MILP") if pname != "Swap_Risk_MILP" else None,
        }

    zone_concentration = {}
    if compute_zone_concentration:
        for lhs, rhs in (("Nominal_MILP", "Greedy_Cap2"), ("Swap_Risk_MILP", "Greedy_Cap2")):
            z_delta = sum(r["zone_pickups"][lhs] - r["zone_pickups"][rhs] for r in results)
            tot_delta = float(z_delta.sum())
            order = np.argsort(-np.abs(z_delta))
            top_rows = []
            for zidx in order[:10]:
                top_rows.append(
                    {
                        "zone_id": int(ZONE_IDS[zidx]),
                        "pickup_delta": float(z_delta[zidx]),
                        "share_of_net_delta_pct": float(z_delta[zidx] / tot_delta * 100.0) if abs(tot_delta) > 1e-9 else 0.0,
                    }
                )
            # Also top positive contributors
            pos_order = np.argsort(-z_delta)
            top1_pos = float(z_delta[pos_order[0]] / tot_delta * 100.0) if abs(tot_delta) > 1e-9 else 0.0
            top3_pos = float(z_delta[pos_order[:3]].sum() / tot_delta * 100.0) if abs(tot_delta) > 1e-9 else 0.0
            top5_pos = float(z_delta[pos_order[:5]].sum() / tot_delta * 100.0) if abs(tot_delta) > 1e-9 else 0.0
            zone_concentration[f"{lhs}_minus_{rhs}"] = {
                "net_pickup_delta": tot_delta,
                "top1_positive_zone_id": int(ZONE_IDS[pos_order[0]]),
                "top1_positive_share_pct": top1_pos,
                "top3_positive_share_pct": top3_pos,
                "top5_positive_share_pct": top5_pos,
                "top10_by_abs_delta": top_rows,
            }

    return {
        "dataset": dataset_name,
        "total_pickups": tot_pickups,
        "policies": policy_summaries,
        "zone_concentration": zone_concentration,
    }


def _run_gamma_dev_task(args: tuple[float, list[str], dict[str, np.ndarray], dict[pd.Timestamp, np.ndarray]]) -> dict[str, Any]:
    gamma, dev_dates, dev_f2, hvf_daily = args
    target_dev_churn = 29.327868852459016
    tot_p, cov_p, tot_ch, tot_neg, tot_swp, tot_ntr = 0.0, 0.0, 0, 0, 0, 0
    for d in dev_dates:
        ts = pd.Timestamp(d)
        w = dev_f2[d]
        y = hvf_daily[ts]
        init = np.zeros(w.shape[1], dtype=bool)
        init[np.argsort(-w[0], kind="stable")[:10]] = True
        b_val = decision_certified.churn(decision_certified.greedy(w, 10, 2, initial=init))
        r, sched = optimize_const_cost_milp(w, 10, 2, b_val, init, gamma=gamma)
        if not is_certified(r, sched):
            raise RuntimeError(f"Uncertified ConstCost gamma={gamma} on dev {d}")
        tot_p += float(y.sum())
        cov_p += float((y * sched).sum())
        tot_ch += decision_certified.churn(sched)
        neg, swp, ntr = _neg_gain_metrics(sched, y)
        tot_neg += neg
        tot_swp += swp
        tot_ntr += ntr
    return {
        "gamma": gamma,
        "dev_pooled_cov_pp": cov_p / tot_p * 100.0,
        "dev_mean_churn": tot_ch / len(dev_dates),
        "dev_neg_gain_all23_pct": tot_neg / tot_ntr * 100.0,
        "dev_neg_gain_given_swap_pct": tot_neg / tot_swp * 100.0,
        "churn_gap_to_swap_risk": abs(tot_ch / len(dev_dates) - target_dev_churn),
    }


def main() -> None:
    t0 = time.perf_counter()
    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)

    print("[WP-A6] Loading HVFHV & Yellow Taxi panels...", flush=True)
    hvf_daily = load_complete_daily_panel(HVFHV_PANEL)
    hvf_res = build_f2_residual_history(hvf_daily)
    hvf_res_days = sorted(hvf_res)

    yel_daily = load_complete_daily_panel(YELLOW_PANEL)
    yel_res = build_f2_residual_history(yel_daily)
    yel_res_days = sorted(yel_res)

    # 1. Tune gamma for ConstCost_MILP on HVFHV Dev (May-Jun, n=61) to match Swap-Risk Dev churn (29.3279)
    dev_dates, dev_f2 = load_cached_f2("dev")
    target_dev_churn = 29.327868852459016
    gamma_grid = [5.0, 10.0, 15.0, 20.0, 22.0, 25.0, 28.0, 30.0, 35.0, 40.0]

    ctx = mp.get_context("spawn")
    sweep_csv = OUTPUT_ROOT / "dev_const_cost_gamma_sweep.csv"
    if sweep_csv.is_file():
        gamma_rows = pd.read_csv(sweep_csv).to_dict(orient="records")
    else:
        print("[WP-A6] Sweeping ConstCost_MILP gamma on HVFHV Dev (61 days)...", flush=True)
        with concurrent.futures.ProcessPoolExecutor(max_workers=8, mp_context=ctx) as pool:
            gamma_rows = list(
                pool.map(
                    _run_gamma_dev_task,
                    [(g, dev_dates, dev_f2, hvf_daily) for g in gamma_grid],
                )
            )
        pd.DataFrame(gamma_rows).to_csv(sweep_csv, index=False)

    best_gamma_row = min(gamma_rows, key=lambda r: (r["churn_gap_to_swap_risk"], -r["dev_pooled_cov_pp"]))
    gamma_star = float(best_gamma_row["gamma"])
    print(f"[WP-A6] Selected ConstCost gamma* = {gamma_star} (Dev churn={best_gamma_row['dev_mean_churn']:.2f} vs target {target_dev_churn:.2f})", flush=True)

    # Policies for C2 ablation (locked from Dev, matched M=28):
    policies = {
        "Greedy_Cap2": {"kind": "greedy"},
        "Nominal_MILP": {"kind": "nominal"},
        "Pure_SAA_M28": {"kind": "swap_risk", "lam": 0.5, "beta": 0.0, "win_m": 28},
        "Pure_Diag_L1": {"kind": "swap_risk", "lam": 0.25, "beta": 1.0, "win_m": 28},
        "ConstCost_MILP": {"kind": "const_cost", "gamma": gamma_star},
        "Swap_Risk_MILP": {"kind": "swap_risk", "lam": 0.5, "beta": 0.25, "win_m": 28},
    }

    # 2. Evaluate on HVFHV D2 (92 days) with checkpoint
    hvf_ckpt = OUTPUT_ROOT / "hvfhv_d2_results.pkl"
    if hvf_ckpt.is_file():
        print("[WP-A6] Loaded cached HVFHV D2 results.", flush=True)
        hvf_results = pickle.loads(hvf_ckpt.read_bytes())
    else:
        d2_dates, d2_f2 = load_cached_f2("d2")
        hvf_tasks = []
        for d in d2_dates:
            ts = pd.Timestamp(d)
            cutoff = ts - pd.Timedelta(days=8)
            elig = [s for s in hvf_res_days if s <= cutoff]
            r28 = np.stack([hvf_res[s] for s in elig[-28:]], axis=0)
            r56 = np.stack([hvf_res[s] for s in elig[-56:]], axis=0)
            hvf_tasks.append((d, d2_f2[d], hvf_daily[ts], r28, r56, policies))

        print("[WP-A6] Running C2 ablation + C5 zone check on HVFHV D2 (92 days)...", flush=True)
        with concurrent.futures.ProcessPoolExecutor(max_workers=8, mp_context=ctx) as pool:
            hvf_results = list(pool.map(_solve_day_bundle, hvf_tasks))
        hvf_ckpt.write_bytes(pickle.dumps(hvf_results))
    hvf_summary = _summarize_period("HVFHV_D2_PostHoc_Ablation", hvf_results, policies)

    # 3. Evaluate on Yellow Taxi Jul-Sep (92 days, F2-R8) with checkpoint
    yel_ckpt = OUTPUT_ROOT / "yellow_taxi_results.pkl"
    if yel_ckpt.is_file():
        print("[WP-A6] Loaded cached Yellow Taxi results.", flush=True)
        yel_results = pickle.loads(yel_ckpt.read_bytes())
    else:
        yel_origins = list(pd.date_range("2026-07-01", "2026-09-30", freq="D"))
        yel_tasks = []
        for o in yel_origins:
            d = o.date().isoformat()
            cutoff = o - pd.Timedelta(days=8)
            pit_daily = {k: v for k, v in yel_daily.items() if k <= cutoff}
            w, msg = f2_r8_forecast(o, pit_daily, ZONE_IDS)
            if w is None:
                raise RuntimeError(f"Missing Yellow F2-R8 on {d}: {msg}")
            elig = [s for s in yel_res_days if s <= cutoff]
            r28 = np.stack([yel_res[s] for s in elig[-28:]], axis=0)
            r56 = np.stack([yel_res[s] for s in elig[-56:]], axis=0)
            yel_tasks.append((d, w, yel_daily[o], r28, r56, policies))

        print("[WP-A6] Running C2 ablation + C5 zone check on Yellow Taxi (92 days, post-hoc addition)...", flush=True)
        with concurrent.futures.ProcessPoolExecutor(max_workers=8, mp_context=ctx) as pool:
            yel_results = list(pool.map(_solve_day_bundle, yel_tasks))
        yel_ckpt.write_bytes(pickle.dumps(yel_results))
    yel_summary = _summarize_period("Yellow_Taxi_PostHoc_Ablation", yel_results, policies)

    report = {
        "audit_role": "POST_HOC_ABLATION_C2_AND_C5_ZONE_CHECK",
        "dev_const_cost_selection": best_gamma_row,
        "dev_const_cost_grid": gamma_rows,
        "hvfhv_d2": hvf_summary,
        "yellow_taxi": yel_summary,
        "runtime_seconds": round(time.perf_counter() - t0, 2),
    }
    (OUTPUT_ROOT / "wp_a6_c2_ablation_summary.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    print(f"[WP-A6] Done in {report['runtime_seconds']}s -> {OUTPUT_ROOT / 'wp_a6_c2_ablation_summary.json'}", flush=True)


if __name__ == "__main__":
    main()
