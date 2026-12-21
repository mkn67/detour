#!/usr/bin/env python3
"""Run Pha G2: OpLoss-DRO + 7 baselines on HVFHV & Yellow Benchmark (n=92 each).

STRICT GOVERNANCE:
  1. Refuses to run unless git tag `v8-protocol-frozen` exists AND SHA-256 of
     `chapters/05_conclusion_future_work/alternative_paper/v8/PROTOCOL_V8.md`
     matches `chapters/05_conclusion_future_work/alternative_paper/v8/protocol_freeze.sha256`.
  2. Uses ONLY frozen Tuning-only parameters from `g2_tuning_freeze/tuning_freeze_summary.json`.
  3. Labels ALL OpLoss-DRO Benchmark results `Exploratory / Post-hoc` (since OpLoss-DRO
     was designed after inspecting V5-V7 results on these NYC Benchmark sets).
  4. Uses purely additive residuals e_add = y - y_hat (no M1/M2).
  5. Reports Per-Service Matched-Churn and Zero-Shot Transfer (HVFHV -> Yellow) separately.
  6. Does NOT modify v5/, v6/, v7/, or main.tex.
"""
from __future__ import annotations

import concurrent.futures
import hashlib
import json
import multiprocessing as mp
import os
import subprocess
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
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "scripts/chapter_05/alternative_paper/v3"))

import decision_certified  # noqa: E402
from oploss_dro_milp import (  # noqa: E402
    build_f2_bundles,
    compute_ex_ante_error_penalty,
    compute_ex_ante_oploss_penalty,
    load_panel_strict_window,
    solve_risk_milp,
)
from stable_topk import metrics_v8 as m8  # noqa: E402

PROTOCOL_PATH = ROOT / "chapters/05_conclusion_future_work/alternative_paper/v8/PROTOCOL_V8.md"
PROTOCOL_HASH_PATH = ROOT / "chapters/05_conclusion_future_work/alternative_paper/v8/protocol_freeze.sha256"
TUNING_SUMMARY_PATH = ROOT / "data/benchmarks/alternative_pickup_hotspots/v8/g2_tuning_freeze/tuning_freeze_summary.json"
OUT = ROOT / "data/benchmarks/alternative_pickup_hotspots/v8/g2_oploss_dro"
CKPT_DIR = OUT / "daily_checkpoints"

PANELS = {
    "HVFHV": str(ROOT / "dist/compact_panels/hvfhv_2026_01_09_panel.parquet"),
    "Yellow": str(ROOT / "dist/compact_panels/yellow_2026_01_09_panel.parquet"),
}

K = 10
CAP = 2
M_SCEN = 28
RHO_DRO = 0.25 / 0.75  # 1/3 exactly for beta=0.25
EVIDENCE_TIER = "Exploratory / Post-hoc"


def _verify_protocol_freeze() -> str:
    if not PROTOCOL_PATH.exists() or not PROTOCOL_HASH_PATH.exists():
        raise RuntimeError("Missing PROTOCOL_V8.md or protocol_freeze.sha256 — freeze protocol BEFORE running G2!")
    tag_out = subprocess.check_output(["git", "tag", "-l", "v8-protocol-frozen"], cwd=str(ROOT), text=True).strip()
    if tag_out != "v8-protocol-frozen":
        raise RuntimeError("Git tag `v8-protocol-frozen` is missing — cannot run G2!")
    actual_sha = hashlib.sha256(PROTOCOL_PATH.read_bytes()).hexdigest()
    recorded = PROTOCOL_HASH_PATH.read_text().strip().split()[0]
    if actual_sha != recorded:
        raise RuntimeError(f"PROTOCOL_V8.md SHA-256 mismatch: actual={actual_sha} recorded={recorded}")
    return actual_sha


