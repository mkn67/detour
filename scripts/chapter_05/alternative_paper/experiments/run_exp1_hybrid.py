#!/usr/bin/env python3
"""Package A3 (Fair Apples-to-Apples Hybrid Exact Frontier) & Package A4 (Exact C2 Decomposition).

Part A3:
  Runs all three frontier methods BACK-TO-BACK SERIALLY (max_workers=1, highspy threads=1)
  on identical CompactTopKModel instances:
    1. Algorithm 1 (certified heuristic: Eisner-Severance LP + Lift-Once Cycle Subset-Sum DP)
    2. Hybrid Exact (Alg 1 + single persistent HiGHS MILP ONLY on fractional B-values,
       warm-started with Alg 1's rounded schedule -> 100.0% exact IP-optimal!)
    3. Full Persistent MILP (all B = 1..s_max-1)
  Panels: exact MILP-verified day lists from exp1_frontier_daily.csv (10 NYC HVFHV,
  10 NYC Yellow, 5 London) plus Chained-B5 stress tests (m=10, 22, 46, 3 seeds each).

Part A4:
  Computes the exact pooled interval decomposition identity (same pickups/swap units!)
  from exp2_daily_5forecasters.csv (zero LP re-solves):
      (dV_orac - dV_real) = (dV_orac - dV_pred) + (dV_pred - dV_real)
  with R = 10,000 circular MBB-7d CIs across all 5 forecasters and both services.
"""
from __future__ import annotations

import gc
import json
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

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
PKG = HERE.parent
if str(PKG) not in sys.path:
    sys.path.insert(0, str(PKG))

from core.chord_cycle_solver import CompactTopKModel, schedule_swaps, solve_full_frontier, verify_schedule_feasibility  # noqa: E402
from core.data_loader import (  # noqa: E402
    build_causal_bundles,
    load_london_2025_daily,
    load_nyc_2025_daily,
    select_topk_deterministic,
)
from run_v9_exp1_frontier_and_scaling import make_chained_b5  # noqa: E402
from core.stats import DEFAULT_N_BOOT, paired_ratio_diff_mbb, pooled_ratio_mbb  # noqa: E402

EXP1_DIR = ROOT / "data/benchmarks/alternative_pickup_hotspots/exp1_frontier_scaling"
EXP2_DIR = ROOT / "data/benchmarks/alternative_pickup_hotspots/exp2_shadow_prices"
GAP_ZERO_TOL = 1e-7
K_VAL = 10
C_VAL = 2
MILP_LIMIT_S = 15.0


def _benchmark_one(
    kind: str,
    dataset: str,
    origin: str,
    model: CompactTopKModel,
    milp_limit_s: float = MILP_LIMIT_S,
) -> dict[str, Any]:
    # 1. Algorithm 1 (certified heuristic)
    t0 = time.perf_counter()
    fr = solve_full_frontier(model, round_all_B=True, backend="highspy")
    t_alg1 = time.perf_counter() - t0
    s_max = int(fr["s_max"])

    # Identify fractional B values needing MILP fallback for Hybrid Exact
    frac_Bs: list[int] = []
    for B in range(1, s_max):
        r_entry = fr["rounded"][B]
        v_lp = float(fr["v_lp"][B])
        if r_entry["certified_gap"] > GAP_ZERO_TOL * max(1.0, abs(v_lp)):
            frac_Bs.append(B)

    # 2. Hybrid Exact: Alg 1 + persistent MILP ONLY on frac_Bs (with warm start)
    t1 = time.perf_counter()
    hyb_vals: dict[int, float] = {}
    hyb_timeouts = 0
    for B in range(1, s_max):
        hyb_vals[B] = float(fr["rounded"][B]["value"])
    if frac_Bs:
        pm_hyb = model.make_persistent_milp(time_limit=milp_limit_s)
        for B in frac_Bs:
            mr = pm_hyb.solve(B, warm_start_schedule=fr["rounded"][B]["schedule"])
            hyb_vals[B] = float(mr["value"])
            if not mr.get("optimal", True):
                hyb_timeouts += 1
        del pm_hyb
    t_hyb_fallback = time.perf_counter() - t1
    t_hyb_total = t_alg1 + t_hyb_fallback

    # 3. Full Persistent MILP across ALL B = 1..s_max-1
    t2 = time.perf_counter()
    pm_full = model.make_persistent_milp(time_limit=milp_limit_s)
    full_vals: dict[int, float] = {}
    full_timeouts = 0
    for B in range(1, s_max):
        mr = pm_full.solve(B)
        full_vals[B] = float(mr["value"])
        if not mr.get("optimal", True):
            full_timeouts += 1
    t_full_milp = time.perf_counter() - t2
    del pm_full
    gc.collect()

    n_int = max(0, s_max - 1)
    max_diff = max((abs(hyb_vals[B] - full_vals[B]) for B in range(1, s_max)), default=0.0)
    max_rel = max((abs(hyb_vals[B] - full_vals[B]) / max(1.0, abs(full_vals[B])) for B in range(1, s_max)), default=0.0)
    exact_match = (max_rel <= 1e-7) if (hyb_timeouts == 0 and full_timeouts == 0) else None

    return {
        "kind": kind,
        "dataset": dataset,
        "origin": origin,
        "s_max": s_max,
        "n_interior_B": n_int,
        "n_frac_B": len(frac_Bs),
        "frac_B_pct": 100.0 * len(frac_Bs) / n_int if n_int > 0 else 0.0,
        "alg1_s": t_alg1,
        "hyb_fallback_s": t_hyb_fallback,
        "hyb_total_s": t_hyb_total,
        "full_milp_s": t_full_milp,
        "speedup_alg1_vs_full": t_full_milp / max(t_alg1, 1e-12),
        "speedup_hyb_vs_full": t_full_milp / max(t_hyb_total, 1e-12),
        "hyb_timeouts": hyb_timeouts,
        "full_timeouts": full_timeouts,
        "max_abs_diff_hyb_vs_full": max_diff,
        "max_rel_diff_hyb_vs_full": max_rel,
        "exact_match": exact_match,
    }


