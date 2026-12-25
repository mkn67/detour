#!/usr/bin/env python3
"""Hotfix inference recomputation for FCDS V9.5 (Issues #2, #5, #6).

1. Exp 2 expansion (Issue #6):
   - Reuses all 552 solved (service, lag in {1,7,14}, day) rows from exp2_daily.csv.
   - Adds 2 strictly causal forecasters across HVFHV & Yellow on Q3/2025 (368 tasks):
       * ``global28``: non-DOW 28-day rolling mean (s <= d-14; heavily smoothed, high WAPE).
       * ``raw_lag14``: single-day unsmoothed same-DOW lag y_{d-14} (zero averaging, high WAPE).
   - Saves combined 5-forecaster daily table to ``exp2_daily_5forecasters.csv``.

2. Upgraded statistical protocol & Holm-Bonferroni control (Issues #2 & #5):
   - Circular MBB-7d with R = 10,000 replicates (N = 92 primary, seed 20261223).
   - Sensitivity p-values: b=5, b=14, N=91 (days 1..91), exact 13-week sign-flip (2^13 = 8,192).
   - Holm-Bonferroni families:
       * Family 2A (m=16): Exp 2 lag14 pooled swap-value shortfall (2 services x 8 intervals).
       * Family 2B (m=16): Exp 2 lag14 shadow-price diff (2 services x 8 budgets B=5..40).
       * Family 3A (m=14): Exp 3 Q3/2025 lag14 Joint_Plugin - Myopic_Plugin (2 services x 7 kappa).
       * Family 3B (m=14): Exp 3 Q3/2025 lag14 Joint_DiagL1 - Joint_Plugin (2 services x 7 kappa).
       * Family 3C (m=14): Exp 3 Q3/2025 lag14 Joint_DiagL1 - Joint_TunedFee (2 services x 7 kappa).
       * Family 3D (m=12): Table 7 replication rows, Joint_Plugin - Myopic_Plugin.
       * Family 3E (m=12): Table 7 replication rows, Joint_DiagL1 - Joint_Plugin.
"""
from __future__ import annotations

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

from core.data_loader import causal_forecast_named, load_nyc_2025_daily  # noqa: E402
from run_v9_exp2_shadow_prices import B_GRID, WORKERS, _run_day  # noqa: E402
from core.stats import (  # noqa: E402
    DEFAULT_N_BOOT,
    holm_bonferroni,
    paired_mbb_sensitivity,
    paired_ratio_diff_sensitivity,
    pooled_ratio_mbb,
)

EXP2_DIR = ROOT / "data/benchmarks/alternative_pickup_hotspots/exp2_shadow_prices"
EXP3_DIR = ROOT / "data/benchmarks/alternative_pickup_hotspots/exp3_regularized_matrix"

FORECASTERS = ("lag1", "lag7", "lag14", "global28", "raw_lag14")
NEW_FORECASTERS = ("global28", "raw_lag14")

# Exact 12 Table 7 rows: (split, service, lag, kappa)
TABLE7_ROWS: list[tuple[str, str, int, float]] = [
    ("Q3_2025_rolling2208h", "HVFHV", 14, 113.8),
    ("Q3_2025_rolling2208h", "HVFHV", 14, 383.8),
    ("Q3_2025_rolling2208h", "Yellow", 14, 270.0),
    ("Q3_2025_rolling2208h", "Yellow", 14, 1662.8),
    ("Q3_2026", "HVFHV", 14, 113.8),
    ("Q3_2026", "HVFHV", 14, 383.8),
    ("Q3_2026", "Yellow", 14, 13.9),
    ("Q3_2026", "Yellow", 14, 270.0),
    ("Q3_2025", "HVFHV", 1, 113.8),
    ("Q3_2025", "HVFHV", 7, 113.8),
    ("Q3_2025", "Yellow", 1, 71.2),
    ("Q3_2025", "Yellow", 7, 71.2),
]


def _run_day_named(task: tuple[Any, ...]) -> list[dict[str, Any]]:
    service, fc_name, lag_tag, origin, w, y = task
    rows = _run_day((service, lag_tag, origin, w, y))
    for r in rows:
        r["forecaster"] = fc_name
    return rows


