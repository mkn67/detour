#!/usr/bin/env python3
"""WP-A2: Policy-Specific End-to-End Budget (Estimand 2) vs Fixed-Budget (Estimand 1).

Strictly reads locked thresholds and statistical family definitions from
chapters/05_conclusion_future_work/alternative_paper/v5/protocol_wp_a2_a3_frozen.json
frozen under git tag `v5-wp-a2-a3-protocol-frozen` before execution.
"""
from __future__ import annotations

import concurrent.futures
import hashlib
import itertools
import json
import math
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

REPO_ROOT = Path(__file__).resolve().parents[4]
V3_SCRIPTS = REPO_ROOT / "scripts/chapter_05/alternative_paper/v3"
sys.path.insert(0, str(V3_SCRIPTS))

import decision_certified
import stage_d_runner as stage_d

PROTOCOL_JSON = (
    REPO_ROOT
    / "chapters/05_conclusion_future_work/alternative_paper/v5/protocol_wp_a2_a3_frozen.json"
)
EXPECTED_PROTOCOL_SHA256 = (
    "4d8c8078a86d85b311d83717f8cd40499381ad2d1cdae5bae4ec9928fb0aab9e"
)
FORECAST_CACHE_ROOT = (
    REPO_ROOT
    / "data/benchmarks/alternative_pickup_hotspots/v4/robustness_20261207_03/forecast_cache"
)
PANEL_PATH = (
    REPO_ROOT
    / "data/benchmarks/alternative_pickup_hotspots/v3/stage_d_panel_20261130_01/panel.parquet"
)
OUTPUT_ROOT = (
    REPO_ROOT
    / "data/benchmarks/alternative_pickup_hotspots/v5/wp_a2_estimand2_20261210"
)