def _eval_day(task: tuple[dict[str, Any], str, str, float, bool]) -> dict[str, Any]:
    bundle, service, policy, param, audit_outer = task
    w = bundle["w"]
    y = bundle["y"]
    res = bundle["res_by_m"][M_SCEN]
    sig = m8.compute_sigma_l1(res)
    init = m8.select_topk_stable(w[0], K)
    g_sched = decision_certified.greedy(w, K, CAP, initial=init)
    b_sw = int(m8.transition_counts(g_sched)["b_sw_total"])

    certified = True
    timed_out = False
    no_incumbent = False
    fallback_active30 = False
    gap = 0.0
    runtime = 0.0
    nodes = 0

    if policy == "Greedy":
        sched = g_sched
    elif policy == "Nominal":
        out = solve_risk_milp(w, res, K, CAP, b_sw, init, mode="nominal", time_limit=60.0, active_top_n=None)
        sched, certified, timed_out, gap, runtime, nodes = (
            out["schedule"], out["certified"], out["timed_out"], out["gap"], out["runtime"], out["nodes"]
        )
    elif policy == "MCF-ConstCost":
        out = solve_risk_milp(w, res, K, CAP, b_sw, init, mode="const_cost", gamma=param, time_limit=60.0, active_top_n=None)
        sched, certified, timed_out, gap, runtime, nodes = (
            out["schedule"], out["certified"], out["timed_out"], out["gap"], out["runtime"], out["nodes"]
        )
    elif policy == "MCF-PureDiagL1":
        out = solve_risk_milp(w, res, K, CAP, b_sw, init, mode="error_dro", lam=param, beta=1.0, time_limit=60.0, active_top_n=None)
        sched, certified, timed_out, gap, runtime, nodes = (
            out["schedule"], out["certified"], out["timed_out"], out["gap"], out["runtime"], out["nodes"]
        )
    elif policy == "Error-DRO":
        out = solve_risk_milp(w, res, K, CAP, b_sw, init, mode="error_dro", lam=param, beta=0.25, time_limit=120.0, active_top_n=None)
        if out["schedule"] is None:
            fallback_active30 = True
            out = solve_risk_milp(w, res, K, CAP, b_sw, init, mode="error_dro", lam=param, beta=0.25, time_limit=60.0, active_top_n=30)
        sched, certified, timed_out, gap, runtime, nodes = (
            out["schedule"], (out["certified"] and not fallback_active30), (out["timed_out"] or fallback_active30),
            out["gap"], out["runtime"], out["nodes"]
        )
    elif policy == "OpLoss-b0":
        out = solve_risk_milp(w, res, K, CAP, b_sw, init, mode="oploss_dro", lam=param, beta=0.0, time_limit=120.0, active_top_n=None)
        if out["schedule"] is None:
            fallback_active30 = True
            out = solve_risk_milp(w, res, K, CAP, b_sw, init, mode="oploss_dro", lam=param, beta=0.0, time_limit=60.0, active_top_n=30)
        sched, certified, timed_out, gap, runtime, nodes = (
            out["schedule"], (out["certified"] and not fallback_active30), (out["timed_out"] or fallback_active30),
            out["gap"], out["runtime"], out["nodes"]
        )
    elif policy == "OpLoss-DRO":
        out = solve_risk_milp(w, res, K, CAP, b_sw, init, mode="oploss_dro", lam=param, beta=0.25, time_limit=120.0, active_top_n=None)
        if out["schedule"] is None:
            fallback_active30 = True
            out = solve_risk_milp(w, res, K, CAP, b_sw, init, mode="oploss_dro", lam=param, beta=0.25, time_limit=60.0, active_top_n=30)
        sched, certified, timed_out, gap, runtime, nodes = (
            out["schedule"], (out["certified"] and not fallback_active30), (out["timed_out"] or fallback_active30),
            out["gap"], out["runtime"], out["nodes"]
        )
    elif policy == "sigma-Hysteresis":
        t0 = time.perf_counter()
        sched = m8.sigma_hysteresis_greedy(w, sig, K, CAP, init, kappa=param, budget=b_sw)
        runtime = time.perf_counter() - t0
    else:
        raise ValueError(f"Unknown policy={policy}")

    if sched is None:
        sched = g_sched
        certified = False
        timed_out = True
        no_incumbent = True

    pred_err_downside = compute_ex_ante_error_penalty(
        sched, res, 0.25 if policy in {"Error-DRO", "OpLoss-DRO"} else (1.0 if policy == "MCF-PureDiagL1" else 0.0)
    )
    pred_op_downside = compute_ex_ante_oploss_penalty(
        sched, w, res, 0.25 if policy == "OpLoss-DRO" else 0.0
    )
    dm = m8.daily_metrics(sched, y, forecast=w, pred_error_downside=pred_err_downside)
    dm["pred_op_downside"] = pred_op_downside

    outer_rows = []
    if audit_outer:
        rho = RHO_DRO if policy == "OpLoss-DRO" else 0.0
        diff = sched[1:].astype(np.float64) - sched[:-1].astype(np.float64)
        swaps_t = m8.transition_counts(sched)["swaps_per_hour"]
        for t_idx in range(23):
            t = t_idx + 1
            ob = m8.compute_restricted_oploss_lower_bound(w[t], res[:, t, :], sig[t], diff[t_idx], rho=rho)
            outer_rows.append(
                {
                    "service": service,
                    "policy": policy,
                    "origin": bundle["origin"],
                    "hour": t,
                    "is_active_hour": int(swaps_t[t_idx] > 0),
                    "swaps_t": int(swaps_t[t_idx]),
                    "rho": float(rho),
                    "rho_min": float(ob["rho_min"]),
                    "feasible": int(ob["feasible"]),
                    "unrestricted_value": float(ob["unrestricted_value"]),
                    "restricted_lower_bound": float(ob["restricted_value"]),
                    "gap_unrest_minus_rest_lb": float(ob["gap_unrest_minus_rest"]),
                    "bound_label": ob["label"],
                    "evidence_tier": EVIDENCE_TIER,
                }
            )

    row = {
        "service": service,
        "policy": policy,
        "origin": bundle["origin"],
        "param": float(param),
        "b_sw_cap": int(b_sw),
        **dm,
        "certified": int(certified),
        "timed_out": int(timed_out),
        "no_incumbent": int(no_incumbent),
        "fallback_active30": int(fallback_active30),
        "g_opt": float(gap),
        "T_comp_s": float(runtime),
        "bb_nodes": int(nodes),
        "evidence_tier": EVIDENCE_TIER,
    }
    return {"daily": row, "outer": outer_rows}