def run_exp2_hotfix() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    t0 = time.perf_counter()
    base_df = pd.read_csv(EXP2_DIR / "exp2_daily.csv")
    base_df["forecaster"] = base_df["lag"].map({1: "lag1", 7: "lag7", 14: "lag14"})
    assert base_df["forecaster"].notna().all()

    cache_path = EXP2_DIR / "exp2_daily_5forecasters.csv"
    if cache_path.is_file():
        df_check = pd.read_csv(cache_path)
        if set(FORECASTERS).issubset(set(df_check["forecaster"].unique())) and len(df_check) == 92 * 2 * 5 * len(B_GRID):
            print(f"[Hotfix] Loaded cached {cache_path.name} ({len(df_check)} rows).", flush=True)
            df = df_check
        else:
            df = _compute_new_exp2(base_df, t0)
            df.to_csv(cache_path, index=False)
    else:
        df = _compute_new_exp2(base_df, t0)
        df.to_csv(cache_path, index=False)

    # 1. Pooled Swap-Value Shortfall (R = 10,000 + sensitivity + Holm-16 on lag14)
    sf_rows: list[dict[str, Any]] = []
    for svc in ("HVFHV", "Yellow"):
        for fc in FORECASTERS:
            sub = df[(df["service"] == svc) & (df["forecaster"] == fc)]
            wape = 100.0 * float(sub[sub["B"] == 0]["day_abs_err"].sum()) / float(sub[sub["B"] == 0]["day_tot_y"].sum())
            lag_val = int(sub["lag"].iloc[0])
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
                pred_r = pooled_ratio_mbb(dp, ds, n_boot=DEFAULT_N_BOOT)
                real_r = pooled_ratio_mbb(dr, ds, n_boot=DEFAULT_N_BOOT)
                sf_mbb = paired_ratio_diff_sensitivity(dp, ds, dr, ds, n_boot=DEFAULT_N_BOOT)
                ratio_mbb = (
                    pooled_ratio_mbb(dr, dp, n_boot=DEFAULT_N_BOOT)
                    if abs(dp.sum()) > 1e-12
                    else {"estimate": float("nan"), "ci_lo": float("nan"), "ci_hi": float("nan")}
                )
                sf_rows.append(
                    {
                        "service": svc,
                        "forecaster": fc,
                        "lag": lag_val,
                        "WAPE_pct": wape,
                        "B1": b1,
                        "B2": b2,
                        "n_days": len(d1),
                        "n_days_ds_pos": int((ds > 0).sum()),
                        "total_ds": tot_ds,
                        "pred_pool": pred_r["estimate"],
                        "real_pool": real_r["estimate"],
                        "shortfall_pred_minus_real": sf_mbb["diff"],
                        "sf_ci_lo": sf_mbb["ci_lo"],
                        "sf_ci_hi": sf_mbb["ci_hi"],
                        "p_two_sided": sf_mbb["p_two_sided"],
                        "p_b5": sf_mbb["p_b5"],
                        "p_b14": sf_mbb["p_b14"],
                        "p_n91": sf_mbb["p_n91"],
                        "p_signflip13": sf_mbb["p_signflip13"],
                        "realization_ratio": ratio_mbb["estimate"],
                        "ratio_ci_lo": ratio_mbb["ci_lo"],
                        "ratio_ci_hi": ratio_mbb["ci_hi"],
                        "holm_family": "2A" if fc == "lag14" else "",
                        "holm_m": 16 if fc == "lag14" else 0,
                        "p_holm": float("nan"),
                    }
                )
    sf_df = pd.DataFrame(sf_rows)
    m2a = sf_df["holm_family"] == "2A"
    assert int(m2a.sum()) == 16, f"Expected 16 rows in Family 2A, got {int(m2a.sum())}"
    sf_df.loc[m2a, "p_holm"] = holm_bonferroni(sf_df.loc[m2a, "p_two_sided"].to_numpy())
    sf_df.to_csv(EXP2_DIR / "exp2_shortfall_summary.csv", index=False)

    # 2. Shadow-Price Calibration (R = 10,000 + sensitivity + Holm-16 on lag14)
    cal_rows: list[dict[str, Any]] = []
    for svc in ("HVFHV", "Yellow"):
        for fc in FORECASTERS:
            sub = df[(df["service"] == svc) & (df["forecaster"] == fc)]
            wape = 100.0 * float(sub[sub["B"] == 0]["day_abs_err"].sum()) / float(sub[sub["B"] == 0]["day_tot_y"].sum())
            lag_val = int(sub["lag"].iloc[0])
            for B in B_GRID:
                if B == 0:
                    continue
                dB = sub[sub["B"] == B].sort_values("origin").reset_index(drop=True)
                gp = dB["gamma_left_pred"].to_numpy(dtype=float)
                go = dB["gamma_left_oracle"].to_numpy(dtype=float)
                bp = dB["bind_pred"].to_numpy(dtype=float)
                bo = dB["bind_oracle"].to_numpy(dtype=float)
                diff_mbb = paired_mbb_sensitivity(gp, go, n_boot=DEFAULT_N_BOOT)
                ratio_mbb = pooled_ratio_mbb(gp, go, n_boot=DEFAULT_N_BOOT)
                cal_rows.append(
                    {
                        "service": svc,
                        "forecaster": fc,
                        "lag": lag_val,
                        "WAPE_pct": wape,
                        "B": int(B),
                        "n_days": len(dB),
                        "p_bind_pred": float(bp.mean()),
                        "p_bind_oracle": float(bo.mean()),
                        "gamma_pred_mean": float(gp.mean()),
                        "gamma_oracle_mean": float(go.mean()),
                        "diff_pred_minus_oracle": diff_mbb["mean_diff"],
                        "diff_ci_lo": diff_mbb["ci_lo"],
                        "diff_ci_hi": diff_mbb["ci_hi"],
                        "p_two_sided": diff_mbb["p_two_sided"],
                        "p_b5": diff_mbb["p_b5"],
                        "p_b14": diff_mbb["p_b14"],
                        "p_n91": diff_mbb["p_n91"],
                        "p_signflip13": diff_mbb["p_signflip13"],
                        "ratio_pred_over_oracle": ratio_mbb["estimate"],
                        "ratio_ci_lo": ratio_mbb["ci_lo"],
                        "ratio_ci_hi": ratio_mbb["ci_hi"],
                        "frac_used_milp": float(dB["used_milp"].mean()),
                        "holm_family": "2B" if fc == "lag14" else "",
                        "holm_m": 16 if fc == "lag14" else 0,
                        "p_holm": float("nan"),
                    }
                )
    cal_df = pd.DataFrame(cal_rows)
    m2b = cal_df["holm_family"] == "2B"
    assert int(m2b.sum()) == 16, f"Expected 16 rows in Family 2B, got {int(m2b.sum())}"
    cal_df.loc[m2b, "p_holm"] = holm_bonferroni(cal_df.loc[m2b, "p_two_sided"].to_numpy())
    cal_df.to_csv(EXP2_DIR / "exp2_shadow_calibration.csv", index=False)

    # 3. 5-forecaster spread summary
    sp_rows: list[dict[str, Any]] = []
    for svc in ("HVFHV", "Yellow"):
        for fc in ("lag1", "lag7", "lag14", "global28", "raw_lag14"):
            s15 = sf_df[(sf_df["service"] == svc) & (sf_df["forecaster"] == fc) & (sf_df["B1"] == 15)].iloc[0]
            s25 = sf_df[(sf_df["service"] == svc) & (sf_df["forecaster"] == fc) & (sf_df["B1"] == 25)].iloc[0]
            c25 = cal_df[(cal_df["service"] == svc) & (cal_df["forecaster"] == fc) & (cal_df["B"] == 25)].iloc[0]
            c40 = cal_df[(cal_df["service"] == svc) & (cal_df["forecaster"] == fc) & (cal_df["B"] == 40)].iloc[0]
            sp_rows.append(
                {
                    "service": svc,
                    "forecaster": fc,
                    "WAPE_pct": float(s15["WAPE_pct"]),
                    "sf_15_20": float(s15["shortfall_pred_minus_real"]),
                    "sf_15_20_p": float(s15["p_two_sided"]),
                    "ratio_15_20": float(s15["realization_ratio"]),
                    "real_25_30": float(s25["real_pool"]),
                    "sf_25_30": float(s25["shortfall_pred_minus_real"]),
                    "ratio_25_30": float(s25["realization_ratio"]),
                    "gamma_ratio_B25": float(c25["ratio_pred_over_oracle"]),
                    "gamma_ratio_B40": float(c40["ratio_pred_over_oracle"]),
                    "p_bind_pred_B40": float(c40["p_bind_pred"]),
                    "p_bind_orac_B40": float(c40["p_bind_oracle"]),
                }
            )
    sp_df = pd.DataFrame(sp_rows)
    sp_df.to_csv(EXP2_DIR / "exp2_forecaster_spread.csv", index=False)
    print(f"[Hotfix Exp2] Done in {time.perf_counter()-t0:.1f}s.", flush=True)
    return sf_df, cal_df, sp_df