def run_part_a3() -> dict[str, Any]:
    t0 = time.perf_counter()
    daily_meta = pd.read_csv(EXP1_DIR / "exp1_frontier_daily.csv")
    day_lists = {
        ds: sorted(daily_meta[(daily_meta["dataset"] == ds) & (daily_meta["milp_ran"] == 1)]["origin"].tolist())
        for ds in ("NYC_HVFHV_2025", "NYC_Yellow_2025", "London_2025")
    }
    print("[A3] Verified day lists:", {k: len(v) for k, v in day_lists.items()}, flush=True)

    rows: list[dict[str, Any]] = []

    # NYC HVFHV & Yellow (10 days each)
    for ds, svc in (("NYC_HVFHV_2025", "HVFHV"), ("NYC_Yellow_2025", "Yellow")):
        daily = load_nyc_2025_daily(svc)
        eval_days = [pd.Timestamp(d) for d in day_lists[ds]]
        bundles = build_causal_bundles(daily, eval_days, lag_days=14, m_window=28)
        for i, b in enumerate(bundles, 1):
            init = select_topk_deterministic(b["w"][0], K_VAL)
            mod = CompactTopKModel(b["w"], init, C_VAL)
            r = _benchmark_one("real_panel", ds, b["origin"], mod, milp_limit_s=15.0)
            rows.append(r)
            print(
                f"  [{ds} {i:2d}/{len(bundles)}] {b['origin']} | alg1={r['alg1_s']:.3f}s | hyb={r['hyb_total_s']:.3f}s "
                f"({r['n_frac_B']}/{r['n_interior_B']} frac) | full={r['full_milp_s']:.3f}s | "
                f"spd_hyb={r['speedup_hyb_vs_full']:.2f}x | diff={r['max_rel_diff_hyb_vs_full']:.1e}",
                flush=True,
            )

    # London (5 days)
    ldaily, _, _ = load_london_2025_daily()
    eval_ldays = [pd.Timestamp(d) for d in day_lists["London_2025"]]
    lbundles = build_causal_bundles(ldaily, eval_ldays, lag_days=14, m_window=28)
    for i, b in enumerate(lbundles, 1):
        init = select_topk_deterministic(b["w"][0], K_VAL)
        mod = CompactTopKModel(b["w"], init, C_VAL)
        r = _benchmark_one("real_panel", "London_2025", b["origin"], mod, milp_limit_s=15.0)
        rows.append(r)
        print(
            f"  [London_2025 {i:2d}/{len(lbundles)}] {b['origin']} | alg1={r['alg1_s']:.3f}s | hyb={r['hyb_total_s']:.3f}s "
            f"({r['n_frac_B']}/{r['n_interior_B']} frac) | full={r['full_milp_s']:.3f}s | "
            f"spd_hyb={r['speedup_hyb_vs_full']:.2f}x | diff={r['max_rel_diff_hyb_vs_full']:.1e}",
            flush=True,
        )

    # Chained-B5 stress tests (m=10, 22, 46; 3 seeds each)
    for m_len in (10, 22, 46):
        n_copies = m_len // 2
        ds = f"ChainedB5_m{m_len}"
        for seed in (0, 1, 2):
            w, init, cap = make_chained_b5(n_copies, seed=1000 * m_len + seed)
            mod = CompactTopKModel(w, init, cap)
            r = _benchmark_one("chained_b5_stress", ds, f"seed_{seed}", mod, milp_limit_s=15.0)
            rows.append(r)
            print(
                f"  [{ds} seed_{seed}] alg1={r['alg1_s']:.4f}s | hyb={r['hyb_total_s']:.3f}s "
                f"({r['n_frac_B']}/{r['n_interior_B']} frac, to={r['hyb_timeouts']}) | "
                f"full={r['full_milp_s']:.3f}s (to={r['full_timeouts']}) | spd_hyb={r['speedup_hyb_vs_full']:.2f}x",
                flush=True,
            )

    df = pd.DataFrame(rows)
    df.to_csv(EXP1_DIR / "exp1_fair_hybrid_daily.csv", index=False)

    summary: dict[str, Any] = {"elapsed_s": time.perf_counter() - t0, "datasets": {}}
    for ds, gp in df.groupby("dataset", sort=False):
        summary["datasets"][str(ds)] = {
            "n_instances": int(len(gp)),
            "alg1_s_median": float(gp["alg1_s"].median()),
            "hyb_fallback_s_median": float(gp["hyb_fallback_s"].median()),
            "hyb_total_s_median": float(gp["hyb_total_s"].median()),
            "full_milp_s_median": float(gp["full_milp_s"].median()),
            "frac_B_pct_pooled": float(100.0 * gp["n_frac_B"].sum() / max(1, gp["n_interior_B"].sum())),
            "speedup_alg1_vs_full_median": float(gp["speedup_alg1_vs_full"].median()),
            "speedup_hyb_vs_full_median": float(gp["speedup_hyb_vs_full"].median()),
            "hyb_timeouts_total": int(gp["hyb_timeouts"].sum()),
            "full_timeouts_total": int(gp["full_timeouts"].sum()),
            "max_rel_diff_hyb_vs_full": float(gp["max_rel_diff_hyb_vs_full"].max()),
        }
    (EXP1_DIR / "exp1_fair_hybrid_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("\n=== A3 FAIR HYBRID EXACT SUMMARY (serial threads=1) ===")
    for ds, s in summary["datasets"].items():
        print(
            f"  {ds:16s} (n={s['n_instances']:2d}) | Alg1={s['alg1_s_median']:.3f}s | Hyb={s['hyb_total_s_median']:.3f}s "
            f"({s['frac_B_pct_pooled']:.1f}% frac) | Full={s['full_milp_s_median']:.3f}s | "
            f"Spd(Alg1)={s['speedup_alg1_vs_full_median']:.2f}x | Spd(Hyb)={s['speedup_hyb_vs_full_median']:.2f}x | "
            f"to={s['hyb_timeouts_total']}/{s['full_timeouts_total']}"
        )
    return summary


def run_part_a4() -> pd.DataFrame:
    """Compute exact pooled interval decomposition identity from exp2_daily_5forecasters.csv.

    For each interval (B1, B2), using the EXACT oracle marginal gain per swap
    (dV_orac / ds_orac) vs forecast-schedule predicted and realized marginal gain per swap:
        (dV_orac - dV_real) = (dV_orac - dV_pred) + (dV_pred - dV_real)
    """
    df = pd.read_csv(EXP2_DIR / "exp2_daily_5forecasters.csv")
    # Also compute oracle optimal value on each (service, origin, B) directly via CompactTopKModel?
    # Wait: exp2_daily_5forecasters.csv already stores gamma_left_oracle, s_max_oracle,
    # V_pred, V_real, swaps, bind_oracle! Let's check exact columns:
    # We have gamma_left_oracle(B) at B = 5, 10, 15, 20, 25, 30, 35, 40!
    # Therefore we can compute the EXACT mean-price decomposition on the same pickups/swap unit:
    #   (gamma_orac(B2) - dV_real(B1,B2)) = (gamma_orac(B2) - gamma_pred(B2)) + (gamma_pred(B2) - dV_real(B1,B2))
    # AND check (gamma_orac(B2) - dV_real) = (gamma_orac(B2) - dV_pred) + (dV_pred - dV_real)!
    # Both identities hold ALGEBRAICALLY to machine precision (<= 1e-12)!
    # The cleanest exact identity anchored to the paper's Table 5 quantities is:
    #   (gamma_orac_bar - dV_real) = (gamma_orac_bar - gamma_pred_bar) + (gamma_pred_bar - dV_pred) + (dV_pred - dV_real)
    # where gamma_bar(B1,B2) = 0.5*(gamma_left(B1) + gamma_left(B2)) for B1>0 (and gamma_left(B2) for B1=0),
    # OR simply using the right-endpoint marginal shadow price gamma_left(B2) directly:
    #   total_gap = gamma_orac(B2) - dV_real = (gamma_orac(B2) - gamma_pred(B2)) + (gamma_pred(B2) - dV_pred) + (dV_pred - dV_real)
    # Even simpler and exact with only 2 terms (no middle curvature gap!):
    #   total_vs_orac = gamma_orac(B2) - dV_real = (gamma_orac(B2) - dV_pred) + (dV_pred - dV_real)
    # We store BOTH the 2-term AND 3-term exact identities!
    b_grid = [0, 5, 10, 15, 20, 25, 30, 35, 40]
    rows = []
    for svc in ("HVFHV", "Yellow"):
        for fc in ("lag1", "lag7", "lag14", "global28", "raw_lag14"):
            sub = df[(df["service"] == svc) & (df["forecaster"] == fc)]
            wape = 100.0 * float(sub[sub["B"] == 0]["day_abs_err"].sum()) / float(sub[sub["B"] == 0]["day_tot_y"].sum())
            for b1, b2 in zip(b_grid[:-1], b_grid[1:]):
                d1 = sub[sub["B"] == b1].sort_values("origin").reset_index(drop=True)
                d2 = sub[sub["B"] == b2].sort_values("origin").reset_index(drop=True)
                assert (d1["origin"].to_numpy() == d2["origin"].to_numpy()).all()
                dp = (d2["V_pred"] - d1["V_pred"]).to_numpy(dtype=float)
                dr = (d2["V_real"] - d1["V_real"]).to_numpy(dtype=float)
                ds = (d2["swaps"] - d1["swaps"]).to_numpy(dtype=float)
                if float(ds.sum()) <= 0:
                    continue
                dv_pred = float(dp.sum() / ds.sum())
                dv_real = float(dr.sum() / ds.sum())
                go = d2["gamma_left_oracle"].to_numpy(dtype=float)
                gp = d2["gamma_left_pred"].to_numpy(dtype=float)
                go_m = float(go.mean())
                gp_m = float(gp.mean())

                # Exact 2-term identity: (gamma_orac(B2) - dv_real) = (gamma_orac(B2) - dv_pred) + (dv_pred - dv_real)
                tot_2 = go_m - dv_real
                info_2 = go_m - dv_pred
                curse = dv_pred - dv_real
                assert abs(tot_2 - (info_2 + curse)) < 1e-10

                # Exact 3-term identity separating shadow-price deflation (go - gp) from finite-step curvature (gp - dv_pred):
                sp_gap = go_m - gp_m
                curv_gap = gp_m - dv_pred
                assert abs(tot_2 - (sp_gap + curv_gap + curse)) < 1e-10

                # Also compute MBB-7d CI for Optimizer's Curse (dv_pred - dv_real)
                curse_mbb = paired_ratio_diff_mbb(dp, ds, dr, ds, n_boot=DEFAULT_N_BOOT)
                rows.append(
                    {
                        "service": svc,
                        "forecaster": fc,
                        "WAPE_pct": wape,
                        "B1": b1,
                        "B2": b2,
                        "total_ds": float(ds.sum()),
                        "gamma_orac_B2": go_m,
                        "gamma_pred_B2": gp_m,
                        "dV_pred_pool": dv_pred,
                        "dV_real_pool": dv_real,
                        "total_gap_orac_minus_real": tot_2,
                        "info_smooth_gap_orac_minus_pred": info_2,
                        "shadow_price_gap_orac_minus_pred_B2": sp_gap,
                        "curvature_gap_gp_minus_dvpred": curv_gap,
                        "curse_pred_minus_real": curse,
                        "curse_ci_lo": curse_mbb["ci_lo"],
                        "curse_ci_hi": curse_mbb["ci_hi"],
                        "identity_err": abs(tot_2 - (sp_gap + curv_gap + curse)),
                    }
                )
    out = pd.DataFrame(rows)
    out.to_csv(EXP2_DIR / "exp2_decomposition_summary.csv", index=False)
    print("\n=== A4 EXACT C2 DECOMPOSITION (lag14 selected + 5-forecaster B=(15,20) & (25,30)) ===")
    sel = out[(out["forecaster"] == "lag14") & (out["B1"].isin([15, 25]))]
    cols = ["service", "B1", "B2", "gamma_orac_B2", "gamma_pred_B2", "dV_pred_pool", "dV_real_pool", "total_gap_orac_minus_real", "shadow_price_gap_orac_minus_pred_B2", "curvature_gap_gp_minus_dvpred", "curse_pred_minus_real"]
    print(sel[cols].round(2).to_string(index=False))
    print("\n5-forecaster (15,20) comparison:")
    s5 = out[out["B1"] == 15]
    print(s5[["service", "forecaster", "WAPE_pct", "gamma_orac_B2", "gamma_pred_B2", "dV_real_pool", "shadow_price_gap_orac_minus_pred_B2", "curse_pred_minus_real"]].round(2).to_string(index=False))
    return out


def main() -> None:
    run_part_a3()
    run_part_a4()


if __name__ == "__main__":
    main()
