#!/usr/bin/env python3
"""V7 Phase 2a: W1-DRO replay and multiplicative-shock ablation.

Outputs:
  data/benchmarks/alternative_pickup_hotspots/v7/mult_shock_ablation/
    v7_mult_shock_grid.csv
    v7_mult_shock_contrasts.csv
    v7_mult_shock_summary.json
    schedules_hvfhv_d2.npz
    schedules_yellow_taxi.npz
"""
from __future__ import annotations

import concurrent.futures
import hashlib
import json
import math
import multiprocessing as mp
import os
import pickle
import sys
import time
from pathlib import Path
from typing import Any

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[3]
V3_SCRIPTS = HERE.parent / "v3"
V5_SCRIPTS = HERE.parent / "v5"
V6_SCRIPTS = HERE.parent / "v6"
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(V3_SCRIPTS))
sys.path.insert(0, str(V5_SCRIPTS))
sys.path.insert(0, str(V6_SCRIPTS))

import decision_certified  # noqa: E402
import v7_common as v7  # noqa: E402
from run_wp_a2_estimand2 import (  # noqa: E402
    exact_sign_flip_p,
    holm_adjust,
    make_contiguous_blocks,
    mbb_ci,
)
from run_wp_a3_swap_risk import build_f2_residual_history, load_complete_daily_panel  # noqa: E402
from swap_risk_milp import (  # noqa: E402
    compute_ex_ante_penalty,
    compute_ex_post_downside,
    is_certified,
    optimize_swap_risk,
)
from run_v6_frontier_sweep import _eval_schedule_metrics  # noqa: E402

PROTOCOL = (
    REPO_ROOT
    / "chapters/05_conclusion_future_work/alternative_paper/v7/PROTOCOL_V7_WDRO_MULT.md"
)
HVFHV_PANEL = (
    REPO_ROOT
    / "data/benchmarks/alternative_pickup_hotspots/v3/stage_d_panel_20261130_01/panel.parquet"
)
YELLOW_PANEL = REPO_ROOT / "dist/compact_panels/yellow_2026_01_09_panel.parquet"
V6_ROOT = REPO_ROOT / "data/benchmarks/alternative_pickup_hotspots/v6/frontier_20261217"
OUTPUT_ROOT = (
    REPO_ROOT / "data/benchmarks/alternative_pickup_hotspots/v7/mult_shock_ablation"
)

D2_START = pd.Timestamp("2026-07-01")
D2_END = pd.Timestamp("2026-09-30")
LAGS = (14, 21, 28, 35)
K, CAP, M_WIN = 10, 2, 28
BETA = 0.25
LAMBDAS = (0.25, 0.50, 0.65, 0.80, 1.00, 1.25)
MATCHED_TARGET = {"HVFHV_D2": 28.15, "Yellow_Taxi": 28.80}
SEED = 20261219

_DATASET: str | None = None
_DAILY: dict[pd.Timestamp, np.ndarray] | None = None
_MAPS: dict[str, dict[pd.Timestamp, np.ndarray]] | None = None


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _build_variant_maps(
    daily: dict[pd.Timestamp, np.ndarray],
) -> tuple[dict[str, dict[pd.Timestamp, np.ndarray]], np.ndarray]:
    maps: dict[str, dict[pd.Timestamp, np.ndarray]] = {v: {} for v in v7.VARIANTS}
    m_values: list[np.ndarray] = []
    for s in sorted(daily):
        if any(s - pd.Timedelta(days=L) not in daily for L in LAGS):
            continue
        w = np.mean([daily[s - pd.Timedelta(days=L)] for L in LAGS], axis=0)
        y = daily[s]
        for variant in v7.VARIANTS:
            maps[variant][s] = v7.make_residual(y, w, variant)
        if "e_add" in maps:
            m_values.append(v7.compute_m_hat(y, w))
    m_arr = np.concatenate([x.ravel() for x in m_values])
    return maps, m_arr


