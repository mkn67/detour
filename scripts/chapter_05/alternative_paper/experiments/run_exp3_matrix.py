#!/usr/bin/env python3
"""Experiment 3 (RQ3 / C3): 2 x 3 Regularized Scheduling Matrix + Rolling 2,208h + Q3/2026.

Hard mathematical guards:
  - TU-preservation guard enforced on EVERY Joint cell: kappa + delta >= 0 and lam >= 0.
  - Synchronized causal residual cutoff c_cut(L) = L across forecast lags L in {1, 7, 14}.
  - Hyperparameters tuned STRICTLY on May-Jun 2025 (N = 61 days) and locked to JSON
    before touching Q3/2025 (N = 92) or Q3/2026 (N = 92).
  - All contrasts use paired circular MBB-7d over ALL N = 92 days (b=7, B_boot=2000).
"""
from __future__ import annotations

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

import highspy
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
    load_nyc_2026_daily,
    select_topk_deterministic,
)
from core.stats import paired_mbb_diff  # noqa: E402

OUT_DIR = ROOT / "data/benchmarks/alternative_pickup_hotspots/exp3_regularized_matrix"
REPORT_PATH = ROOT / "chapters/05_conclusion_future_work/alternative_paper/notes/EXP3_RESULTS_SUMMARY.md"
K_VAL = 10
C_VAL = 2
LAM_GRID = [0.0, 0.05, 0.1, 0.15, 0.2, 0.3, 0.4, 0.5, 0.75, 1.0, 1.5, 2.0]
FEE_MULT_GRID = [0.0, 0.25, 0.5, 0.75, 0.9, 1.0, 1.15, 1.3, 1.5, 2.0, 2.5, 3.0, 4.0]
WORKERS = 4


# ---------------------------------------------------------------------------
# Policies (verified feasible, deterministic tie-breaking, TU-guarded)
# ---------------------------------------------------------------------------

def myopic_schedule(
    w: np.ndarray,
    sigma: np.ndarray,
    initial: np.ndarray,
    cap: int,
    fee_const: float = 0.0,
    lam_sigma: float = 0.0,
) -> np.ndarray:
    """1-hour greedy cap-c schedule maximizing (w_in - lam*sig_in) - (w_out + lam*sig_out) - fee."""
    if fee_const < -1e-12:
        raise ValueError(f"TU/fee guard violated: fee_const={fee_const}")
    if lam_sigma < -1e-12:
        raise ValueError(f"lam_sigma must be >= 0, got {lam_sigma}")
    T, Z = w.shape
    sched = np.zeros((T, Z), dtype=bool)
    cur = np.asarray(initial, dtype=bool).copy()
    sched[0] = cur
    for t in range(1, T):
        if cap > 0:
            in_score = w[t] - lam_sigma * sigma[t]
            out_score = w[t] + lam_sigma * sigma[t]
            selected = set(np.flatnonzero(cur).tolist())
            for _ in range(cap):
                # Deterministic tie-breaking by lowest zone ID (argsort mergesort).
                cand_in = [z for z in range(Z) if z not in selected]
                cand_out = sorted(selected)
                if not cand_in or not cand_out:
                    break
                best_in = max(cand_in, key=lambda z: (in_score[z], -z))
                best_out = min(cand_out, key=lambda z: (out_score[z], z))
                margin = float(in_score[best_in] - out_score[best_out] - fee_const)
                if margin > 1e-12:
                    selected.remove(best_out)
                    selected.add(best_in)
                else:
                    break
            cur = np.zeros(Z, dtype=bool)
            cur[list(selected)] = True
        sched[t] = cur
    verify_schedule_feasibility(sched, initial, cap)
    return sched


def joint_schedule(
    w: np.ndarray,
    sigma: np.ndarray,
    initial: np.ndarray,
    cap: int,
    fee_hub: float = 0.0,
    lam_diag: float = 0.0,
) -> np.ndarray:
    """Exact TU-LP 24h (or 25h rolling) schedule with TU guards fee_hub >= 0 and lam_diag >= 0."""
    if fee_hub < -1e-12:
        raise ValueError(f"TU guard violated: fee_hub={fee_hub}")
    if lam_diag < -1e-12:
        raise ValueError(f"TU guard violated: lam_diag={lam_diag}")
    T, Z = w.shape
    m = T - 1
    gp = lam_diag * sigma[1:, :] if lam_diag > 0 else None
    gm = gp
    gh = np.full(m, max(0.0, fee_hub), dtype=np.float64)
    model = CompactTopKModel(w, initial, cap, gamma_plus=gp, gamma_minus=gm, gamma_hub=gh)
    plp = model.make_persistent_lp()
    res = plp.solve(gamma=0.0)
    sched = res["schedule"]
    verify_schedule_feasibility(sched, initial, cap)
    return sched


