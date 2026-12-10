#!/usr/bin/env python3
"""WP-D3: Analytical Break-Even Cost Model connecting DETOUR to RelJoin (2024).

Fits and validates closed-form analytical cost models across:
  - Track 1 v4 18 synthetic cells (12 dev + 6 held-out)
  - S3 WideDim (25 MiB, 240 MiB, 101.26M rows)
  - Track 1 v5 Zero-Scan 6 brand-new two-regime held-out cells
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[2]
V4_ROOT = REPO_ROOT / "data/benchmarks/phase_c/track1_v4_20261204T073741Z"
V5_ROOT = REPO_ROOT / "data/benchmarks/phase_c/track1_v5_zero_scan_20261210"


def parse_cell_features(cell_id: str) -> tuple[float, float, float]:
    """Parse (zipf, dim_mib, fact_millions) from cell_id like z1_4_25mib_10m or new_z1_6_40mib_5m."""
    m = re.search(r"z(\d+_\d+)_(\d+)mib_(\d+)m", cell_id)
    if not m:
        raise ValueError(f"Cannot parse cell_id: {cell_id}")
    zipf = float(m.group(1).replace("_", "."))
    dim_mib = float(m.group(2))
    fact_m = float(m.group(3))
    return zipf, dim_mib, fact_m


def fit_ols(X: np.ndarray, y: np.ndarray) -> dict[str, Any]:
    coef, _, _, _ = np.linalg.lstsq(X, y, rcond=None)
    pred = X @ coef
    resid = y - pred
    ss_res = float((resid ** 2).sum())
    ss_tot = float(((y - y.mean()) ** 2).sum())
    r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else 1.0
    mae = float(np.abs(resid).mean())
    mape = float((np.abs(resid) / np.maximum(y, 1e-9)).mean() * 100.0)
    return {
        "coef": [float(c) for c in coef],
        "r_squared": r2,
        "mae_seconds": mae,
        "mape_pct": mape,
        "n_points": int(len(y)),
    }


def main() -> None:
    v4_summ = pd.read_csv(V4_ROOT / "reports/synthetic_strategy_summary.csv")
    s3_wide = pd.read_csv(V4_ROOT / "reports/s3_widedim_summary.csv")
    v5_rep = json.loads((V5_ROOT / "wp_d2_zero_scan_report.json").read_text())
    v5_df = pd.DataFrame(v5_rep["cells"])
    lock = json.loads((V4_ROOT / "advisor_frozen.json").read_text())

    # Fit on v4 12 development cells ONLY, evaluate out-of-sample on v4 6 held-out + v5 6 new cells
    dev_df = v4_summ[v4_summ["split"] == "development"].copy()
    ho_v4 = v4_summ[v4_summ["split"] == "held_out"].copy()

    def _design(df: pd.DataFrame, strategy: str, is_v5: bool = False) -> tuple[np.ndarray, np.ndarray]:
        if not is_v5:
            sub = df[df["strategy"] == strategy].copy()
            feats = [parse_cell_features(cid) for cid in sub["cell_id"]]
            y = sub["median_wall_seconds"].to_numpy(dtype=float)
        else:
            col_map = {
                "Forced-Broadcast": "forced_bc_median_s",
                "AQE-Skew": "aqe_skew_median_s",
                "SMJ": "smj_median_s",
            }
            sub = df[df[col_map[strategy]].notna()].copy()
            feats = [(float(r["zipf"]), float(r["dim_mib"]), float(r["fact_rows"]) / 1e6) for _, r in sub.iterrows()]
            y = sub[col_map[strategy]].to_numpy(dtype=float)
        X = np.array([[1.0, f[2], f[1], f[0]] for f in feats], dtype=float)  # [1, fact_M, dim_MiB, zipf]
        return X, y

    models = {}
    oos_eval = {}
    for strat in ("Forced-Broadcast", "AQE-Skew", "SMJ", "Partial-Broadcast-Direct", "Salting-S8"):
        X_dev, y_dev = _design(dev_df, strat)
        fit = fit_ols(X_dev, y_dev)
        models[strat] = {
            "features": ["intercept", "fact_million_rows", "dim_parquet_mib", "zipf_exponent"],
            **fit,
        }
        coef = np.asarray(fit["coef"])
        # Out-of-sample v4 6 held-out
        X_ho, y_ho = _design(ho_v4, strat)
        pred_ho = X_ho @ coef
        oos_v4_mae = float(np.abs(y_ho - pred_ho).mean())
        oos_v4_mape = float((np.abs(y_ho - pred_ho) / y_ho).mean() * 100.0)
        rec = {
            "v4_heldout_6cells_mae_s": oos_v4_mae,
            "v4_heldout_6cells_mape_pct": oos_v4_mape,
        }
        if strat in ("Forced-Broadcast", "AQE-Skew", "SMJ"):
            X_v5, y_v5 = _design(v5_df, strat, is_v5=True)
            pred_v5 = X_v5 @ coef
            rec["v5_new_heldout_mae_s"] = float(np.abs(y_v5 - pred_v5).mean())
            rec["v5_new_heldout_mape_pct"] = float((np.abs(y_v5 - pred_v5) / y_v5).mean() * 100.0)
            rec["v5_n_cells"] = int(len(y_v5))
        oos_eval[strat] = rec

    # Analytical Break-Even Formulas (Closed-Form Summary)
    slope = float(lock["full_dimension_model"]["slope"])
    intercept = float(lock["full_dimension_model"]["intercept"])
    safe_lim = float(lock["safe_broadcast_limit_bytes"])
    eff_lim = 0.90 * safe_lim
    # Max safe Parquet size in MiB:
    max_safe_parquet_mib = (eff_lim - intercept) / slope / (1024 * 1024)
    raw_guard_parquet_mib = (safe_lim - intercept) / slope / (1024 * 1024)

    # Pre-flight profiling break-even query duration at tau = 5% regret:
    v4_prof = float(v5_rep["v4_vs_v5_profiling_ablation"]["v4_sampling_advisor_median_profile_s"])
    v5_prof = float(v5_rep["v4_vs_v5_profiling_ablation"]["new_zero_scan_median_profile_s"])
    breakeven_q_sampling_5pct = v4_prof / 0.05
    breakeven_q_zeroscan_5pct = v5_prof / 0.05

    # S3 WideDim double-scan ratio (Partial-Broadcast-Direct vs SMJ)
    s3_25 = s3_wide[s3_wide["dimension"] == "25mib"].set_index("strategy")["median_wall_seconds"]
    s3_240 = s3_wide[s3_wide["dimension"] == "240mib"].set_index("strategy")["median_wall_seconds"]

    cost_report = {
        "protocol_link": "DETOUR-WP-D3-BREAKEVEN-COST-MODEL",
        "dev_fitted_linear_cost_models": models,
        "out_of_sample_accuracy": oos_eval,
        "analytical_breakeven_conditions": {
            "broadcast_memory_guard_boundary": {
                "formula": "JVM_est(S_D) = 2.3603 * S_D - 11.33 MiB <= M_eff",
                "measured_guard_jvm_mib": safe_lim / (1024 * 1024),
                "effective_90pct_guard_jvm_mib": eff_lim / (1024 * 1024),
                "max_safe_parquet_mib_90pct": round(max_safe_parquet_mib, 2),
                "raw_guard_parquet_mib": round(raw_guard_parquet_mib, 2),
            },
            "profiling_overhead_breakeven_at_5pct_regret": {
                "formula": "T_query_min = T_profile / tau_regret (tau = 0.05)",
                "sampling_advisor_profile_s": v4_prof,
                "sampling_advisor_min_query_s": round(breakeven_q_sampling_5pct, 2),
                "zero_scan_advisor_profile_s": v5_prof,
                "zero_scan_advisor_min_query_s": round(breakeven_q_zeroscan_5pct, 4),
            },
            "s3_widedim_double_scan_penalty": {
                "s3_25mib_fbc_vs_smj_speedup": round(float(s3_25["SMJ"] / s3_25["Forced-Broadcast"]), 3),
                "s3_25mib_pbc_vs_smj_slowdown": round(float(s3_25["Partial-Broadcast-Direct"] / s3_25["SMJ"]), 3),
                "s3_240mib_pbc_vs_smj_slowdown": round(float(s3_240["Partial-Broadcast-Direct"] / s3_240["SMJ"]), 3),
                "s3_240mib_double_scan_overhead_s": round(
                    float(s3_240["Partial-Broadcast-Direct"] - s3_240["SMJ"]), 2
                ),
            },
        },
    }
    out_path = V5_ROOT / "wp_d3_breakeven_cost_model.json"
    out_path.write_text(json.dumps(cost_report, indent=2, sort_keys=True) + "\n")
    print(json.dumps(cost_report, indent=2))


if __name__ == "__main__":
    main()
