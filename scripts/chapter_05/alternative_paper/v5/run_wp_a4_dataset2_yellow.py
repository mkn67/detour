#!/usr/bin/env python3
"""WP-A4b: Confirmatory Holdout Evaluation on Dataset #2 (NYC Yellow Taxi 2026).

Locked prior to download under git tag `v5-dataset2-confirmatory-frozen`:
  - Protocol JSON SHA-256 verified at runtime.
  - Zero hyperparameter tuning on Yellow Taxi; Swap-Risk MILP uses frozen HVFHV Dev
    parameters (lam=0.5, beta=0.25, M=28).
  - Runs:
      (1) WP-A2 Estimand 1 vs Estimand 2 (F1/F2/F4, K=10, c in {1, 2}) + Scenario A/B verdict
      (2) WP-A3 Zero-Shot Confirmatory Swap-Risk MILP (H1, H2, H3 checks) + Greedy Cap 1-3 Pareto
      (3) WP-A4a Continuous Multi-Day Rolling Horizon (no 00:00 midnight reset)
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
V4_SCRIPTS = HERE.parent / "v4"
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(V3_SCRIPTS))
sys.path.insert(0, str(V4_SCRIPTS))

import decision_certified
import stage_d_runner as stage_d
from r8_forecast_grid import f1_r8_forecast, f2_r8_forecast, f4_r8_forecast
from run_wp_a2_estimand2 import (
    EXPECTED_PROTOCOL_SHA256 as A2_PROTOCOL_SHA,
    MODEL_KEY_MAP,
    _solve_one_day,
    load_frozen_protocol,
    make_contiguous_blocks,
    mbb_ci,
    exact_sign_flip_p,
    negative_gain_hours,
    sha256_file,
    summarize_and_evaluate,
)
from run_wp_a3_swap_risk import build_f2_residual_history
from run_wp_a4_rolling_horizon import run_rolling_period
from swap_risk_milp import (
    compute_ex_ante_penalty,
    compute_ex_post_downside,
    is_certified,
    optimize_swap_risk,
)

DS2_PROTOCOL_JSON = (
    REPO_ROOT
    / "chapters/05_conclusion_future_work/alternative_paper/v5/protocol_dataset2_yellow_confirmatory.json"
)
EXPECTED_DS2_SHA256 = (
    "6872d865029e59714c186d75a00272d14e1a02c3edb992ba16895da035beb244"
)
RAW_YELLOW_DIR = REPO_ROOT / "data/raw_yellow"
OUTPUT_ROOT = (
    REPO_ROOT
    / "data/benchmarks/alternative_pickup_hotspots/v5/dataset2_yellow_confirmatory_20261210"
)
ZONE_IDS = stage_d.EXPECTED_ZONES


def build_yellow_daily_panel() -> tuple[dict[pd.Timestamp, np.ndarray], dict[str, Any]]:
    """Aggregate yellow_tripdata_2026-01..09 into complete 24x263 hourly pickup matrices."""
    counts_by_day_hour_zone: dict[pd.Timestamp, np.ndarray] = {}
    hour_seen: dict[pd.Timestamp, set[int]] = {}
    file_hashes: dict[str, str] = {}
    raw_rows_total = 0
    valid_rows_total = 0

    start_ts = pd.Timestamp("2026-01-01 00:00:00")
    end_ts = pd.Timestamp("2026-10-01 00:00:00")

    for m in range(1, 10):
        fpath = RAW_YELLOW_DIR / f"yellow_tripdata_2026-{m:02d}.parquet"
        if not fpath.is_file():
            raise FileNotFoundError(fpath)
        file_hashes[fpath.name] = sha256_file(fpath)
        tbl = pq.read_table(fpath, columns=["tpep_pickup_datetime", "PULocationID"])
        df = tbl.to_pandas()
        raw_rows_total += len(df)
        ts = pd.to_datetime(df["tpep_pickup_datetime"], errors="coerce")
        pu = pd.to_numeric(df["PULocationID"], errors="coerce")
        mask = (
            ts.notna()
            & (ts >= start_ts)
            & (ts < end_ts)
            & pu.notna()
            & (pu >= 1)
            & (pu <= 263)
        )
        sub = pd.DataFrame(
            {
                "day": ts[mask].dt.normalize(),
                "hour": ts[mask].dt.hour.astype(np.int16),
                "zone_idx": (pu[mask].astype(np.int32) - 1),
            }
        )
        valid_rows_total += len(sub)
        grouped = sub.groupby(["day", "hour", "zone_idx"]).size()
        for (day, hr, zidx), cnt in grouped.items():
            day_ts = pd.Timestamp(day).normalize()
            if day_ts not in counts_by_day_hour_zone:
                counts_by_day_hour_zone[day_ts] = np.zeros((24, 263), dtype=np.float64)
                hour_seen[day_ts] = set()
            counts_by_day_hour_zone[day_ts][int(hr), int(zidx)] += float(cnt)
            hour_seen[day_ts].add(int(hr))

    # Keep only complete 24-hour calendar days (matches HVFHV RollingDailyHistory discipline)
    daily: dict[pd.Timestamp, np.ndarray] = {}
    skipped_days = []
    for day_ts in sorted(counts_by_day_hour_zone):
        if len(hour_seen[day_ts]) == 24:
            daily[day_ts] = counts_by_day_hour_zone[day_ts]
        else:
            skipped_days.append(day_ts.date().isoformat())

    meta = {
        "raw_rows_total": raw_rows_total,
        "valid_rows_total": valid_rows_total,
        "complete_days": len(daily),
        "skipped_incomplete_days": skipped_days,
        "file_sha256": file_hashes,
    }
    return daily, meta


def generate_r8_forecasts_for_window(
    daily: dict[pd.Timestamp, np.ndarray], origins: list[pd.Timestamp]
) -> dict[str, dict[str, np.ndarray]]:
    out: dict[str, dict[str, np.ndarray]] = {}
    for origin in origins:
        cutoff = origin - pd.Timedelta(days=8)
        pit_daily = {d: mat for d, mat in daily.items() if d <= cutoff}
        f1, m1 = f1_r8_forecast(origin, pit_daily, ZONE_IDS)
        f2, m2 = f2_r8_forecast(origin, pit_daily, ZONE_IDS)
        f4, m4 = f4_r8_forecast(origin, pit_daily, ZONE_IDS)
        if f1 is None or f2 is None or f4 is None:
            raise RuntimeError(f"Missing R8 forecast on {origin.date()}: {m1}, {m2}, {m4}")
        out[origin.date().isoformat()] = {
            "f1_r8_lag14": f1,
            "f2_r8": f2,
            "f4_r8": f4,
        }
    return out


def _solve_sr_yellow_day(task: tuple) -> dict[str, Any]:
    d, w, y, res_m, k, cap, lam, beta = task
    init = np.zeros(w.shape[1], dtype=bool)
    init[np.argsort(-w[0], kind="stable")[:k]] = True
    g_sched = decision_certified.greedy(w, k, cap, initial=init)
    b_val = decision_certified.churn(g_sched)
    r_nom, n_sched = decision_certified.optimize(
        w, k, cap, b_val, init, time_limit=60, objective_tolerance=1e-7
    )
    if not is_certified(r_nom, n_sched):
        raise RuntimeError(f"Uncertified Nominal MILP on yellow {d}")
    r_sr, sr_sched = optimize_swap_risk(
        w,
        res_m,
        k,
        cap,
        b_val,
        init,
        lam=lam,
        beta=beta,
        time_limit=90.0,
        objective_tolerance=1e-7,
        lex_churn_eps=1e-6,
        active_top_n=None,
    )
    if not is_certified(r_sr, sr_sched):
        raise RuntimeError(f"Uncertified Swap-Risk MILP on yellow {d}")
    tot_d = float(y.sum())
    gp = float((y * g_sched).sum())
    np_p = float((y * n_sched).sum())
    srp = float((y * sr_sched).sum())
    gn, ntr = negative_gain_hours(g_sched, y)
    nn, _ = negative_gain_hours(n_sched, y)
    srn, _ = negative_gain_hours(sr_sched, y)
    pred_p = compute_ex_ante_penalty(sr_sched, res_m, beta)
    real_d = compute_ex_post_downside(sr_sched, y - w)
    return {
        "origin": d,
        "total_pickups": tot_d,
        "greedy_pickups": gp,
        "nominal_pickups": np_p,
        "swap_risk_pickups": srp,
        "greedy_churn": b_val,
        "nominal_churn": decision_certified.churn(n_sched),
        "swap_risk_churn": decision_certified.churn(sr_sched),
        "greedy_neg_hours": gn,
        "nominal_neg_hours": nn,
        "swap_risk_neg_hours": srn,
        "transition_hours": ntr,
        "ex_ante_penalty": pred_p,
        "ex_post_downside": real_d,
        "certified": 1,
    }


def main() -> None:
    t0 = time.perf_counter()
    ds2_sha = sha256_file(DS2_PROTOCOL_JSON)
    if ds2_sha != EXPECTED_DS2_SHA256:
        raise RuntimeError(f"DS2 protocol hash mismatch: {ds2_sha} != {EXPECTED_DS2_SHA256}")
    ds2_spec = json.loads(DS2_PROTOCOL_JSON.read_text())
    a2_spec = load_frozen_protocol(verify_hash=True)

    print("[DS2-YELLOW] Building complete hourly pickup panel from yellow_tripdata_2026-01..09...", flush=True)
    daily, panel_meta = build_yellow_daily_panel()
    print(f"[DS2-YELLOW] Panel ready: {panel_meta['valid_rows_total']:,} valid pickups, {panel_meta['complete_days']} complete days (skipped: {panel_meta['skipped_incomplete_days']})", flush=True)

    origins = list(pd.date_range("2026-07-01", "2026-09-30", freq="D"))
    missing = [o.date().isoformat() for o in origins if o not in daily]
    if missing:
        raise RuntimeError(f"Missing confirmatory Yellow Taxi dates: {missing}")
    dates = [o.date().isoformat() for o in origins]

    print("[DS2-YELLOW] Generating R8-safe F1/F2/F4 forecasts for 92 confirmatory days...", flush=True)
    forecasts = generate_r8_forecasts_for_window(daily, origins)

    # Also measure WAPE for F1/F2/F4 on Yellow Taxi Jul-Sep
    wape_summary = {}
    for mname, mkey in MODEL_KEY_MAP.items():
        abs_err = sum(float(np.abs(daily[pd.Timestamp(d)] - forecasts[d][mkey]).sum()) for d in dates)
        tot_y = sum(float(daily[pd.Timestamp(d)].sum()) for d in dates)
        wape_summary[mname] = abs_err / tot_y * 100.0
    print(f"[DS2-YELLOW] Confirmatory Global WAPE (%): {wape_summary}", flush=True)

    # --- PART 1: WP-A2 Estimand 1 & Estimand 2 on Yellow Taxi (spawn pool!) ---
    k = int(ds2_spec["k"])
    caps = [int(c) for c in ds2_spec["diagnostic_caps"]]
    a2_tasks = [("d2", d, daily[pd.Timestamp(d)], forecasts[d], k, caps) for d in dates]
    max_workers = max(1, min(os.cpu_count() or 4, 8))
    print(f"[DS2-YELLOW] Running WP-A2 Estimand 1+2 (92 days x caps={caps} x 3 models) across {max_workers} spawn workers...", flush=True)
    ctx = mp.get_context("spawn")
    a2_rows: list[dict[str, Any]] = []
    with concurrent.futures.ProcessPoolExecutor(max_workers=max_workers, mp_context=ctx) as pool:
        for res_rows in pool.map(_solve_one_day, a2_tasks):
            a2_rows.extend(res_rows)
    a2_df = pd.DataFrame(a2_rows).sort_values(["period", "estimand", "cap", "model", "origin"])
    a2_summary = summarize_and_evaluate(a2_df, a2_spec)
    # Relabel period 'd2' -> 'yellow_confirmatory' in verdict
    a2_verdict = a2_summary["verdict"]
    a2_verdict["dataset"] = "NYC_TLC_Yellow_Taxi_2026_Jul_Sep_Confirmatory"
    a2_verdict["evidence_status"] = "CONFIRMATORY_PRE_REGISTERED"

    # --- PART 2: WP-A3 Zero-Shot Confirmatory Transfer of Swap-Risk MILP (0.5, 0.25, 28) ---
    sr_p = ds2_spec["zero_shot_swap_risk_params"]
    lam, beta, win_m = float(sr_p["lam"]), float(sr_p["beta"]), int(sr_p["window_m"])
    res_map = build_f2_residual_history(daily)
    sorted_res_days = sorted(res_map)
    sr_tasks = []
    for d in dates:
        ts = pd.Timestamp(d)
        elig = [s for s in sorted_res_days if s <= ts - pd.Timedelta(days=8)]
        res_m = np.stack([res_map[s] for s in elig[-win_m:]], axis=0)
        sr_tasks.append((d, forecasts[d]["f2_r8"], daily[ts], res_m, k, 2, lam, beta))

    print(f"[DS2-YELLOW] Running WP-A3 Zero-Shot Swap-Risk MILP (lam={lam}, beta={beta}, M={win_m}) full-263 across {max_workers} spawn workers...", flush=True)
    with concurrent.futures.ProcessPoolExecutor(max_workers=max_workers, mp_context=ctx) as pool:
        sr_daily_rows = list(pool.map(_solve_sr_yellow_day, sr_tasks))
    sr_df = pd.DataFrame(sr_daily_rows).sort_values("origin").reset_index(drop=True)

    tot_d = sr_df["total_pickups"].to_numpy()
    tot_all = float(tot_d.sum())
    tot_tr = float(sr_df["transition_hours"].sum())
    blocks = make_contiguous_blocks(len(sr_df), d2_mode=True)

    def _contrast_sr(a_col: str, b_col: str) -> dict[str, Any]:
        pa = sr_df[a_col].to_numpy()
        pb = sr_df[b_col].to_numpy()
        daily_diff = (pa - pb) / tot_d * 100.0
        blk_eff, blk_w = [], []
        for s, e in blocks:
            wb = float(tot_d[s:e].sum())
            blk_eff.append(float((pa[s:e] - pb[s:e]).sum()) / wb * 100.0)
            blk_w.append(wb)
        ci_lo, ci_hi = mbb_ci(daily_diff, tot_d, block_len=7, replicates=10_000, seed=20261210)
        return {
            "pooled_delta_pp": float((pa - pb).sum() / tot_all * 100.0),
            "mbb95_lo_pp": ci_lo,
            "mbb95_hi_pp": ci_hi,
            "pos_days": int((daily_diff > 0).sum()),
            "pos_blocks_out_of_13": int((np.asarray(blk_eff) > 0).sum()),
            "p_sign_flip_raw": exact_sign_flip_p(np.asarray(blk_eff), np.asarray(blk_w)),
        }

    c_vs_g = _contrast_sr("swap_risk_pickups", "greedy_pickups")
    c_vs_n = _contrast_sr("swap_risk_pickups", "nominal_pickups")
    c_n_vs_g = _contrast_sr("nominal_pickups", "greedy_pickups")
    sr_cov = float(sr_df["swap_risk_pickups"].sum() / tot_all * 100.0)
    g_cov = float(sr_df["greedy_pickups"].sum() / tot_all * 100.0)
    n_cov = float(sr_df["nominal_pickups"].sum() / tot_all * 100.0)
    sr_ch = float(sr_df["swap_risk_churn"].mean())
    g_ch = float(sr_df["greedy_churn"].mean())
    n_ch = float(sr_df["nominal_churn"].mean())
    sr_neg = float(sr_df["swap_risk_neg_hours"].sum() / tot_tr * 100.0)
    g_neg = float(sr_df["greedy_neg_hours"].sum() / tot_tr * 100.0)
    n_neg = float(sr_df["nominal_neg_hours"].sum() / tot_tr * 100.0)
    cal_ratio = float(sr_df["ex_ante_penalty"].sum() / max(float(sr_df["ex_post_downside"].sum()), 1e-9))

    # Greedy Cap 1-3 Pareto curve on Yellow Taxi
    pareto_refs = []
    for c_ref in (1, 2, 3):
        ps = chs = ngs = trs = 0.0
        for d in dates:
            w = forecasts[d]["f2_r8"]
            y = daily[pd.Timestamp(d)]
            init = np.zeros(263, dtype=bool); init[np.argsort(-w[0], kind="stable")[:k]] = True
            gs = decision_certified.greedy(w, k, c_ref, initial=init)
            ps += float((y * gs).sum())
            chs += decision_certified.churn(gs)
            ng, tr = negative_gain_hours(gs, y)
            ngs += ng; trs += tr
        pareto_refs.append({
            "policy": f"Greedy_Cap{c_ref}",
            "pooled_cov_pp": ps / tot_all * 100.0,
            "mean_churn": chs / len(dates),
            "neg_gain_pct": ngs / trs * 100.0,
        })

    h1_pass = bool(c_vs_g["pooled_delta_pp"] > 0 and c_vs_g["mbb95_lo_pp"] > 0 and c_vs_g["p_sign_flip_raw"] < 0.05)
    h2_pass = bool(sr_ch < g_ch and sr_neg < g_neg and sr_neg < n_neg)
    h3_pass = bool(0.5 <= cal_ratio <= 2.0)

    # --- PART 3: WP-A4a Continuous Rolling Horizon on Yellow Taxi ---
    print("[DS2-YELLOW] Running WP-A4a Continuous Rolling Horizon (no 00:00 reset) on Yellow Taxi...", flush=True)
    f2_only = {d: forecasts[d]["f2_r8"] for d in dates}
    rolling_out = run_rolling_period(
        dates,
        f2_only,
        daily,
        res_map,
        k=k,
        cap=2,
        sr_lam=lam,
        sr_beta=beta,
        sr_win_m=win_m,
        d2_mode=True,
    )

    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    a2_df.to_csv(OUTPUT_ROOT / "yellow_wp_a2_daily.csv", index=False)
    a2_summary["within_df"].to_csv(OUTPUT_ROOT / "yellow_wp_a2_within_model.csv", index=False)
    a2_summary["did_df"].to_csv(OUTPUT_ROOT / "yellow_wp_a2_did.csv", index=False)
    a2_summary["budget_df"].to_csv(OUTPUT_ROOT / "yellow_wp_a2_budget.csv", index=False)
    sr_df.to_csv(OUTPUT_ROOT / "yellow_wp_a3_swap_risk_daily.csv", index=False)
    pd.DataFrame(pareto_refs).to_csv(OUTPUT_ROOT / "yellow_greedy_pareto_curve.csv", index=False)
    rolling_out["daily_df"].to_csv(OUTPUT_ROOT / "yellow_rolling_daily.csv", index=False)

    final_report = {
        "protocol_id": ds2_spec["protocol_id"],
        "protocol_sha256": ds2_sha,
        "panel_meta": panel_meta,
        "confirmatory_window_total_pickups": tot_all,
        "confirmatory_wape_pct": wape_summary,
        "wp_a2_verdict": a2_verdict,
        "wp_a3_zero_shot_confirmatory": {
            "params": {"lam": lam, "beta": beta, "window_m": win_m},
            "n_days": len(sr_df),
            "n_certified": int(sr_df["certified"].sum()),
            "greedy_cap2": {"pooled_cov_pp": g_cov, "mean_churn": g_ch, "neg_gain_pct": g_neg},
            "nominal_milp": {"pooled_cov_pp": n_cov, "mean_churn": n_ch, "neg_gain_pct": n_neg},
            "swap_risk_milp": {
                "pooled_cov_pp": sr_cov,
                "mean_churn": sr_ch,
                "neg_gain_pct": sr_neg,
                "calibration_ratio": cal_ratio,
            },
            "contrasts": {
                "nominal_minus_greedy": c_n_vs_g,
                "swap_risk_minus_greedy": c_vs_g,
                "swap_risk_minus_nominal": c_vs_n,
            },
            "confirmatory_hypotheses": {
                "H1_cov_gt_greedy_sig": h1_pass,
                "H2_churn_and_neg_gain_lower": h2_pass,
                "H3_calibration_in_0.5_2.0": h3_pass,
                "ALL_CONFIRMATORY_PASS": bool(h1_pass and h2_pass and h3_pass),
            },
            "greedy_pareto_curve": pareto_refs,
        },
        "wp_a4_rolling_confirmatory": {k_: v_ for k_, v_ in rolling_out.items() if k_ != "daily_df"},
        "total_runtime_seconds": time.perf_counter() - t0,
    }
    (OUTPUT_ROOT / "dataset2_yellow_confirmatory_summary.json").write_text(
        json.dumps(final_report, indent=2, sort_keys=True) + "\n"
    )
    print("\n=== DATASET #2 (YELLOW TAXI 2026) CONFIRMATORY SUMMARY ===")
    print(json.dumps(final_report, indent=2))


if __name__ == "__main__":
    main()
