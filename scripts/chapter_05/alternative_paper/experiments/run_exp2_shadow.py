#!/usr/bin/env python3
"""Experiment 2 (RQ2 / C2): Shadow-Price Calibration & Pooled Swap-Value Shortfall.

Scope:
  - NYC 2025 Q3 (N = 92 days), BOTH HVFHV and Yellow, K = 10, c = 2.
  - All 3 causal forecast lags L in {1, 7, 14} with synchronized residual cutoff c_cut(L) = L.
  - Budget grid B in {0, 5, 10, 15, 20, 25, 30, 35, 40}.
  - Exact integer forecast schedules x_d(B): uses Alg 1 rounded schedule when certified
    gap <= 1e-7 * max(1, |V_LP|), and falls back to exact HighsPersistentMILP ONLY on
    fractional B-values (zero rounding error in C2 measurements!).
  - Oracle frontier on realized y_d sharing the exact same initial state I_d.
  - Paired Circular MBB-7d CIs and p-values over ALL N = 92 days (b=7, B_boot=2000).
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
    load_nyc_2025_daily,
    select_topk_deterministic,
)
from core.stats import paired_mbb_diff, paired_ratio_diff_mbb, pooled_ratio_mbb  # noqa: E402

OUT_DIR = ROOT / "data/benchmarks/alternative_pickup_hotspots/exp2_shadow_prices"
REPORT_PATH = ROOT / "chapters/05_conclusion_future_work/alternative_paper/notes/EXP2_RESULTS_SUMMARY.md"
B_GRID = [0, 5, 10, 15, 20, 25, 30, 35, 40]
K_VAL = 10
C_VAL = 2
GAP_ZERO_TOL = 1e-7
WORKERS = 4


def _run_day(task: tuple[Any, ...]) -> list[dict[str, Any]]:
    service, lag, origin, w, y = task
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
    n_milp_calls = 0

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
                n_milp_calls += 1
            g_pred = float(fr_pred["gamma_left"][B])
            g_orac = float(fr_orac["gamma_left"][B]) if B <= len(fr_orac["gamma_left"]) - 1 else 0.0

        verify_schedule_feasibility(sched, init, C_VAL, budget=B)
        _, s_chk = schedule_swaps(sched)
        assert s_chk == s_val
        v_pred = float(np.sum(w * sched))
        v_real = float(np.sum(y * sched))

        # Exact binding status on B>0: for oracle, budget binds iff s_max_orac >= B.
        rows.append(
            {
                "service": service,
                "lag": int(lag),
                "origin": origin,
                "B": int(B),
                "swaps": int(s_val),
                "s_max_pred": s_max_pred,
                "s_max_oracle": s_max_orac,
                "V_pred": v_pred,
                "V_real": v_real,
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

    tasks: list[tuple[Any, ...]] = []
    for svc in ("HVFHV", "Yellow"):
        daily = load_nyc_2025_daily(svc)
        q3_days = [d for d in sorted(daily) if q3_start <= d < q3_end]
        assert len(q3_days) == 92
        for lag in (1, 7, 14):
            bundles = build_causal_bundles(daily, q3_days, lag_days=lag, m_window=28)
            for b in bundles:
                tasks.append((svc, lag, b["origin"], b["w"], b["y"]))

    print(f"[Exp2] Running {len(tasks)} (service, lag, day) tasks on {WORKERS} workers...", flush=True)
    all_rows: list[dict[str, Any]] = []
    done = 0
    with ProcessPoolExecutor(max_workers=WORKERS) as ex:
        futs = [ex.submit(_run_day, t) for t in tasks]
        for fut in as_completed(futs):
            all_rows.extend(fut.result())
            done += 1
            if done % 60 == 0 or done == len(tasks):
                print(f"  [Exp2 {done:3d}/{len(tasks)} | {time.perf_counter()-t0:5.1f}s]", flush=True)

    df = pd.DataFrame(all_rows).sort_values(["service", "lag", "origin", "B"]).reset_index(drop=True)
    df.to_csv(OUT_DIR / "exp2_daily.csv", index=False)

    # 1. Pooled Swap-Value Shortfall (correct delta_s weighting)
    sf_rows: list[dict[str, Any]] = []
    for svc in ("HVFHV", "Yellow"):
        for lag in (1, 7, 14):
            sub = df[(df["service"] == svc) & (df["lag"] == lag)]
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
                pred_r = pooled_ratio_mbb(dp, ds)
                real_r = pooled_ratio_mbb(dr, ds)
                sf_mbb = paired_ratio_diff_mbb(dp, ds, dr, ds)
                ratio_mbb = pooled_ratio_mbb(dr, dp) if abs(dp.sum()) > 1e-12 else {"estimate": float("nan"), "ci_lo": float("nan"), "ci_hi": float("nan")}
                sf_rows.append(
                    {
                        "service": svc,
                        "lag": lag,
                        "WAPE_pct": wape,
                        "B1": b1,
                        "B2": b2,
                        "n_days": len(d1),
                        "n_days_ds_pos": int((ds > 0).sum()),
                        "total_delta_s": tot_ds,
                        "pred_pool": pred_r["estimate"],
                        "pred_ci_lo": pred_r["ci_lo"],
                        "pred_ci_hi": pred_r["ci_hi"],
                        "real_pool": real_r["estimate"],
                        "real_ci_lo": real_r["ci_lo"],
                        "real_ci_hi": real_r["ci_hi"],
                        "shortfall_pred_minus_real": sf_mbb["diff"],
                        "sf_ci_lo": sf_mbb["ci_lo"],
                        "sf_ci_hi": sf_mbb["ci_hi"],
                        "sf_p_two_sided": sf_mbb["p_two_sided"],
                        "realization_ratio": ratio_mbb["estimate"],
                        "rr_ci_lo": ratio_mbb["ci_lo"],
                        "rr_ci_hi": ratio_mbb["ci_hi"],
                    }
                )
    sf_df = pd.DataFrame(sf_rows)
    sf_df.to_csv(OUT_DIR / "exp2_shortfall_summary.csv", index=False)

    # 2. Shadow-Price Calibration (gamma^-_left,pred vs gamma^-_left,oracle)
    cal_rows: list[dict[str, Any]] = []
    for svc in ("HVFHV", "Yellow"):
        for lag in (1, 7, 14):
            sub = df[(df["service"] == svc) & (df["lag"] == lag)]
            wape = 100.0 * float(sub[sub["B"] == 0]["day_abs_err"].sum()) / float(sub[sub["B"] == 0]["day_tot_y"].sum())
            for B in B_GRID[1:]:
                db = sub[sub["B"] == B].sort_values("origin").reset_index(drop=True)
                gp = db["gamma_left_pred"].to_numpy(dtype=float)
                go = db["gamma_left_oracle"].to_numpy(dtype=float)
                md = paired_mbb_diff(gp, go)
                bp = db[db["bind_pred"] == 1]["gamma_left_pred"]
                bo = db[db["bind_oracle"] == 1]["gamma_left_oracle"]
                cal_rows.append(
                    {
                        "service": svc,
                        "lag": lag,
                        "WAPE_pct": wape,
                        "B": B,
                        "n_days": len(db),
                        "p_bind_pred": float(db["bind_pred"].mean()),
                        "p_bind_oracle": float(db["bind_oracle"].mean()),
                        "mean_gamma_pred_all": float(gp.mean()),
                        "mean_gamma_oracle_all": float(go.mean()),
                        "diff_pred_minus_oracle": md["mean_diff"],
                        "diff_ci_lo": md["ci_lo"],
                        "diff_ci_hi": md["ci_hi"],
                        "diff_p_two_sided": md["p_two_sided"],
                        "ratio_pred_over_oracle": float(gp.mean() / go.mean()) if go.mean() > 1e-12 else float("nan"),
                        "mean_gamma_pred_bind": float(bp.mean()) if len(bp) > 0 else float("nan"),
                        "mean_gamma_oracle_bind": float(bo.mean()) if len(bo) > 0 else float("nan"),
                    }
                )
    cal_df = pd.DataFrame(cal_rows)
    cal_df.to_csv(OUT_DIR / "exp2_shadow_calibration.csv", index=False)

    n_total_b = int(((df["B"] > 0) & (df["B"] < df["s_max_pred"])).sum())
    n_milp_used = int(df["used_milp"].sum())
    summary = {
        "total_wall_s": float(time.perf_counter() - t0),
        "n_interior_budgets": n_total_b,
        "n_milp_fallback_used": n_milp_used,
        "milp_fallback_pct": float(100.0 * n_milp_used / n_total_b) if n_total_b > 0 else 0.0,
        "wape_q3_2025": {
            f"{svc}_lag{lag}": float(sf_df[(sf_df["service"] == svc) & (sf_df["lag"] == lag)]["WAPE_pct"].iloc[0])
            for svc in ("HVFHV", "Yellow")
            for lag in (1, 7, 14)
        },
    }
    (OUT_DIR / "exp2_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    # Write Markdown summary
    lines = [
        "# Experiment 2 Results Summary — V9.5 (`C2`: Shadow Prices & Swap-Value Shortfall)",
        "",
        f"- **Runtime:** `{summary['total_wall_s']:.1f}s` | Exact MILP fallback triggered on `{n_milp_used}/{n_total_b}` (`{summary['milp_fallback_pct']:.2f}%`) interior budgets.",
        f"- **Panel:** NYC Q3/2025 (`N = 92` days, `K = 10, c = 2`), Circular MBB-7d (`B_boot = 2000`, seed `20261223`).",
        f"- **Q3/2025 WAPE (%):** HVFHV lag 1/7/14 = `{summary['wape_q3_2025']['HVFHV_lag1']:.2f}% / {summary['wape_q3_2025']['HVFHV_lag7']:.2f}% / {summary['wape_q3_2025']['HVFHV_lag14']:.2f}%`; "
        f"Yellow lag 1/7/14 = `{summary['wape_q3_2025']['Yellow_lag1']:.2f}% / {summary['wape_q3_2025']['Yellow_lag7']:.2f}% / {summary['wape_q3_2025']['Yellow_lag14']:.2f}%`.",
        "",
        "## 1. Pooled Swap-Value Shortfall (`lag = 14`, Primary)",
        "",
        "| Service | Interval `(B1, B2)` | `ΣΔs` | `ΔV_pred` | `ΔV_real` | Shortfall `[95% CI]` | `p` | Realiz. Ratio |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for _, r in sf_df[sf_df["lag"] == 14].iterrows():
        lines.append(
            f"| `{r['service']}` | `({int(r['B1'])},{int(r['B2'])})` | {int(r['total_delta_s'])} | "
            f"{r['pred_pool']:.1f} | {r['real_pool']:.1f} | "
            f"{r['shortfall_pred_minus_real']:+.1f} `[{r['sf_ci_lo']:+.1f}, {r['sf_ci_hi']:+.1f}]` | "
            f"{r['sf_p_two_sided']:.4f} | {r['realization_ratio']:.3f} |"
        )
    lines += [
        "",
        "## 2. Shadow-Price Calibration `γ⁻_left,pred` vs. `γ⁻_left,oracle` (`lag = 14`, Primary)",
        "",
        "| Service | `B` | `p_bind` (pred / orac) | `γ⁻_pred` (all) | `γ⁻_orac` (all) | Diff `[95% CI]` | `p` | `γ⁻_pred / γ⁻_orac` | `γ⁻_pred` (bind) | `γ⁻_orac` (bind) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for _, r in cal_df[cal_df["lag"] == 14].iterrows():
        lines.append(
            f"| `{r['service']}` | {int(r['B'])} | {r['p_bind_pred']:.2f} / {r['p_bind_oracle']:.2f} | "
            f"{r['mean_gamma_pred_all']:.1f} | {r['mean_gamma_oracle_all']:.1f} | "
            f"{r['diff_pred_minus_oracle']:+.1f} `[{r['diff_ci_lo']:+.1f}, {r['diff_ci_hi']:+.1f}]` | "
            f"{r['diff_p_two_sided']:.4f} | {r['ratio_pred_over_oracle']:.3f} | "
            f"{r['mean_gamma_pred_bind']:.1f} | {r['mean_gamma_oracle_bind']:.1f} |"
        )
    lines += [
        "",
        "## 3. Lag Sensitivity (`B1,B2 = (15,20)` and `B = 20`)",
        "",
        "| Service | Lag | WAPE (%) | `(15,20)` Shortfall | Realiz. Ratio | `B=20` `γ⁻_pred` | `B=20` `γ⁻_orac` | `γ⁻_pred / γ⁻_orac` |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for svc in ("HVFHV", "Yellow"):
        for lag in (1, 7, 14):
            srow = sf_df[(sf_df["service"] == svc) & (sf_df["lag"] == lag) & (sf_df["B1"] == 15)].iloc[0]
            crow = cal_df[(cal_df["service"] == svc) & (cal_df["lag"] == lag) & (cal_df["B"] == 20)].iloc[0]
            lines.append(
                f"| `{svc}` | {lag} | {srow['WAPE_pct']:.2f}% | {srow['shortfall_pred_minus_real']:+.1f} | "
                f"{srow['realization_ratio']:.3f} | {crow['mean_gamma_pred_all']:.1f} | "
                f"{crow['mean_gamma_oracle_all']:.1f} | {crow['ratio_pred_over_oracle']:.3f} |"
            )
    REPORT_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"[Exp2] DONE in {summary['total_wall_s']:.1f}s -> {REPORT_PATH}", flush=True)


if __name__ == "__main__":
    main()
