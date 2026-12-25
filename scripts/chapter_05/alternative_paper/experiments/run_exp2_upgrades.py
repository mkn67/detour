#!/usr/bin/env python3
"""Experiment 2 Upgrades (C2): London Santander Cycles (Z=810) & Causal ML (HistGBDT-Poisson, Ridge).

Evaluates exact integer frontier schedules (zero rounding error: Alg 1 + persistent HiGHS MILP
fallback strictly on fractional B-values) over Q3/2025 (N=92 days, K=10, c=2, B_GRID=0..40 step 5):
  1. London 2025 (Z=810): lag14 (Same-DOW), lag1 (Same-DOW), raw_lag14 (unsmoothed single-day).
  2. NYC 2025 HVFHV & Yellow (Z=263): ml_hgbt_lag1, ml_hgbt_lag14, ml_ridge_lag1, ml_ridge_lag14.

Computes circular MBB-7d inference (R=10,000, plus b in {5,14}, N=91, 13-week sign-flip) with
Holm-Bonferroni multiplicity control, plus the exact three-term telescoping accounting identity:
    (gamma_orac(B2) - dV_real) = (gamma_orac(B2) - gamma_pred(B2))
                               + (gamma_pred(B2) - dV_pred)
                               + (dV_pred - dV_real)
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
    schedule_swaps,
    solve_full_frontier,
    verify_schedule_feasibility,
)
from core.data_loader import (  # noqa: E402
    build_causal_bundles,
    causal_forecast_named,
    compute_sigma_l1,
    load_london_2025_daily,
    load_nyc_2025_daily,
    select_topk_deterministic,
)
from core.ml_forecaster import _cache_key, build_ml_bundles, load_or_build_ml_cache  # noqa: E402
from core.stats import (  # noqa: E402
    DEFAULT_N_BOOT,
    holm_bonferroni,
    paired_mbb_sensitivity,
    paired_ratio_diff_sensitivity,
    pooled_ratio_mbb,
)

OUT_DIR = ROOT / "data/benchmarks/alternative_pickup_hotspots/exp2_shadow_prices"
B_GRID = [0, 5, 10, 15, 20, 25, 30, 35, 40]
K_VAL = 10
C_VAL = 2
GAP_ZERO_TOL = 1e-7
WORKERS = 4


def _build_named_bundles(
    daily: dict[pd.Timestamp, np.ndarray],
    eval_days: list[pd.Timestamp],
    name: str,
    lag_days: int,
    m_window: int = 28,
) -> list[dict[str, Any]]:
    sorted_days = sorted(daily.keys())
    cache: dict[pd.Timestamp, np.ndarray | None] = {}

    def _get(dt: pd.Timestamp) -> np.ndarray | None:
        if dt in cache:
            return cache[dt]
        try:
            f = causal_forecast_named(daily, dt, name)
        except KeyError:
            f = None
        cache[dt] = f
        return f

    out: list[dict[str, Any]] = []
    for raw_d in eval_days:
        d = pd.Timestamp(raw_d)
        w = _get(d)
        if w is None:
            raise KeyError(f"Forecast unavailable for {name} on {d.date()}")
        cutoff = d - pd.Timedelta(days=lag_days)
        bank: list[np.ndarray] = []
        for s in reversed(sorted_days):
            if s > cutoff:
                continue
            fs = _get(s)
            if fs is None:
                continue
            bank.append(daily[s] - fs)
            if len(bank) == m_window:
                break
        if len(bank) < m_window:
            raise ValueError(f"Insufficient bank for {name} {d.date()}: {len(bank)} < {m_window}")
        res = np.stack(bank, axis=0)
        out.append(
            {
                "origin": d.strftime("%Y-%m-%d"),
                "date": d,
                "lag_days": int(lag_days),
                "w": w,
                "y": daily[d],
                "sigma": compute_sigma_l1(res),
            }
        )
    return out


def _run_day(task: tuple[Any, ...]) -> list[dict[str, Any]]:
    service, fc_name, lag, origin, w, y = task
    init = select_topk_deterministic(w[0], K_VAL)

    m_pred = CompactTopKModel(w, init, C_VAL)
    fr_pred = solve_full_frontier(m_pred, round_all_B=True, backend="highspy")

    m_orac = CompactTopKModel(y, init, C_VAL)
    fr_orac = solve_full_frontier(m_orac, round_all_B=False, backend="highspy")

    day_abs_err = float(np.abs(y - w).sum())
    day_tot_y = float(y.sum())
    s_max_pred = int(fr_pred["s_max"])
    s_max_orac = int(fr_orac["s_max"])

    pm_pred = None
    rows: list[dict[str, Any]] = []
    for B in B_GRID:
        if B == 0:
            sched = m_pred.static_schedule
            s_val = 0
            g_pred = float("nan")
            g_orac = float("nan")
            used_milp = 0
        elif B >= s_max_pred:
            sched = fr_pred["rounded"][s_max_pred]["schedule"]
            s_val = s_max_pred
            g_pred = 0.0
            g_orac = float(fr_orac["gamma_left"][B]) if B <= len(fr_orac["gamma_left"]) - 1 else 0.0
            used_milp = 0
        else:
            r_entry = fr_pred["rounded"][B]
            v_lp = float(fr_pred["v_lp"][B])
            if r_entry["certified_gap"] <= GAP_ZERO_TOL * max(1.0, abs(v_lp)):
                sched = r_entry["schedule"]
                s_val = int(r_entry["swaps"])
                used_milp = 0
            else:
                if pm_pred is None:
                    pm_pred = m_pred.make_persistent_milp(time_limit=30.0)
                mr = pm_pred.solve(B, warm_start_schedule=r_entry["schedule"])
                sched = mr["schedule"]
                s_val = int(mr["swaps"])
                used_milp = 1
            g_pred = float(fr_pred["gamma_left"][B])
            g_orac = float(fr_orac["gamma_left"][B]) if B <= len(fr_orac["gamma_left"]) - 1 else 0.0

        verify_schedule_feasibility(sched, init, C_VAL, budget=B)
        _, s_chk = schedule_swaps(sched)
        assert s_chk == s_val
        rows.append(
            {
                "service": service,
                "forecaster": fc_name,
                "lag": int(lag),
                "origin": origin,
                "B": int(B),
                "swaps": int(s_val),
                "s_max_pred": s_max_pred,
                "s_max_oracle": s_max_orac,
                "V_pred": float(np.sum(w * sched)),
                "V_real": float(np.sum(y * sched)),
                "gamma_left_pred": g_pred,
                "gamma_left_oracle": g_orac,
                "bind_pred": int(B > 0 and s_val == B),
                "bind_oracle": int(B > 0 and s_max_orac >= B),
                "used_milp": used_milp,
                "day_abs_err": day_abs_err,
                "day_tot_y": day_tot_y,
            }
        )
    if pm_pred is not None:
        del pm_pred
        gc.collect()
    return rows


def main() -> None:
    t0 = time.perf_counter()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    q3_start = pd.Timestamp("2025-07-01")
    q3_end = pd.Timestamp("2025-10-01")

    ml_cache = load_or_build_ml_cache(force_rebuild=False)
    tasks: list[tuple[Any, ...]] = []

    # 1. London 2025 (Z=810): lag14, lag1, raw_lag14
    ldaily, stations, excl = load_london_2025_daily()
    q3_ld = [d for d in sorted(ldaily) if q3_start <= d < q3_end]
    assert len(q3_ld) == 92
    for fc_name, lag in (("lag14", 14), ("lag1", 1), ("raw_lag14", 14)):
        if fc_name == "raw_lag14":
            bundles = _build_named_bundles(ldaily, q3_ld, "raw_lag14", lag_days=14, m_window=28)
        else:
            bundles = build_causal_bundles(ldaily, q3_ld, lag_days=lag, m_window=28)
        for b in bundles:
            tasks.append(("London", fc_name, lag, b["origin"], b["w"], b["y"]))

    # 2. NYC 2025 HVFHV & Yellow: ml_hgbt & ml_ridge at lag 1 & 14
    for svc in ("HVFHV", "Yellow"):
        daily = load_nyc_2025_daily(svc)
        q3_days = [d for d in sorted(daily) if q3_start <= d < q3_end]
        assert len(q3_days) == 92
        for mn in ("ml_hgbt", "ml_ridge"):
            for lag in (1, 14):
                fc_name = f"{mn}_lag{lag}"
                bundles = build_ml_bundles(daily, ml_cache[_cache_key(2025, svc, lag, mn)], q3_days, lag_days=lag, m_window=28)
                for b in bundles:
                    tasks.append((svc, fc_name, lag, b["origin"], b["w"], b["y"]))

    print(f"[Exp2-Upgrades] Running {len(tasks)} (service, fc, day) tasks on {WORKERS} workers...", flush=True)
    all_rows: list[dict[str, Any]] = []
    done = 0
    with ProcessPoolExecutor(max_workers=WORKERS) as ex:
        futs = [ex.submit(_run_day, t) for t in tasks]
        for fut in as_completed(futs):
            all_rows.extend(fut.result())
            done += 1
            if done % 100 == 0 or done == len(tasks):
                print(f"  [Exp2-Upgrades {done:4d}/{len(tasks)} | {time.perf_counter()-t0:5.1f}s]", flush=True)

    df = pd.DataFrame(all_rows).sort_values(["service", "forecaster", "origin", "B"]).reset_index(drop=True)
    df.to_csv(OUT_DIR / "exp2_upgrades_daily.csv", index=False)

    sf_rows: list[dict[str, Any]] = []
    cal_rows: list[dict[str, Any]] = []
    dec_rows: list[dict[str, Any]] = []

    for (svc, fc_name), sub in df.groupby(["service", "forecaster"], sort=True):
        lag = int(sub["lag"].iloc[0])
        wape = 100.0 * float(sub[sub["B"] == 0]["day_abs_err"].sum()) / float(sub[sub["B"] == 0]["day_tot_y"].sum())

        for b1, b2 in zip(B_GRID[:-1], B_GRID[1:]):
            d1 = sub[sub["B"] == b1].sort_values("origin").reset_index(drop=True)
            d2 = sub[sub["B"] == b2].sort_values("origin").reset_index(drop=True)
            assert (d1["origin"].to_numpy() == d2["origin"].to_numpy()).all()
            dp = (d2["V_pred"] - d1["V_pred"]).to_numpy(dtype=float)
            dr = (d2["V_real"] - d1["V_real"]).to_numpy(dtype=float)
            ds = (d2["swaps"] - d1["swaps"]).to_numpy(dtype=float)
            tot_ds = float(ds.sum())
            if tot_ds <= 0:
                continue
            dv_pred = float(dp.sum() / tot_ds)
            dv_real = float(dr.sum() / tot_ds)
            sf = paired_ratio_diff_sensitivity(dp, ds, dr, ds, n_boot=DEFAULT_N_BOOT)
            rr = pooled_ratio_mbb(dr, dp, n_boot=DEFAULT_N_BOOT) if abs(dp.sum()) > 1e-12 else {"estimate": float("nan"), "ci_lo": float("nan"), "ci_hi": float("nan")}
            sf_rows.append(
                {
                    "service": svc,
                    "forecaster": fc_name,
                    "lag": lag,
                    "WAPE_pct": wape,
                    "B1": b1,
                    "B2": b2,
                    "n_days": len(d1),
                    "n_days_ds_pos": int((ds > 0).sum()),
                    "total_ds": tot_ds,
                    "pred_pool": dv_pred,
                    "real_pool": dv_real,
                    "shortfall_pred_minus_real": sf["diff"],
                    "sf_ci_lo": sf["ci_lo"],
                    "sf_ci_hi": sf["ci_hi"],
                    "p_two_sided": sf["p_two_sided"],
                    "p_b5": sf["p_b5"],
                    "p_b14": sf["p_b14"],
                    "p_n91": sf["p_n91"],
                    "p_signflip13": sf["p_signflip13"],
                    "realization_ratio": rr["estimate"],
                    "ratio_ci_lo": rr["ci_lo"],
                    "ratio_ci_hi": rr["ci_hi"],
                    "holm_family": f"C2up_SF_{svc}_{fc_name}",
                }
            )
            go = d2["gamma_left_oracle"].to_numpy(dtype=float)
            gp = d2["gamma_left_pred"].to_numpy(dtype=float)
            go_m, gp_m = float(go.mean()), float(gp.mean())
            tot_gap = go_m - dv_real
            sp_gap = go_m - gp_m
            curv_gap = gp_m - dv_pred
            curse = dv_pred - dv_real
            assert abs(tot_gap - (sp_gap + curv_gap + curse)) < 1e-10
            dec_rows.append(
                {
                    "service": svc,
                    "forecaster": fc_name,
                    "lag": lag,
                    "WAPE_pct": wape,
                    "B1": b1,
                    "B2": b2,
                    "total_ds": tot_ds,
                    "gamma_orac_B2": go_m,
                    "gamma_pred_B2": gp_m,
                    "dV_pred_pool": dv_pred,
                    "dV_real_pool": dv_real,
                    "total_gap_orac_minus_real": tot_gap,
                    "shadow_price_gap_orac_minus_pred_B2": sp_gap,
                    "curvature_gap_gp_minus_dvpred": curv_gap,
                    "curse_pred_minus_real": curse,
                    "curse_ci_lo": sf["ci_lo"],
                    "curse_ci_hi": sf["ci_hi"],
                    "identity_err": abs(tot_gap - (sp_gap + curv_gap + curse)),
                }
            )

        for B in B_GRID[1:]:
            db = sub[sub["B"] == B].sort_values("origin").reset_index(drop=True)
            gp = db["gamma_left_pred"].to_numpy(dtype=float)
            go = db["gamma_left_oracle"].to_numpy(dtype=float)
            md = paired_mbb_sensitivity(gp, go, n_boot=DEFAULT_N_BOOT)
            rr = pooled_ratio_mbb(gp, go, n_boot=DEFAULT_N_BOOT)
            cal_rows.append(
                {
                    "service": svc,
                    "forecaster": fc_name,
                    "lag": lag,
                    "WAPE_pct": wape,
                    "B": B,
                    "n_days": len(db),
                    "p_bind_pred": float(db["bind_pred"].mean()),
                    "p_bind_oracle": float(db["bind_oracle"].mean()),
                    "gamma_pred_mean": float(gp.mean()),
                    "gamma_oracle_mean": float(go.mean()),
                    "diff_pred_minus_oracle": md["mean_diff"],
                    "diff_ci_lo": md["ci_lo"],
                    "diff_ci_hi": md["ci_hi"],
                    "p_two_sided": md["p_two_sided"],
                    "p_b5": md["p_b5"],
                    "p_b14": md["p_b14"],
                    "p_n91": md["p_n91"],
                    "p_signflip13": md["p_signflip13"],
                    "ratio_pred_over_oracle": rr["estimate"],
                    "ratio_ci_lo": rr["ci_lo"],
                    "ratio_ci_hi": rr["ci_hi"],
                    "frac_used_milp": float(db["used_milp"].mean()),
                    "holm_family": f"C2up_CAL_{svc}_{fc_name}",
                }
            )

    sf_df = pd.DataFrame(sf_rows)
    cal_df = pd.DataFrame(cal_rows)
    dec_df = pd.DataFrame(dec_rows)

    for target_df in (sf_df, cal_df):
        target_df["holm_m"] = 0
        target_df["p_holm"] = np.nan
        for fam, idx in target_df.groupby("holm_family").groups.items():
            idxs = list(idx)
            target_df.loc[idxs, "holm_m"] = len(idxs)
            target_df.loc[idxs, "p_holm"] = holm_bonferroni(target_df.loc[idxs, "p_two_sided"].to_numpy())

    sf_df.to_csv(OUT_DIR / "exp2_upgrades_shortfall.csv", index=False)
    cal_df.to_csv(OUT_DIR / "exp2_upgrades_calibration.csv", index=False)
    dec_df.to_csv(OUT_DIR / "exp2_upgrades_decomposition.csv", index=False)

    n_int = int(((df["B"] > 0) & (df["B"] < df["s_max_pred"])).sum())
    n_milp = int(df["used_milp"].sum())
    summary = {
        "total_wall_s": float(time.perf_counter() - t0),
        "london_stations": len(stations),
        "london_excl_pct": float(100.0 * excl),
        "n_interior_budgets": n_int,
        "n_milp_fallback": n_milp,
        "milp_fallback_pct": float(100.0 * n_milp / max(1, n_int)),
        "n_boot": DEFAULT_N_BOOT,
        "wape_summary": {
            f"{svc}_{fc}": float(sub["WAPE_pct"].iloc[0])
            for (svc, fc), sub in sf_df.groupby(["service", "forecaster"])
        },
    }
    (OUT_DIR / "exp2_upgrades_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    print(f"\n[Exp2-Upgrades] DONE in {summary['total_wall_s']:.1f}s | MILP fallback {n_milp}/{n_int} ({summary['milp_fallback_pct']:.2f}%)")
    print("\n=== SUMMARY: (15,20) Shortfall, (25,30) Realized, B=25 & B=40 Shadow Ratio ===")
    print(f"{'Service':<8} {'Forecaster':<15} {'WAPE':>6} | {'SF(15,20)':>9} {'RR':>6} {'pH':>7} | {'Real(25,30)':>11} | {'p/o B25':>7} {'p/o B40':>7}")
    print("-" * 92)
    for (svc, fc), _ in sf_df.groupby(["service", "forecaster"]):
        s15 = sf_df[(sf_df.service == svc) & (sf_df.forecaster == fc) & (sf_df.B1 == 15)]
        s25 = sf_df[(sf_df.service == svc) & (sf_df.forecaster == fc) & (sf_df.B1 == 25)]
        c25 = cal_df[(cal_df.service == svc) & (cal_df.forecaster == fc) & (cal_df.B == 25)]
        c40 = cal_df[(cal_df.service == svc) & (cal_df.forecaster == fc) & (cal_df.B == 40)]
        wape = float(s15["WAPE_pct"].iloc[0]) if len(s15) else float(c25["WAPE_pct"].iloc[0])
        sf15 = f"{s15['shortfall_pred_minus_real'].iloc[0]:+.1f}" if len(s15) else "N/A"
        rr15 = f"{s15['realization_ratio'].iloc[0]:.3f}" if len(s15) else "N/A"
        ph15 = f"{s15['p_holm'].iloc[0]:.4f}" if len(s15) else "N/A"
        rl25 = f"{s25['real_pool'].iloc[0]:+.2f}" if len(s25) else "N/A"
        r25 = f"{c25['ratio_pred_over_oracle'].iloc[0]:.3f}" if len(c25) else "N/A"
        r40 = f"{c40['ratio_pred_over_oracle'].iloc[0]:.3f}" if len(c40) else "N/A"
        print(f"{svc:<8} {fc:<15} {wape:>5.2f}% | {sf15:>9} {rr15:>6} {ph15:>7} | {rl25:>11} | {r25:>7} {r40:>7}")


if __name__ == "__main__":
    main()