def _fee_grid_for_kappa(kappa: float, med_gamma: float) -> list[float]:
    if kappa <= 1e-12:
        raw = [0.0, 0.05, 0.1, 0.2, 0.35, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0, 4.0]
        return sorted({round(x * max(10.0, med_gamma), 2) for x in raw})
    return sorted({round(max(0.0, m * kappa), 4) for m in FEE_MULT_GRID})


def _net_val(sched: np.ndarray, y: np.ndarray, kappa: float) -> tuple[float, int, float]:
    _, s_tot = schedule_swaps(sched)
    pickups = float(np.sum(y * sched))
    total_y = float(np.sum(y))
    return pickups - float(kappa) * s_tot, int(s_tot), (100.0 * pickups / total_y if total_y > 0 else float("nan"))


def _make_kappa_grid_from_tuning(tuning_bundles: list[dict]) -> tuple[list[float], dict[str, float]]:
    """Compute empirical gamma^-_left,pred quantiles & kappa_static on May-Jun 2025 Tuning."""
    gammas: list[float] = []
    for b in tuning_bundles:
        w = b["w"]
        init = select_topk_deterministic(w[0], K_VAL)
        model = CompactTopKModel(w, init, C_VAL)
        fr = solve_full_frontier(model, round_all_B=False, backend="highspy")
        for B in range(1, min(fr["s_max"] + 1, len(fr["gamma_left"]))):
            g = float(fr["gamma_left"][B])
            if np.isfinite(g) and g > 0:
                gammas.append(g)
    arr = np.asarray(gammas, dtype=np.float64)
    q25, q50, q75, q90 = [float(np.percentile(arr, q)) for q in (25, 50, 75, 90)]

    # Find smallest kappa where mean swaps/day of Joint Plug-in on Tuning <= 1.0.
    lo, hi = q90, max(q90 * 2.0, float(np.max(arr)) * 1.1)
    for _ in range(14):
        mid = 0.5 * (lo + hi)
        sw = []
        for b in tuning_bundles:
            w = b["w"]
            init = select_topk_deterministic(w[0], K_VAL)
            m = CompactTopKModel(w, init, C_VAL)
            plp = m.make_persistent_lp()
            sw.append(plp.solve(gamma=mid)["swaps"])
        if float(np.mean(sw)) <= 1.0:
            hi = mid
        else:
            lo = mid
    k_static = round(hi, 1)
    k_grid = [0.0, round(q25, 1), round(q50, 1), round(q75, 1), round(q90, 1), k_static, round(1.25 * k_static, 1)]
    stats = {"q25": q25, "q50": q50, "q75": q75, "q90": q90, "kappa_static": k_static}
    return k_grid, stats


