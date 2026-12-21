#!/usr/bin/env python3
"""Compute strictly Tuning-only (May-Jun 2026, n=61/service) thresholds for PROTOCOL_V8.

STRICT DATA ISOLATION: pushdown filter local_timestamp < 2026-07-01.
ZERO Benchmark (Jul-Sep 2026) or Q3/2025 rows are read or referenced.
"""
from __future__ import annotations

import concurrent.futures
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
from scipy.stats import t as student_t

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "scripts/chapter_05/alternative_paper/v3"))

import decision_certified  # noqa: E402
from oploss_dro_milp import (  # noqa: E402
    build_f2_bundles,
    compute_ex_ante_error_penalty,
    compute_ex_ante_oploss_penalty,
    load_panel_strict_window,
    solve_risk_milp,
)
from stable_topk import metrics_v8 as m8  # noqa: E402

PANELS = {
    "HVFHV": str(ROOT / "dist/compact_panels/hvfhv_2026_01_09_panel.parquet"),
    "Yellow": str(ROOT / "dist/compact_panels/yellow_2026_01_09_panel.parquet"),
}
OUT = ROOT / "data/benchmarks/alternative_pickup_hotspots/v8/g2_tuning_freeze"

K = 10
CAP = 2
M_SCEN = 28
CHURN_TARGET_FRAC = 0.75  # exogenous: 25% churn reduction relative to Greedy Cap-2

# Compact 1D grids evaluated ONLY on May-Jun 2026 Tuning (61 days)
GRIDS = {
    "MCF-ConstCost": [("gamma", v) for v in (2.0, 5.0, 10.0, 15.0, 20.0, 25.0, 35.0, 50.0)],
    "MCF-PureDiagL1": [("lam_diag", v) for v in (0.05, 0.1, 0.2, 0.3, 0.5, 0.75, 1.0, 1.5)],
    "Error-DRO": [("lam", v) for v in (0.1, 0.25, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0)],
    "OpLoss-b0": [("lam", v) for v in (0.1, 0.25, 0.5, 0.75, 1.0, 1.5, 2.5, 4.0, 6.0, 10.0, 15.0)],
    "OpLoss-DRO": [("lam", v) for v in (0.1, 0.25, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0, 5.0, 8.0, 12.0)],
    "sigma-Hysteresis": [("kappa", v) for v in (0.05, 0.1, 0.2, 0.35, 0.5, 0.75, 1.0, 1.5, 2.0)],
}