def _compute_new_exp2(base_df: pd.DataFrame, t0: float) -> pd.DataFrame:
    q3_start = pd.Timestamp("2025-07-01")
    q3_end = pd.Timestamp("2025-10-01")
    tasks: list[tuple[Any, ...]] = []
    for svc in ("HVFHV", "Yellow"):
        daily = load_nyc_2025_daily(svc)
        q3_days = [d for d in sorted(daily) if q3_start <= d < q3_end]
        assert len(q3_days) == 92
        for fc in NEW_FORECASTERS:
            lag_tag = 14
            for d in q3_days:
                w = causal_forecast_named(daily, d, fc)
                y = daily[d]
                tasks.append((svc, fc, lag_tag, d.strftime("%Y-%m-%d"), w, y))
    print(f"[Hotfix Exp2] Solving {len(tasks)} new (service, forecaster, day) tasks on {WORKERS} workers...", flush=True)
    new_rows: list[dict[str, Any]] = []
    done = 0
    with ProcessPoolExecutor(max_workers=WORKERS) as ex:
        futs = [ex.submit(_run_day_named, t) for t in tasks]
        for fut in as_completed(futs):
            new_rows.extend(fut.result())
            done += 1
            if done % 60 == 0 or done == len(tasks):
                print(f"  [NewExp2 {done:3d}/{len(tasks)} | {time.perf_counter()-t0:5.1f}s]", flush=True)
    new_df = pd.DataFrame(new_rows)
    df = pd.concat([base_df, new_df], ignore_index=True)
    df = df.sort_values(["service", "forecaster", "origin", "B"]).reset_index(drop=True)
    return df