def _init_worker(dataset: str, panel_path: str) -> None:
    global _DATASET, _DAILY, _MAPS
    _DATASET = dataset
    _DAILY = load_complete_daily_panel(Path(panel_path))
    _MAPS, _ = _build_variant_maps(_DAILY)


def _forecast(daily: dict[pd.Timestamp, np.ndarray], d: pd.Timestamp) -> np.ndarray:
    return np.mean([daily[d - pd.Timedelta(days=L)] for L in LAGS], axis=0)


def _metrics(
    sched: np.ndarray,
    w: np.ndarray,
    y: np.ndarray,
    variant: str,
    res_pred: np.ndarray | None = None,
    beta: float = BETA,
) -> dict[str, Any]:
    base = _eval_schedule_metrics(sched, w, y)
    added = np.logical_and(sched[1:], ~sched[:-1])
    removed = np.logical_and(~sched[1:], sched[:-1])
    diff = added.astype(np.int32) - removed.astype(np.int32)
    rg = (y[1:] * diff).sum(axis=1)
    loss_real = float(np.maximum(0.0, -rg).sum())
    real_rel = v7.make_residual(y, w, variant)
    r_pred = compute_ex_ante_penalty(sched, res_pred, beta) if res_pred is not None else 0.0
    r_raw = compute_ex_post_downside(sched, y - w)
    r_rel = compute_ex_post_downside(sched, real_rel)
    swap_hours = int(base["swap_hours"])
    neg_hours = int(base["neg_hours"])
    total_swaps = int(base["churn"])
    return {
        **base,
        "loss_real": loss_real,
        "R_pred": float(r_pred),
        "R_real_raw": float(r_raw),
        "R_real_rel": float(r_rel),
        "cal_ratio_rel": (r_pred / r_rel) if r_rel > 0 and r_pred > 0 else None,
        "cal_ratio_raw": (r_pred / r_raw) if r_raw > 0 and r_pred > 0 else None,
        "neg_gain_all23_pct": neg_hours / 23.0 * 100.0,
        "neg_gain_cond_pct": (neg_hours / swap_hours * 100.0) if swap_hours > 0 else 0.0,
        "exp_gain_per_swap": base["exp_gain_sum"] / total_swaps if total_swaps else 0.0,
        "real_gain_per_swap": base["real_gain_sum"] / total_swaps if total_swaps else 0.0,
        "shortfall_pct": (
            1.0 - base["real_gain_sum"] / base["exp_gain_sum"]
            if base["exp_gain_sum"] > 0
            else 0.0
        ),
    }


def _grid_configs() -> list[dict[str, Any]]:
    cfgs: list[dict[str, Any]] = []
    for variant in ("e_mult_m1", "e_mult_m2"):
        for lam in LAMBDAS:
            cfgs.append({
                "config_id": f"{variant}_lam{lam:g}",
                "family": variant,
                "variant": variant,
                "lam": float(lam),
                "beta": BETA,
                "param_val": float(lam),
            })
    cfgs.append({
        "config_id": "PureDiagL1_unscaled_lam0.25",
        "family": "PureDiagL1_unscaled",
        "variant": "e_add",
        "lam": 0.25,
        "beta": 1.0,
        "param_val": 0.25,
    })
    return cfgs