def _eval_one_day(task: tuple[dict[str, Any], str, float, int | None, float, float]) -> dict[str, Any]:
    bundle, policy, param, active_top_n, tlim, rel_gap = task
    w = bundle["w"]
    y = bundle["y"]
    res = bundle["res_by_m"][M_SCEN]
    sig = m8.compute_sigma_l1(res)
    init = m8.select_topk_stable(w[0], K)
    g_sched = decision_certified.greedy(w, K, CAP, initial=init)
    b_sw = int(m8.transition_counts(g_sched)["b_sw_total"])

    certified = True
    gap = 0.0
    runtime = 0.0
    no_incumbent = False
    if policy == "Greedy":
        sched = g_sched
    elif policy == "Nominal":
        out = solve_risk_milp(w, res, K, CAP, b_sw, init, mode="nominal", time_limit=tlim, mip_rel_gap=rel_gap, active_top_n=None)
        sched, certified, gap, runtime = out["schedule"], out["certified"], out["gap"], out["runtime"]
    elif policy == "MCF-ConstCost":
        out = solve_risk_milp(w, res, K, CAP, b_sw, init, mode="const_cost", gamma=param, time_limit=tlim, mip_rel_gap=rel_gap, active_top_n=None)
        sched, certified, gap, runtime = out["schedule"], out["certified"], out["gap"], out["runtime"]
    elif policy == "MCF-PureDiagL1":
        out = solve_risk_milp(w, res, K, CAP, b_sw, init, mode="error_dro", lam=param, beta=1.0, time_limit=tlim, mip_rel_gap=rel_gap, active_top_n=None)
        sched, certified, gap, runtime = out["schedule"], out["certified"], out["gap"], out["runtime"]
    elif policy == "Error-DRO":
        out = solve_risk_milp(w, res, K, CAP, b_sw, init, mode="error_dro", lam=param, beta=0.25, time_limit=tlim, mip_rel_gap=rel_gap, active_top_n=active_top_n)
        sched, certified, gap, runtime = out["schedule"], out["certified"], out["gap"], out["runtime"]
    elif policy == "OpLoss-b0":
        out = solve_risk_milp(w, res, K, CAP, b_sw, init, mode="oploss_dro", lam=param, beta=0.0, time_limit=tlim, mip_rel_gap=rel_gap, active_top_n=active_top_n)
        sched, certified, gap, runtime = out["schedule"], out["certified"], out["gap"], out["runtime"]
    elif policy == "OpLoss-DRO":
        out = solve_risk_milp(w, res, K, CAP, b_sw, init, mode="oploss_dro", lam=param, beta=0.25, time_limit=tlim, mip_rel_gap=rel_gap, active_top_n=active_top_n)
        sched, certified, gap, runtime = out["schedule"], out["certified"], out["gap"], out["runtime"]
    elif policy == "sigma-Hysteresis":
        t0 = time.perf_counter()
        sched = m8.sigma_hysteresis_greedy(w, sig, K, CAP, init, kappa=param, budget=b_sw)
        runtime = time.perf_counter() - t0
    else:
        raise ValueError(policy)

    if sched is None:
        # Safe fallback strictly for tracking; flagged certified=0, no_incumbent=1
        sched = g_sched
        certified = False
        no_incumbent = True
    dm = m8.daily_metrics(sched, y, forecast=w)
    return {
        "origin": bundle["origin"],
        "policy": policy,
        "param": param,
        "swaps_total": dm["swaps_total"],
        "selected_pickups": dm["selected_pickups"],
        "total_pickups": dm["total_pickups"],
        "D_d": dm["D_d"],
        "certified": int(certified),
        "no_incumbent": int(no_incumbent),
        "gap": gap,
        "runtime": runtime,
    }


def _run_batch(
    pool: concurrent.futures.ProcessPoolExecutor,
    bundles: list[dict],
    policy: str,
    param: float,
    *,
    active_top_n: int | None = None,
    tlim: float = 45.0,
    rel_gap: float = 0.0,
) -> pd.DataFrame:
    tasks = [(b, policy, param, active_top_n, tlim, rel_gap) for b in bundles]
    rows = list(pool.map(_eval_one_day, tasks))
    return pd.DataFrame(rows)