def _tune_one_combo(task: tuple[Any, ...]) -> dict[str, Any]:
    """Tune (delta_myo, lam_myo, delta_jnt, lam_jnt) strictly on May-Jun 2025 (61 days)."""
    svc, lag, kappa, med_gamma, bundles = task
    fee_grid = _fee_grid_for_kappa(kappa, med_gamma)

    # Pre-build models & persistent LPs once per tuning day for speed!
    inits = [select_topk_deterministic(b["w"][0], K_VAL) for b in bundles]
    base_models = [CompactTopKModel(b["w"], init, C_VAL) for b, init in zip(bundles, inits)]
    base_plps = [m.make_persistent_lp() for m in base_models]

    # 1. Myopic Tuned-Fee (fee_eff = kappa + delta >= 0)
    best_fee_m = kappa
    best_val_m = -1e30
    for fee in fee_grid:
        vals = [
            _net_val(myopic_schedule(b["w"], b["sigma"], init, C_VAL, fee_const=fee, lam_sigma=0.0), b["y"], kappa)[0]
            for b, init in zip(bundles, inits)
        ]
        mv = float(np.mean(vals))
        if mv > best_val_m + 1e-12 or (abs(mv - best_val_m) <= 1e-12 and abs(fee - kappa) < abs(best_fee_m - kappa)):
            best_val_m = mv
            best_fee_m = fee

    # 2. Myopic kappa + sigma-Buffer (lam >= 0)
    best_lam_m = 0.0
    best_val_lm = -1e30
    for lam in LAM_GRID:
        vals = [
            _net_val(myopic_schedule(b["w"], b["sigma"], init, C_VAL, fee_const=kappa, lam_sigma=lam), b["y"], kappa)[0]
            for b, init in zip(bundles, inits)
        ]
        mv = float(np.mean(vals))
        if mv > best_val_lm + 1e-12 or (abs(mv - best_val_lm) <= 1e-12 and lam < best_lam_m):
            best_val_lm = mv
            best_lam_m = lam

    # 3. Joint Tuned-Fee (fee_eff = kappa + delta >= 0) — uses persistent LP warm-start!
    best_fee_j = kappa
    best_val_j = -1e30
    for fee in fee_grid:
        vals = [_net_val(plp.solve(gamma=fee)["schedule"], b["y"], kappa)[0] for plp, b in zip(base_plps, bundles)]
        mv = float(np.mean(vals))
        if mv > best_val_j + 1e-12 or (abs(mv - best_val_j) <= 1e-12 and abs(fee - kappa) < abs(best_fee_j - kappa)):
            best_val_j = mv
            best_fee_j = fee

    # 4. Joint kappa + DiagL1 (lam >= 0) — reuse persistent LP via changeColsCost (10x faster, identical math!).
    best_lam_j = 0.0
    best_val_lj = -1e30
    ar_idx = np.arange(base_models[0].ia, base_models[0].n_vars, dtype=np.int32)
    sig_flats = [b["sigma"][1:, :].ravel() for b in bundles]
    for lam in LAM_GRID:
        vals = []
        for plp, b, sf in zip(base_plps, bundles, sig_flats):
            new_ar = np.concatenate([lam * sf + kappa, lam * sf])
            plp.h.changeColsCost(len(ar_idx), ar_idx, new_ar)
            status = plp.h.run()
            if status != highspy.HighsStatus.kOk:
                raise RuntimeError(f"Persistent HiGHS DiagL1 tune failed: status={status}")
            sol_x = np.asarray(plp.h.getSolution().col_value[: base_models[0].n_x], dtype=np.float64)
            frac = float(np.max(np.minimum(np.abs(sol_x), np.abs(1.0 - sol_x))))
            if frac > 1e-7:
                raise RuntimeError(f"TU-LP fractional vertex during DiagL1 tune: max_frac={frac:.3e}")
            sched = sol_x.reshape(base_models[0].T, base_models[0].Z) >= 0.5
            vals.append(_net_val(sched, b["y"], kappa)[0])
        mv = float(np.mean(vals))
        if mv > best_val_lj + 1e-12 or (abs(mv - best_val_lj) <= 1e-12 and lam < best_lam_j):
            best_val_lj = mv
            best_lam_j = lam

    # Free HiGHS instances promptly to keep worker RSS tiny.
    del base_plps, base_models

    return {
        "service": svc,
        "lag": int(lag),
        "kappa": float(kappa),
        "delta_myo": float(best_fee_m - kappa),
        "fee_eff_myo": float(best_fee_m),
        "lam_myo": float(best_lam_m),
        "delta_jnt": float(best_fee_j - kappa),
        "fee_eff_jnt": float(best_fee_j),
        "lam_jnt": float(best_lam_j),
        "tuning_mean_v_myo_fee": best_val_m,
        "tuning_mean_v_myo_sig": best_val_lm,
        "tuning_mean_v_jnt_fee": best_val_j,
        "tuning_mean_v_jnt_diag": best_val_lj,
    }


def _build_static_hourly_schedule(mean_profile: np.ndarray, kappa: float) -> np.ndarray:
    """Solve deterministic cap-c problem once on May-Jun 2025 mean hourly profile."""
    init = select_topk_deterministic(mean_profile[0], K_VAL)
    m = CompactTopKModel(mean_profile, init, C_VAL)
    return m.make_persistent_lp().solve(gamma=kappa)["schedule"]


def _unconstrained_topk_value(y: np.ndarray) -> tuple[float, float]:
    tot_y = float(y.sum())
    best_per_h = np.sort(y, axis=1)[:, -K_VAL:].sum()
    return float(best_per_h), (100.0 * float(best_per_h) / tot_y if tot_y > 0 else float("nan"))