def _aggregate_policy(df: pd.DataFrame, *, eval_mode: str, param_source: str, s_target: float) -> dict[str, Any]:
    n_days = len(df)
    tot_pick = float(df["total_pickups"].sum())
    sel_pick = float(df["selected_pickups"].sum())
    cov_pct = 100.0 * sel_pick / tot_pick
    tot_swaps = float(df["swaps_total"].sum())
    tot_loss = float(df["total_loss"].sum())
    mean_swaps = float(df["swaps_total"].mean())
    active_df = df[df["n_active_hours"] > 0]
    n_zero = int((df["is_zero_swap_day"] == 1).sum())
    real_err = float(df["real_err_downside"].sum())
    pred_err = float(df["pred_err_downside"].sum())
    pred_op = float(df["pred_op_downside"].sum())
    tot_active_h = float(df["n_active_hours"].sum())
    tot_neg_h = float(df["neg_hours"].sum())
    return {
        "eval_mode": eval_mode,
        "param_source": param_source,
        "service": str(df["service"].iloc[0]),
        "policy": str(df["policy"].iloc[0]),
        "param": float(df["param"].iloc[0]),
        "n_days": int(n_days),
        "s_target": float(s_target),
        "mean_swaps_per_day": mean_swaps,
        "mean_sym_diff_churn_per_day": 2.0 * mean_swaps,
        "n_zero_swap_days": n_zero,
        "pooled_cov_pct": cov_pct,
        "mean_D_d_all23": float(df["D_d"].mean()),
        "mean_D_active_excl_zero_days": float(active_df["D_active"].mean()) if len(active_df) > 0 else float("nan"),
        "pooled_loss_per_swap": (tot_loss / tot_swaps) if tot_swaps > 0 else float("nan"),
        "neg_all23_pct": 100.0 * tot_neg_h / (23.0 * n_days),
        "neg_cond_active_pct": (100.0 * tot_neg_h / tot_active_h) if tot_active_h > 0 else float("nan"),
        "CalRatio_err": (pred_err / real_err) if real_err > 0 else float("nan"),
        "CalRatio_op_vs_loss": (pred_op / tot_loss) if tot_loss > 0 else float("nan"),
        "n_certified": int(df["certified"].sum()),
        "n_timed_out": int(df["timed_out"].sum()),
        "n_fallback_active30": int(df["fallback_active30"].sum()),
        "n_no_incumbent": int(df["no_incumbent"].sum()),
        "median_T_comp_s": float(df["T_comp_s"].median()),
        "max_T_comp_s": float(df["T_comp_s"].max()),
        "max_g_opt": float(df["g_opt"].dropna().max()) if df["g_opt"].notna().any() else float("nan"),
        "day92_D_d": float(df.sort_values("origin").iloc[-1]["D_d"]),
        "day92_cov_pct": float(df.sort_values("origin").iloc[-1]["coverage_pct"]),
        "evidence_tier": EVIDENCE_TIER,
    }


