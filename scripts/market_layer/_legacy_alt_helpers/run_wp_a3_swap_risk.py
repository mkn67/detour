#!/usr/bin/env python3
"""WP-A3: Shrinkage Joint Downside Swap-Risk MILP Dev Calibration, Selection & D2 Post-Hoc.

Strictly reads locked grid, calibration bounds, and constrained selection criteria from
chapters/05_conclusion_future_work/alternative_paper/v5/protocol_wp_a2_a3_frozen.json.
"""
from __future__ import annotations

import concurrent.futures
import json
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
import pyarrow.parquet as pq

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[3]
V3_SCRIPTS = HERE.parent / "v3"
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(V3_SCRIPTS))

import decision_certified
import stage_d_runner as stage_d
from run_wp_a2_estimand2 import (
    exact_sign_flip_p,
    load_frozen_protocol,
    make_contiguous_blocks,
    mbb_ci,
    negative_gain_hours,
    sha256_file,
)
from swap_risk_milp import (
    compute_ex_ante_penalty,
    compute_ex_post_downside,
    is_certified,
    optimize_swap_risk,
)

FORECAST_CACHE_ROOT = (
    REPO_ROOT
    / "data/benchmarks/alternative_pickup_hotspots/v4/robustness_20261207_03/forecast_cache"
)
PANEL_PATH = (
    REPO_ROOT
    / "data/benchmarks/alternative_pickup_hotspots/v3/stage_d_panel_20261130_01/panel.parquet"
)
OUTPUT_ROOT = (
    REPO_ROOT
    / "data/benchmarks/alternative_pickup_hotspots/v5/wp_a3_swap_risk_20261210"
)
R8_LAGS = (14, 21, 28, 35)


def load_complete_daily_panel(panel_path: Path) -> dict[pd.Timestamp, np.ndarray]:
    """Load all complete 24x263 local-time daily actuals matrices (matching RollingDailyHistory)."""
    zone_ids = stage_d.EXPECTED_ZONES
    tbl = pq.read_table(
        panel_path, columns=["local_timestamp", "zone_id", "snapshot_count"]
    )
    df = tbl.to_pandas()
    df["local_timestamp"] = pd.to_datetime(df["local_timestamp"])
    df["day"] = df["local_timestamp"].dt.normalize()
    df["hour"] = df["local_timestamp"].dt.hour
    daily: dict[pd.Timestamp, np.ndarray] = {}
    for d, g in df.groupby("day", sort=True):
        mat = (
            g.pivot(index="hour", columns="zone_id", values="snapshot_count")
            .reindex(index=range(24), columns=zone_ids)
        )
        if mat.shape != (24, len(zone_ids)) or mat.isna().any().any():
            continue
        daily[pd.Timestamp(d).normalize()] = mat.to_numpy(dtype=float)
    return daily


def build_f2_residual_history(
    daily: dict[pd.Timestamp, np.ndarray]
) -> dict[pd.Timestamp, np.ndarray]:
    """Precompute exact F2-R8 historical residual e_s = y_s - f2_s for every eligible day s."""
    res_map: dict[pd.Timestamp, np.ndarray] = {}
    for s in sorted(daily):
        lags = [s - pd.Timedelta(days=L) for L in R8_LAGS]
        if all(L in daily for L in lags):
            f2_s = np.mean([daily[L] for L in lags], axis=0)
            res_map[s] = daily[s] - f2_s
    return res_map


def load_cached_f2(period: str) -> tuple[list[str], dict[str, np.ndarray]]:
    pdir = FORECAST_CACHE_ROOT / period
    commitment = json.loads((pdir / "forecast_commitment.json").read_text())
    dates, f2_map = [], {}
    for row in commitment["origins"]:
        d = row["origin"]
        fpath = pdir / row["forecast_file"]
        if sha256_file(fpath) != row["forecast_file_sha256"]:
            raise RuntimeError(f"Forecast cache SHA-256 mismatch: {fpath}")
        with np.load(fpath) as npz:
            f2_map[d] = np.asarray(npz["f2_r8"], dtype=float)
        dates.append(d)
    return sorted(dates), f2_map


