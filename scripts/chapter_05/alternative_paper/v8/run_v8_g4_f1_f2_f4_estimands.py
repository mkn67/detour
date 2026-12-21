#!/usr/bin/env python3
"""Q3/2025 F1/F2/F4 shared-vs-policy-specific B_sw audit (same initial state)."""
from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts/chapter_05/alternative_paper/v3"))
sys.path.insert(0, str(ROOT / "scripts/chapter_05/alternative_paper/v4"))
from decision_certified import greedy, optimize  # noqa: E402
from r8_forecast_grid import f1_r8_forecast, f2_r8_forecast, f4_r8_forecast  # noqa: E402
from run_v8_mcf_and_lp_audit import solve_lp  # noqa: E402
from stable_topk import metrics_v8 as m8  # noqa: E402

OUT = ROOT / "data/benchmarks/alternative_pickup_hotspots/v8/g4_transfer_and_regimes"
PANEL_DIR = OUT
FREEZE = ROOT / "data/benchmarks/alternative_pickup_hotspots/v8/g2_tuning_freeze/tuning_freeze_summary.json"
K, CAP, LP_INT_TOL, TIME_LIMIT = 10, 2, 1e-7, 60.0
ZONE_IDS = tuple(range(1, 264))


def daily_panel(service: str) -> dict[pd.Timestamp, np.ndarray]:
    path = PANEL_DIR / f"{service.lower()}_2025_hourly_zone_counts.parquet"
    frame = pd.read_parquet(path)
    frame["local_timestamp"] = pd.to_datetime(frame["local_timestamp"])
    frame["day"] = frame.local_timestamp.dt.normalize()
    frame["hour"] = frame.local_timestamp.dt.hour
    result = {}
    for day, group in frame.groupby("day", sort=True):
        observed = group.pivot(index="hour", columns="zone_id", values="snapshot_count")
        if len(observed.index) != 24:
            # R8 matrices require 24 local hours; omit DST spring-forward (23h) day.
            continue
        mat = observed.reindex(index=range(24), columns=ZONE_IDS)
        # Sparse station-zone rows mean zero pickups, not missing timestamps.
        result[pd.Timestamp(day)] = mat.fillna(0.0).to_numpy(float)
    return result


def solve_budgeted(w: np.ndarray, initial: np.ndarray, budget: int) -> dict:
    """Use an integral LP optimum as a primal=LP-bound certificate; otherwise certified MILP."""
    z = w.shape[1]
    zero_g = np.zeros((w.shape[0] - 1, z))
    zero_h = np.zeros(w.shape[0] - 1)
    t0 = time.perf_counter()
    lp = solve_lp(w, initial, CAP, zero_g, zero_g, zero_h, b_sw=budget)
    x = np.asarray(lp["schedule_relax"], float)
    frac = float(np.max(np.minimum(np.abs(x), np.abs(1.0-x))))
    elapsed = time.perf_counter() - t0
    if frac <= LP_INT_TOL:
        schedule = np.rint(x).astype(bool)
        return {"schedule": schedule, "T_comp_s": elapsed, "g_opt": np.nan,
                "certified": 1, "timed_out": 0, "solver": "LP integral optimum; LP bound certificate",
                "tu_integrality_ok": 0, "lp_integrality_distance": frac}

    t0 = time.perf_counter()
    res, schedule = optimize(w, K, CAP, budget, initial, time_limit=TIME_LIMIT, objective_tolerance=1e-8)
    elapsed += time.perf_counter() - t0
    sec = getattr(res, "secondary", None)
    gaps = [getattr(res, "mip_gap", np.nan), getattr(sec, "mip_gap", np.nan)] if sec is not None else [getattr(res, "mip_gap", np.nan)]
    finite_gaps = [float(x) for x in gaps if x is not None and np.isfinite(x)]
    gap = max(finite_gaps) if finite_gaps else np.nan
    certified = int(schedule is not None and res.status == 0 and sec is not None and sec.status == 0 and gap <= 1e-8)
    return {"schedule": schedule if certified else None, "T_comp_s": elapsed, "g_opt": gap,
            "certified": certified, "timed_out": int(not certified), "solver": "HiGHS MILP after fractional LP bound",
            "tu_integrality_ok": 0, "lp_integrality_distance": frac}