def _run_or_load(
    pool: concurrent.futures.ProcessPoolExecutor,
    bundles: list[dict],
    service: str,
    policy: str,
    param: float,
    tag: str,
    *,
    audit_outer: bool = False,
) -> tuple[pd.DataFrame, list[dict]]:
    CKPT_DIR.mkdir(parents=True, exist_ok=True)
    d_path = CKPT_DIR / f"{tag}_daily.csv"
    o_path = CKPT_DIR / f"{tag}_outer.csv"
    if d_path.exists() and (not audit_outer or o_path.exists()):
        df_d = pd.read_csv(d_path)
        if len(df_d) == len(bundles):
            outer = pd.read_csv(o_path).to_dict("records") if audit_outer else []
            print(f"  [CKPT] Loaded {tag} ({len(df_d)} days)", flush=True)
            return df_d, outer
    t0 = time.perf_counter()
    tasks = [(b, service, policy, param, audit_outer) for b in bundles]
    out = list(pool.map(_eval_day, tasks))
    df_d = pd.DataFrame([r["daily"] for r in out]).sort_values("origin").reset_index(drop=True)
    df_d.to_csv(d_path, index=False)
    outer = [row for r in out for row in r["outer"]]
    if audit_outer:
        pd.DataFrame(outer).to_csv(o_path, index=False)
    print(
        f"  [DONE] {tag:34s} swaps={df_d['swaps_total'].mean():.2f} "
        f"cov={100*df_d['selected_pickups'].sum()/df_d['total_pickups'].sum():.4f}% "
        f"D={df_d['D_d'].mean():.3f} cert={int(df_d['certified'].sum())}/{len(df_d)} "
        f"fb30={int(df_d['fallback_active30'].sum())} ({time.perf_counter()-t0:.1f}s)",
        flush=True,
    )
    return df_d, outer