def run_exp3_hotfix() -> pd.DataFrame:
    t0 = time.perf_counter()
    d_std = pd.read_csv(EXP3_DIR / "exp3_daily_results.csv")
    d_roll = pd.read_csv(EXP3_DIR / "exp3_rolling_2208h_daily.csv")
    all_daily = pd.concat([d_std, d_roll], ignore_index=True)

    old_c = pd.read_csv(EXP3_DIR / "exp3_contrasts_mbb7.csv")
    new_rows: list[dict[str, Any]] = []

    for row in old_c.itertuples(index=False):
        pol_a, pol_b = [s.strip() for s in row.contrast.split("-")]
        sub = all_daily[
            (all_daily["split"] == row.split)
            & (all_daily["service"] == row.service)
            & (all_daily["lag"] == row.lag)
            & (np.isclose(all_daily["kappa"], row.kappa, atol=1e-9))
        ]
        da = sub[sub["policy"] == pol_a].sort_values("origin").reset_index(drop=True)
        db = sub[sub["policy"] == pol_b].sort_values("origin").reset_index(drop=True)
        assert len(da) == 92 and len(db) == 92, f"Missing days for {row.split} {row.service} {row.lag} {row.kappa} {row.contrast}"
        assert (da["origin"].to_numpy() == db["origin"].to_numpy()).all()
        res = paired_mbb_sensitivity(
            da["v_net_per_hr"].to_numpy(dtype=float),
            db["v_net_per_hr"].to_numpy(dtype=float),
            n_boot=DEFAULT_N_BOOT,
        )
        new_rows.append(
            {
                "split": row.split,
                "service": row.service,
                "lag": int(row.lag),
                "kappa": float(row.kappa),
                "contrast": row.contrast,
                "diff_per_hr": res["mean_diff"],
                "ci_lo": res["ci_lo"],
                "ci_hi": res["ci_hi"],
                "p_two_sided": res["p_two_sided"],
                "p_b5": res["p_b5"],
                "p_b14": res["p_b14"],
                "p_n91": res["p_n91"],
                "p_signflip13": res["p_signflip13"],
                "headroom_pct_gain": float(row.headroom_pct_gain),
                "holm_family": "",
                "holm_m": 0,
                "p_holm": float("nan"),
            }
        )

    cdf = pd.DataFrame(new_rows)

    def _assign_family(mask: pd.Series, fam: str, expected_m: int) -> None:
        got = int(mask.sum())
        assert got == expected_m, f"Family {fam}: expected {expected_m} rows, got {got}"
        cdf.loc[mask, "holm_family"] = fam
        cdf.loc[mask, "holm_m"] = expected_m
        cdf.loc[mask, "p_holm"] = holm_bonferroni(cdf.loc[mask, "p_two_sided"].to_numpy())

    # Primary Q3/2025 lag=14 families (m = 14 each)
    p_base = (cdf["split"] == "Q3_2025") & (cdf["lag"] == 14)
    _assign_family(p_base & (cdf["contrast"] == "Joint_Plugin - Myopic_Plugin"), "3A", 14)
    _assign_family(p_base & (cdf["contrast"] == "Joint_DiagL1 - Joint_Plugin"), "3B", 14)
    _assign_family(p_base & (cdf["contrast"] == "Joint_DiagL1 - Joint_TunedFee"), "3C", 14)

    # Table 7 replication families (m = 12 each)
    t7_keys = {(sp, sv, lg, round(kp, 4)) for sp, sv, lg, kp in TABLE7_ROWS}
    row_keys = [
        (r.split, r.service, int(r.lag), round(float(r.kappa), 4)) in t7_keys
        for r in cdf.itertuples(index=False)
    ]
    t7_mask = pd.Series(row_keys, index=cdf.index)
    _assign_family(t7_mask & (cdf["contrast"] == "Joint_Plugin - Myopic_Plugin"), "3D", 12)
    _assign_family(t7_mask & (cdf["contrast"] == "Joint_DiagL1 - Joint_Plugin"), "3E", 12)

    cdf.to_csv(EXP3_DIR / "exp3_contrasts_mbb7.csv", index=False)
    print(f"[Hotfix Exp3] Done in {time.perf_counter()-t0:.1f}s ({len(cdf)} contrasts).", flush=True)
    return cdf