def _solve_day(task: tuple[str, np.ndarray]) -> dict[str, Any]:
    assert _DAILY is not None and _MAPS is not None and _DATASET is not None
    origin, y = task
    d = pd.Timestamp(origin)
    w = _forecast(_DAILY, d)
    init = np.zeros(w.shape[1], dtype=bool)
    init[np.argsort(-w[0], kind="stable")[:K]] = True
    g2 = decision_certified.greedy(w, K, CAP, initial=init)
    budget = decision_certified.churn(g2)
    res_28 = {
        variant: np.stack(
            [
                _MAPS[variant][s]
                for s in sorted(_MAPS[variant])
                if s <= d - pd.Timedelta(days=8)
            ][-M_WIN:],
            axis=0,
        )
        for variant in v7.VARIANTS
    }
    out: dict[str, Any] = {"origin": origin, "total_pickups": float(y.sum()), "metrics": {}, "scheds": {}}
    for cfg in _grid_configs():
        attempts = ((60.0, None, "full263"), (60.0, 35, "fallback_top35"))
        r = sched = None
        mode = "none"
        time_limit_used = 0.0
        for tl, topn, attempt_mode in attempts:
            r, sched = optimize_swap_risk(
                w,
                res_28[cfg["variant"]],
                K,
                CAP,
                budget,
                init,
                lam=float(cfg["lam"]),
                beta=float(cfg["beta"]),
                time_limit=tl,
                objective_tolerance=1e-7,
                mip_rel_gap=0.0,
                lex_churn_eps=1e-6,
                active_top_n=topn,
                allow_incumbent_on_timeout=True,
            )
            mode = attempt_mode
            time_limit_used = tl
            if sched is not None:
                break
        if sched is None:
            raise RuntimeError(f"{_DATASET} {origin} {cfg['config_id']} returned no incumbent")
        cert = is_certified(r, sched)
        m = _metrics(
            sched, w, y, cfg["variant"],
            res_pred=res_28[cfg["variant"]] if cfg["beta"] < 1.0 else res_28["e_add"],
            beta=float(cfg["beta"]),
        )
        m["certified"] = int(cert)
        m["timed_out"] = int(not cert)
        m["solver_mode"] = mode
        m["fallback_top35"] = int(mode == "fallback_top35")
        m["time_limit_used"] = time_limit_used
        out["metrics"][cfg["config_id"]] = m
        out["scheds"][cfg["config_id"]] = sched.astype(np.uint8)
    return out


def _replay_comparators(
    dataset: str,
    daily: dict[pd.Timestamp, np.ndarray],
    maps: dict[str, dict[pd.Timestamp, np.ndarray]],
    origins: list[str],
) -> dict[str, dict[str, dict[str, Any]]]:
    npz = np.load(V6_ROOT / f"schedules_{ 'hvfhv_d2' if dataset == 'HVFHV_D2' else 'yellow_taxi'}.npz", allow_pickle=True)
    ids = [str(x) for x in npz["config_ids"]]
    origins_np = [str(x) for x in npz["origins"]]
    assert origins_np == origins
    requested = {
        "e_add_lam0.5": ("SwapRisk_lam0.5", "e_add"),
        "Nominal_MILP": ("Nominal_MILP", "ConstCost"),
        "Greedy_Cap2": ("Greedy_Cap2", "GreedyCap"),
        "ConstCost_g15": ("ConstCost_g15", "ConstCost"),
        "ConstCost_g10": ("ConstCost_g10", "ConstCost"),
        "PureDiagL1_rescaled_lam0.5": ("PureDiagL1_lam0.5", "PureDiagL1_rescaled"),
        "Hysteresis_t20": ("Hysteresis_t20", "Hysteresis"),
        "Hysteresis_t15": ("Hysteresis_t15", "Hysteresis"),
    }
    source_idx = {src: ids.index(src) for src, _ in requested.values()}
    result: dict[str, dict[str, dict[str, Any]]] = {}
    for d_str in origins:
        d = pd.Timestamp(d_str)
        y = daily[d]
        w = _forecast(daily, d)
        res_28 = np.stack(
            [maps["e_add"][s] for s in sorted(maps["e_add"]) if s <= d - pd.Timedelta(days=8)][-M_WIN:],
            axis=0,
        )
        day_i = origins_np.index(d_str)
        result[d_str] = {}
        for out_id, (src, fam) in requested.items():
            sched = npz["schedules"][source_idx[src], day_i].astype(bool)
            if src == "SwapRisk_lam0.5":
                m = _metrics(sched, w, y, "e_add", res_pred=res_28, beta=0.25)
            elif src == "PureDiagL1_lam0.5":
                m = _metrics(sched, w, y, "e_add", res_pred=res_28, beta=1.0)
            elif src == "Nominal_MILP" or src == "ConstCost_g15" or src == "ConstCost_g10" or src == "Greedy_Cap2" or src.startswith("Hysteresis"):
                m = _metrics(sched, w, y, "e_add", res_pred=None)
            else:
                raise ValueError(src)
            m["certified"] = 1
            m["timed_out"] = 0
            m["solver_mode"] = "v6_replay"
            m["fallback_top35"] = 0
            result[d_str][out_id] = m
    return result