_GLOBAL_BUNDLES: list[dict[str, Any]] = []


def _init_spawn_worker(period: str, k: int, cap: int, windows: list[int]) -> None:
    """Load period bundles once per spawned worker without running MILP in parent."""
    global _GLOBAL_BUNDLES
    daily_panel = load_complete_daily_panel(PANEL_PATH)
    res_map = build_f2_residual_history(daily_panel)
    dates, f2_map = load_cached_f2(period)
    sorted_res_days = sorted(res_map)
    bundles = []
    for d in dates:
        ts = pd.Timestamp(d)
        cutoff = ts - pd.Timedelta(days=8)
        eligible = [s for s in sorted_res_days if s <= cutoff]
        w = f2_map[d]
        y = daily_panel[ts]
        init = np.zeros(w.shape[1], dtype=bool)
        init[np.argsort(-w[0], kind="stable")[:k]] = True
        g_sched = decision_certified.greedy(w, k, cap, initial=init)
        b_val = decision_certified.churn(g_sched)
        res_by_m = {
            m: np.stack([res_map[s] for s in eligible[-m:]], axis=0) for m in windows
        }
        bundles.append(
            {
                "origin": d,
                "f2": w,
                "actuals": y,
                "init": init,
                "budget": int(b_val),
                "res_by_m": res_by_m,
            }
        )
    _GLOBAL_BUNDLES = bundles


def _solve_single_day_sr(args: tuple) -> dict[str, Any]:
    idx, lam, beta, win_m, k, cap, active_top_n, lex_eps = args
    b = _GLOBAL_BUNDLES[idx]
    d = b["origin"]
    w = b["f2"]
    y = b["actuals"]
    init = b["init"]
    budget = b["budget"]
    res_m = b["res_by_m"][win_m]
    e_real = y - w
    r, sched = optimize_swap_risk(
        w,
        res_m,
        k,
        cap,
        budget,
        init,
        lam=lam,
        beta=beta,
        time_limit=90.0,
        objective_tolerance=1e-7,
        lex_churn_eps=lex_eps,
        active_top_n=active_top_n,
    )
    if not is_certified(r, sched):
        raise RuntimeError(
            f"Uncertified Swap-Risk MILP: d={d} lam={lam} beta={beta} M={win_m} st={r.status}"
        )
    p = float((y * sched).sum())
    tot_d = float(y.sum())
    ch = decision_certified.churn(sched)
    neg, ntr = negative_gain_hours(sched, y)
    pred_p = compute_ex_ante_penalty(sched, res_m, beta)
    real_d = compute_ex_post_downside(sched, e_real)
    return {
        "origin": d,
        "lam": lam,
        "beta": beta,
        "window_m": win_m,
        "total_pickups": tot_d,
        "covered_pickups": p,
        "cov_pp": p / tot_d * 100.0,
        "churn": ch,
        "neg_hours": neg,
        "transition_hours": ntr,
        "ex_ante_penalty": pred_p,
        "ex_post_downside": real_d,
        "certified": 1,
    }