MODEL_KEY_MAP = {
    "F1-R8-lag14": "f1_r8_lag14",
    "F2-R8": "f2_r8",
    "F4-R8": "f4_r8",
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def load_frozen_protocol(verify_hash: bool = True) -> dict[str, Any]:
    actual_sha = sha256_file(PROTOCOL_JSON)
    if verify_hash and actual_sha != EXPECTED_PROTOCOL_SHA256:
        raise RuntimeError(
            f"Frozen protocol hash mismatch: expected {EXPECTED_PROTOCOL_SHA256}, got {actual_sha}"
        )
    spec = json.loads(PROTOCOL_JSON.read_text())
    spec["_protocol_sha256"] = actual_sha
    return spec


def make_contiguous_blocks(n_days: int, d2_mode: bool = False) -> list[tuple[int, int]]:
    """Return list of [start, end) index slices per frozen remainder-day rule."""
    if d2_mode:
        if n_days != 92:
            raise ValueError(f"D2 block rule expects 92 days, got {n_days}")
        blocks = [(i * 7, (i + 1) * 7) for i in range(12)]
        blocks.append((84, 92))
        return blocks
    if n_days < 7:
        return [(0, n_days)]
    full = n_days // 7
    rem = n_days % 7
    blocks = [(i * 7, (i + 1) * 7) for i in range(full)]
    if 1 <= rem <= 3:
        s, _ = blocks[-1]
        blocks[-1] = (s, n_days)
    elif rem >= 4:
        blocks.append((full * 7, n_days))
    return blocks


def exact_sign_flip_p(effect: np.ndarray, weights: np.ndarray) -> float:
    effect = np.asarray(effect, dtype=np.float64)
    weights = np.asarray(weights, dtype=np.float64)
    if effect.shape != weights.shape or effect.ndim != 1 or len(effect) == 0:
        raise ValueError("invalid block arrays for sign-flip test")
    if len(effect) > 20:
        raise ValueError("exact sign-flip exceeds 2^20 enumerations")
    signs = np.asarray(
        list(itertools.product((-1.0, 1.0), repeat=len(effect))), dtype=np.float64
    )
    weighted = effect * weights
    total_w = float(weights.sum())
    observed = abs(float(weighted.sum()) / total_w)
    simulated = np.abs(signs @ weighted) / total_w
    return float(np.count_nonzero(simulated >= observed - 1e-14) / len(simulated))


def holm_adjust(p_values: list[float]) -> list[float]:
    n = len(p_values)
    order = np.argsort(p_values)
    adjusted = np.empty(n, dtype=np.float64)
    running = 0.0
    for rank, idx in enumerate(order):
        cand = min(1.0, (n - rank) * float(p_values[idx]))
        running = max(running, cand)
        adjusted[idx] = running
    return adjusted.tolist()


def mbb_ci(
    values: np.ndarray,
    weights: np.ndarray | None = None,
    *,
    block_len: int = 7,
    replicates: int = 10_000,
    seed: int = 20261210,
) -> tuple[float, float]:
    vals = np.asarray(values, dtype=np.float64)
    n = len(vals)
    rng = np.random.default_rng(seed)
    segments = math.ceil(n / block_len)
    starts = rng.integers(0, n, size=(replicates, segments))
    offsets = np.arange(block_len)
    idx = ((starts[:, :, None] + offsets[None, None, :]) % n).reshape(replicates, -1)[:, :n]
    sampled = vals[idx]
    if weights is None:
        means = sampled.mean(axis=1)
    else:
        w = np.asarray(weights, dtype=np.float64)[idx]
        means = (sampled * w).sum(axis=1) / w.sum(axis=1)
    lo, hi = np.quantile(means, [0.025, 0.975])
    return float(lo), float(hi)


def compute_pooled_rho(
    delta_pp: float, oracle_gap_pp: float, min_gap_pp: float = 0.01
) -> float | None:
    if not np.isfinite(oracle_gap_pp) or oracle_gap_pp < min_gap_pp:
        return None
    return float(delta_pp / oracle_gap_pp)


def negative_gain_hours(schedule: np.ndarray, actuals: np.ndarray) -> tuple[int, int]:
    """Count transition hours (out of T-1) where added zones < removed zones in actual pickups."""
    sched = np.asarray(schedule, dtype=bool)
    added = np.logical_and(sched[1:], ~sched[:-1])
    removed = np.logical_and(~sched[1:], sched[:-1])
    add_y = (actuals[1:] * added).sum(axis=1)
    rem_y = (actuals[1:] * removed).sum(axis=1)
    swapped = added.any(axis=1)
    neg = int(np.logical_and(swapped, add_y < rem_y).sum())
    return neg, int(sched.shape[0] - 1)


def is_certified(res, schedule: np.ndarray | None, tol: float = 1e-8) -> bool:
    sec = getattr(res, "secondary", None)
    if res.status != 0 or schedule is None or sec is None or sec.status != 0:
        return False
    for r in (res, sec):
        gap = getattr(r, "mip_gap", None)
        bound = getattr(r, "mip_dual_bound", None)
        val = getattr(r, "fun", None)
        if gap is None or bound is None or val is None:
            return False
        if not np.isfinite([gap, bound, val]).all():
            return False
        if gap > tol or abs(float(val) - float(bound)) > tol:
            return False
    return True


def _load_actuals_panel(panel_path: Path, dates: list[str]) -> dict[str, np.ndarray]:
    zone_ids = stage_d.EXPECTED_ZONES
    start = pd.Timestamp(min(dates))
    end = pd.Timestamp(max(dates)) + pd.Timedelta(days=1)
    table = pq.read_table(
        panel_path,
        columns=["local_timestamp", "zone_id", "snapshot_count"],
        filters=[
            ("local_timestamp", ">=", start.to_pydatetime()),
            ("local_timestamp", "<", end.to_pydatetime()),
        ],
    )
    df = table.to_pandas()
    df["local_timestamp"] = pd.to_datetime(df["local_timestamp"])
    df["day"] = df["local_timestamp"].dt.strftime("%Y-%m-%d")
    df["hour"] = df["local_timestamp"].dt.hour
    out: dict[str, np.ndarray] = {}
    for d in dates:
        sub = df[df["day"] == d]
        mat = (
            sub.pivot(index="hour", columns="zone_id", values="snapshot_count")
            .reindex(index=range(24), columns=zone_ids)
        )
        if mat.shape != (24, len(zone_ids)) or mat.isna().any().any():
            raise ValueError(f"Incomplete actuals matrix for {d}")
        out[d] = mat.to_numpy(dtype=float)
    return out


def _load_cached_forecasts(period: str) -> tuple[list[str], dict[str, dict[str, np.ndarray]]]:
    pdir = FORECAST_CACHE_ROOT / period
    commitment = json.loads((pdir / "forecast_commitment.json").read_text())
    dates: list[str] = []
    forecasts: dict[str, dict[str, np.ndarray]] = {}
    for row in commitment["origins"]:
        d = row["origin"]
        fpath = pdir / row["forecast_file"]
        if sha256_file(fpath) != row["forecast_file_sha256"]:
            raise RuntimeError(f"Forecast cache SHA-256 mismatch: {fpath}")
        with np.load(fpath) as npz:
            forecasts[d] = {k: np.asarray(npz[k], dtype=float) for k in npz.files}
        dates.append(d)
    return sorted(dates), forecasts


def _solve_one_day(task: tuple) -> list[dict[str, Any]]:
    period, date_str, actuals, day_forecasts, k, caps = task
    f2_w = day_forecasts[MODEL_KEY_MAP["F2-R8"]]
    f2_init = np.zeros(f2_w.shape[1], dtype=bool)
    f2_init[np.argsort(-f2_w[0], kind="stable")[:k]] = True
    total_pickups = float(actuals.sum())
    rows: list[dict[str, Any]] = []

    for cap in caps:
        # Reference F2 Greedy budget for Estimand 1
        f2_greedy_sched = decision_certified.greedy(f2_w, k, cap, initial=f2_init)
        f2_budget = decision_certified.churn(f2_greedy_sched)
        # Solve O2 once for Estimand 1 shared feasible set (F2 init, F2 budget)
        res_o2_e1, sched_o2_e1 = decision_certified.optimize(
            actuals, k, cap, f2_budget, f2_init, time_limit=60, objective_tolerance=1e-7
        )
        if not is_certified(res_o2_e1, sched_o2_e1):
            raise RuntimeError(f"Uncertified O2 E1 on {period} {date_str} cap={cap}")
        o2_e1_pickups = float((actuals * sched_o2_e1).sum())

        for model_name, cache_key in MODEL_KEY_MAP.items():
            w = day_forecasts[cache_key]
            # Model's own hour-00 initial set
            m_init = np.zeros(w.shape[1], dtype=bool)
            m_init[np.argsort(-w[0], kind="stable")[:k]] = True
            init_overlap = float(np.logical_and(m_init, f2_init).sum() / k)
            h0_cov_m = float((actuals[0] * m_init).sum()) / float(actuals[0].sum()) * 100.0
            h0_cov_f2 = float((actuals[0] * f2_init).sum()) / float(actuals[0].sum()) * 100.0

            # --- Estimand 1: Fixed F2 init & F2 budget ---
            g1 = decision_certified.greedy(w, k, cap, budget=f2_budget, initial=f2_init)
            res_m1, m1 = decision_certified.optimize(
                w, k, cap, f2_budget, f2_init, time_limit=60, objective_tolerance=1e-7
            )
            if not is_certified(res_m1, m1):
                raise RuntimeError(f"Uncertified MILP E1 on {period} {date_str} {model_name} cap={cap}")
            g1_p = float((actuals * g1).sum())
            m1_p = float((actuals * m1).sum())
            g1_neg, n_trans = negative_gain_hours(g1, actuals)
            m1_neg, _ = negative_gain_hours(m1, actuals)
            m1_adds = np.logical_and(m1[1:], ~m1[:-1]).sum(axis=1)
            rows.append(
                {
                    "period": period,
                    "estimand": "E1_fixed_f2_budget",
                    "cap": cap,
                    "model": model_name,
                    "origin": date_str,
                    "total_pickups": total_pickups,
                    "budget_b": int(f2_budget),
                    "greedy_churn": int(decision_certified.churn(g1)),
                    "milp_churn": int(decision_certified.churn(m1)),
                    "milp_budget_binding": int(decision_certified.churn(m1) == f2_budget),
                    "milp_cap_binding_hours": int((m1_adds == cap).sum()),
                    "init_overlap_with_f2": init_overlap,
                    "h0_cov_diff_vs_f2_pp": h0_cov_m - h0_cov_f2,
                    "greedy_pickups": g1_p,
                    "milp_pickups": m1_p,
                    "oracle_o2_pickups": o2_e1_pickups,
                    "greedy_cov_pp": g1_p / total_pickups * 100.0,
                    "milp_cov_pp": m1_p / total_pickups * 100.0,
                    "oracle_o2_cov_pp": o2_e1_pickups / total_pickups * 100.0,
                    "delta_milp_minus_greedy_pp": (m1_p - g1_p) / total_pickups * 100.0,
                    "greedy_neg_hours": g1_neg,
                    "milp_neg_hours": m1_neg,
                    "transition_hours": n_trans,
                    "milp_certified": 1,
                    "o2_certified": 1,
                }
            )

            # --- Estimand 2: Policy-Specific init I^(m) & budget B^(m) ---
            if model_name == "F2-R8":
                # Identical feasible set to E1 for F2-R8
                g2, m2, b2, o2_e2_pickups = g1, m1, f2_budget, o2_e1_pickups
                g2_p, m2_p, g2_neg, m2_neg = g1_p, m1_p, g1_neg, m1_neg
                m2_adds = m1_adds
            else:
                g2 = decision_certified.greedy(w, k, cap, initial=m_init)
                b2 = decision_certified.churn(g2)
                res_m2, m2 = decision_certified.optimize(
                    w, k, cap, b2, m_init, time_limit=60, objective_tolerance=1e-7
                )
                if not is_certified(res_m2, m2):
                    raise RuntimeError(f"Uncertified MILP E2 on {period} {date_str} {model_name} cap={cap}")
                res_o2_e2, sched_o2_e2 = decision_certified.optimize(
                    actuals, k, cap, b2, m_init, time_limit=60, objective_tolerance=1e-7
                )
                if not is_certified(res_o2_e2, sched_o2_e2):
                    raise RuntimeError(f"Uncertified O2 E2 on {period} {date_str} {model_name} cap={cap}")
                g2_p = float((actuals * g2).sum())
                m2_p = float((actuals * m2).sum())
                o2_e2_pickups = float((actuals * sched_o2_e2).sum())
                g2_neg, n_trans = negative_gain_hours(g2, actuals)
                m2_neg, _ = negative_gain_hours(m2, actuals)
                m2_adds = np.logical_and(m2[1:], ~m2[:-1]).sum(axis=1)

            rows.append(
                {
                    "period": period,
                    "estimand": "E2_policy_specific_budget",
                    "cap": cap,
                    "model": model_name,
                    "origin": date_str,
                    "total_pickups": total_pickups,
                    "budget_b": int(b2),
                    "greedy_churn": int(decision_certified.churn(g2)),
                    "milp_churn": int(decision_certified.churn(m2)),
                    "milp_budget_binding": int(decision_certified.churn(m2) == b2),
                    "milp_cap_binding_hours": int((m2_adds == cap).sum()),
                    "init_overlap_with_f2": init_overlap,
                    "h0_cov_diff_vs_f2_pp": h0_cov_m - h0_cov_f2,
                    "greedy_pickups": g2_p,
                    "milp_pickups": m2_p,
                    "oracle_o2_pickups": o2_e2_pickups,
                    "greedy_cov_pp": g2_p / total_pickups * 100.0,
                    "milp_cov_pp": m2_p / total_pickups * 100.0,
                    "oracle_o2_cov_pp": o2_e2_pickups / total_pickups * 100.0,
                    "delta_milp_minus_greedy_pp": (m2_p - g2_p) / total_pickups * 100.0,
                    "greedy_neg_hours": g2_neg,
                    "milp_neg_hours": m2_neg,
                    "transition_hours": n_trans,
                    "milp_certified": 1,
                    "o2_certified": 1,
                }
            )
    return rows


def summarize_and_evaluate(df: pd.DataFrame, spec: dict[str, Any]) -> dict[str, Any]:
    a2 = spec["wp_a2_estimand2"]
    min_gap_pp = float(a2["rho_min_pooled_gap_pp"])
    replicates = int(a2["bootstrap_replicates"])
    block_len = int(a2["bootstrap_block_days"])
    seed = int(a2["bootstrap_seed"])

    within_rows = []
    budget_rows = []
    did_rows = []

    for (period, estimand, cap, model), grp in df.groupby(
        ["period", "estimand", "cap", "model"], sort=True
    ):
        g = grp.sort_values("origin")
        tot = float(g["total_pickups"].sum())
        gp = float(g["greedy_pickups"].sum())
        mp = float(g["milp_pickups"].sum())
        op = float(g["oracle_o2_pickups"].sum())
        g_cov = gp / tot * 100.0
        m_cov = mp / tot * 100.0
        o_cov = op / tot * 100.0
        delta_pool = m_cov - g_cov
        gap_pool = o_cov - g_cov
        rho_pool = compute_pooled_rho(delta_pool, gap_pool, min_gap_pp=min_gap_pp)
        ci_lo, ci_hi = mbb_ci(
            g["delta_milp_minus_greedy_pp"].to_numpy(),
            g["total_pickups"].to_numpy(),
            block_len=block_len,
            replicates=replicates,
            seed=seed,
        )
        within_rows.append(
            {
                "period": period,
                "estimand": estimand,
                "cap": int(cap),
                "model": model,
                "n_days": int(len(g)),
                "greedy_pooled_cov_pp": g_cov,
                "milp_pooled_cov_pp": m_cov,
                "oracle_o2_pooled_cov_pp": o_cov,
                "delta_pooled_pp": delta_pool,
                "delta_mean_daily_pp": float(g["delta_milp_minus_greedy_pp"].mean()),
                "delta_mbb95_lo_pp": ci_lo,
                "delta_mbb95_hi_pp": ci_hi,
                "pos_days": int((g["delta_milp_minus_greedy_pp"] > 0).sum()),
                "oracle_gap_pooled_pp": gap_pool,
                "rho_oracle_closure_pooled": rho_pool,
                "greedy_neg_gain_pct": float(g["greedy_neg_hours"].sum() / g["transition_hours"].sum() * 100.0),
                "milp_neg_gain_pct": float(g["milp_neg_hours"].sum() / g["transition_hours"].sum() * 100.0),
                "all_certified": int(g["milp_certified"].all() and g["o2_certified"].all()),
            }
        )
        b_arr = g["budget_b"].to_numpy(dtype=float)
        q25, q50, q75 = np.quantile(b_arr, [0.25, 0.50, 0.75])
        budget_rows.append(
            {
                "period": period,
                "estimand": estimand,
                "cap": int(cap),
                "model": model,
                "budget_mean": float(b_arr.mean()),
                "budget_median": float(q50),
                "budget_iqr": float(q75 - q25),
                "milp_churn_mean": float(g["milp_churn"].mean()),
                "milp_budget_binding_rate": float(g["milp_budget_binding"].mean()),
                "milp_cap_binding_hour_rate": float(
                    g["milp_cap_binding_hours"].sum() / g["transition_hours"].sum()
                ),
                "init_overlap_with_f2_mean": float(g["init_overlap_with_f2"].mean()),
                "h0_cov_diff_vs_f2_mean_pp": float(g["h0_cov_diff_vs_f2_pp"].mean()),
            }
        )

    # Cross-model paired DiD contrasts
    for (period, estimand, cap), grp in df.groupby(["period", "estimand", "cap"], sort=True):
        piv_m = grp.pivot(index="origin", columns="model", values="milp_pickups").sort_index()
        piv_g = grp.pivot(index="origin", columns="model", values="greedy_pickups").sort_index()
        piv_t = grp.pivot(index="origin", columns="model", values="total_pickups").sort_index()
        piv_b = grp.pivot(index="origin", columns="model", values="budget_b").sort_index()
        n_days = len(piv_m)
        blocks = make_contiguous_blocks(n_days, d2_mode=(period == "d2"))
        contrasts = [("F1-R8-lag14", "F2-R8", "F1-F2"), ("F1-R8-lag14", "F4-R8", "F1-F4")]
        raw_ps = []
        temp_records = []
        for m_a, m_b, label in contrasts:
            tot_d = piv_t[m_a].to_numpy(dtype=float)
            da = (piv_m[m_a].to_numpy() - piv_g[m_a].to_numpy()) / tot_d * 100.0
            db = (piv_m[m_b].to_numpy() - piv_g[m_b].to_numpy()) / tot_d * 100.0
            did_d = da - db
            b_diff = piv_b[m_a].to_numpy(dtype=float) - piv_b[m_b].to_numpy(dtype=float)

            # Pooled block deltas
            blk_da, blk_db, blk_did, blk_w = [], [], [], []
            for s, e in blocks:
                w_b = float(tot_d[s:e].sum())
                pa = float((piv_m[m_a].to_numpy()[s:e] - piv_g[m_a].to_numpy()[s:e]).sum()) / w_b * 100.0
                pb = float((piv_m[m_b].to_numpy()[s:e] - piv_g[m_b].to_numpy()[s:e]).sum()) / w_b * 100.0
                blk_da.append(pa)
                blk_db.append(pb)
                blk_did.append(pa - pb)
                blk_w.append(w_b)
            blk_da_arr = np.asarray(blk_da)
            blk_db_arr = np.asarray(blk_db)
            blk_did_arr = np.asarray(blk_did)
            blk_w_arr = np.asarray(blk_w)
            p_raw = exact_sign_flip_p(blk_did_arr, blk_w_arr)
            ci_lo, ci_hi = mbb_ci(
                did_d, tot_d, block_len=block_len, replicates=replicates, seed=seed
            )
            b_ci_lo, b_ci_hi = mbb_ci(
                b_diff, None, block_len=block_len, replicates=replicates, seed=seed + 1
            )
            pooled_a = float((piv_m[m_a].to_numpy() - piv_g[m_a].to_numpy()).sum() / tot_d.sum() * 100.0)
            pooled_b = float((piv_m[m_b].to_numpy() - piv_g[m_b].to_numpy()).sum() / tot_d.sum() * 100.0)
            raw_ps.append(p_raw)
            temp_records.append(
                {
                    "period": period,
                    "estimand": estimand,
                    "cap": int(cap),
                    "contrast": label,
                    "n_blocks": len(blocks),
                    "pooled_delta_a_pp": pooled_a,
                    "pooled_delta_b_pp": pooled_b,
                    "pooled_did_pp": pooled_a - pooled_b,
                    "ratio_a_over_b": pooled_a / max(pooled_b, 1e-6),
                    "did_mbb95_lo_pp": ci_lo,
                    "did_mbb95_hi_pp": ci_hi,
                    "blocks_a_gt_b": int((blk_da_arr > blk_db_arr).sum()),
                    "blocks_a_gt_0": int((blk_da_arr > 0).sum()),
                    "p_sign_flip_raw": p_raw,
                    "budget_diff_mean": float(b_diff.mean()),
                    "budget_diff_mbb95_lo": b_ci_lo,
                    "budget_diff_mbb95_hi": b_ci_hi,
                }
            )
        p_holm = holm_adjust(raw_ps)
        for rec, ph in zip(temp_records, p_holm):
            rec["p_sign_flip_holm_m2"] = ph
            did_rows.append(rec)

    within_df = pd.DataFrame(within_rows)
    did_df = pd.DataFrame(did_rows)
    budget_df = pd.DataFrame(budget_rows)

    # Evaluate locked 4-condition Scenario A verdict on D2 Estimand 2 K=10 Cap=2
    th = a2["scenario_a_thresholds"]
    d2_e2_w = within_df[
        (within_df["period"] == "d2")
        & (within_df["estimand"] == "E2_policy_specific_budget")
        & (within_df["cap"] == 2)
    ].set_index("model")
    d2_e2_d = did_df[
        (did_df["period"] == "d2")
        & (did_df["estimand"] == "E2_policy_specific_budget")
        & (did_df["cap"] == 2)
    ].set_index("contrast")

    f1_delta = float(d2_e2_w.loc["F1-R8-lag14", "delta_pooled_pp"])
    f2_delta = float(d2_e2_w.loc["F2-R8", "delta_pooled_pp"])
    f4_delta = float(d2_e2_w.loc["F4-R8", "delta_pooled_pp"])
    cond1 = bool(
        f1_delta >= th["min_f1_pooled_delta_pp"]
        and f1_delta >= th["min_ratio_vs_f2"] * max(f2_delta, 1e-6)
        and f1_delta >= th["min_ratio_vs_f4"] * max(f4_delta, 1e-6)
    )
    cond2 = bool(
        float(d2_e2_d.loc["F1-F2", "p_sign_flip_holm_m2"]) < th["max_holm_p"]
        and float(d2_e2_d.loc["F1-F4", "p_sign_flip_holm_m2"]) < th["max_holm_p"]
        and float(d2_e2_d.loc["F1-F2", "did_mbb95_lo_pp"]) > 0.0
        and float(d2_e2_d.loc["F1-F4", "did_mbb95_lo_pp"]) > 0.0
    )
    min_blk = int(th["min_d2_blocks_out_of_13"])
    cond3 = bool(
        int(d2_e2_d.loc["F1-F2", "blocks_a_gt_b"]) >= min_blk
        and int(d2_e2_d.loc["F1-F4", "blocks_a_gt_b"]) >= min_blk
        and int(d2_e2_d.loc["F1-F2", "blocks_a_gt_0"]) >= min_blk
    )
    rho_f1 = d2_e2_w.loc["F1-R8-lag14", "rho_oracle_closure_pooled"]
    rho_f2 = d2_e2_w.loc["F2-R8", "rho_oracle_closure_pooled"]
    rho_f4 = d2_e2_w.loc["F4-R8", "rho_oracle_closure_pooled"]
    rho_f1_gt_f2 = bool(
        pd.notna(rho_f1) and pd.notna(rho_f2) and float(rho_f1) > float(rho_f2)
    )
    d2_passes_a = bool(cond1 and cond2 and cond3)

    verdict = {
        "protocol_id": spec["protocol_id"],
        "protocol_sha256": spec["_protocol_sha256"],
        "evidence_status_on_d2": "post_hoc_awaiting_dataset2_confirmatory",
        "d2_estimand2_k10_cap2": {
            "f1_pooled_delta_pp": f1_delta,
            "f2_pooled_delta_pp": f2_delta,
            "f4_pooled_delta_pp": f4_delta,
            "ratio_f1_over_f2": f1_delta / max(f2_delta, 1e-6),
            "ratio_f1_over_f4": f1_delta / max(f4_delta, 1e-6),
            "rho_f1": None if pd.isna(rho_f1) else float(rho_f1),
            "rho_f2": None if pd.isna(rho_f2) else float(rho_f2),
            "rho_f4": None if pd.isna(rho_f4) else float(rho_f4),
            "cond1_effect_size_pass": cond1,
            "cond2_did_holm_mbb_pass": cond2,
            "cond3_block_consistency_pass": cond3,
            "cond4_rho_f1_gt_f2": rho_f1_gt_f2,
            "d2_scenario_a_pass": d2_passes_a,
            "provisional_label": (
                "PASS_ON_D2_POSTHOC_PENDING_DATASET2_REPLICATION"
                if d2_passes_a
                else "SCENARIO_B_REJECT_HIGH_NOISE_REGIME"
            ),
        },
    }
    return {
        "within_df": within_df,
        "did_df": did_df,
        "budget_df": budget_df,
        "verdict": verdict,
    }


def main() -> None:
    t0 = time.perf_counter()
    spec = load_frozen_protocol(verify_hash=True)
    a2 = spec["wp_a2_estimand2"]
    k = int(a2["k"])
    caps = [int(c) for c in a2["diagnostic_caps"]]

    tasks = []
    for period in ("dev", "d2"):
        dates, forecasts = _load_cached_forecasts(period)
        actuals_map = _load_actuals_panel(PANEL_PATH, dates)
        for d in dates:
            tasks.append((period, d, actuals_map[d], forecasts[d], k, caps))

    max_workers = max(1, min(os.cpu_count() or 4, 8))
    print(f"[WP-A2] Running {len(tasks)} day-tasks across {max_workers} workers (caps={caps})...")
    all_rows: list[dict[str, Any]] = []
    with concurrent.futures.ProcessPoolExecutor(max_workers=max_workers) as pool:
        for res_rows in pool.map(_solve_one_day, tasks):
            all_rows.extend(res_rows)

    df = pd.DataFrame(all_rows).sort_values(["period", "estimand", "cap", "model", "origin"])
    summary = summarize_and_evaluate(df, spec)

    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUTPUT_ROOT / "daily_results.csv", index=False)
    summary["within_df"].to_csv(OUTPUT_ROOT / "summary_within_model.csv", index=False)
    summary["did_df"].to_csv(OUTPUT_ROOT / "did_cross_model.csv", index=False)
    summary["budget_df"].to_csv(OUTPUT_ROOT / "budget_mechanism_diagnostics.csv", index=False)
    (OUTPUT_ROOT / "wp_a2_verdict.json").write_text(
        json.dumps(summary["verdict"], indent=2, sort_keys=True) + "\n"
    )

    elapsed = time.perf_counter() - t0
    print(f"[WP-A2] Completed in {elapsed:.1f}s. Total rows: {len(df)}")
    print("\n=== WITHIN-MODEL SUMMARY (D2, K=10) ===")
    d2_w = summary["within_df"][summary["within_df"]["period"] == "d2"]
    print(
        d2_w[
            [
                "estimand",
                "cap",
                "model",
                "delta_pooled_pp",
                "oracle_gap_pooled_pp",
                "rho_oracle_closure_pooled",
                "greedy_neg_gain_pct",
                "milp_neg_gain_pct",
            ]
        ].to_string(index=False)
    )
    print("\n=== CROSS-MODEL DiD (D2, K=10) ===")
    d2_d = summary["did_df"][summary["did_df"]["period"] == "d2"]
    print(
        d2_d[
            [
                "estimand",
                "cap",
                "contrast",
                "pooled_did_pp",
                "ratio_a_over_b",
                "did_mbb95_lo_pp",
                "did_mbb95_hi_pp",
                "blocks_a_gt_b",
                "p_sign_flip_raw",
                "p_sign_flip_holm_m2",
                "budget_diff_mean",
            ]
        ].to_string(index=False)
    )
    print("\n=== BUDGET MECHANISM (D2, E2, K=10) ===")
    d2_b = summary["budget_df"][
        (summary["budget_df"]["period"] == "d2")
        & (summary["budget_df"]["estimand"] == "E2_policy_specific_budget")
    ]
    print(d2_b.to_string(index=False))
    print("\n=== LOCKED VERDICT ===")
    print(json.dumps(summary["verdict"], indent=2))


if __name__ == "__main__":
    main()