def _eval_one_combo(task: tuple[Any, ...]) -> list[dict[str, Any]]:
    """Evaluate all 6 matrix cells + 4 anchors for one (split, service, lag, kappa)."""
    split, svc, lag, kappa, locked, bundles, static_hr_sched = task
    rows: list[dict[str, Any]] = []

    fee_myo = max(0.0, float(locked["fee_eff_myo"]))
    lam_myo = max(0.0, float(locked["lam_myo"]))
    fee_jnt = max(0.0, float(locked["fee_eff_jnt"]))
    lam_jnt = max(0.0, float(locked["lam_jnt"]))
    assert fee_myo >= 0.0 and fee_jnt >= 0.0 and lam_myo >= 0.0 and lam_jnt >= 0.0

    for b in bundles:
        w, y, sig, origin = b["w"], b["y"], b["sigma"], b["origin"]
        init = select_topk_deterministic(w[0], K_VAL)
        m_w = CompactTopKModel(w, init, C_VAL)
        plp_w = m_w.make_persistent_lp()

        # 6 Matrix cells
        cells = {
            "Myopic_Plugin": myopic_schedule(w, sig, init, C_VAL, fee_const=kappa, lam_sigma=0.0),
            "Myopic_TunedFee": myopic_schedule(w, sig, init, C_VAL, fee_const=fee_myo, lam_sigma=0.0),
            "Myopic_SigmaBuf": myopic_schedule(w, sig, init, C_VAL, fee_const=kappa, lam_sigma=lam_myo),
            "Joint_Plugin": plp_w.solve(gamma=kappa)["schedule"],
            "Joint_TunedFee": plp_w.solve(gamma=fee_jnt)["schedule"],
            "Joint_DiagL1": joint_schedule(w, sig, init, C_VAL, fee_hub=kappa, lam_diag=lam_jnt),
        }
        # 4 Anchors
        cells["Static_24h"] = m_w.static_schedule
        cells["Static_Hourly"] = static_hr_sched
        m_y = CompactTopKModel(y, init, C_VAL)
        cells["Cap_Oracle"] = m_y.make_persistent_lp().solve(gamma=kappa)["schedule"]
        del plp_w, m_w, m_y

        for pname, sched in cells.items():
            vnet, sw, cov = _net_val(sched, y, kappa)
            rows.append(
                {
                    "split": split,
                    "service": svc,
                    "lag": int(lag),
                    "kappa": float(kappa),
                    "origin": origin,
                    "policy": pname,
                    "v_net_day": vnet,
                    "v_net_per_hr": vnet / 24.0,
                    "swaps": sw,
                    "cov_pct": cov,
                }
            )
        uv, ucov = _unconstrained_topk_value(y)
        rows.append(
            {
                "split": split,
                "service": svc,
                "lag": int(lag),
                "kappa": float(kappa),
                "origin": origin,
                "policy": "Unconstrained_TopK",
                "v_net_day": uv,
                "v_net_per_hr": uv / 24.0,
                "swaps": -1,
                "cov_pct": ucov,
            }
        )
    return rows


def _eval_rolling_2208h(task: tuple[Any, ...]) -> list[dict[str, Any]]:
    """Continuous 2,208-hour rolling horizon (Q3/2025, lag=14): carries x_{d-1,23} across days."""
    svc, kappa, locked, bundles = task
    fee_myo = max(0.0, float(locked["fee_eff_myo"]))
    lam_myo = max(0.0, float(locked["lam_myo"]))
    fee_jnt = max(0.0, float(locked["fee_eff_jnt"]))
    lam_jnt = max(0.0, float(locked["lam_jnt"]))

    policies = ["Static_24h", "Myopic_Plugin", "Myopic_TunedFee", "Myopic_SigmaBuf", "Joint_Plugin", "Joint_TunedFee", "Joint_DiagL1"]
    init0 = select_topk_deterministic(bundles[0]["w"][0], K_VAL)
    prev_state = {p: init0.copy() for p in policies}
    rows: list[dict[str, Any]] = []

    for d_idx, b in enumerate(bundles):
        w, y, sig, origin = b["w"], b["y"], b["sigma"], b["origin"]
        for p in policies:
            if p == "Static_24h":
                sched = np.broadcast_to(init0[None, :], (24, w.shape[1])).copy()
                sw = 0
                pickups = float(np.sum(y * sched))
                prev_state[p] = init0.copy()
            else:
                if d_idx == 0:
                    # Day 0 starts at hour 0 state init0 (0 transition before hour 0).
                    st = init0
                    if p == "Myopic_Plugin":
                        sched = myopic_schedule(w, sig, st, C_VAL, fee_const=kappa, lam_sigma=0.0)
                    elif p == "Myopic_TunedFee":
                        sched = myopic_schedule(w, sig, st, C_VAL, fee_const=fee_myo, lam_sigma=0.0)
                    elif p == "Myopic_SigmaBuf":
                        sched = myopic_schedule(w, sig, st, C_VAL, fee_const=kappa, lam_sigma=lam_myo)
                    elif p == "Joint_Plugin":
                        sched = joint_schedule(w, sig, st, C_VAL, fee_hub=kappa, lam_diag=0.0)
                    elif p == "Joint_TunedFee":
                        sched = joint_schedule(w, sig, st, C_VAL, fee_hub=fee_jnt, lam_diag=0.0)
                    else:
                        sched = joint_schedule(w, sig, st, C_VAL, fee_hub=kappa, lam_diag=lam_jnt)
                    _, sw = schedule_swaps(sched)
                else:
                    # Prepend pseudo-hour -1 with fixed state x_{d-1,23} and zero reward.
                    w_ext = np.vstack([np.zeros((1, w.shape[1]), dtype=np.float64), w])
                    s_ext = np.vstack([np.zeros((1, sig.shape[1]), dtype=np.float64), sig])
                    st = prev_state[p]
                    if p == "Myopic_Plugin":
                        sc_ext = myopic_schedule(w_ext, s_ext, st, C_VAL, fee_const=kappa, lam_sigma=0.0)
                    elif p == "Myopic_TunedFee":
                        sc_ext = myopic_schedule(w_ext, s_ext, st, C_VAL, fee_const=fee_myo, lam_sigma=0.0)
                    elif p == "Myopic_SigmaBuf":
                        sc_ext = myopic_schedule(w_ext, s_ext, st, C_VAL, fee_const=kappa, lam_sigma=lam_myo)
                    elif p == "Joint_Plugin":
                        sc_ext = joint_schedule(w_ext, s_ext, st, C_VAL, fee_hub=kappa, lam_diag=0.0)
                    elif p == "Joint_TunedFee":
                        sc_ext = joint_schedule(w_ext, s_ext, st, C_VAL, fee_hub=fee_jnt, lam_diag=0.0)
                    else:
                        sc_ext = joint_schedule(w_ext, s_ext, st, C_VAL, fee_hub=kappa, lam_diag=lam_jnt)
                    _, sw = schedule_swaps(sc_ext)  # includes overnight transition hour -1 -> 0!
                    sched = sc_ext[1:]
                pickups = float(np.sum(y * sched))
                prev_state[p] = sched[-1].copy()

            vnet = pickups - float(kappa) * sw
            rows.append(
                {
                    "split": "Q3_2025_rolling2208h",
                    "service": svc,
                    "lag": 14,
                    "kappa": float(kappa),
                    "origin": origin,
                    "policy": p,
                    "v_net_day": vnet,
                    "v_net_per_hr": vnet / 24.0,
                    "swaps": int(sw),
                    "cov_pct": 100.0 * pickups / float(y.sum()),
                }
            )
    return rows