def _stats_from_df(df: pd.DataFrame) -> dict[str, float]:
    cov = 100.0 * df["selected_pickups"].sum() / df["total_pickups"].sum()
    return {
        "n_days": int(len(df)),
        "mean_swaps": float(df["swaps_total"].mean()),
        "pooled_cov_pct": float(cov),
        "mean_D_d": float(df["D_d"].mean()),
        "pct_certified": float(100.0 * df["certified"].mean()),
        "n_no_incumbent": int(df["no_incumbent"].sum()),
        "max_runtime_s": float(df["runtime"].max()),
    }


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    ctx = mp.get_context("spawn")
    summary: dict[str, Any] = {
        "data_window": "2026-05-01..2026-06-30 ONLY (n=61/service)",
        "benchmark_or_q3_2025_read": False,
        "K": K,
        "cap": CAP,
        "M": M_SCEN,
        "churn_target_rule": "round(0.75 * mean_Tuning_swaps(Greedy Cap-2)) (exogenous to DRO)",
        "services": {},
    }
    grid_records = []

    with concurrent.futures.ProcessPoolExecutor(max_workers=10, mp_context=ctx) as pool:
        for srv, path in PANELS.items():
            t_srv = time.perf_counter()
            daily = load_panel_strict_window(path, "2026-01-01", "2026-07-01")
            origins = [d for d in sorted(daily) if pd.Timestamp("2026-05-01") <= d < pd.Timestamp("2026-07-01")]
            assert len(origins) == 61, f"{srv}: expected 61 Tuning days, got {len(origins)}"
            assert max(origins) == pd.Timestamp("2026-06-30"), f"{srv}: unexpected max origin"
            bundles = build_f2_bundles(daily, origins, m_windows=(M_SCEN,))
            print(f"[{srv}] Loaded 61 Tuning days (strictly < 2026-07-01). Running baselines...", flush=True)

            df_g = _run_batch(pool, bundles, "Greedy", 0.0)
            df_n = _run_batch(pool, bundles, "Nominal", 0.0, active_top_n=None, tlim=60.0)
            st_g = _stats_from_df(df_g)
            st_n = _stats_from_df(df_n)
            headroom_pp = st_n["pooled_cov_pct"] - st_g["pooled_cov_pct"]
            delta_cov_ni = 0.20 * headroom_pp
            s_target = int(round(CHURN_TARGET_FRAC * st_g["mean_swaps"]))
            print(
                f"[{srv}] Greedy swaps={st_g['mean_swaps']:.2f} cov={st_g['pooled_cov_pct']:.4f}% | "
                f"Nominal swaps={st_n['mean_swaps']:.2f} cov={st_n['pooled_cov_pct']:.4f}% | "
                f"H_srv={headroom_pp:.5f} pp | delta_NI(20%)={delta_cov_ni:.5f} pp | s_target={s_target}",
                flush=True,
            )

            dfs_by_policy: dict[str, pd.DataFrame] = {"Greedy": df_g, "Nominal": df_n}
            chosen_params: dict[str, dict[str, Any]] = {}

            for pol, pgrid in GRIDS.items():
                is_hinge = pol in {"Error-DRO", "OpLoss-b0", "OpLoss-DRO"}
                screen_top_n = 22 if is_hinge else None
                screen_tlim = 12.0 if is_hinge else 30.0
                screen_gap = 1e-3 if is_hinge else 0.0
                best_df = None
                best_info = None
                best_dist = float("inf")
                for pname, pval in pgrid:
                    t_pt = time.perf_counter()
                    df_p = _run_batch(
                        pool, bundles, pol, pval,
                        active_top_n=screen_top_n, tlim=screen_tlim, rel_gap=screen_gap,
                    )
                    st = _stats_from_df(df_p)
                    dist = abs(st["mean_swaps"] - s_target)
                    print(
                        f"    [{srv}] {pol:16s} {pname}={pval:<5} swaps={st['mean_swaps']:5.2f} "
                        f"D={st['mean_D_d']:6.3f} cert={st['pct_certified']:3.0f}% "
                        f"({time.perf_counter()-t_pt:.1f}s)",
                        flush=True,
                    )
                    grid_records.append(
                        {
                            "service": srv,
                            "policy": pol,
                            "param_name": pname,
                            "param_value": pval,
                            "active_top_n_screen": screen_top_n if screen_top_n is not None else -1,
                            "s_target": s_target,
                            "abs_dist_target": dist,
                            **st,
                        }
                    )
                    if dist < best_dist:
                        best_dist = dist
                        best_df = df_p
                        best_info = {"param_name": pname, "param_value": pval, **st}
                    if st["mean_swaps"] < s_target - 3.0:
                        print(f"    [{srv}] {pol:16s} early-stop (swaps={st['mean_swaps']:.2f} < {s_target-3.0:.1f})", flush=True)
                        break
                # Re-verify selected hinge policy on exact full 263 zones (active_top_n=None)
                if is_hinge:
                    t_ex = time.perf_counter()
                    df_exact = _run_batch(
                        pool, bundles, pol, best_info["param_value"],
                        active_top_n=None, tlim=90.0, rel_gap=0.0,
                    )
                    st_exact = _stats_from_df(df_exact)
                    best_info = {
                        "param_name": best_info["param_name"],
                        "param_value": best_info["param_value"],
                        "screen_top_n": screen_top_n,
                        "screen_mean_swaps": best_info["mean_swaps"],
                        "screen_mean_D_d": best_info["mean_D_d"],
                        "exact_full_zones": True,
                        "exact_verify_s": float(time.perf_counter() - t_ex),
                        **st_exact,
                    }
                    best_df = df_exact
                chosen_params[pol] = best_info
                dfs_by_policy[pol] = best_df
                print(
                    f"  [{srv}] {pol:16s} -> {best_info['param_name']}={best_info['param_value']} "
                    f"swaps={best_info['mean_swaps']:.2f} cov={best_info['pooled_cov_pct']:.4f}% "
                    f"D={best_info['mean_D_d']:.3f} cert={best_info['pct_certified']:.0f}% "
                    f"(no_inc={best_info['n_no_incumbent']})",
                    flush=True,
                )

            # Best-tuned full-horizon competitor on Tuning (excluding OpLoss-DRO and OpLoss-b0)
            fh_candidates = ["MCF-ConstCost", "MCF-PureDiagL1", "Error-DRO"]
            best_fh = min(fh_candidates, key=lambda p: chosen_params[p]["mean_D_d"])
            best_fh_d = chosen_params[best_fh]["mean_D_d"]
            tau_srv = 0.05 * best_fh_d
            delta_d_srv = 0.05 * best_fh_d

            # Compute MDE from first 8 full weeks (days 0..55) using weekly paired diffs vs OpLoss-DRO
            alpha_star = 0.05 / 8.0
            t_crit = float(student_t.ppf(1.0 - alpha_star / 2.0, df=7))
            t_pow = float(student_t.ppf(0.80, df=7))
            mde_by_contrast: dict[str, dict[str, float]] = {}
            df_op = dfs_by_policy["OpLoss-DRO"].sort_values("origin").reset_index(drop=True)
            for opp in ("Error-DRO", "MCF-ConstCost", "MCF-PureDiagL1", "sigma-Hysteresis"):
                df_opp = dfs_by_policy[opp].sort_values("origin").reset_index(drop=True)
                assert (df_op["origin"] == df_opp["origin"]).all()
                diff = (df_op["D_d"] - df_opp["D_d"]).to_numpy(dtype=float)
                wk = diff[:56].reshape(8, 7).mean(axis=1)
                s_q = float(np.std(wk, ddof=1))
                mde_8w = (t_crit + t_pow) * s_q / math.sqrt(8.0)
                mde_13w_proj = (t_crit + t_pow) * s_q / math.sqrt(13.0)
                mde_by_contrast[opp] = {
                    "tuning_mean_diff": float(diff.mean()),
                    "s_q_8w": s_q,
                    "mde_8w_holm8": float(mde_8w),
                    "mde_13w_projected_holm8": float(mde_13w_proj),
                }

            summary["services"][srv] = {
                "n_days": 61,
                "greedy_cap2": st_g,
                "nominal_milp": st_n,
                "H_srv_pp": float(headroom_pp),
                "delta_cov_ni_pp_20pct": float(delta_cov_ni),
                "s_target_swaps_per_day": int(s_target),
                "chosen_params": chosen_params,
                "best_fh_competitor": best_fh,
                "best_fh_mean_D_d": float(best_fh_d),
                "tau_srv_5pct_D_d": float(tau_srv),
                "delta_D_ni_sigma_hyst_5pct": float(delta_d_srv),
                "mde_holm8_from_8_full_weeks": mde_by_contrast,
                "elapsed_s": float(time.perf_counter() - t_srv),
            }
            print(
                f"[{srv}] DONE in {time.perf_counter()-t_srv:.1f}s | bestFH={best_fh} (D={best_fh_d:.3f}) | "
                f"tau=delta_D={tau_srv:.4f} | delta_Cov_NI={delta_cov_ni:.5f} pp",
                flush=True,
            )

    pd.DataFrame(grid_records).to_csv(OUT / "tuning_grid.csv", index=False)
    (OUT / "tuning_freeze_summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print("Wrote", OUT / "tuning_freeze_summary.json")


if __name__ == "__main__":
    main()