def _eval_config_parallel(
    period: str,
    n_days: int,
    lam: float,
    beta: float,
    win_m: int,
    k: int,
    cap: int,
    active_top_n: int | None,
    lex_eps: float | None,
    max_workers: int,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    t0 = time.perf_counter()
    args_list = [
        (idx, lam, beta, win_m, k, cap, active_top_n, lex_eps)
        for idx in range(n_days)
    ]
    ctx = mp.get_context("spawn")
    with concurrent.futures.ProcessPoolExecutor(
        max_workers=max_workers,
        mp_context=ctx,
        initializer=_init_spawn_worker,
        initargs=(period, k, cap, [win_m]),
    ) as pool:
        daily_rows = list(pool.map(_solve_single_day_sr, args_list))
    tot_pickups = sum(r["total_pickups"] for r in daily_rows)
    cov_pickups = sum(r["covered_pickups"] for r in daily_rows)
    tot_churn = sum(r["churn"] for r in daily_rows)
    tot_neg = sum(r["neg_hours"] for r in daily_rows)
    tot_trans = sum(r["transition_hours"] for r in daily_rows)
    pred_pen_sum = sum(r["ex_ante_penalty"] for r in daily_rows)
    real_down_sum = sum(r["ex_post_downside"] for r in daily_rows)
    n_days = len(daily_rows)
    summary = {
        "lam": float(lam),
        "beta": float(beta),
        "window_m": int(win_m),
        "n_days": n_days,
        "n_certified": sum(r["certified"] for r in daily_rows),
        "pooled_cov_pp": cov_pickups / tot_pickups * 100.0,
        "mean_churn": tot_churn / float(n_days),
        "neg_gain_pct": tot_neg / float(tot_trans) * 100.0,
        "ex_ante_penalty_sum": pred_pen_sum,
        "ex_post_downside_sum": real_down_sum,
        "calibration_ratio": pred_pen_sum / max(real_down_sum, 1e-9),
        "solve_seconds": time.perf_counter() - t0,
    }
    return summary, daily_rows


def _eval_config_on_days(task: tuple) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Evaluate one (lam, beta, M) configuration across all days in _GLOBAL_BUNDLES."""
    lam, beta, win_m, k, cap, active_top_n, lex_eps = task
    day_bundles = _GLOBAL_BUNDLES
    daily_rows = []
    tot_pickups = 0.0
    cov_pickups = 0.0
    tot_churn = 0
    tot_neg = 0
    tot_trans = 0
    pred_pen_sum = 0.0
    real_down_sum = 0.0
    n_cert = 0
    t0 = time.perf_counter()

    for b in day_bundles:
        d = b["origin"]
        w = b["f2"]
        y = b["actuals"]
        init = b["init"]
        budget = b["budget"]
        res_m = b["res_by_m"][win_m]
        e_real = y - w

        r, sched = optimize_swap_risk(
            w,
            res_m,
            k,
            cap,
            budget,
            init,
            lam=lam,
            beta=beta,
            time_limit=45.0,
            objective_tolerance=1e-7,
            lex_churn_eps=lex_eps,
            active_top_n=active_top_n,
            allow_incumbent_on_timeout=True,
        )
        cert = is_certified(r, sched)
        if sched is None:
            raise RuntimeError(
                f"No feasible Swap-Risk MILP incumbent: d={d} lam={lam} beta={beta} M={win_m} st={r.status}"
            )
        if cert:
            n_cert += 1
        p = float((y * sched).sum())
        tot_d = float(y.sum())
        ch = decision_certified.churn(sched)
        neg, ntr = negative_gain_hours(sched, y)
        pred_p = compute_ex_ante_penalty(sched, res_m, beta)
        real_d = compute_ex_post_downside(sched, e_real)

        tot_pickups += tot_d
        cov_pickups += p
        tot_churn += ch
        tot_neg += neg
        tot_trans += ntr
        pred_pen_sum += pred_p
        real_down_sum += real_d
        daily_rows.append(
            {
                "origin": d,
                "lam": lam,
                "beta": beta,
                "window_m": win_m,
                "total_pickups": tot_d,
                "covered_pickups": p,
                "cov_pp": p / tot_d * 100.0,
                "churn": ch,
                "neg_hours": neg,
                "transition_hours": ntr,
                "ex_ante_penalty": pred_p,
                "ex_post_downside": real_d,
                "certified": int(cert),
            }
        )

    n_days = len(day_bundles)
    cal_ratio = pred_pen_sum / max(real_down_sum, 1e-9)
    summary = {
        "lam": float(lam),
        "beta": float(beta),
        "window_m": int(win_m),
        "n_days": n_days,
        "n_certified": n_cert,
        "pooled_cov_pp": cov_pickups / tot_pickups * 100.0,
        "mean_churn": tot_churn / float(n_days),
        "neg_gain_pct": tot_neg / float(tot_trans) * 100.0,
        "ex_ante_penalty_sum": pred_pen_sum,
        "ex_post_downside_sum": real_down_sum,
        "calibration_ratio": cal_ratio,
        "solve_seconds": time.perf_counter() - t0,
    }
    return summary, daily_rows


def _build_day_bundles(
    period: str,
    daily_panel: dict[pd.Timestamp, np.ndarray],
    res_map: dict[pd.Timestamp, np.ndarray],
    k: int,
    cap: int,
    windows: list[int],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    dates, f2_map = load_cached_f2(period)
    sorted_res_days = sorted(res_map)
    bundles = []

    g_tot = g_cov = n_cov = 0.0
    g_ch = n_ch = g_neg = n_neg = tot_tr = 0
    baseline_daily = []

    for d in dates:
        ts = pd.Timestamp(d)
        cutoff = ts - pd.Timedelta(days=8)
        eligible = [s for s in sorted_res_days if s <= cutoff]
        if len(eligible) < max(windows):
            raise RuntimeError(f"Insufficient R8 residual days for {d}: {len(eligible)}")
        w = f2_map[d]
        y = daily_panel[ts]
        init = np.zeros(w.shape[1], dtype=bool)
        init[np.argsort(-w[0], kind="stable")[:k]] = True
        g_sched = decision_certified.greedy(w, k, cap, initial=init)
        b_val = decision_certified.churn(g_sched)
        r_nom, n_sched = decision_certified.optimize(
            w, k, cap, b_val, init, time_limit=60, objective_tolerance=1e-7
        )
        if not is_certified(r_nom, n_sched):
            raise RuntimeError(f"Uncertified Nominal MILP on {period} {d}")

        tot_d = float(y.sum())
        gp = float((y * g_sched).sum())
        np_p = float((y * n_sched).sum())
        gn, ntr = negative_gain_hours(g_sched, y)
        nn, _ = negative_gain_hours(n_sched, y)
        g_tot += tot_d
        g_cov += gp
        n_cov += np_p
        g_ch += b_val
        n_ch += decision_certified.churn(n_sched)
        g_neg += gn
        n_neg += nn
        tot_tr += ntr

        baseline_daily.append(
            {
                "origin": d,
                "total_pickups": tot_d,
                "greedy_pickups": gp,
                "nominal_pickups": np_p,
                "greedy_churn": b_val,
                "nominal_churn": decision_certified.churn(n_sched),
                "greedy_neg_hours": gn,
                "nominal_neg_hours": nn,
                "transition_hours": ntr,
            }
        )
        res_by_m = {
            m: np.stack([res_map[s] for s in eligible[-m:]], axis=0) for m in windows
        }
        bundles.append(
            {
                "origin": d,
                "f2": w,
                "actuals": y,
                "init": init,
                "budget": int(b_val),
                "res_by_m": res_by_m,
            }
        )

    n_days = len(dates)
    baselines = {
        "period": period,
        "n_days": n_days,
        "greedy_pooled_cov_pp": g_cov / g_tot * 100.0,
        "nominal_pooled_cov_pp": n_cov / g_tot * 100.0,
        "greedy_mean_churn": g_ch / float(n_days),
        "nominal_mean_churn": n_ch / float(n_days),
        "greedy_neg_gain_pct": g_neg / float(tot_tr) * 100.0,
        "nominal_neg_gain_pct": n_neg / float(tot_tr) * 100.0,
        "daily": baseline_daily,
    }
    return bundles, baselines


def select_winner_per_protocol(
    grid_df: pd.DataFrame, dev_base: dict[str, Any], spec: dict[str, Any]
) -> dict[str, Any]:
    a3 = spec["wp_a3_swap_risk_milp"]
    cal_lo, cal_hi = [float(x) for x in a3["calibration_ratio_bounds"]]
    g_neg = float(dev_base["greedy_neg_gain_pct"])
    n_neg = float(dev_base["nominal_neg_gain_pct"])
    n_ch = float(dev_base["nominal_mean_churn"])
    g_cov = float(dev_base["greedy_pooled_cov_pp"])

    df = grid_df.copy()
    df["passes_neg_gain"] = df["neg_gain_pct"] <= g_neg + 1e-12
    df["passes_churn"] = df["mean_churn"] <= n_ch + 1e-12
    df["passes_cal_ratio"] = (df["calibration_ratio"] >= cal_lo) & (
        df["calibration_ratio"] <= cal_hi
    )
    df["passes_certified"] = df["n_certified"] == df["n_days"]
    df["passes_primary_filter"] = (
        df["passes_neg_gain"] & df["passes_churn"] & df["passes_cal_ratio"] & df["passes_certified"]
    )
    df["pareto_dominates_greedy_on_dev"] = (
        (df["pooled_cov_pp"] >= g_cov - 1e-12)
        & df["passes_neg_gain"]
        & (df["mean_churn"] <= float(dev_base["greedy_mean_churn"]) + 1e-12)
    )

    def _pick_best(sub: pd.DataFrame) -> pd.Series:
        ordered = sub.sort_values(
            by=["pooled_cov_pp", "neg_gain_pct", "lam", "beta", "window_m"],
            ascending=[False, True, True, False, False],
        )
        return ordered.iloc[0]

    passing = df[df["passes_primary_filter"]]
    if len(passing) > 0:
        win = _pick_best(passing)
        rule_used = "PRIMARY_CONSTRAINED_MAX_COVERAGE"
        pareto_ok = bool(float(win["pooled_cov_pp"]) >= g_cov - 1e-12)
    else:
        fb_red = float(a3["fallback_neg_gain_reduction_pp"])
        fb = df[
            (df["neg_gain_pct"] <= n_neg - fb_red + 1e-12) & df["passes_cal_ratio"]
        ]
        if len(fb) > 0:
            win = _pick_best(fb)
            rule_used = "FALLBACK_CALIBRATED_NEG_GAIN_REDUCTION"
        else:
            fb2 = df[df["neg_gain_pct"] < n_neg]
            win = _pick_best(fb2 if len(fb2) > 0 else df)
            rule_used = "FALLBACK_UNCONSTRAINED_BELOW_NOMINAL_NEG_GAIN"
        pareto_ok = False

    return {
        "rule_used": rule_used,
        "n_passing_primary_filter": int(len(passing)),
        "dev_pareto_dominates_greedy": pareto_ok,
        "selected": {
            "lam": float(win["lam"]),
            "beta": float(win["beta"]),
            "window_m": int(win["window_m"]),
            "dev_pooled_cov_pp": float(win["pooled_cov_pp"]),
            "dev_delta_vs_greedy_pp": float(win["pooled_cov_pp"] - g_cov),
            "dev_delta_vs_nominal_pp": float(
                win["pooled_cov_pp"] - float(dev_base["nominal_pooled_cov_pp"])
            ),
            "dev_mean_churn": float(win["mean_churn"]),
            "dev_neg_gain_pct": float(win["neg_gain_pct"]),
            "dev_calibration_ratio": float(win["calibration_ratio"]),
        },
        "annotated_df": df,
    }


def main() -> None:
    t0 = time.perf_counter()
    spec = load_frozen_protocol(verify_hash=True)
    a3 = spec["wp_a3_swap_risk_milp"]
    k = int(a3["k"])
    cap = int(a3["cap"])
    lam_grid = [float(x) for x in a3["lambda_grid"]]
    beta_grid = [float(x) for x in a3["beta_grid"]]
    m_grid = [int(x) for x in a3["window_m_grid"]]

    print("[WP-A3] Loading complete daily panel and precomputing R8-safe F2 residuals...")
    daily_panel = load_complete_daily_panel(PANEL_PATH)
    res_map = build_f2_residual_history(daily_panel)
    dev_bundles, dev_base = _build_day_bundles("dev", daily_panel, res_map, k, cap, m_grid)
    print(
        f"[WP-A3] Dev baselines (n={dev_base['n_days']}): "
        f"Greedy={dev_base['greedy_pooled_cov_pp']:.4f}% (ch={dev_base['greedy_mean_churn']:.2f}, neg={dev_base['greedy_neg_gain_pct']:.2f}%) | "
        f"Nominal={dev_base['nominal_pooled_cov_pp']:.4f}% (ch={dev_base['nominal_mean_churn']:.2f}, neg={dev_base['nominal_neg_gain_pct']:.2f}%)"
    )

    # Spawn pool (immune to HiGHS C++ threadpool fork deadlock), loading panel once per worker
    tasks = [
        (lam, beta, m, k, cap, 22, 1e-6)
        for beta in sorted(beta_grid, reverse=True)
        for m in sorted(m_grid)
        for lam in sorted(lam_grid)
    ]
    max_workers = max(1, min(os.cpu_count() or 4, 8))
    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    ckpt_path = OUTPUT_ROOT / "dev_grid_checkpoint.jsonl"
    if "--from-checkpoint" in sys.argv and ckpt_path.is_file():
        summaries = [
            json.loads(line)
            for line in ckpt_path.read_text().splitlines()
            if line.strip()
        ]
        print(f"[WP-A3] Loaded {len(summaries)} completed Dev grid rows from checkpoint.", flush=True)
    else:
        if ckpt_path.exists():
            ckpt_path.unlink()
        print(f"[WP-A3] Running {len(tasks)} Dev grid configs (active_top_n=22, lex=1e-6, spawn pool) across {max_workers} workers...", flush=True)
        summaries = []
        ctx = mp.get_context("spawn")
        with concurrent.futures.ProcessPoolExecutor(
            max_workers=max_workers,
            mp_context=ctx,
            initializer=_init_spawn_worker,
            initargs=("dev", k, cap, m_grid),
        ) as pool:
            futs = [pool.submit(_eval_config_on_days, t) for t in tasks]
            for fut in concurrent.futures.as_completed(futs):
                summ, _ = fut.result()
                summaries.append(summ)
                with ckpt_path.open("a") as cf:
                    cf.write(json.dumps(summ, sort_keys=True) + "\n")
                print(
                    f"  [{len(summaries):2d}/{len(tasks)}] M={summ['window_m']:2d} beta={summ['beta']:.2f} lam={summ['lam']:.2f}: "
                    f"cov={summ['pooled_cov_pp']:.4f}% ch={summ['mean_churn']:.2f} "
                    f"neg={summ['neg_gain_pct']:.2f}% cal={summ['calibration_ratio']:.3f} "
                    f"cert={summ['n_certified']}/{summ['n_days']} ({summ['solve_seconds']:.1f}s)",
                    flush=True,
                )

    grid_df = pd.DataFrame(summaries).sort_values(["window_m", "beta", "lam"])
    sel = select_winner_per_protocol(grid_df, dev_base, spec)
    win = sel["selected"]
    print("\n=== WP-A3 DEV LOCKED SELECTION ===")
    print(json.dumps({k_: v_ for k_, v_ in sel.items() if k_ != "annotated_df"}, indent=2))

    # Full 263-zone exact check of winner on Dev + evaluation on D2 (post-hoc)
    print(f"\n[WP-A3] Evaluating locked winner (lam={win['lam']}, beta={win['beta']}, M={win['window_m']}) on D2 (post-hoc)...")
    d2_bundles, d2_base = _build_day_bundles("d2", daily_panel, res_map, k, cap, [win["window_m"]])

    # Parallel full 263-zone exact evaluation of locked winner on Dev + D2 (post-hoc)
    d2_summ, d2_daily = _eval_config_parallel(
        "d2", len(d2_bundles), win["lam"], win["beta"], win["window_m"], k, cap, None, 1e-6, max_workers
    )
    dev_full_summ, dev_full_daily = _eval_config_parallel(
        "dev", len(dev_bundles), win["lam"], win["beta"], win["window_m"], k, cap, None, 1e-6, max_workers
    )

    # Paired D2 block diagnostics vs Greedy and Nominal
    d2_b_df = pd.DataFrame(d2_base["daily"]).sort_values("origin").reset_index(drop=True)
    d2_sr_df = pd.DataFrame(d2_daily).sort_values("origin").reset_index(drop=True)
    assert list(d2_b_df["origin"]) == list(d2_sr_df["origin"])
    tot_d = d2_b_df["total_pickups"].to_numpy()
    sr_p = d2_sr_df["covered_pickups"].to_numpy()
    g_p = d2_b_df["greedy_pickups"].to_numpy()
    n_p = d2_b_df["nominal_pickups"].to_numpy()

    blocks = make_contiguous_blocks(len(d2_b_df), d2_mode=True)
    d2_contrasts = {}
    for ref_name, ref_p in (("greedy_cap2", g_p), ("nominal_milp", n_p)):
        daily_diff = (sr_p - ref_p) / tot_d * 100.0
        blk_eff, blk_w = [], []
        for s, e in blocks:
            wb = float(tot_d[s:e].sum())
            blk_eff.append(float((sr_p[s:e] - ref_p[s:e]).sum()) / wb * 100.0)
            blk_w.append(wb)
        blk_eff_arr = np.asarray(blk_eff)
        blk_w_arr = np.asarray(blk_w)
        ci_lo, ci_hi = mbb_ci(daily_diff, tot_d, block_len=7, replicates=10_000, seed=20261210)
        d2_contrasts[f"swap_risk_minus_{ref_name}"] = {
            "pooled_delta_pp": float((sr_p - ref_p).sum() / tot_d.sum() * 100.0),
            "mbb95_lo_pp": ci_lo,
            "mbb95_hi_pp": ci_hi,
            "pos_days": int((daily_diff > 0).sum()),
            "pos_blocks_out_of_13": int((blk_eff_arr > 0).sum()),
            "p_sign_flip_raw": exact_sign_flip_p(blk_eff_arr, blk_w_arr),
        }

    # Also compute D2 Pareto curve across Greedy Cap 1, 2, 3 for fair Pareto audit
    pareto_refs = []
    for c_ref in (1, 2, 3):
        p_sum = ch_sum = neg_sum = tr_sum = 0.0
        for b in d2_bundles:
            gs = decision_certified.greedy(b["f2"], k, c_ref, initial=b["init"])
            p_sum += float((b["actuals"] * gs).sum())
            ch_sum += decision_certified.churn(gs)
            ng, tr = negative_gain_hours(gs, b["actuals"])
            neg_sum += ng
            tr_sum += tr
        pareto_refs.append(
            {
                "policy": f"Greedy_Cap{c_ref}",
                "d2_pooled_cov_pp": p_sum / float(tot_d.sum()) * 100.0,
                "d2_mean_churn": ch_sum / len(d2_bundles),
                "d2_neg_gain_pct": neg_sum / tr_sum * 100.0,
            }
        )

    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    sel["annotated_df"].to_csv(OUTPUT_ROOT / "dev_grid_48configs.csv", index=False)
    d2_sr_df.to_csv(OUTPUT_ROOT / "d2_winner_daily.csv", index=False)
    pd.DataFrame(dev_full_daily).to_csv(OUTPUT_ROOT / "dev_winner_full263_daily.csv", index=False)
    pd.DataFrame(pareto_refs).to_csv(OUTPUT_ROOT / "d2_greedy_pareto_curve.csv", index=False)

    report = {
        "protocol_id": spec["protocol_id"],
        "protocol_sha256": spec["_protocol_sha256"],
        "dev_baselines": {k_: v_ for k_, v_ in dev_base.items() if k_ != "daily"},
        "d2_baselines": {k_: v_ for k_, v_ in d2_base.items() if k_ != "daily"},
        "dev_selection": {k_: v_ for k_, v_ in sel.items() if k_ != "annotated_df"},
        "dev_winner_full263_verification": dev_full_summ,
        "d2_winner_post_hoc": d2_summ,
        "d2_contrasts_post_hoc": d2_contrasts,
        "d2_greedy_pareto_curve": pareto_refs,
        "total_runtime_seconds": time.perf_counter() - t0,
    }
    (OUTPUT_ROOT / "wp_a3_summary.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n"
    )
    print("\n=== WP-A3 FINAL SUMMARY (DEV FULL-263 + D2 POST-HOC) ===")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