def _compute_contrasts(df: pd.DataFrame, group_cols: list[str]) -> pd.DataFrame:
    pairs = [
        ("Joint_Plugin", "Myopic_Plugin"),
        ("Joint_DiagL1", "Joint_Plugin"),
        ("Joint_DiagL1", "Joint_TunedFee"),
        ("Joint_DiagL1", "Myopic_SigmaBuf"),
    ]
    rows: list[dict[str, Any]] = []
    for keys, g in df.groupby(group_cols, sort=True):
        if not isinstance(keys, tuple):
            keys = (keys,)
        base = dict(zip(group_cols, keys))
        piv = g.pivot(index="origin", columns="policy", values="v_net_per_hr").sort_index()
        if "Static_24h" in piv.columns and "Cap_Oracle" in piv.columns:
            headroom = float((piv["Cap_Oracle"] - piv["Static_24h"]).mean())
        else:
            headroom = float("nan")
        for pa, pb in pairs:
            if pa not in piv.columns or pb not in piv.columns:
                continue
            res = paired_mbb_diff(piv[pa].to_numpy(dtype=float), piv[pb].to_numpy(dtype=float))
            rows.append(
                {
                    **base,
                    "contrast": f"{pa} - {pb}",
                    "diff_per_hr": res["mean_diff"],
                    "ci_lo": res["ci_lo"],
                    "ci_hi": res["ci_hi"],
                    "p_two_sided": res["p_two_sided"],
                    "headroom_pct_gain": (100.0 * res["mean_diff"] / headroom) if (np.isfinite(headroom) and headroom > 1e-9) else float("nan"),
                }
            )
    return pd.DataFrame(rows)


def _slim_bundles(bundles: list[dict]) -> list[dict]:
    """Keep only fields needed by Exp 3 so IPC pickles stay tiny (drop 28x24x263 residuals)."""
    return [{"origin": b["origin"], "w": b["w"], "y": b["y"], "sigma": b["sigma"]} for b in bundles]


