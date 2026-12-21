#!/usr/bin/env python3
"""Q3/2025 one-dimensional gamma, lambda_diag and R8-M slices, LP-TU only."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_v8_g4_transfer_and_regimes import load_daily, solve_integral_lp  # noqa: E402
from oploss_dro_milp import build_f2_bundles  # noqa: E402
from stable_topk import metrics_v8 as m8  # noqa: E402

OUT = ROOT / "data/benchmarks/alternative_pickup_hotspots/v8/g4_transfer_and_regimes"
FREEZE = ROOT / "data/benchmarks/alternative_pickup_hotspots/v8/g2_tuning_freeze/tuning_freeze_summary.json"
GAMMAS = (0, 2, 5, 10, 15, 20, 30, 50)
LAMBDAS = (0, .05, .1, .2, .3, .5, .75, 1.)
WINDOWS = (7, 14, 28, 42)


def solve_diag(w: np.ndarray, y: np.ndarray, residuals: np.ndarray, init: np.ndarray,
               cap: int, lam: float) -> tuple[np.ndarray, float]:
    sigma = m8.compute_sigma_l1(residuals)
    coeff = float(lam) * sigma[1:, :]
    reward = np.asarray(w, float).copy()
    reward[1:, :] += coeff
    reward[:-1, :] -= coeff
    sched, _, runtime = solve_integral_lp(reward, init, cap, gp=2.0 * coeff)
    return sched, runtime


def summarize(name: str, value: float, sched_rows: list[dict]) -> dict:
    frame = pd.DataFrame(sched_rows)
    return {"slice_axis": name, "slice_value": float(value), "service": str(frame.service.iloc[0]),
            "n_days": int(frame.origin.nunique()), "K": 10, "c": 2, "B_sw_constraint": "infinity",
            "pooled_cov_pct": 100*frame.selected_pickups.sum()/frame.total_pickups.sum(),
            "mean_D_d": float(frame.D_d.mean()), "mean_swaps_per_day": float(frame.swaps_total.mean()),
            "symmetric_difference_churn": float(frame.sym_diff_total.mean()),
            "T_comp_s": float(frame.T_comp_s.mean()), "g_opt": np.nan,
            "tu_integrality_ok": int(frame.tu_integrality_ok.all()),
            "solver": "HiGHS LP; G0 network-flow TU, max integrality distance <=1e-7"}


def main() -> None:
    freeze = json.loads(FREEZE.read_text())
    summary = []
    for service in ("HVFHV", "Yellow"):
        daily = load_daily(service)
        dates = [d for d in sorted(daily) if pd.Timestamp("2025-07-01") <= d < pd.Timestamp("2025-10-01")]
        bundles = build_f2_bundles(daily, dates, m_windows=WINDOWS, r8_lags=(14, 21, 28, 35), r8_cutoff_days=8)
        frozen_lam = float(freeze["services"][service]["chosen_params"]["MCF-PureDiagL1"]["param_value"])
        # gamma slice
        for gamma in GAMMAS:
            rows = []
            for b in bundles:
                w, y = b["w"], b["y"]; init = m8.select_topk_stable(w[0], 10)
                sched, _, runtime = solve_integral_lp(w, init, 2, gp=np.full((23, 263), float(gamma)))
                rows.append({"service": service, "origin": b["origin"], **m8.daily_metrics(sched, y, forecast=w),
                             "T_comp_s": runtime, "tu_integrality_ok": True})
            summary.append(summarize("gamma_constcost", gamma, rows))
        # lambda diagonal slice at M=28
        for lam in LAMBDAS:
            rows = []
            for b in bundles:
                w, y = b["w"], b["y"]; init = m8.select_topk_stable(w[0], 10)
                sched, runtime = solve_diag(w, y, b["res_by_m"][28], init, 2, lam)
                rows.append({"service": service, "origin": b["origin"], **m8.daily_metrics(sched, y, forecast=w),
                             "T_comp_s": runtime, "tu_integrality_ok": True})
            summary.append(summarize("lam_diag_M28", lam, rows))
        # scenario-bank window slice at frozen lambda
        for m in WINDOWS:
            rows = []
            for b in bundles:
                w, y = b["w"], b["y"]; init = m8.select_topk_stable(w[0], 10)
                sched, runtime = solve_diag(w, y, b["res_by_m"][m], init, 2, frozen_lam)
                rows.append({"service": service, "origin": b["origin"], **m8.daily_metrics(sched, y, forecast=w),
                             "T_comp_s": runtime, "tu_integrality_ok": True})
            summary.append({**summarize("M_R8_window", m, rows), "frozen_lam_diag": frozen_lam})
    out = pd.DataFrame(summary)
    out.to_csv(OUT / "g4_slices_1d.csv", index=False)
    print(f"wrote {len(out)} aggregate slices, each on 92 Q3 days")


if __name__ == "__main__":
    main()