def main() -> None:
    sf_df, cal_df, sp_df = run_exp2_hotfix()
    c_df = run_exp3_hotfix()

    pd.set_option("display.max_columns", 30)
    pd.set_option("display.width", 220)

    print("\n=== TABLE 5 PANEL A (Family 2A, Holm-16, R=10000) ===")
    cols_2a = ["service", "B1", "B2", "total_ds", "pred_pool", "real_pool", "shortfall_pred_minus_real", "sf_ci_lo", "sf_ci_hi", "p_two_sided", "p_holm", "p_b5", "p_b14", "p_n91", "p_signflip13", "realization_ratio"]
    print(sf_df[sf_df["holm_family"] == "2A"][cols_2a].to_string(index=False))

    print("\n=== TABLE 5 PANEL B (Family 2B, Holm-16, R=10000) ===")
    cols_2b = ["service", "B", "p_bind_pred", "p_bind_oracle", "gamma_pred_mean", "gamma_oracle_mean", "diff_pred_minus_oracle", "diff_ci_lo", "diff_ci_hi", "p_two_sided", "p_holm", "p_b5", "p_b14", "p_n91", "p_signflip13", "ratio_pred_over_oracle"]
    print(cal_df[cal_df["holm_family"] == "2B"][cols_2b].to_string(index=False))

    print("\n=== 5-FORECASTER SPREAD (EXP 2) ===")
    print(sp_df.to_string(index=False))

    for fam in ("3A", "3B", "3C", "3D", "3E"):
        print(f"\n=== EXP 3 FAMILY {fam} (R=10000) ===")
        cols = ["split", "service", "lag", "kappa", "contrast", "diff_per_hr", "p_two_sided", "p_holm", "p_b5", "p_b14", "p_n91", "p_signflip13"]
        print(c_df[c_df["holm_family"] == fam][cols].to_string(index=False))


if __name__ == "__main__":
    main()