def main() -> None:
    t0 = time.perf_counter()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    t_start, t_end = pd.Timestamp("2025-05-01"), pd.Timestamp("2025-07-01")
    q3_start, q3_end = pd.Timestamp("2025-07-01"), pd.Timestamp("2025-10-01")
    q26_start, q26_end = pd.Timestamp("2026-07-01"), pd.Timestamp("2026-10-01")

    print("[Exp3] Loading NYC 2025 & NYC 2026 panels...", flush=True)
    daily25 = {svc: load_nyc_2025_daily(svc) for svc in ("HVFHV", "Yellow")}
    daily26 = {svc: load_nyc_2026_daily(svc) for svc in ("HVFHV", "Yellow")}

    # Build Tuning bundles (May-Jun 2025, 61 days) and kappa grids.
    kappa_grids: dict[str, list[float]] = {}
    kappa_stats: dict[str, dict[str, float]] = {}
    mean_profiles_25: dict[str, np.ndarray] = {}
    tuning_bundles: dict[tuple[str, int], list[dict]] = {}
    for svc in ("HVFHV", "Yellow"):
        t_days = [d for d in sorted(daily25[svc]) if t_start <= d < t_end]
        assert len(t_days) == 61
        mean_profiles_25[svc] = np.mean([daily25[svc][d] for d in t_days], axis=0)
        for lag in (1, 7, 14):
            tuning_bundles[(svc, lag)] = _slim_bundles(build_causal_bundles(daily25[svc], t_days, lag_days=lag, m_window=28))
        kgrid, kstats = _make_kappa_grid_from_tuning(tuning_bundles[(svc, 14)])
        kappa_grids[svc] = kgrid
        kappa_stats[svc] = kstats
        print(f"  {svc} kappa grid (from May-Jun 2025): {kgrid}", flush=True)

    # 1. Tuning strictly on May-Jun 2025
    tune_tasks = [
        (svc, lag, kap, kappa_stats[svc]["q50"], tuning_bundles[(svc, lag)])
        for svc in ("HVFHV", "Yellow")
        for lag in (1, 7, 14)
        for kap in kappa_grids[svc]
    ]
    print(f"[Exp3] Tuning {len(tune_tasks)} (service, lag, kappa) combos on May-Jun 2025 ({WORKERS}w)...", flush=True)
    locked_rows: list[dict[str, Any]] = []
    done_t = 0
    with ProcessPoolExecutor(max_workers=WORKERS) as ex:
        futs = [ex.submit(_tune_one_combo, t) for t in tune_tasks]
        for fut in as_completed(futs):
            locked_rows.append(fut.result())
            done_t += 1
            if done_t % 7 == 0 or done_t == len(tune_tasks):
                print(f"  [Exp3 tune {done_t:2d}/{len(tune_tasks)} | {time.perf_counter()-t0:5.1f}s]", flush=True)
    locked_rows.sort(key=lambda r: (r["service"], r["lag"], r["kappa"]))
    locked_map = {(r["service"], r["lag"], r["kappa"]): r for r in locked_rows}
    (OUT_DIR / "exp3_tuning_lock.json").write_text(
        json.dumps({"kappa_grids": kappa_grids, "kappa_stats": kappa_stats, "locked_params": locked_rows}, indent=2),
        encoding="utf-8",
    )
    print(f"[Exp3] Tuning locked in {time.perf_counter()-t0:.1f}s -> exp3_tuning_lock.json", flush=True)

    # 2. Primary Q3/2025 (lags 1, 7, 14) + Secondary Q3/2026 (lag 14)
    eval_tasks: list[tuple[Any, ...]] = []
    q3_bundles25: dict[tuple[str, int], list[dict]] = {}
    for svc in ("HVFHV", "Yellow"):
        q_days = [d for d in sorted(daily25[svc]) if q3_start <= d < q3_end]
        assert len(q_days) == 92
        for lag in (1, 7, 14):
            q3_bundles25[(svc, lag)] = _slim_bundles(build_causal_bundles(daily25[svc], q_days, lag_days=lag, m_window=28))
        for kap in kappa_grids[svc]:
            sh_sched = _build_static_hourly_schedule(mean_profiles_25[svc], kap)
            for lag in (1, 7, 14):
                eval_tasks.append(("Q3_2025", svc, lag, kap, locked_map[(svc, lag, kap)], q3_bundles25[(svc, lag)], sh_sched))
            q26_days = [d for d in sorted(daily26[svc]) if q26_start <= d < q26_end]
            assert len(q26_days) == 92
            q26_b = _slim_bundles(build_causal_bundles(daily26[svc], q26_days, lag_days=14, m_window=28))
            eval_tasks.append(("Q3_2026", svc, 14, kap, locked_map[(svc, 14, kap)], q26_b, sh_sched))

    print(f"[Exp3] Evaluating {len(eval_tasks)} (split, service, lag, kappa) combos ({WORKERS}w)...", flush=True)
    eval_rows: list[dict[str, Any]] = []
    done = 0
    with ProcessPoolExecutor(max_workers=WORKERS) as ex:
        futs = [ex.submit(_eval_one_combo, t) for t in eval_tasks]
        for fut in as_completed(futs):
            eval_rows.extend(fut.result())
            done += 1
            if done % 14 == 0 or done == len(eval_tasks):
                print(f"  [Exp3 eval {done:2d}/{len(eval_tasks)} | {time.perf_counter()-t0:5.1f}s]", flush=True)

    eval_df = pd.DataFrame(eval_rows).sort_values(["split", "service", "lag", "kappa", "origin", "policy"]).reset_index(drop=True)
    eval_df.to_csv(OUT_DIR / "exp3_daily_results.csv", index=False)

    # 3. Continuous 2,208h Rolling Horizon Check (Q3/2025, lag=14)
    roll_tasks = [
        (svc, kap, locked_map[(svc, 14, kap)], q3_bundles25[(svc, 14)])
        for svc in ("HVFHV", "Yellow")
        for kap in kappa_grids[svc]
    ]
    print(f"[Exp3] Running continuous 2,208h rolling check ({len(roll_tasks)} combos, {WORKERS}w)...", flush=True)
    roll_rows: list[dict[str, Any]] = []
    with ProcessPoolExecutor(max_workers=WORKERS) as ex:
        futs = [ex.submit(_eval_rolling_2208h, t) for t in roll_tasks]
        for fut in as_completed(futs):
            roll_rows.extend(fut.result())
    roll_df = pd.DataFrame(roll_rows).sort_values(["service", "kappa", "origin", "policy"]).reset_index(drop=True)
    roll_df.to_csv(OUT_DIR / "exp3_rolling_2208h_daily.csv", index=False)

    # Aggregate summary table with % Headroom (Static_24h -> Cap_Oracle)
    sum_rows: list[dict[str, Any]] = []
    for (split, svc, lag, kap), g in eval_df.groupby(["split", "service", "lag", "kappa"], sort=True):
        s24 = float(g[g["policy"] == "Static_24h"]["v_net_per_hr"].mean())
        co = float(g[g["policy"] == "Cap_Oracle"]["v_net_per_hr"].mean())
        denom = co - s24
        for pol, gp in g.groupby("policy"):
            mv = float(gp["v_net_per_hr"].mean())
            sum_rows.append(
                {
                    "split": split,
                    "service": svc,
                    "lag": int(lag),
                    "kappa": float(kap),
                    "policy": pol,
                    "mean_v_net_per_hr": mv,
                    "headroom_pct": (100.0 * (mv - s24) / denom) if denom > 1e-9 else float("nan"),
                    "mean_cov_pct": float(gp["cov_pct"].mean()),
                    "mean_swaps_per_day": float(gp["swaps"].mean()),
                }
            )
    sum_df = pd.DataFrame(sum_rows)
    sum_df.to_csv(OUT_DIR / "exp3_matrix_summary.csv", index=False)

    contrasts_eval = _compute_contrasts(eval_df, ["split", "service", "lag", "kappa"])
    contrasts_roll = _compute_contrasts(roll_df, ["split", "service", "lag", "kappa"])
    contrasts_df = pd.concat([contrasts_eval, contrasts_roll], ignore_index=True)
    contrasts_df.to_csv(OUT_DIR / "exp3_contrasts_mbb7.csv", index=False)

    # Markdown report
    def _tbl_matrix(sub_sum: pd.DataFrame, sub_con: pd.DataFrame, title: str) -> list[str]:
        out = [f"## {title}", "", "| Service | `κ` | Static-24h | Stat-Hr | Myopic-PI | Myopic-Fee | Myopic-σ | Joint-PI | Joint-Fee | Joint-DiagL1 | Cap-Oracle | `JPI - MPI` (`p`) | `JDiag - JPI` (`p`) | `JDiag - JFee` (`p`) |",
               "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
        for (svc, kap), g in sub_sum.groupby(["service", "kappa"], sort=True):
            pm = {r["policy"]: r["mean_v_net_per_hr"] for _, r in g.iterrows()}
            def _fc(cname: str) -> str:
                cc = sub_con[(sub_con["service"] == svc) & (sub_con["kappa"] == kap) & (sub_con["contrast"] == cname)]
                if len(cc) == 0:
                    return "—"
                r = cc.iloc[0]
                return f"{r['diff_per_hr']:+.2f} (`{r['p_two_sided']:.3f}`)"
            out.append(
                f"| `{svc}` | {kap:.1f} | {pm.get('Static_24h', float('nan')):.1f} | {pm.get('Static_Hourly', float('nan')):.1f} | "
                f"{pm.get('Myopic_Plugin', float('nan')):.1f} | {pm.get('Myopic_TunedFee', float('nan')):.1f} | {pm.get('Myopic_SigmaBuf', float('nan')):.1f} | "
                f"{pm.get('Joint_Plugin', float('nan')):.1f} | {pm.get('Joint_TunedFee', float('nan')):.1f} | **{pm.get('Joint_DiagL1', float('nan')):.1f}** | "
                f"{pm.get('Cap_Oracle', float('nan')):.1f} | {_fc('Joint_Plugin - Myopic_Plugin')} | "
                f"{_fc('Joint_DiagL1 - Joint_Plugin')} | {_fc('Joint_DiagL1 - Joint_TunedFee')} |"
            )
        out.append("")
        return out

    lines = [
        "# Experiment 3 Results Summary — V9.5 (`C3`: 2×3 Regularized Matrix, Rolling 2,208h, Q3/2026)",
        "",
        f"- **Runtime:** `{time.perf_counter()-t0:.1f}s` | All TU guards enforced (`kappa + delta >= 0`, `lambda >= 0`, 0 fractional vertices, 0 self-swaps).",
        f"- **Tuning split:** strictly `May–Jun 2025` (`N = 61` days). Evaluation: `Q3/2025` (`N = 92`) & zero-shot `Q3/2026` (`N = 92`).",
        f"- **Kappa grids:** HVFHV `{kappa_grids['HVFHV']}` | Yellow `{kappa_grids['Yellow']}`.",
        "- **Values shown:** mean realized net value `V_real(κ) / 24` in **pickups/hour**; MBB-7d two-sided `p`-values over all `N = 92` days.",
        "",
    ]
    lines += _tbl_matrix(
        sum_df[(sum_df["split"] == "Q3_2025") & (sum_df["lag"] == 14)],
        contrasts_eval[(contrasts_eval["split"] == "Q3_2025") & (contrasts_eval["lag"] == 14)],
        "1. Primary Matrix — `NYC Q3/2025`, `lag = 14` (`N = 92` days, pickups/hour)",
    )
    # Compact Rolling 2,208h table
    r_sum_rows = []
    for (svc, kap), g in roll_df.groupby(["service", "kappa"], sort=True):
        for pol, gp in g.groupby("policy"):
            r_sum_rows.append({"service": svc, "kappa": kap, "policy": pol, "mean_v_net_per_hr": float(gp["v_net_per_hr"].mean())})
    r_sum_df = pd.DataFrame(r_sum_rows)
    lines += _tbl_matrix(r_sum_df, contrasts_roll, "2. Continuous `2,208`-Hour Rolling Horizon — `NYC Q3/2025`, `lag = 14` (pickups/hour)")
    lines += _tbl_matrix(
        sum_df[(sum_df["split"] == "Q3_2026") & (sum_df["lag"] == 14)],
        contrasts_eval[(contrasts_eval["split"] == "Q3_2026") & (contrasts_eval["lag"] == 14)],
        "3. Multi-Year Zero-Shot Replication — `NYC Q3/2026`, `lag = 14` (`N = 92` days, pickups/hour)",
    )
    # Lag sensitivity highlight at q50 kappa
    lines += ["## 4. Lag Sensitivity on `Q3/2025` at Median `κ = q50`", "",
              "| Service | Lag | `κ` | `Myopic-PI` | `Joint-PI` | `Joint-Fee` | `Joint-DiagL1` | `JPI - MPI` (`p`) | `JDiag - JPI` (`p`) |",
              "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for svc in ("HVFHV", "Yellow"):
        k50 = kappa_grids[svc][2]
        for lag in (1, 7, 14):
            gs = sum_df[(sum_df["split"] == "Q3_2025") & (sum_df["service"] == svc) & (sum_df["lag"] == lag) & (sum_df["kappa"] == k50)]
            gc = contrasts_eval[(contrasts_eval["split"] == "Q3_2025") & (contrasts_eval["service"] == svc) & (contrasts_eval["lag"] == lag) & (contrasts_eval["kappa"] == k50)]
            pm = {r["policy"]: r["mean_v_net_per_hr"] for _, r in gs.iterrows()}
            c1 = gc[gc["contrast"] == "Joint_Plugin - Myopic_Plugin"].iloc[0]
            c2 = gc[gc["contrast"] == "Joint_DiagL1 - Joint_Plugin"].iloc[0]
            lines.append(
                f"| `{svc}` | {lag} | {k50:.1f} | {pm['Myopic_Plugin']:.1f} | {pm['Joint_Plugin']:.1f} | "
                f"{pm['Joint_TunedFee']:.1f} | **{pm['Joint_DiagL1']:.1f}** | "
                f"{c1['diff_per_hr']:+.2f} (`{c1['p_two_sided']:.3f}`) | {c2['diff_per_hr']:+.2f} (`{c2['p_two_sided']:.3f}`) |"
            )

    REPORT_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"[Exp3] ALL DONE in {time.perf_counter()-t0:.1f}s -> {REPORT_PATH}", flush=True)


if __name__ == "__main__":
    main()
