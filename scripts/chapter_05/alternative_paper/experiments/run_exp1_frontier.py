#!/usr/bin/env python3
"""Experiment 1 (RQ1 / C1): Persistent HiGHS Algorithm 1 vs. Persistent HiGHS MILP.

Streamlined 3-stage runner with live ``as_completed`` logging & per-stage CSV checkpoints:
  Stage A — Full-92 real mobility panels (ProcessPoolExecutor max_workers=4, threads=1/worker):
    - NYC 2025 HVFHV (92d Alg 1; 10 evenly spaced days persistent MILP full frontier)
    - NYC 2025 Yellow (92d Alg 1; 10 evenly spaced days persistent MILP full frontier)
    - London 2025 Santander Cycles (92d Alg 1, Z=810; 5 evenly spaced days persistent MILP)
  Stage B — Uncontended Serial Timing Calibration (max_workers=1, threads=1):
    - 2 NYC HVFHV days, 2 NYC Yellow days, 1 London day (2025-07-01).
  Stage C — Synthetic Scaling & Chained-B5 Fractional Stress Test (max_workers=4, threads=1):
    - Scaling grid (Z, T, K, c) in {(263,24,10,2), (810,24,10,2), (2000,24,10,2),
      (810,48,10,2), (810,24,20,3)} (3 seeds each).
    - Chained-B5 stress grid at T in {11, 23, 47} (m in {10, 22, 46}, 3 seeds each),
      measuring BOTH cold persistent MILP and warm-started persistent MILP.
"""
from __future__ import annotations

import gc
import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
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

from core.chord_cycle_solver import (  # noqa: E402
    CompactTopKModel,
    solve_full_frontier,
    verify_schedule_feasibility,
)
from core.data_loader import (  # noqa: E402
    build_causal_bundles,
    load_london_2025_daily,
    load_nyc_2025_daily,
    select_topk_deterministic,
)

OUT_DIR = ROOT / "data/benchmarks/alternative_pickup_hotspots/exp1_frontier_scaling"
REPORT_PATH = ROOT / "chapters/05_conclusion_future_work/alternative_paper/notes/EXP1_RESULTS_SUMMARY.md"
K_REAL = 10
C_REAL = 2
GAP_ZERO_TOL = 1e-7
WORKERS_STAGE_A = 4
WORKERS_STAGE_C = 4