def _aggregate(
    dataset: str,
    origins: list[str],
    day_metrics: dict[str, dict[str, dict[str, Any]]],
    configs: list[dict[str, Any]],
    m_stats: dict[str, float],
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    n_days = len(origins)
    total_pickups = sum(day_metrics[d]["__total__"]["total_pickups"] for d in origins)
    for cfg in configs:
        cid = cfg["config_id"]
        ms = [day_metrics[d][cid] for d in origins]
        cov = sum(m["covered_pickups"] for m in ms)
        ch = sum(m["churn"] for m in ms)
        sw = sum(m["swap_hours"] for m in ms)
        neg = sum(m["neg_hours"] for m in ms)
        exp = sum(m["exp_gain_sum"] for m in ms)
        real = sum(m["real_gain_sum"] for m in ms)
        loss = sum(m["loss_real"] for m in ms)
        pred = sum(m["R_pred"] for m in ms)
        raw = sum(m["R_real_raw"] for m in ms)
        rel = sum(m["R_real_rel"] for m in ms)
        rows.append({
            "dataset": dataset,
            "config_id": cid,
            "family": cfg["family"],
            "variant": cfg["variant"],
            "param_name": "lam",
            "param_val": cfg["param_val"],
            "beta": cfg["beta"],
            "n_days": n_days,
            "n_certified": sum(m["certified"] for m in ms),
            "n_timeout": sum(m["timed_out"] for m in ms),
            "n_fallback_top35": sum(m.get("fallback_top35", 0) for m in ms),
            "pooled_cov_pp": cov / total_pickups * 100.0,
            "mean_churn": ch / n_days,
            "total_swaps": ch,
            "neg_gain_all23_pct": neg / (n_days * 23) * 100.0,
            "neg_gain_cond_pct": (neg / sw * 100.0) if sw > 0 else 0.0,
            "exp_gain_per_swap": exp / ch if ch else 0.0,
            "real_gain_per_swap": real / ch if ch else 0.0,
            "shortfall_pct": (1.0 - real / exp) * 100.0 if exp > 0 else 0.0,
            "R_pred": pred,
            "R_real_raw": raw,
            "R_real_rel": rel,
            "Loss_real": loss,
            "CalRatio_rel": pred / rel if rel > 0 else None,
            "CalRatio_raw": pred / raw if raw > 0 else None,
            **m_stats,
        })
    return rows


def _daily_series(day_metrics: dict[str, dict[str, dict[str, Any]]], origins: list[str], cid: str) -> dict[str, np.ndarray]:
    ms = [day_metrics[d][cid] for d in origins]
    return {
        "total": np.array([day_metrics[d]["__total__"]["total_pickups"] for d in origins]),
        "covered": np.array([m["covered_pickups"] for m in ms]),
        "churn": np.array([m["churn"] for m in ms]),
        "swap_hours": np.array([m["swap_hours"] for m in ms]),
        "neg_hours": np.array([m["neg_hours"] for m in ms]),
        "loss": np.array([m["loss_real"] for m in ms]),
        "real_gain": np.array([m["real_gain_sum"] for m in ms]),
        "exp_gain": np.array([m["exp_gain_sum"] for m in ms]),
        "R_raw": np.array([m["R_real_raw"] for m in ms]),
        "R_rel": np.array([m["R_real_rel"] for m in ms]),
    }


def _paired(
    dataset: str,
    anchor: str,
    lhs_id: str,
    rhs_id: str,
    day_metrics: dict[str, dict[str, dict[str, Any]]],
    origins: list[str],
) -> list[dict[str, Any]]:
    blocks = make_contiguous_blocks(len(origins), d2_mode=True)
    l = _daily_series(day_metrics, origins, lhs_id)
    r = _daily_series(day_metrics, origins, rhs_id)
    rows: list[dict[str, Any]] = []

    def add(metric: str, delta: float, daily: np.ndarray, block_vals: np.ndarray,
            mbb_weights: np.ndarray | None = None, sign_weights: np.ndarray | None = None) -> None:
        lo, hi = mbb_ci(daily, weights=mbb_weights, block_len=7, replicates=10000, seed=SEED)
        p = exact_sign_flip_p(block_vals, np.ones(len(blocks)) if sign_weights is None else sign_weights)
        rows.append({
            "dataset": dataset,
            "anchor": anchor,
            "contrast": f"{lhs_id} - {rhs_id}",
            "lhs_id": lhs_id,
            "rhs_id": rhs_id,
            "metric": metric,
            "delta": float(delta),
            "mbb95_lo": lo,
            "mbb95_hi": hi,
            "p_raw": p,
        })

    # Coverage: pooled percentage-point difference, pickup-weighted.
    cov_l = l["covered"] / l["total"] * 100.0
    cov_r = r["covered"] / r["total"] * 100.0
    b_cov, b_w = [], []
    for s, e in blocks:
        den = l["total"][s:e].sum()
        b_cov.append((l["covered"][s:e].sum() - r["covered"][s:e].sum()) / den * 100.0)
        b_w.append(den)
    add("pooled_cov_pp", (l["covered"].sum() - r["covered"].sum()) / l["total"].sum() * 100.0, cov_l - cov_r, np.array(b_cov), l["total"], np.array(b_w))

    n_l = l["neg_hours"] / 23.0 * 100.0
    n_r = r["neg_hours"] / 23.0 * 100.0
    b = np.array([(l["neg_hours"][s:e].sum() - r["neg_hours"][s:e].sum()) / ((e - s) * 23.0) * 100.0 for s, e in blocks])
    add("neg_gain_all23_pp", (l["neg_hours"].sum() - r["neg_hours"].sum()) / (len(origins) * 23.0) * 100.0, n_l - n_r, b)

    c_l = np.divide(l["neg_hours"], l["swap_hours"], out=np.zeros_like(l["neg_hours"], dtype=float), where=l["swap_hours"] > 0) * 100.0
    c_r = np.divide(r["neg_hours"], r["swap_hours"], out=np.zeros_like(r["neg_hours"], dtype=float), where=r["swap_hours"] > 0) * 100.0
    b = np.array([
        (l["neg_hours"][s:e].sum() / max(1, l["swap_hours"][s:e].sum()) - r["neg_hours"][s:e].sum() / max(1, r["swap_hours"][s:e].sum())) * 100.0
        for s, e in blocks
    ])
    add("neg_gain_cond_pp", (l["neg_hours"].sum() / max(1, l["swap_hours"].sum()) - r["neg_hours"].sum() / max(1, r["swap_hours"].sum())) * 100.0, c_l - c_r, b)

    b = np.array([l["loss"][s:e].sum() - r["loss"][s:e].sum() for s, e in blocks])
    add("Loss_real", l["loss"].sum() - r["loss"].sum(), l["loss"] - r["loss"], b)

    b = np.array([l["churn"][s:e].sum() - r["churn"][s:e].sum() for s, e in blocks])
    add("mean_churn", (l["churn"].sum() - r["churn"].sum()) / len(origins), l["churn"] - r["churn"], b)

    b = np.array([l["R_rel"][s:e].sum() - r["R_rel"][s:e].sum() for s, e in blocks])
    add("R_real_rel", l["R_rel"].sum() - r["R_rel"].sum(), l["R_rel"] - r["R_rel"], b)
    b = np.array([l["R_raw"][s:e].sum() - r["R_raw"][s:e].sum() for s, e in blocks])
    add("R_real_raw", l["R_raw"].sum() - r["R_raw"].sum(), l["R_raw"] - r["R_raw"], b)
    return rows


def _interp(rows: dict[str, dict[str, Any]], target: float) -> dict[str, float] | None:
    points = sorted(rows.values(), key=lambda r: (r["mean_churn"], r["config_id"]))
    for a, b in zip(points, points[1:]):
        c0, c1 = a["mean_churn"], b["mean_churn"]
        if (c0 <= target <= c1) or (c1 <= target <= c0):
            wt = 0.0 if abs(c1 - c0) < 1e-12 else (target - c0) / (c1 - c0)
            return {
                "left_id": a["config_id"],
                "right_id": b["config_id"],
                "weight": float(wt),
                "cov_pp": a["pooled_cov_pp"] + wt * (b["pooled_cov_pp"] - a["pooled_cov_pp"]),
                "churn": a["mean_churn"] + wt * (b["mean_churn"] - a["mean_churn"]),
                "neg_all23_pct": a["neg_gain_all23_pct"] + wt * (b["neg_gain_all23_pct"] - a["neg_gain_all23_pct"]),
                "neg_cond_pct": a["neg_gain_cond_pct"] + wt * (b["neg_gain_cond_pct"] - a["neg_gain_cond_pct"]),
                "loss_real": a["Loss_real"] + wt * (b["Loss_real"] - a["Loss_real"]),
                "cal_rel": a["CalRatio_rel"] + wt * (b["CalRatio_rel"] - a["CalRatio_rel"]),
            }
    return None


def main() -> int:
    t0 = time.perf_counter()
    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    configs = _grid_configs()
    all_grid: list[dict[str, Any]] = []
    all_contrasts: list[dict[str, Any]] = []
    summary: dict[str, Any] = {
        "protocol_id": "V7-WDRO-MULT-20261218",
        "protocol_sha256": sha256_file(PROTOCOL),
        "labels": {
            "e_add_lam0.5": "post-hoc replay of V5/V6 pre-locked point",
            "e_mult_m1": "post-hoc ablation",
            "e_mult_m2": "post-hoc ablation",
        },
        "datasets": {},
    }

    for dataset, panel in (("HVFHV_D2", HVFHV_PANEL), ("Yellow_Taxi", YELLOW_PANEL)):
        print(f"[V7] Loading {dataset}...", flush=True)
        daily = load_complete_daily_panel(panel)
        maps, m_arr = _build_variant_maps(daily)
        origins = sorted(d for d in daily if D2_START <= d <= D2_END)
        origins_str = [d.strftime("%Y-%m-%d") for d in origins]
        assert len(origins) == 92, (dataset, len(origins))
        m_stats = {
            "m_hat_min": float(np.min(m_arr)),
            "m_hat_p01": float(np.quantile(m_arr, 0.01)),
            "m_hat_p50": float(np.quantile(m_arr, 0.50)),
            "m_hat_p99": float(np.quantile(m_arr, 0.99)),
            "m_hat_max": float(np.max(m_arr)),
            "m_hat_clamp_count": int(np.sum(m_arr < 0.1)),
        }
        print(f"[V7] {dataset} m_hat stats: {m_stats}", flush=True)

        tasks = [(origins_str[i], daily[origins[i]]) for i in range(len(origins))]
        cache_dir = OUTPUT_ROOT / f"cache_v2_{dataset.lower()}"
        cache_dir.mkdir(parents=True, exist_ok=True)
        day_results = []
        pending = []
        for task in tasks:
            cpath = cache_dir / f"{task[0]}.pkl"
            if cpath.exists():
                with cpath.open("rb") as f:
                    day_results.append(pickle.load(f))
            else:
                pending.append(task)
        print(f"[V7] Cache hits {len(day_results)}/92; pending {len(pending)}", flush=True)
        if pending:
            ctx = mp.get_context("spawn")
            workers = min(10, os.cpu_count() or 1)
            print(f"[V7] Solving {len(configs)} configs x {len(pending)} days on {dataset} ({workers} workers)...", flush=True)
            with concurrent.futures.ProcessPoolExecutor(
                max_workers=workers, mp_context=ctx, initializer=_init_worker, initargs=(dataset, str(panel))
            ) as pool:
                futures = {pool.submit(_solve_day, task): task for task in pending}
                for fut in concurrent.futures.as_completed(futures):
                    res = fut.result()
                    cpath = cache_dir / f"{res['origin']}.pkl"
                    with cpath.open("wb") as f:
                        pickle.dump(res, f, protocol=pickle.HIGHEST_PROTOCOL)
                    day_results.append(res)
                    if len(day_results) % 10 == 0:
                        print(f"[V7] {dataset} {len(day_results)}/92 days done", flush=True)
        day_results.sort(key=lambda x: x["origin"])

        day_metrics: dict[str, dict[str, dict[str, Any]]] = {}
        schedules: dict[str, np.ndarray] = {c["config_id"]: [] for c in configs}
        for res in day_results:
            d = res["origin"]
            day_metrics[d] = {"__total__": {"total_pickups": res["total_pickups"]}}
            for cid, m in res["metrics"].items():
                day_metrics[d][cid] = m
            for cid, sched in res["scheds"].items():
                if cid in schedules:
                    schedules[cid].append(sched)

        comp_metrics = _replay_comparators(dataset, daily, maps, origins_str)
        for d in origins_str:
            day_metrics[d].update(comp_metrics[d])

        grid_rows = _aggregate(dataset, origins_str, day_metrics, configs, m_stats)
        for cid in ("e_add_lam0.5", "Nominal_MILP", "Greedy_Cap2", "ConstCost_g15", "ConstCost_g10",
                    "PureDiagL1_rescaled_lam0.5", "Hysteresis_t20", "Hysteresis_t15"):
            fam = (
                "e_add" if cid == "e_add_lam0.5" else
                "Nominal" if cid == "Nominal_MILP" else
                "GreedyCap" if cid == "Greedy_Cap2" else
                "ConstCost" if cid.startswith("ConstCost") else
                "PureDiagL1_rescaled" if cid.startswith("PureDiag") else "Hysteresis"
            )
            cfg = {
                "config_id": cid, "family": fam, "variant": "e_add",
                "param_val": 0.5 if cid == "e_add_lam0.5" else np.nan,
                "beta": BETA if cid == "e_add_lam0.5" else np.nan,
            }
            grid_rows.append(_aggregate(dataset, origins_str, day_metrics, [cfg], m_stats)[0])
        all_grid.extend(grid_rows)

        # V5/V6 sanity anchors.
        anchors = {
            "HVFHV_D2": (14.0657, 28.15, 19.42),
            "Yellow_Taxi": (37.7940, 28.80, 17.96),
        }[dataset]
        got = next(r for r in grid_rows if r["config_id"] == "e_add_lam0.5")
        print(f"[V7] {dataset} e_add replay cov={got['pooled_cov_pp']:.4f} churn={got['mean_churn']:.4f} neg={got['neg_gain_all23_pct']:.4f} cert={got['n_certified']}/92", flush=True)
        if abs(got["pooled_cov_pp"] - anchors[0]) > 0.005 or abs(got["mean_churn"] - anchors[1]) > 0.25 or abs(got["neg_gain_all23_pct"] - anchors[2]) > 0.05:
            raise RuntimeError(f"{dataset} e_add anchor mismatch: {got['pooled_cov_pp']}, {got['mean_churn']}, {got['neg_gain_all23_pct']}")

        # Save solved schedule archive (including the exact V6 e_add replay).
        v6_npz = np.load(V6_ROOT / f"schedules_{'hvfhv_d2' if dataset == 'HVFHV_D2' else 'yellow_taxi'}.npz", allow_pickle=True)
        v6_ids = [str(x) for x in v6_npz["config_ids"]]
        e_add_sched = v6_npz["schedules"][v6_ids.index("SwapRisk_lam0.5")].astype(np.uint8)
        archive_ids = ["e_add_lam0.5"] + [c["config_id"] for c in configs]
        archive_scheds = [e_add_sched] + [np.stack(schedules[c["config_id"]], axis=0) for c in configs]
        np.savez_compressed(
            OUTPUT_ROOT / f"schedules_{'hvfhv_d2' if dataset == 'HVFHV_D2' else 'yellow_taxi'}.npz",
            config_ids=np.array(archive_ids),
            origins=np.array(origins_str),
            schedules=np.stack(archive_scheds, axis=0),
        )

        # Matched-churn selection and contrasts.
        gmap = {r["config_id"]: r for r in grid_rows}
        target = MATCHED_TARGET[dataset]
        selection: dict[str, Any] = {}
        for variant in ("e_mult_m1", "e_mult_m2"):
            rows = {r["config_id"]: r for r in grid_rows if r["family"] == variant}
            best = min(rows.values(), key=lambda r: (abs(r["mean_churn"] - target), -r["pooled_cov_pp"]))
            selection[variant] = {
                "matched_id": best["config_id"],
                "matched_churn": best["mean_churn"],
                "interp": _interp(rows, target),
            }
        selection["e_add"] = {"matched_id": "e_add_lam0.5", "matched_churn": gmap["e_add_lam0.5"]["mean_churn"]}
        selection["ConstCost"] = {
            "matched_id": "ConstCost_g15" if dataset == "HVFHV_D2" else "ConstCost_g10",
            "matched_churn": gmap["ConstCost_g15" if dataset == "HVFHV_D2" else "ConstCost_g10"]["mean_churn"],
        }
        selection["PureDiagL1_unscaled"] = {"matched_id": "PureDiagL1_unscaled_lam0.25", "matched_churn": gmap["PureDiagL1_unscaled_lam0.25"]["mean_churn"]}
        selection["PureDiagL1_rescaled"] = {"matched_id": "PureDiagL1_rescaled_lam0.5", "matched_churn": gmap["PureDiagL1_rescaled_lam0.5"]["mean_churn"]}
        selection["Greedy_Cap2"] = {"matched_id": "Greedy_Cap2", "matched_churn": gmap["Greedy_Cap2"]["mean_churn"]}
        summary["datasets"][dataset] = {"m_hat": m_stats, "selection": selection}

        comparators = ["e_add_lam0.5", "ConstCost_g15" if dataset == "HVFHV_D2" else "ConstCost_g10",
                       "PureDiagL1_unscaled_lam0.25", "PureDiagL1_rescaled_lam0.5", "Greedy_Cap2"]
        for variant in ("e_mult_m1", "e_mult_m2"):
            for anchor_name, lhs in (
                ("same_lambda_0.5", f"{variant}_lam0.5"),
                ("matched_churn", selection[variant]["matched_id"]),
            ):
                for rhs in comparators:
                    all_contrasts.extend(
                        _paired(dataset, anchor_name, lhs, rhs, day_metrics, origins_str)
                    )

    # Holm adjustment within dataset/anchor/metric across all tested contrasts.
    contrast_df = pd.DataFrame(all_contrasts)
    if not contrast_df.empty:
        adjusted = []
        for _, idx in contrast_df.groupby(["dataset", "anchor", "metric"]).groups.items():
            vals = contrast_df.loc[idx, "p_raw"].tolist()
            adjusted.extend(zip(idx, holm_adjust(vals)))
        for idx, p in adjusted:
            contrast_df.at[idx, "p_holm"] = p
    contrast_df.to_csv(OUTPUT_ROOT / "v7_mult_shock_contrasts.csv", index=False)
    pd.DataFrame(all_grid).to_csv(OUTPUT_ROOT / "v7_mult_shock_grid.csv", index=False)
    summary["runtime_seconds"] = time.perf_counter() - t0
    (OUTPUT_ROOT / "v7_mult_shock_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(f"[V7] Saved outputs to {OUTPUT_ROOT} in {summary['runtime_seconds']:.1f}s", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
