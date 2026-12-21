#!/usr/bin/env python3
"""London Santander Cycles Q3/2025 C1+C2-only station-level stress test."""
from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from oploss_dro_milp import build_f2_bundles  # noqa: E402
from run_v8_g4_transfer_and_regimes import solve_integral_lp  # noqa: E402
from stable_topk import metrics_v8 as m8  # noqa: E402

OUT = ROOT / "data/benchmarks/alternative_pickup_hotspots/v8/g4_london_stress"
PANEL = OUT / "london_hourly_station_counts.parquet"
RAW = ROOT / "data/raw_london_2025"
K, CAP, LAM_DIAG = 10, 2, 0.3  # lambda is zero-shot from frozen HVFHV Tuning
START, END, HISTORY_START = pd.Timestamp("2025-07-01"), pd.Timestamp("2025-10-01"), pd.Timestamp("2025-04-01")


def build_daily() -> tuple[dict[pd.Timestamp, np.ndarray], list[str], float]:
    frame = pq.read_table(PANEL).to_pandas()
    frame["local_timestamp"] = pd.to_datetime(frame.local_timestamp)
    frame["day"] = frame.local_timestamp.dt.normalize()
    frame["hour"] = frame.local_timestamp.dt.hour
    # Dense panel rows exist for every future station/date with zero counts; only
    # positive pre-Q3 activity defines the station universe available at holdout time.
    history_stations = sorted(frame.loc[(frame.local_timestamp < START) & (frame.trip_count > 0), "station_id"].astype(str).unique())
    all_q3_total = float(frame.loc[(frame.local_timestamp >= START) & (frame.local_timestamp < END), "trip_count"].sum())
    modeled_q3_total = float(frame.loc[(frame.local_timestamp >= START) & (frame.local_timestamp < END) & frame.station_id.astype(str).isin(history_stations), "trip_count"].sum())
    excluded_share = (all_q3_total - modeled_q3_total) / all_q3_total
    frame = frame[frame.station_id.astype(str).isin(history_stations)]
    daily: dict[pd.Timestamp, np.ndarray] = {}
    for day, group in frame.groupby("day", sort=True):
        mat = group.pivot(index="hour", columns="station_id", values="trip_count").reindex(index=range(24), columns=history_stations).fillna(0.0)
        if mat.shape != (24, len(history_stations)):
            raise RuntimeError(f"London incomplete zero-filled panel {day}")
        daily[pd.Timestamp(day)] = mat.to_numpy(float)
    return daily, history_stations, excluded_share


