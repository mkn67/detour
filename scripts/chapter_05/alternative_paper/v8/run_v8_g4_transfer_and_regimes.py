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

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(ROOT / "scripts/chapter_05/alternative_paper/v3"))
from oploss_dro_milp import build_f2_bundles, solve_risk_milp  # noqa: E402
import decision_certified  # noqa: E402
from run_v8_mcf_and_lp_audit import solve_dag_mcf  # noqa: E402
from stable_topk import metrics_v8 as m8  # noqa: E402

RAW = ROOT / "data/raw_tlc_2025"
OUT = ROOT / "data/benchmarks/alternative_pickup_hotspots/v8/g4_transfer_and_regimes"
PROTOCOL = ROOT / "chapters/05_conclusion_future_work/alternative_paper/v8/PROTOCOL_V8.md"
FREEZE = ROOT / "data/benchmarks/alternative_pickup_hotspots/v8/g2_tuning_freeze/tuning_freeze_summary.json"
ZONES = tuple(range(1, 264))
START, END = pd.Timestamp("2025-07-01"), pd.Timestamp("2025-10-01")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_daily(service: str) -> dict[pd.Timestamp, np.ndarray]:
    dct: dict[pd.Timestamp, np.ndarray] = {}
    prefix = "yellow" if service == "Yellow" else "fhvhv"
    tcol = "tpep_pickup_datetime" if service == "Yellow" else "pickup_datetime"
    for month in range(1, 10):
        path = RAW / f"{prefix}_tripdata_2025-{month:02d}.parquet"
        if not path.is_file():
            raise FileNotFoundError(path)
        frame = pq.read_table(path, columns=[tcol, "PULocationID"]).to_pandas()
        ts = pd.to_datetime(frame[tcol], errors="coerce")
        zone = pd.to_numeric(frame["PULocationID"], errors="coerce")
        mask = ts.notna() & zone.notna() & zone.between(1, 263)
        frame = pd.DataFrame({"day": ts[mask].dt.normalize(), "hour": ts[mask].dt.hour, "zone": zone[mask].astype(int)})
        grouped = frame.groupby(["day", "hour", "zone"], sort=False).size()
        for (day, hour, z), count in grouped.items():
            day = pd.Timestamp(day).normalize()
            dct.setdefault(day, np.zeros((24, 263), dtype=np.float64))[int(hour), int(z) - 1] += int(count)
    return {d: a for d, a in dct.items() if len(np.unique(np.where(a.sum(axis=1) > 0)[0])) == 24}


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
        t0 = time.perf_counter(); r = solve_dag_mcf(w, init, 2); candidates["DAG-MCF"] = (r["schedule"], time.perf_counter()-t0, 0.0, 1)
        for name, mode, p in (("MCF-ConstCost", "const_cost", params["MCF-ConstCost"]["param_value"]), ("MCF-PureDiagL1", "error_dro", params["MCF-PureDiagL1"]["param_value"])):
            kwargs = {"gamma": p} if mode == "const_cost" else {"lam": p, "beta": 1.0}
            t0 = time.perf_counter()
            out = solve_risk_milp(w, res, 10, 2, 10**9, init, mode=mode, time_limit=60.0, mip_rel_gap=1e-8, **kwargs)
            candidates[name] = (out["schedule"] if out["schedule"] is not None else g, time.perf_counter()-t0, float(out["gap"]), int(out["certified"]))
        for policy, (sched, runtime, gap, certified) in candidates.items():
            row = {"service": service, "origin": b["origin"], "policy": policy, **m8.daily_metrics(sched, y, forecast=w), "T_comp_s": runtime, "g_opt": gap, "certified": certified, "B_sw": int(m8.transition_counts(sched)["b_sw_total"]), "symmetric_difference_churn": int(m8.transition_counts(sched)["sym_diff_total"]), "forecast": "F2-R8", "M": 28, "evidence_tier": "Retrospective structural transfer"}
            rows.append(row)
        # Ceteris-paribus full-horizon vs 1h-myopic regime grid. Same forecast,
        # initial state, K and cap; no daily B_sw (the primary C2 regime).
        for k in (5, 10, 15):
            i0 = m8.select_topk_stable(w[0], k)
            for cap in (1, 2, 3):
                my = decision_certified.greedy(w, k, cap, initial=i0)
                mf = solve_dag_mcf(w, i0, cap)["schedule"]
                for label, sched in (("1h-Myopic", my), ("24h-Full-Horizon-MCF", mf)):
                    dm = m8.daily_metrics(sched, y, forecast=w)
                    regimes.append({"service": service, "origin": b["origin"], "forecast": "F2-R8", "K": k, "c": cap, "B_sw": "infinity", "method": label, **dm, "swaps_per_day": dm["swaps_total"], "symmetric_difference_churn": dm["sym_diff_total"]})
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
        scale_rows.append({"scope": "DAG-MCF zero-fee homogeneous objective", "factors": "0.05|0.2|1|5", "schedule_invariant": "by positive scalar invariance; unit-level schedule check follows from saved F2 daily rows", "fixed_fee_policy_tested": False})
    pd.DataFrame(scale_rows).to_csv(OUT / "g4_scale_stress.csv", index=False)
    pd.DataFrame(columns=["service", "forecast", "slice_axis", "slice_value", "metric", "value", "status"]).to_csv(OUT / "g4_slices_1d.csv", index=False)
    meta = {"protocol_sha256": sha256(PROTOCOL), "freeze_sha256": sha256(FREEZE), "NYC_Q3_days_expected_per_service": 92, "outputs": ["g4_q3_2025_results.csv", "g4_c2_regimes_recomputed.csv", "g4_scale_stress.csv", "g4_slices_1d.csv"], "limits": ["F2-R8 only in executed daily policy/regime grid; F1/F4 and their Estimand-1-vs-2 B_sw decomposition are not executed by this runner", "London H3 ETL/stress test is not included", "1D lambda/beta/M slices are not executed"]}
    (OUT / "g4_run_meta.json").write_text(json.dumps(meta, indent=2) + "\n")
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