def main() -> None:
    proto_sha = _verify_protocol_freeze()
    print(f"Verified PROTOCOL_V8.md SHA-256={proto_sha} & git tag=v8-protocol-frozen", flush=True)
    tuning = json.loads(TUNING_SUMMARY_PATH.read_text())
    OUT.mkdir(parents=True, exist_ok=True)

    ctx = mp.get_context("spawn")
    daily_store: dict[tuple[str, str, str], pd.DataFrame] = {}
    master_rows: list[dict[str, Any]] = []
    outer_all: list[dict[str, Any]] = []

    with concurrent.futures.ProcessPoolExecutor(max_workers=10, mp_context=ctx) as pool:
        for srv, path in PANELS.items():
            daily = load_panel_strict_window(path, "2026-05-01", "2026-10-01")
            origins = [d for d in sorted(daily) if pd.Timestamp("2026-07-01") <= d < pd.Timestamp("2026-10-01")]
            assert len(origins) == 92, f"{srv}: expected 92 Benchmark days, got {len(origins)}"
            assert origins[0] == pd.Timestamp("2026-07-01") and origins[-1] == pd.Timestamp("2026-09-30")
            bundles = build_f2_bundles(daily, origins, m_windows=(M_SCEN,))
            s_info = tuning["services"][srv]
            s_target = float(s_info["s_target_swaps_per_day"])
            print(f"\n=== [{srv}] Benchmark 2026-07-01..2026-09-30 (n=92, s_target={s_target}) ===", flush=True)

            # Per-service Matched-Churn (8 policies)
            spec = [
                ("Greedy", 0.0, False),
                ("Nominal", 0.0, False),
                ("MCF-ConstCost", float(s_info["chosen_params"]["MCF-ConstCost"]["param_value"]), False),
                ("MCF-PureDiagL1", float(s_info["chosen_params"]["MCF-PureDiagL1"]["param_value"]), False),
                ("Error-DRO", float(s_info["chosen_params"]["Error-DRO"]["param_value"]), False),
                ("OpLoss-b0", float(s_info["chosen_params"]["OpLoss-b0"]["param_value"]), True),
                ("sigma-Hysteresis", float(s_info["chosen_params"]["sigma-Hysteresis"]["param_value"]), False),
                ("OpLoss-DRO", float(s_info["chosen_params"]["OpLoss-DRO"]["param_value"]), True),
            ]
            for pol, pval, do_outer in spec:
                df_d, outer = _run_or_load(
                    pool, bundles, srv, pol, pval, f"matched_{srv}_{pol}", audit_outer=do_outer
                )
                daily_store[("matched", srv, pol)] = df_d
                outer_all.extend(outer)
                master_rows.append(
                    _aggregate_policy(df_d, eval_mode="matched_per_service", param_source=f"{srv}_Tuning", s_target=s_target)
                )

            # Zero-Shot Transfer: HVFHV frozen params applied unchanged to Yellow
            if srv == "Yellow":
                hv_info = tuning["services"]["HVFHV"]
                hv_target = float(hv_info["s_target_swaps_per_day"])
                print("\n=== [Yellow ZERO-SHOT] HVFHV Tuning params transferred unchanged ===", flush=True)
                for pol in ("MCF-ConstCost", "MCF-PureDiagL1", "Error-DRO", "OpLoss-b0", "sigma-Hysteresis", "OpLoss-DRO"):
                    pval = float(hv_info["chosen_params"][pol]["param_value"])
                    df_d, _ = _run_or_load(
                        pool, bundles, "Yellow", pol, pval, f"zeroshot_Yellow_{pol}", audit_outer=False
                    )
                    daily_store[("zeroshot", "Yellow", pol)] = df_d
                    master_rows.append(
                        _aggregate_policy(
                            df_d, eval_mode="zero_shot_hvfhv_to_yellow", param_source="HVFHV_Tuning", s_target=hv_target
                        )
                    )

    master_df = pd.DataFrame(master_rows)
    master_df.to_csv(OUT / "g2_master_results.csv", index=False)
    outer_df = pd.DataFrame(outer_all)
    outer_df.to_csv(OUT / "g2_outer_bound_audit.csv", index=False)

    # --- Global Holm-8 family (4 HVFHV + 4 Yellow, Per-Service Matched-Churn) ---
    opponents = ["Error-DRO", "MCF-ConstCost", "MCF-PureDiagL1", "sigma-Hysteresis"]
    contrast_rows = []
    for srv in ("HVFHV", "Yellow"):
        s_info = tuning["services"][srv]
        s_target = float(s_info["s_target_swaps_per_day"])
        tau_srv = float(s_info["tau_srv_5pct_D_d"])
        delta_d_srv = float(s_info["delta_D_ni_sigma_hyst_5pct"])
        df_op = daily_store[("matched", srv, "OpLoss-DRO")].sort_values("origin").reset_index(drop=True)
        for opp in opponents:
            df_opp = daily_store[("matched", srv, opp)].sort_values("origin").reset_index(drop=True)
            assert (df_op["origin"] == df_opp["origin"]).all()
            diff_D = (df_op["D_d"] - df_opp["D_d"]).to_numpy(dtype=np.float64)
            diff_cov_pp = (
                100.0 * (df_op["selected_pickups"] - df_opp["selected_pickups"]) / df_op["total_pickups"]
            ).to_numpy(dtype=np.float64)
            pooled_cov_diff = (
                100.0 * df_op["selected_pickups"].sum() / df_op["total_pickups"].sum()
                - 100.0 * df_opp["selected_pickups"].sum() / df_opp["total_pickups"].sum()
            )
            mc = m8.matched_churn_status(
                float(df_op["swaps_total"].mean()), float(df_opp["swaps_total"].mean()), s_target, tol=1.0
            )
            # Primary window 1..91 (indices 0:91)
            d91 = diff_D[:91]
            c91 = diff_cov_pp[:91]
            b7 = m8.mbb_paired_stats(d91, block_length=7, n_boot=10000, seed=20261221)
            b5 = m8.mbb_paired_stats(d91, block_length=5, n_boot=10000, seed=20261221)
            b10 = m8.mbb_paired_stats(d91, block_length=10, n_boot=10000, seed=20261221)
            b14 = m8.mbb_paired_stats(d91, block_length=14, n_boot=10000, seed=20261221)
            w92 = m8.mbb_paired_stats(diff_D, block_length=7, n_boot=10000, seed=20261221)
            w2_92 = m8.mbb_paired_stats(diff_D[1:], block_length=7, n_boot=10000, seed=20261221)
            sf13 = m8.weekly_sign_flip_p(diff_D, n_full_weeks=13)

            if opp == "sigma-Hysteresis":
                p_cov_sup = m8.mbb_paired_stats(c91, block_length=7, n_boot=10000, seed=20261221)["p_gt0"]
                ni_d = m8.mbb_ni_pvalue(d91, delta_d_srv, direction="upper", block_length=7, n_boot=10000, seed=20261221)
                p_primary = max(p_cov_sup, ni_d["p_ni"])
                test_type = "IUT: max(p_Cov-sup, p_D-NI)"
                d_ni_bound95 = ni_d["bound_95_1s"]
                p_d_ni_val = ni_d["p_ni"]
                p_cov_sup_val = p_cov_sup
            else:
                p_primary = b7["p_lt0"]  # One-sided H1: D_OpLoss < D_opp
                test_type = "MBB-7 one-sided (D_OpLoss < D_opp)"
                d_ni_bound95 = float("nan")
                p_d_ni_val = float("nan")
                p_cov_sup_val = float("nan")

            contrast_rows.append(
                {
                    "service": srv,
                    "opponent": opp,
                    "test_type": test_type,
                    "primary_window": "1..91 (13x7+1)",
                    "mean_diff_D_1_91": float(d91.mean()),
                    "ci95_lo_b7": b7["ci95_lo"],
                    "ci95_hi_b7": b7["ci95_hi"],
                    "p_raw_primary": float(p_primary),
                    "p_cov_sup_mbb7": p_cov_sup_val,
                    "p_D_ni_mbb7": p_d_ni_val,
                    "bound95_1s_D_diff": d_ni_bound95,
                    "delta_D_ni_margin": delta_d_srv if opp == "sigma-Hysteresis" else float("nan"),
                    "tau_srv_5pct_D_d": tau_srv,
                    "meets_5pct_practical_reduction": int((-float(d91.mean())) >= tau_srv),
                    "mean_diff_D_1_92": float(diff_D.mean()),
                    "p_mbb7_b5_1s": b5["p_lt0"],
                    "p_mbb7_b10_1s": b10["p_lt0"],
                    "p_mbb7_b14_1s": b14["p_lt0"],
                    "p_mbb7_1_92_1s": w92["p_lt0"],
                    "p_mbb7_2_92_1s": w2_92["p_lt0"],
                    "p_signflip_13w_supp_2s": sf13["p_two_sided"],
                    "mean_diff_cov_pp_1_91": float(c91.mean()),
                    "pooled_cov_diff_pp_all92": float(pooled_cov_diff),
                    "swaps_oploss": float(df_op["swaps_total"].mean()),
                    "swaps_opp": float(df_opp["swaps_total"].mean()),
                    "s_target": s_target,
                    "matched_confirmatory": int(mc["matched_confirmatory"]),
                    "evidence_tier": EVIDENCE_TIER,
                }
            )

    cdf = pd.DataFrame(contrast_rows)
    cdf["p_holm8"] = m8.holm_adjust(cdf["p_raw_primary"].tolist())
    # Descriptive-only per-service 4-contrast Holm note
    p4_desc = []
    for srv in ("HVFHV", "Yellow"):
        sub = cdf[cdf["service"] == srv]
        p4_desc.extend(m8.holm_adjust(sub["p_raw_primary"].tolist()))
    cdf["p_holm4_descriptive_only"] = p4_desc

    # NI 20% headroom vs Nominal per service
    ni_cov_rows = []
    for srv in ("HVFHV", "Yellow"):
        s_info = tuning["services"][srv]
        df_op = daily_store[("matched", srv, "OpLoss-DRO")].sort_values("origin").reset_index(drop=True)
        df_nom = daily_store[("matched", srv, "Nominal")].sort_values("origin").reset_index(drop=True)
        df_g = daily_store[("matched", srv, "Greedy")].sort_values("origin").reset_index(drop=True)
        diff_cov = (100.0 * (df_op["selected_pickups"] - df_nom["selected_pickups"]) / df_op["total_pickups"]).to_numpy()
        margin = float(s_info["delta_cov_ni_pp_20pct"])
        ni_res = m8.mbb_ni_pvalue(diff_cov[:91], margin, direction="lower", block_length=7, n_boot=10000, seed=20261221)
        h_bench = (
            100.0 * df_nom["selected_pickups"].sum() / df_nom["total_pickups"].sum()
            - 100.0 * df_g["selected_pickups"].sum() / df_g["total_pickups"].sum()
        )
        ni_cov_rows.append(
            {
                "service": srv,
                "H_srv_tuning_pp": float(s_info["H_srv_pp"]),
                "H_srv_bench_pp": float(h_bench),
                "delta_cov_ni_pp_20pct": margin,
                "mean_cov_diff_vs_nom_1_91_pp": float(ni_res["mean"]),
                "bound95_1s_lower_pp": float(ni_res["bound_95_1s"]),
                "p_ni_vs_nom_mbb7": float(ni_res["p_ni"]),
                "pass_ni_20pct": int(ni_res["p_ni"] < 0.05),
            }
        )

    cdf.to_csv(OUT / "g2_holm8_contrasts.csv", index=False)
    (OUT / "g2_ni_headroom_and_meta.json").write_text(
        json.dumps(
            {
                "protocol_sha256": proto_sha,
                "git_tag": "v8-protocol-frozen",
                "evidence_tier": EVIDENCE_TIER,
                "ni_headroom_vs_nominal": ni_cov_rows,
            },
            indent=2,
        )
        + "\n"
    )
    print("\nWrote:", OUT / "g2_master_results.csv")
    print("Wrote:", OUT / "g2_holm8_contrasts.csv")
    print("Wrote:", OUT / "g2_outer_bound_audit.csv")
    print("Wrote:", OUT / "g2_ni_headroom_and_meta.json")


if __name__ == "__main__":
    main()