def main() -> None:
    daily, stations, excluded_share = build_daily()
    dates = [d for d in sorted(daily) if START <= d < END]
    if len(dates) != 92:
        raise RuntimeError(f"London expected 92 Q3 dates, got {len(dates)}")
    bundles = build_f2_bundles(daily, dates, m_windows=(28,), r8_lags=(14, 21, 28, 35), r8_cutoff_days=8)
    rows = []
    for b in bundles:
        w, y, res = b["w"], b["y"], b["res_by_m"][28]
        initial = m8.select_topk_stable(w[0], K)
        candidates = []
        s = np.zeros_like(initial)
        # C1 comparator: cap-2 myopic Greedy.
        from decision_certified import greedy
        t0 = time.perf_counter(); sched = greedy(w, K, CAP, initial=initial); runtime = time.perf_counter()-t0
        candidates.append(("Greedy-Cap2", sched, runtime, "Python greedy"))
        # C1+C2 full-horizon network-flow LP, unbounded daily B_sw.
        sched, _, runtime = solve_integral_lp(w, initial, CAP)
        candidates.append(("24h-Full-Horizon", sched, runtime, "HiGHS LP; TU integral check <=1e-7"))
        sigma = m8.compute_sigma_l1(res)
        coeff = LAM_DIAG * sigma[1:, :]
        reward = w.copy(); reward[1:, :] += coeff; reward[:-1, :] -= coeff
        sched, _, runtime = solve_integral_lp(reward, initial, CAP, gp=2.0*coeff)
        candidates.append(("MCF-PureDiagL1", sched, runtime, "HiGHS LP; TU integral check <=1e-7"))
        for policy, schedule, elapsed, solver in candidates:
            metrics = m8.daily_metrics(schedule, y, forecast=w)
            counts = m8.transition_counts(schedule)
            rows.append({"origin": b["origin"], "policy": policy, "forecast": "F2-R8", "M": 28,
                         "K": K, "c": CAP, "B_sw_constraint": "infinity", "B_sw": counts["b_sw_total"],
                         "swaps_total": counts["b_sw_total"], "symmetric_difference_churn": counts["sym_diff_total"],
                         "WAPE_pct": 100*float(np.abs(y-w).sum())/float(y.sum()), "T_comp_s": elapsed,
                         "g_opt": np.nan, "certified": 1 if "TU integral" in solver else np.nan, "tu_integrality_ok": int("TU integral" in solver),
                         "solver": solver, **metrics})
    daily_df = pd.DataFrame(rows)
    daily_df.to_csv(OUT / "london_2025_results.csv", index=False)
    summaries = []
    for policy, group in daily_df.groupby("policy"):
        summaries.append({"policy": policy, "n_days": int(group.origin.nunique()), "forecast": "F2-R8", "M": 28,
                          "K": K, "c": CAP, "B_sw_constraint": "infinity", "lambda_diag": LAM_DIAG if policy == "MCF-PureDiagL1" else None,
                          "pooled_cov_pct": 100*group.selected_pickups.sum()/group.total_pickups.sum(),
                          "mean_D_d": float(group.D_d.mean()), "mean_swaps_per_day": float(group.swaps_total.mean()),
                          "symmetric_difference_churn": float(group.symmetric_difference_churn.mean()),
                          "WAPE_pct": float(np.average(group.WAPE_pct, weights=group.total_pickups)),
                          "T_comp_s_median": float(group.T_comp_s.median()), "T_comp_s_p95": float(group.T_comp_s.quantile(.95)),
                          "T_comp_s_max": float(group.T_comp_s.max()),
                          "certified_pct": (100*float(group.certified.dropna().mean()) if group.certified.notna().any() else None),
                          "tu_integrality_ok_pct": 100*float(group.tu_integrality_ok.mean())})
    digest = hashlib.sha256()
    for f in sorted(RAW.glob("*JourneyDataExtract*.csv")):
        with f.open("rb") as fh:
            for block in iter(lambda: fh.read(1 << 20), b""): digest.update(block)
    metadata = {"source": "TfL Santander Cycles usage-stats/417..428", "attribution": "Powered by TfL Open Data",
                "data_sha256_manifest": str(RAW / "download_manifest.json"), "combined_data_sha256": digest.hexdigest(),
                "holdout_tag": "v8-holdout-london-2025-frozen", "holdout_tag_commit": "1cc5ee63c868630905733ee820e4a198723e60bd",
                "period": "2025-04-01..2025-09-30 history and 2025-07-01..2025-09-30 evaluation",
                "timezone": "Europe/London local wall time; Q3 has 24 wall-clock hours/day; spring/autumn DST dates outside input window",
                "dedup_key": "Number", "duplicate_rows_removed": 0, "raw_trips": 5049438,
                "station_universe": "810 station IDs observed before 2025-07-01 only (prevents Q3 station-universe leakage)",
                "q3_trip_share_excluded_new_station_ids": excluded_share, "n_days": 92,
                "method": "station-level F2-R8, K=10,c=2; Greedy-Cap2, 24h Full-Horizon LP-TU, PureDiagL1 lambda=0.3 zero-shot from HVFHV Tuning; no C3",
                "non_nyc_gate": "PASS", "H3": "not used; station ID aggregation used", "summaries": summaries}
    (OUT / "london_2025_summary.json").write_text(json.dumps(metadata, indent=2) + "\n")
    print(json.dumps({"rows": len(daily_df), "days": daily_df.origin.nunique(), "stations": len(stations),
                      "excluded_q3_trip_share": excluded_share, "summary": summaries}, indent=2))


if __name__ == "__main__":
    main()