def _run_one_task(task: tuple[Any, ...]) -> dict[str, Any]:
    (
        dataset,
        origin,
        reward,
        initial,
        cap,
        run_milp,
        milp_time_limit,
        sample_if_slow,
        run_warmstart,
        kind,
    ) = task
    model = CompactTopKModel(reward, initial, cap)
    fr = solve_full_frontier(model, round_all_B=True, backend="highspy")
    m = model.m
    s_max = int(fr["s_max"])
    n_budgets_eval = max(0, s_max - 1)

    milp_setup_s = float("nan")
    milp_solve_s = float("nan")
    milp_warmstart_s = float("nan")
    milp_mode = "none"
    n_ip_optimal = -1
    n_fractional_B = -1
    n_milp_B_checked = 0
    n_milp_timeouts = 0
    max_gap_vs_ip = float("nan")
    mean_milp_nodes = float("nan")

    if run_milp and n_budgets_eval > 0:
        pm = model.make_persistent_milp(time_limit=milp_time_limit)
        milp_setup_s = float(pm.setup_s)
        all_bs = list(range(1, s_max))
        if sample_if_slow and len(all_bs) > 5:
            probe_bs = [all_bs[0], all_bs[len(all_bs) // 2], all_bs[-1]]
            t_p = 0.0
            for pb in probe_bs:
                t_p += pm.solve(pb)["solve_s"]
            est_full = (t_p / len(probe_bs)) * len(all_bs)
            if est_full > 20.0:
                idx = np.linspace(0, len(all_bs) - 1, 5, dtype=int)
                eval_bs = sorted({all_bs[int(i)] for i in idx})
                milp_mode = "sampled_5B"
            else:
                eval_bs = all_bs
                milp_mode = "full"
        else:
            eval_bs = all_bs
            milp_mode = "full"

        t_m = 0.0
        t_ws = 0.0
        ip_opt = 0
        frac_b = 0
        max_g_ip = 0.0
        nodes_list: list[int] = []
        for B in eval_bs:
            mr = pm.solve(B)
            t_m += mr["solve_s"]
            nodes_list.append(int(mr["nodes"]))
            if not mr["optimal"]:
                n_milp_timeouts += 1
            r = fr["rounded"][B]
            gap_ip = max(0.0, mr["value"] - r["value"])
            if gap_ip <= GAP_ZERO_TOL * max(1.0, abs(mr["value"])):
                ip_opt += 1
            if gap_ip > max_g_ip:
                max_g_ip = gap_ip
            if fr["v_lp"][B] - mr["value"] > GAP_ZERO_TOL * max(1.0, abs(fr["v_lp"][B])):
                frac_b += 1
            if run_warmstart:
                mw = pm.solve(B, warm_start_schedule=r["schedule"])
                t_ws += mw["solve_s"]

        n_milp_B_checked = len(eval_bs)
        if milp_mode == "sampled_5B":
            milp_solve_s = (t_m / n_milp_B_checked) * n_budgets_eval
        else:
            milp_solve_s = t_m
        milp_warmstart_s = t_ws if run_warmstart else float("nan")
        n_ip_optimal = ip_opt
        n_fractional_B = frac_b
        max_gap_vs_ip = max_g_ip
        mean_milp_nodes = float(np.mean(nodes_list)) if nodes_list else 0.0
        del pm
    elif run_milp and n_budgets_eval == 0:
        milp_setup_s = 0.0
        milp_solve_s = 0.0
        milp_mode = "full"
        n_ip_optimal = 0
        n_fractional_B = 0
        max_gap_vs_ip = 0.0
        mean_milp_nodes = 0.0

    # Verify Theorem 1 and Corollary 1 on ALL interior integer budgets B in [1, s_max-1].
    n_gap_zero = 0
    max_abs_gap = 0.0
    max_rel_gap = 0.0
    max_bound_ratio = 0.0
    all_bound_ok = True
    for B in range(1, s_max):
        r = fr["rounded"][B]
        verify_schedule_feasibility(r["schedule"], initial, cap, budget=B)
        if r["self_swaps"] != 0:
            raise AssertionError(f"Self-swap in {dataset} {origin} B={B}")
        v_lp = float(fr["v_lp"][B])
        gap = max(0.0, v_lp - r["value"])
        tol = GAP_ZERO_TOL * max(1.0, abs(v_lp))
        if gap <= tol:
            n_gap_zero += 1
        if gap > max_abs_gap:
            max_abs_gap = gap
        if v_lp > 0 and gap / v_lp > max_rel_gap:
            max_rel_gap = gap / v_lp
        g_left = float(fr["gamma_left"][B])
        th_bound = g_left * (m - 1)
        if gap > th_bound + tol:
            all_bound_ok = False
        if th_bound > tol:
            max_bound_ratio = max(max_bound_ratio, gap / th_bound)

    alg1_total = float(fr["build_s"] + fr["total_s"])
    milp_total = (float(model.build_s) + milp_setup_s + milp_solve_s) if np.isfinite(milp_solve_s) else float("nan")
    speedup = (milp_solve_s / alg1_total) if (np.isfinite(milp_solve_s) and alg1_total > 0) else float("nan")
    speedup_inc = (milp_total / alg1_total) if (np.isfinite(milp_total) and alg1_total > 0) else float("nan")

    out = {
        "kind": kind,
        "dataset": dataset,
        "origin": origin,
        "Z": int(model.Z),
        "T": int(model.T),
        "K": int(model.K),
        "c": int(cap),
        "s_max": s_max,
        "n_budgets_eval": int(n_budgets_eval),
        "n_breakpoints": int(fr["n_breakpoints"]),
        "n_lp_solves": int(fr["n_lp_solves"]),
        "total_lp_iters": int(fr["total_lp_iters"]),
        "mean_lp_iters": float(fr["mean_lp_iters"]),
        "build_s": float(fr["build_s"]),
        "lp_setup_s": float(fr["lp_setup_s"]),
        "lp_solve_s": float(fr["lp_solve_s"]),
        "lift_dp_s": float(fr["lift_dp_s"]),
        "alg1_total_s": alg1_total,
        "milp_ran": int(run_milp),
        "milp_mode": milp_mode,
        "milp_n_B_checked": int(n_milp_B_checked),
        "n_milp_timeouts": int(n_milp_timeouts),
        "milp_setup_s": milp_setup_s,
        "milp_frontier_solve_s": float(milp_solve_s),
        "milp_warmstart_s": float(milp_warmstart_s),
        "milp_mean_nodes": mean_milp_nodes,
        "speedup_milp_solve_vs_alg1": float(speedup),
        "speedup_milp_total_vs_alg1": float(speedup_inc),
        "n_gap_zero": int(n_gap_zero),
        "frac_gap_zero": float(n_gap_zero / n_budgets_eval) if n_budgets_eval > 0 else 1.0,
        "n_ip_optimal": int(n_ip_optimal),
        "frac_ip_optimal": float(n_ip_optimal / n_milp_B_checked) if n_milp_B_checked > 0 else (1.0 if run_milp else float("nan")),
        "n_fractional_B_gap": int(n_fractional_B),
        "max_abs_gap_vs_lp": float(max_abs_gap),
        "max_rel_gap_vs_lp": float(max_rel_gap),
        "max_gap_vs_ip": float(max_gap_vs_ip),
        "max_cycle_ds": int(fr["max_cycle_ds"]),
        "m_minus_1": int(m - 1),
        "max_bound_ratio": float(max_bound_ratio),
        "max_soft_dev": int(fr["max_soft_dev"]),
        "floor_m_half": int(m // 2),
        "all_bound_ok": int(all_bound_ok),
    }
    del fr, model
    if run_milp:
        gc.collect()
    return out


def make_chained_b5(n_gadgets: int, seed: int) -> tuple[np.ndarray, np.ndarray, int]:
    rng = np.random.default_rng(seed)
    T = 2 * n_gadgets + 1
    reward = np.zeros((T, 2), dtype=np.float64)
    for g in range(n_gadgets):
        bump = 1.0 + float(rng.uniform(0.0, 0.25))
        reward[2 * g + 1, 1] = bump
        reward[2 * g + 2, 0] = bump
    init = np.array([True, False], dtype=bool)
    return reward, init, 1


def make_synthetic_instance(Z: int, T: int, K: int, cap: int, seed: int) -> tuple[np.ndarray, np.ndarray, int]:
    rng = np.random.default_rng(seed)
    z_base = np.exp(rng.normal(2.0, 1.1, size=Z))
    t_prof = 0.6 + 0.6 * np.sin(2.0 * np.pi * np.arange(T) / 24.0 - 1.2)
    noise = rng.lognormal(0.0, 0.25, size=(T, Z))
    reward = z_base[None, :] * t_prof[:, None] * noise
    init = select_topk_deterministic(reward[0], K)
    return reward, init, cap


def _run_pool_logged(tasks: list[tuple[Any, ...]], max_workers: int, stage_label: str) -> list[dict[str, Any]]:
    t0 = time.perf_counter()
    results: list[dict[str, Any]] = []
    total = len(tasks)
    done = 0
    with ProcessPoolExecutor(max_workers=max_workers) as ex:
        futs = [ex.submit(_run_one_task, t) for t in tasks]
        for fut in as_completed(futs):
            r = fut.result()
            results.append(r)
            done += 1
            elapsed = time.perf_counter() - t0
            if r["milp_ran"] == 1:
                print(
                    f"  [{stage_label} {done:3d}/{total} | {elapsed:5.1f}s] "
                    f"{r['dataset']} {r['origin']} ({r['milp_mode']}, to={r['n_milp_timeouts']}): "
                    f"alg1={r['alg1_total_s']:.3f}s milp={r['milp_frontier_solve_s']:.3f}s "
                    f"speedup={r['speedup_milp_solve_vs_alg1']:.2f}x gap0={100*r['frac_gap_zero']:.1f}%",
                    flush=True,
                )
            elif done % 15 == 0 or done == total:
                print(f"  [{stage_label} {done:3d}/{total} | {elapsed:5.1f}s] progress ({r['dataset']} {r['origin']} alg1={r['alg1_total_s']:.3f}s)", flush=True)
    return results


def summarize_dataset(df: pd.DataFrame) -> dict[str, Any]:
    milp_df = df[df["milp_ran"] == 1]
    n_b_tot = int(df["n_budgets_eval"].sum())
    n_gz_tot = int(df["n_gap_zero"].sum())
    out: dict[str, Any] = {
        "n_days": int(len(df)),
        "Z": int(df["Z"].iloc[0]),
        "T": int(df["T"].iloc[0]),
        "K": int(df["K"].iloc[0]),
        "c": int(df["c"].iloc[0]),
        "total_budgets_eval": n_b_tot,
        "mean_s_max": float(df["s_max"].mean()),
        "mean_n_breakpoints": float(df["n_breakpoints"].mean()),
        "mean_n_lp_solves": float(df["n_lp_solves"].mean()),
        "mean_lp_iters": float(df["mean_lp_iters"].mean()),
        "build_s_median": float(df["build_s"].median()),
        "lp_setup_s_median": float(df["lp_setup_s"].median()),
        "lp_solve_s_median": float(df["lp_solve_s"].median()),
        "lift_dp_s_median": float(df["lift_dp_s"].median()),
        "alg1_total_s_median": float(df["alg1_total_s"].median()),
        "alg1_total_s_sum": float(df["alg1_total_s"].sum()),
        "gap_zero_count": n_gz_tot,
        "gap_zero_pct": float(100.0 * n_gz_tot / n_b_tot) if n_b_tot > 0 else 100.0,
        "max_abs_gap_vs_lp": float(df["max_abs_gap_vs_lp"].max()),
        "max_rel_gap_vs_lp_pct": float(100.0 * df["max_rel_gap_vs_lp"].max()),
        "max_cycle_ds": int(df["max_cycle_ds"].max()),
        "median_max_cycle_ds": float(df["max_cycle_ds"].median()),
        "m_minus_1": int(df["m_minus_1"].iloc[0]),
        "max_bound_ratio": float(df["max_bound_ratio"].max()),
        "max_soft_dev": int(df["max_soft_dev"].max()),
        "floor_m_half": int(df["floor_m_half"].iloc[0]),
        "all_bound_ok": bool((df["all_bound_ok"] == 1).all()),
        "milp_n_days": int(len(milp_df)),
    }
    if len(milp_df) > 0:
        mb_tot = int(milp_df["milp_n_B_checked"].sum())
        ip_tot = int(milp_df["n_ip_optimal"].sum())
        fr_tot = int(milp_df["n_fractional_B_gap"].sum())
        to_tot = int(milp_df["n_milp_timeouts"].sum())
        modes = sorted(milp_df["milp_mode"].unique().tolist())
        out.update(
            {
                "milp_mode": ",".join(modes),
                "milp_timeouts": to_tot,
                "milp_setup_s_median": float(milp_df["milp_setup_s"].median()),
                "milp_frontier_solve_s_median": float(milp_df["milp_frontier_solve_s"].median()),
                "milp_frontier_solve_s_sum": float(milp_df["milp_frontier_solve_s"].sum()),
                "milp_warmstart_s_median": float(milp_df["milp_warmstart_s"].dropna().median()) if milp_df["milp_warmstart_s"].notna().any() else None,
                "milp_mean_nodes": float(milp_df["milp_mean_nodes"].mean()),
                "speedup_median": float(milp_df["speedup_milp_solve_vs_alg1"].median()),
                "speedup_inc_setup_median": float(milp_df["speedup_milp_total_vs_alg1"].median()),
                "speedup_sum_ratio": float(
                    milp_df["milp_frontier_solve_s"].sum() / milp_df["alg1_total_s"].sum()
                )
                if milp_df["alg1_total_s"].sum() > 0
                else float("nan"),
                "milp_B_checked": mb_tot,
                "ip_optimal_count": ip_tot,
                "ip_optimal_pct": float(100.0 * ip_tot / mb_tot) if mb_tot > 0 else 100.0,
                "fractional_B_gap_count": fr_tot,
                "fractional_B_gap_pct": float(100.0 * fr_tot / mb_tot) if mb_tot > 0 else 0.0,
                "max_gap_vs_ip": float(milp_df["max_gap_vs_ip"].max()),
            }
        )
    return out


def main() -> None:
    t_wall0 = time.perf_counter()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    q3_start = pd.Timestamp("2025-07-01")
    q3_end = pd.Timestamp("2025-10-01")

    print("[Exp1] Loading cached NYC 2025 & London 2025 panels...", flush=True)
    hvfhv_daily = load_nyc_2025_daily("HVFHV")
    yellow_daily = load_nyc_2025_daily("Yellow")
    ld_daily, ld_stations, ld_excl = load_london_2025_daily()
    assert len(ld_stations) == 810, f"Unexpected London station count: {len(ld_stations)}"

    h_bundles = build_causal_bundles(hvfhv_daily, [d for d in sorted(hvfhv_daily) if q3_start <= d < q3_end], lag_days=14, m_window=28)
    y_bundles = build_causal_bundles(yellow_daily, [d for d in sorted(yellow_daily) if q3_start <= d < q3_end], lag_days=14, m_window=28)
    l_bundles = build_causal_bundles(ld_daily, [d for d in sorted(ld_daily) if q3_start <= d < q3_end], lag_days=14, m_window=28)

    # ------------------------------------------------------------------
    # Stage A: Full-92 Real Panels (max_workers=4, threads=1/worker)
    # ------------------------------------------------------------------
    t_a0 = time.perf_counter()
    h_milp_idx = set(np.linspace(0, len(h_bundles) - 1, 10, dtype=int).tolist())
    y_milp_idx = set(np.linspace(0, len(y_bundles) - 1, 10, dtype=int).tolist())
    l_milp_idx = set(np.linspace(0, len(l_bundles) - 1, 5, dtype=int).tolist())

    stage_a_tasks: list[tuple[Any, ...]] = []
    # Submit MILP-enabled days first so they overlap neatly with fast Alg1-only days.
    for ds_name, bundles, m_idx in (
        ("London_2025", l_bundles, l_milp_idx),
        ("NYC_HVFHV_2025", h_bundles, h_milp_idx),
        ("NYC_Yellow_2025", y_bundles, y_milp_idx),
    ):
        for i in sorted(m_idx):
            b = bundles[i]
            init = select_topk_deterministic(b["w"][0], K_REAL)
            stage_a_tasks.append((ds_name, b["origin"], b["w"], init, C_REAL, True, 15.0, False, False, "real_panel"))
    for ds_name, bundles, m_idx in (
        ("London_2025", l_bundles, l_milp_idx),
        ("NYC_HVFHV_2025", h_bundles, h_milp_idx),
        ("NYC_Yellow_2025", y_bundles, y_milp_idx),
    ):
        for i, b in enumerate(bundles):
            if i in m_idx:
                continue
            init = select_topk_deterministic(b["w"][0], K_REAL)
            stage_a_tasks.append((ds_name, b["origin"], b["w"], init, C_REAL, False, 15.0, False, False, "real_panel"))

    print(f"[Exp1] Stage A: running {len(stage_a_tasks)} day-tasks on {WORKERS_STAGE_A} workers (threads=1 each)...", flush=True)
    daily_rows = _run_pool_logged(stage_a_tasks, max_workers=WORKERS_STAGE_A, stage_label="StageA")
    daily_df = pd.DataFrame(daily_rows).sort_values(["dataset", "origin"]).reset_index(drop=True)
    daily_df.to_csv(OUT_DIR / "exp1_frontier_daily.csv", index=False)
    t_a = time.perf_counter() - t_a0
    print(f"[Exp1] Stage A DONE in {t_a:.1f}s -> saved exp1_frontier_daily.csv", flush=True)

    # ------------------------------------------------------------------
    # Stage B: Uncontended Serial Timing Calibration (max_workers=1)
    # ------------------------------------------------------------------
    t_b0 = time.perf_counter()
    print("[Exp1] Stage B: uncontended serial timing calibration (max_workers=1, threads=1)...", flush=True)
    serial_rows: list[dict[str, Any]] = []
    for ds_name, bundles, indices in (
        ("NYC_HVFHV_2025", h_bundles, [0, len(h_bundles) - 1]),
        ("NYC_Yellow_2025", y_bundles, [0, len(y_bundles) - 1]),
        ("London_2025", l_bundles, [0]),
    ):
        for i in indices:
            b = bundles[i]
            init = select_topk_deterministic(b["w"][0], K_REAL)
            r = _run_one_task((ds_name, b["origin"], b["w"], init, C_REAL, True, 15.0, False, False, "serial_calibration"))
            serial_rows.append(r)
            print(
                f"  [StageB] {ds_name} {b['origin']}: Alg1={r['alg1_total_s']:.3f}s "
                f"(iters={r['mean_lp_iters']:.1f}) | MILP={r['milp_frontier_solve_s']:.3f}s "
                f"(to={r['n_milp_timeouts']}) | speedup={r['speedup_milp_solve_vs_alg1']:.2f}x",
                flush=True,
            )
    serial_df = pd.DataFrame(serial_rows)
    serial_df.to_csv(OUT_DIR / "exp1_serial_calibration.csv", index=False)
    t_b = time.perf_counter() - t_b0
    print(f"[Exp1] Stage B DONE in {t_b:.1f}s -> saved exp1_serial_calibration.csv", flush=True)

    # ------------------------------------------------------------------
    # Stage C: Synthetic Scaling & Chained-B5 Fractional Stress Test
    # ------------------------------------------------------------------
    t_c0 = time.perf_counter()
    stage_c_tasks: list[tuple[Any, ...]] = []
    scaling_cfgs = [
        (263, 24, 10, 2, 3, True, False),
        (810, 24, 10, 2, 3, True, False),
        (2000, 24, 10, 2, 3, False, True),
        (810, 48, 10, 2, 3, False, True),
        (810, 24, 20, 3, 3, False, True),
    ]
    for (Z, T, K, cap, n_seeds, all_milp, sample_slow) in scaling_cfgs:
        label = f"Synth_Z{Z}_T{T}_K{K}_c{cap}"
        for s in range(n_seeds):
            reward, init, c = make_synthetic_instance(Z, T, K, cap, seed=1000 + s + Z + T)
            do_milp = all_milp or (s == 0)
            stage_c_tasks.append((label, f"seed_{s}", reward, init, c, do_milp, 15.0, sample_slow, False, "synthetic_scaling"))

    for T_target in (11, 23, 47):
        n_g = (T_target - 1) // 2
        label = f"ChainedB5_m{2 * n_g}"
        for s in range(3):
            reward, init, c = make_chained_b5(n_g, seed=5000 + 10 * T_target + s)
            stage_c_tasks.append((label, f"seed_{s}", reward, init, c, True, 15.0, False, True, "chained_b5_stress"))

    print(f"[Exp1] Stage C: running {len(stage_c_tasks)} synthetic/stress tasks on {WORKERS_STAGE_C} workers...", flush=True)
    stress_rows = _run_pool_logged(stage_c_tasks, max_workers=WORKERS_STAGE_C, stage_label="StageC")
    stress_df = pd.DataFrame(stress_rows).sort_values(["kind", "dataset", "origin"]).reset_index(drop=True)
    stress_df.to_csv(OUT_DIR / "exp1_scaling_stress.csv", index=False)
    t_c = time.perf_counter() - t_c0
    print(f"[Exp1] Stage C DONE in {t_c:.1f}s -> saved exp1_scaling_stress.csv", flush=True)

    # Build summary JSON
    serial_summary = {}
    for ds in ("NYC_HVFHV_2025", "NYC_Yellow_2025", "London_2025"):
        sdf = serial_df[serial_df["dataset"] == ds]
        pdf = daily_df[(daily_df["dataset"] == ds) & (daily_df["milp_ran"] == 1)]
        serial_summary[ds] = {
            "n_cal_days": int(len(sdf)),
            "dates": sdf["origin"].tolist(),
            "serial_alg1_median_s": float(sdf["alg1_total_s"].median()),
            "serial_milp_median_s": float(sdf["milp_frontier_solve_s"].median()),
            "serial_speedup_median": float(sdf["speedup_milp_solve_vs_alg1"].median()),
            "serial_mean_lp_iters": float(sdf["mean_lp_iters"].mean()),
            "pool4_alg1_median_s": float(pdf["alg1_total_s"].median()),
            "pool4_milp_median_s": float(pdf["milp_frontier_solve_s"].median()),
            "pool4_speedup_median": float(pdf["speedup_milp_solve_vs_alg1"].median()),
        }

    all_ok = bool(daily_df["all_bound_ok"].all() and serial_df["all_bound_ok"].all() and stress_df["all_bound_ok"].all())
    summary = {
        "backend": "highspy (HiGHS 1.16.1 persistent LP dual-simplex warm-start vs persistent MILP)",
        "london_station_count": len(ld_stations),
        "london_excluded_q3_trip_share_pct": float(100.0 * ld_excl),
        "stage_wall_s": {"stage_a": float(t_a), "stage_b_serial": float(t_b), "stage_c_stress": float(t_c)},
        "total_wall_s": float(time.perf_counter() - t_wall0),
        "all_bound_ok": all_ok,
        "real_panels": {
            ds: summarize_dataset(daily_df[daily_df["dataset"] == ds])
            for ds in ("NYC_HVFHV_2025", "NYC_Yellow_2025", "London_2025")
        },
        "serial_timing_calibration": serial_summary,
        "stress_panels": {
            ds: summarize_dataset(stress_df[stress_df["dataset"] == ds])
            for ds in stress_df["dataset"].unique().tolist()
        },
    }
    (OUT_DIR / "exp1_frontier_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    # Write Markdown summary report
    lines = [
        "# Experiment 1 Results Summary — V9.5 (`C1`: Persistent HiGHS Full-Frontier Solver & Scaling)",
        "",
        "- **Backend:** Persistent `highspy` (HiGHS 1.16.1, `threads=1`, `OMP_NUM_THREADS=1`, shared exact sparse matrices — zero rebuilds for either `Alg 1` or `MILP`).",
        f"- **Wall time:** Stage A (4w) `{t_a:.1f}s` | Stage B (1w serial) `{t_b:.1f}s` | Stage C (4w stress) `{t_c:.1f}s` | **Total `{summary['total_wall_s']:.1f}s`**.",
        f"- **London pre-Q3 active stations:** `{len(ld_stations)}` (excluded Q3 trip share from 2 new stations: `{100.0 * ld_excl:.4f}%`).",
        f"- **All Theorem 1 / Corollary 1 bounds & zero self-swaps:** **{'100% PASS' if all_ok else 'FAIL'}**.",
        "",
        "## 1. Real Urban Mobility Panels (Q3/2025, `F2 lag=14`, `T=24, K=10, c=2`)",
        "",
        "| Dataset | Days (MILP) | `build` / `lp_set` / `lp` / `dp` (med s) | `Alg 1` med (s) | `MILP` med (s) | Speedup (med / sum) | LP solves (mean) | LP iters/chord | Gap=0 vs LP (%) | IP-opt (%) | Frac B-gap (%) | Timeouts | max `Δs(C)` / `m-1` | max soft dev / `⌊m/2⌋` |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for ds in ("NYC_HVFHV_2025", "NYC_Yellow_2025", "London_2025"):
        s = summary["real_panels"][ds]
        lines.append(
            f"| `{ds}` | {s['n_days']} ({s['milp_n_days']}) | "
            f"{s['build_s_median']:.3f} / {s['lp_setup_s_median']:.3f} / {s['lp_solve_s_median']:.3f} / {s['lift_dp_s_median']:.3f} | "
            f"{s['alg1_total_s_median']:.3f} | {s['milp_frontier_solve_s_median']:.3f} | "
            f"**{s['speedup_median']:.2f}×** / {s['speedup_sum_ratio']:.2f}× | "
            f"{s['mean_n_lp_solves']:.1f} | {s['mean_lp_iters']:.1f} | "
            f"{s['gap_zero_pct']:.2f}% | {s['ip_optimal_pct']:.2f}% | {s['fractional_B_gap_pct']:.2f}% | "
            f"{s['milp_timeouts']} | {s['max_cycle_ds']} / {s['m_minus_1']} | {s['max_soft_dev']} / {s['floor_m_half']} |"
        )

    lines += [
        "",
        "## 2. Uncontended Serial Timing Calibration (`max_workers=1`, `threads=1`) vs. 4-Worker Pool",
        "",
        "| Dataset | Cal dates | Serial `Alg 1` med (s) | Serial `MILP` med (s) | Serial speedup (med) | 4w `Alg 1` med (s) | 4w `MILP` med (s) | 4w speedup (med) |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for ds in ("NYC_HVFHV_2025", "NYC_Yellow_2025", "London_2025"):
        c = serial_summary[ds]
        lines.append(
            f"| `{ds}` | {', '.join(c['dates'])} | {c['serial_alg1_median_s']:.3f} | {c['serial_milp_median_s']:.3f} | "
            f"**{c['serial_speedup_median']:.2f}×** | {c['pool4_alg1_median_s']:.3f} | {c['pool4_milp_median_s']:.3f} | "
            f"{c['pool4_speedup_median']:.2f}× |"
        )

    lines += [
        "",
        "## 3. Synthetic Scaling & Chained-$B_5$ Fractional Stress Test",
        "",
        "| Suite | Seeds (MILP, mode) | `Alg 1` med (s) | `MILP` cold med (s) | `MILP` WS med (s) | Speedup (med) | LP iters/chord | Gap=0 vs LP (%) | IP-opt (%) | Frac B-gap (%) | max `Δs(C)` / `m-1` | max bound ratio |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for ds, s in summary["stress_panels"].items():
        ws = f"{s['milp_warmstart_s_median']:.3f}" if s.get("milp_warmstart_s_median") is not None else "—"
        lines.append(
            f"| `{ds}` | {s['n_days']} ({s['milp_n_days']}, `{s.get('milp_mode', 'none')}`) | "
            f"{s['alg1_total_s_median']:.3f} | {s.get('milp_frontier_solve_s_median', float('nan')):.3f} | {ws} | "
            f"**{s.get('speedup_median', float('nan')):.2f}×** | {s['mean_lp_iters']:.1f} | "
            f"{s['gap_zero_pct']:.2f}% | {s.get('ip_optimal_pct', float('nan')):.2f}% | {s.get('fractional_B_gap_pct', float('nan')):.2f}% | "
            f"{s['max_cycle_ds']} / {s['m_minus_1']} | {s['max_bound_ratio']:.3f} |"
        )

    lines += [
        "",
        "## 4. Outputs",
        "- `data/benchmarks/alternative_pickup_hotspots/exp1_frontier_scaling/exp1_frontier_daily.csv`",
        "- `data/benchmarks/alternative_pickup_hotspots/exp1_frontier_scaling/exp1_serial_calibration.csv`",
        "- `data/benchmarks/alternative_pickup_hotspots/exp1_frontier_scaling/exp1_frontier_summary.json`",
        "- `data/benchmarks/alternative_pickup_hotspots/exp1_frontier_scaling/exp1_scaling_stress.csv`",
    ]
    REPORT_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"[Exp1] ALL DONE in {summary['total_wall_s']:.1f}s -> {REPORT_PATH}", flush=True)


if __name__ == "__main__":
    main()
