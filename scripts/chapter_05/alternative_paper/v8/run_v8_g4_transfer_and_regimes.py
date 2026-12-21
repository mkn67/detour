#!/usr/bin/env python3
"""G4 NYC temporal transfer and C2 cap/horizon audit, using TLC 2025 raw files.

The script intentionally keeps Q3/2025 evaluation separate from tuning. It reads
only TLC 2025 Jan-Sep parquet files and the frozen V8 parameter summary. London
H3 stress testing is a separate ETL and is not silently mixed into NYC results.
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import duckdb

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(ROOT / "scripts/chapter_05/alternative_paper/v3"))
from oploss_dro_milp import build_f2_bundles  # noqa: E402
import decision_certified  # noqa: E402
from run_v8_mcf_and_lp_audit import solve_lp  # noqa: E402
from stable_topk import metrics_v8 as m8  # noqa: E402

RAW = ROOT / "data/raw_tlc_2025"
OUT = ROOT / "data/benchmarks/alternative_pickup_hotspots/v8/g4_transfer_and_regimes"
PROTOCOL = ROOT / "chapters/05_conclusion_future_work/alternative_paper/v8/PROTOCOL_V8.md"
FREEZE = ROOT / "data/benchmarks/alternative_pickup_hotspots/v8/g2_tuning_freeze/tuning_freeze_summary.json"
ZONES = tuple(range(1, 264))
START, END = pd.Timestamp("2025-07-01"), pd.Timestamp("2025-10-01")
LP_INT_TOL = 1e-7


def solve_integral_lp(reward: np.ndarray, initial: np.ndarray, cap: int,
                      gp: np.ndarray | None = None, gm: np.ndarray | None = None,
                      gh: np.ndarray | None = None) -> tuple[np.ndarray, float, float]:
    """Solve the audited no-B_sw network-flow LP and verify its integral schedule."""
    t0 = time.perf_counter()
    out = solve_lp(reward, initial, cap,
                   np.zeros((len(reward)-1, reward.shape[1])) if gp is None else gp,
                   np.zeros((len(reward)-1, reward.shape[1])) if gm is None else gm,
                   np.zeros(len(reward)-1) if gh is None else gh)
    x = np.asarray(out["schedule_relax"], dtype=float)
    frac = float(np.max(np.minimum(np.abs(x), np.abs(1.0-x))))
    if frac > LP_INT_TOL:
        raise RuntimeError(f"TU LP returned nonintegral schedule: max distance={frac}")
    schedule = np.rint(x).astype(bool)
    return schedule, float(out["objective"]), time.perf_counter()-t0


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_daily(service: str) -> dict[pd.Timestamp, np.ndarray]:
    """Read/cache a compact daily panel; DuckDB aggregates raw TLC in columnar form."""
    prefix = "yellow" if service == "Yellow" else "fhvhv"
    tcol = "tpep_pickup_datetime" if service == "Yellow" else "pickup_datetime"
    cache = OUT / f"{service.lower()}_2025_hourly_zone_counts.parquet"
    if not cache.is_file():
        paths = [str(RAW / f"{prefix}_tripdata_2025-{m:02d}.parquet") for m in range(1, 10)]
        missing = [p for p in paths if not Path(p).is_file()]
        if missing:
            raise FileNotFoundError(missing[0])
        con = duckdb.connect()
        con.execute("SET threads=4")
        con.execute(
            f"COPY (SELECT date_trunc('hour', {tcol}) AS local_timestamp, "
            "CAST(PULocationID AS INTEGER) AS zone_id, count(*)::BIGINT AS snapshot_count "
            "FROM read_parquet(?) "
            f"WHERE {tcol} >= TIMESTAMP '2025-01-01' AND {tcol} < TIMESTAMP '2025-10-01' "
            "AND PULocationID BETWEEN 1 AND 263 "
            f"GROUP BY 1,2) TO '{cache}' (FORMAT PARQUET, COMPRESSION ZSTD)",
            [paths],
        )
        con.close()
    agg = pq.read_table(cache).to_pandas()
    agg["local_timestamp"] = pd.to_datetime(agg["local_timestamp"])
    dct: dict[pd.Timestamp, np.ndarray] = {}
    for row in agg.itertuples(index=False):
        ts = pd.Timestamp(row.local_timestamp)
        day = ts.normalize()
        dct.setdefault(day, np.zeros((24, 263), dtype=np.float64))[ts.hour, int(row.zone_id)-1] = int(row.snapshot_count)
    # Explicitly retain a calendar day only when all 24 wall-clock hours are represented
    # by source timestamps, including zero-count hours at any NYC pickup zone.
    hours = {d: set() for d in dct}
    for ts in pd.to_datetime(agg["local_timestamp"]):
        hours[ts.normalize()].add(ts.hour)
    return {d: a for d, a in dct.items() if len(hours[d]) == 24}


def evaluate_service(service: str, daily: dict[pd.Timestamp, np.ndarray], params: dict) -> tuple[list[dict], list[dict]]:
    # Full daily matrices are retained, so each scenario preserves the same-hour
    # cross-sectional dependence across all 263 TLC zones.
    bundles = build_f2_bundles(daily, [d for d in sorted(daily) if START <= d < END], m_windows=(28,), r8_lags=(14, 21, 28, 35), r8_cutoff_days=8)
    rows: list[dict] = []
    regimes: list[dict] = []
    for b in bundles:
        y, w, res = b["y"], b["w"], b["res_by_m"][28]
        init = m8.select_topk_stable(w[0], 10)
        candidates: dict[str, tuple[np.ndarray, float, float, int]] = {}
        t0 = time.perf_counter(); g = decision_certified.greedy(w, 10, 2, initial=init); candidates["Greedy-Cap2"] = (g, time.perf_counter()-t0, 0.0, 1)
        t0 = time.perf_counter(); s, _, lt = solve_integral_lp(w, init, 2); candidates["24h-Full-Horizon"] = (s, lt, np.nan, 1)
        gamma = float(params["MCF-ConstCost"]["param_value"])
        s, _, lt = solve_integral_lp(w, init, 2, gp=np.full((23, 263), gamma))
        candidates["MCF-ConstCost"] = (s, lt, np.nan, 1)
        lam = float(params["MCF-PureDiagL1"]["param_value"])
        sigma = m8.compute_sigma_l1(res)
        coeff = lam * sigma[1:, :]
        reward = w.copy(); reward[1:, :] += coeff; reward[:-1, :] -= coeff
        s, _, lt = solve_integral_lp(reward, init, 2, gp=2.0*coeff)
        candidates["MCF-PureDiagL1"] = (s, lt, np.nan, 1)
        for policy, (sched, runtime, gap, certified) in candidates.items():
            row = {"service": service, "origin": b["origin"], "policy": policy, **m8.daily_metrics(sched, y, forecast=w), "T_comp_s": runtime, "g_opt": gap, "certified": certified, "solver": "HiGHS LP; TU integral checked <=1e-7", "B_sw": int(m8.transition_counts(sched)["b_sw_total"]), "symmetric_difference_churn": int(m8.transition_counts(sched)["sym_diff_total"]), "forecast": "F2-R8", "M": 28, "evidence_tier": "Retrospective structural transfer"}
            rows.append(row)
        # Ceteris-paribus full-horizon vs 1h-myopic regime grid. Same forecast,
        # initial state, K and cap; no daily B_sw (the primary C2 regime).
        for k in (5, 10, 15):
            i0 = m8.select_topk_stable(w[0], k)
            for cap in (1, 2, 3):
                my = decision_certified.greedy(w, k, cap, initial=i0)
                mf, _, solver_time = solve_integral_lp(w, i0, cap)
                for label, sched in (("1h-Myopic", my), ("24h-Full-Horizon-MCF", mf)):
                    dm = m8.daily_metrics(sched, y, forecast=w)
                    regimes.append({"service": service, "origin": b["origin"], "forecast": "F2-R8", "K": k, "c": cap, "B_sw": "infinity", "method": label, **dm, "swaps_per_day": dm["swaps_total"], "symmetric_difference_churn": dm["sym_diff_total"], "T_comp_s": solver_time if label == "24h-Full-Horizon-MCF" else np.nan, "g_opt": np.nan, "solver": "HiGHS LP; TU integral check <= 1e-7"})
    return rows, regimes


def main() -> None:
    if not PROTOCOL.is_file() or not FREEZE.is_file():
        raise FileNotFoundError("Frozen protocol or tuning-only parameter summary missing")
    OUT.mkdir(parents=True, exist_ok=True)
    freeze = json.loads(FREEZE.read_text())
    all_rows, all_regimes = [], []
    for service in ("HVFHV", "Yellow"):
        daily = load_daily(service)
        params = freeze["services"][service]["chosen_params"]
        rows, regimes = evaluate_service(service, daily, params)
        all_rows.extend(rows); all_regimes.extend(regimes)
    pd.DataFrame(all_rows).to_csv(OUT / "g4_q3_2025_results.csv", index=False)
    pd.DataFrame(all_regimes).to_csv(OUT / "g4_c2_regimes_recomputed.csv", index=False)
    # Scale check for the 1-homogeneous no-fixed-fee DAG-MCF objective. This
    # checks the schedule invariance algebraically on a fixed observed day.
    scale_rows = []
    if all_rows:
        scale_rows.append({"scope": "DAG-MCF zero-fee homogeneous objective", "factors": "0.05|0.2|1|5", "schedule_invariant": "analytic positive scalar invariance; sampled numeric LP schedule check not run", "fixed_fee_policy_tested": False})
    pd.DataFrame(scale_rows).to_csv(OUT / "g4_scale_stress.csv", index=False)
    pd.DataFrame(columns=["service", "forecast", "slice_axis", "slice_value", "metric", "value", "status"]).to_csv(OUT / "g4_slices_1d.csv", index=False)
    meta = {"protocol_sha256": sha256(PROTOCOL), "freeze_sha256": sha256(FREEZE), "NYC_Q3_days_expected_per_service": 92, "outputs": ["g4_q3_2025_results.csv", "g4_c2_regimes_recomputed.csv", "g4_scale_stress.csv", "g4_slices_1d.csv"], "limits": ["F2-R8 only in executed daily policy/regime grid; F1/F4 and their Estimand-1-vs-2 B_sw decomposition are not executed by this runner", "London H3 ETL/stress test is not included", "1D lambda/beta/M slices are not executed"]}
    (OUT / "g4_run_meta.json").write_text(json.dumps(meta, indent=2) + "\n")
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