def main() -> None:
    freeze = json.loads(FREEZE.read_text())
    all_rows = []
    for service in ("HVFHV", "Yellow"):
        daily = daily_panel(service)
        dates = [d for d in sorted(daily) if pd.Timestamp("2025-07-01") <= d < pd.Timestamp("2025-10-01")]
        if len(dates) != 92:
            raise RuntimeError(f"Expected 92 Q3 days for {service}, found {len(dates)}")
        for d in dates:
            actual = daily[d]
            forecasts = {}
            for name, fn in (("F1", f1_r8_forecast), ("F2", f2_r8_forecast), ("F4", f4_r8_forecast)):
                w, info = fn(d, daily, ZONE_IDS)
                if w is None or info.get("status") != "OK":
                    raise RuntimeError(f"{service} {d.date()} {name} R8 forecast failed: {info}")
                max_ts = pd.Timestamp(info.get("feature_max_timestamp", info.get("target_source_max_timestamp")))
                if max_ts >= d:
                    raise RuntimeError(f"R8 leakage for {service} {d.date()} {name}: {max_ts}")
                forecasts[name] = (w, info)
            initial = m8.select_topk_stable(forecasts["F2"][0][0], K)
            init_hash = hashlib.sha256(initial.astype(np.uint8).tobytes()).hexdigest()
            ref_sched = greedy(forecasts["F2"][0], K, CAP, initial=initial)
            ref_budget = int(m8.transition_counts(ref_sched)["b_sw_total"])
            for forecaster, (w, info) in forecasts.items():
                own_sched = greedy(w, K, CAP, initial=initial)
                own_budget = int(m8.transition_counts(own_sched)["b_sw_total"])
                wape = 100.0 * float(np.abs(actual-w).sum()) / float(actual.sum())
                for estimand, budget in (("E1_shared_budget", ref_budget), ("E2_policy_specific_budget", own_budget)):
                    result = solve_budgeted(w, initial, budget)
                    row = {"service": service, "origin": d.date().isoformat(), "forecaster": forecaster,
                           "estimand": estimand, "initial_hash": init_hash, "B_sw": budget,
                           "B_sw_reference_F2": ref_budget, "B_sw_forecaster_greedy": own_budget,
                           "WAPE_pct": wape, "T_comp_s": result["T_comp_s"], "g_opt": result["g_opt"],
                           "certified": result["certified"], "timed_out": result["timed_out"],
                           "solver": result["solver"], "tu_integrality_ok": result["tu_integrality_ok"],
                           "lp_integrality_distance": result["lp_integrality_distance"]}
                    sched = result["schedule"]
                    if sched is None:
                        row.update({"swaps_total": np.nan, "symmetric_difference_churn": np.nan,
                                    "coverage_pct": np.nan, "D_d": np.nan})
                    else:
                        row.update(m8.daily_metrics(sched, actual, forecast=w))
                        counts = m8.transition_counts(sched)
                        row["swaps_total"] = counts["b_sw_total"]
                        row["symmetric_difference_churn"] = counts["sym_diff_total"]
                    all_rows.append(row)
            # The same F2-derived initial state must be used for every forecaster and both estimands.
            day_rows = [r for r in all_rows if r["service"] == service and r["origin"] == d.date().isoformat()]
            assert len({r["initial_hash"] for r in day_rows}) == 1
    df = pd.DataFrame(all_rows)
    # hard paired identity assertion; this is the V8 correction to the old E1/E2 implementation
    assert df.groupby(["service", "origin", "forecaster"])["initial_hash"].nunique().eq(1).all()
    df.to_csv(OUT / "g4_f1_f2_f4_estimands.csv", index=False)
    summary = []
    for (service, forecaster), g in df.groupby(["service", "forecaster"]):
        base = g[g.estimand == "E1_shared_budget"].sort_values("origin")
        own = g[g.estimand == "E2_policy_specific_budget"].sort_values("origin")
        summary.append({"service": service, "forecaster": forecaster, "n_days": len(base),
                       "E1_pooled_cov_pct": 100*base.selected_pickups.sum()/base.total_pickups.sum(),
                       "E2_pooled_cov_pct": 100*own.selected_pickups.sum()/own.total_pickups.sum(),
                       "E1_mean_D_d": base.D_d.mean(), "E2_mean_D_d": own.D_d.mean(),
                       "E1_mean_swaps": base.swaps_total.mean(), "E2_mean_swaps": own.swaps_total.mean(),
                       "WAPE_pct": float((base.WAPE_pct * base.total_pickups).sum() / base.total_pickups.sum()),
                       "E1_certified_pct": 100*base.certified.mean(), "E2_certified_pct": 100*own.certified.mean(),
                       "E1_timeout_days": int(base.timed_out.sum()), "E2_timeout_days": int(own.timed_out.sum())})
    pd.DataFrame(summary).to_csv(OUT / "g4_f1_f2_f4_summary.csv", index=False)
    inference = []
    for (service, forecaster), g in df.groupby(["service", "forecaster"]):
        e1 = g[g.estimand == "E1_shared_budget"].set_index("origin").sort_index()
        e2 = g[g.estimand == "E2_policy_specific_budget"].set_index("origin").sort_index()
        if e1.certified.eq(1).all() and e2.certified.eq(1).all():
            for window, slc in (("1..91", slice(0, 91)), ("1..92", slice(0, 92)), ("2..92", slice(1, 92))):
                a, b = e2.iloc[slc], e1.iloc[slc]
                for metric in ("D_d", "coverage_pct", "swaps_total"):
                    diffs = (a[metric] - b[metric]).to_numpy(float)
                    for block in ((7,) if window != "1..91" else (5, 7, 10, 14)):
                        s = m8.mbb_paired_stats(diffs, block_length=block, n_boot=10000, seed=20261221)
                        inference.append({"service": service, "forecaster": forecaster, "contrast": "E2-E1", "period": window,
                                         "metric": metric, "MBB_b": block, "mean": s["mean"], "ci95_lo": s["ci95_lo"],
                                         "ci95_hi": s["ci95_hi"], "p_lt0": s["p_lt0"], "p_gt0": s["p_gt0"], "p_two_sided": s["p_two_sided"]})
                if window == "1..91":
                    for metric in ("D_d", "coverage_pct", "swaps_total"):
                        s = m8.weekly_sign_flip_p((e2.iloc[:91][metric] - e1.iloc[:91][metric]).to_numpy(float), n_full_weeks=13)
                        inference.append({"service": service, "forecaster": forecaster, "contrast": "E2-E1", "period": window,
                                         "metric": metric, "method": "13-week sign-flip", **s})
        else:
            inference.append({"service": service, "forecaster": forecaster, "contrast": "E2-E1", "period": "N/A",
                              "status": "inference withheld: uncertified or missing daily solver rows"})
    pd.DataFrame(inference).to_csv(OUT / "g4_f1_f2_f4_inference.csv", index=False)
    print(f"wrote {len(df)} daily estimand rows; shared initial hashes asserted")


if __name__ == "__main__":
    main()
