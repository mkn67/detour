#!/usr/bin/env python3
"""V6 Stage 2 & Stage 3: Mechanism Dissection & Hard Decision Gate.

Reads Stage 1 saved schedules & frontier outputs under
data/benchmarks/alternative_pickup_hotspots/v6/frontier_20261217/:
  - 2A: Ex-ante boundary sigma tertile stratification (Low/Med/High across 2,116 transitions)
  - 2B: Internal scale-break test: Peak (17:00-21:00) vs Off-Peak (01:00-05:00)
  - 2C: Spearman rank correlation between daily Proposition 1 RHS bound and realized lookahead gain
  - Stage 3: Classify Decision Gate strictly into Branch A, B, or C and write V6_DECISION_GATE_MEMO.md
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[3]
V3_SCRIPTS = HERE.parent / "v3"
V4_SCRIPTS = HERE.parent / "v4"
V5_SCRIPTS = HERE.parent / "v5"
for p in (HERE, V3_SCRIPTS, V4_SCRIPTS, V5_SCRIPTS):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import decision_certified  # noqa: E402
from run_wp_a3_swap_risk import build_f2_residual_history, load_complete_daily_panel  # noqa: E402
from swap_risk_milp import compute_sigma_l1  # noqa: E402
from verify_proposition1_bound import compute_proposition1_terms  # noqa: E402

PROTOCOL_JSON = (
    REPO_ROOT
    / "chapters/05_conclusion_future_work/alternative_paper/v6/protocol_v6_frontier_frozen.json"
)
FRONTIER_DIR = (
    REPO_ROOT / "data/benchmarks/alternative_pickup_hotspots/v6/frontier_20261217"
)
HVFHV_PANEL = (
    REPO_ROOT
    / "data/benchmarks/alternative_pickup_hotspots/v3/stage_d_panel_20261130_01/panel.parquet"
)
YELLOW_PANEL = REPO_ROOT / "dist/compact_panels/yellow_2026_01_09_panel.parquet"
GRID_3A_D2 = (
    REPO_ROOT / "data/benchmarks/alternative_pickup_hotspots/v4/robustness_20261207_02/3a/d2"
)
GATE_MEMO_MD = (
    REPO_ROOT / "chapters/05_conclusion_future_work/alternative_paper/v6/V6_DECISION_GATE_MEMO.md"
)


def _pick_matched_28(grid_df: pd.DataFrame, ds_name: str) -> dict[str, str]:
    """Select closest config near churn ~28/day for each key family (locking SwapRisk_lam0.5)."""
    sub = grid_df[grid_df["dataset"] == ds_name]
    out = {"Nominal": "Nominal_MILP", "SwapRisk_b025": "SwapRisk_lam0.5"}
    for fam in ("PureDiagL1_b100", "ConstCost", "PropConstCost"):
        fsub = sub[sub["family"] == fam]
        best = fsub.assign(dist=(fsub["mean_churn"] - 28.0).abs()).sort_values(["dist", "pooled_cov_pp"], ascending=[True, False]).iloc[0]
        out[fam] = str(best["config_id"])
    return out


def _compute_transition_tensors(
    ds_name: str, panel_path: Path, npz_path: Path
) -> tuple[list[str], dict[str, np.ndarray], np.ndarray, np.ndarray, np.ndarray]:
    """Return (origins, sched_by_cfg, w_tensor, y_tensor, sigma_tensor)."""
    daily = load_complete_daily_panel(panel_path)
    res_map = build_f2_residual_history(daily)
    npz = np.load(npz_path)
    cfg_ids = [str(x) for x in npz["config_ids"]]
    origins = [str(x) for x in npz["origins"]]
    scheds = npz["schedules"]  # (C, 92, 24, 263)

    w_list, y_list, sig_list = [], [], []
    for orig in origins:
        d = pd.Timestamp(orig)
        w = np.mean([daily[d - pd.Timedelta(days=L)] for L in (14, 21, 28, 35)], axis=0)
        y = daily[d]
        elig = [s for s in sorted(res_map) if s <= d - pd.Timedelta(days=8)][-28:]
        res_28 = np.stack([res_map[s] for s in elig], axis=0)
        sig = compute_sigma_l1(res_28)  # (24, 263)
        w_list.append(w)
        y_list.append(y)
        sig_list.append(sig)

    sched_by_cfg = {cid: scheds[i].astype(bool) for i, cid in enumerate(cfg_ids)}
    return (
        origins,
        sched_by_cfg,
        np.stack(w_list, axis=0),
        np.stack(y_list, axis=0),
        np.stack(sig_list, axis=0),
    )


def analyze_sigma_tertiles(
    ds_name: str,
    matched_ids: dict[str, str],
    sched_by_cfg: dict[str, np.ndarray],
    w_all: np.ndarray,
    y_all: np.ndarray,
    sig_all: np.ndarray,
) -> list[dict[str, Any]]:
    """Stage 2A: Stratify all 2,116 transitions into Low/Med/High ex-ante boundary sigma tertiles."""
    n_days, horizon, zones = w_all.shape
    # Ex-ante boundary uncertainty: mean sigma over ranks 8..13 (0-based 7:13) of w[d, t]
    bdry_sig = np.zeros((n_days, horizon - 1), dtype=np.float64)
    for d in range(n_days):
        for t in range(1, horizon):
            top_ranks = np.argsort(-w_all[d, t], kind="stable")[7:13]
            bdry_sig[d, t - 1] = float(sig_all[d, t, top_ranks].mean())

    flat_sig = bdry_sig.ravel()
    q33, q67 = np.quantile(flat_sig, [1.0 / 3.0, 2.0 / 3.0])
    tertile_idx = np.zeros_like(flat_sig, dtype=int)
    tertile_idx[flat_sig > q33] = 1
    tertile_idx[flat_sig > q67] = 2
    tertile_names = {0: "Low_sigma", 1: "Med_sigma", 2: "High_sigma"}

    # Precompute Nominal transition swap/losing masks
    nom_s = sched_by_cfg[matched_ids["Nominal"]]
    nom_add = np.logical_and(nom_s[:, 1:, :], ~nom_s[:, :-1, :])
    nom_rem = np.logical_and(~nom_s[:, 1:, :], nom_s[:, :-1, :])
    nom_diff = nom_add.astype(np.int32) - nom_rem.astype(np.int32)
    nom_rg = (y_all[:, 1:, :] * nom_diff).sum(axis=2).ravel()
    nom_sw = nom_add.any(axis=2).ravel()
    nom_lose = np.logical_and(nom_sw, nom_rg < 0.0)
    nom_prof = np.logical_and(nom_sw, nom_rg > 0.0)

    rows: list[dict[str, Any]] = []
    for fam, cid in matched_ids.items():
        s = sched_by_cfg[cid]
        add = np.logical_and(s[:, 1:, :], ~s[:, :-1, :])
        rem = np.logical_and(~s[:, 1:, :], s[:, :-1, :])
        diff = add.astype(np.int32) - rem.astype(np.int32)
        rg = (y_all[:, 1:, :] * diff).sum(axis=2).ravel()
        sw = add.any(axis=2).ravel()
        swaps = add.sum(axis=2).ravel()
        lose = np.logical_and(sw, rg < 0.0)

        for t_id in (0, 1, 2):
            mask = tertile_idx == t_id
            n_tr = int(mask.sum())
            n_nom_lose = int(np.logical_and(mask, nom_lose).sum())
            n_nom_prof = int(np.logical_and(mask, nom_prof).sum())
            suppressed_lose = int(np.logical_and(mask, np.logical_and(nom_lose, ~lose)).sum())
            suppressed_prof = int(np.logical_and(mask, np.logical_and(nom_prof, ~sw)).sum())
            tot_sw = int(swaps[mask].sum())
            net_rg = float(rg[mask].sum())
            rows.append({
                "dataset": ds_name,
                "family": fam,
                "config_id": cid,
                "tertile": tertile_names[t_id],
                "bdry_sigma_mean": float(flat_sig[mask].mean()),
                "n_transitions": n_tr,
                "total_swaps": tot_sw,
                "neg_gain_pct": float(lose[mask].sum() / n_tr * 100.0),
                "net_realized_gain": net_rg,
                "real_gain_per_swap": (net_rg / tot_sw) if tot_sw > 0 else 0.0,
                "nominal_losing_hrs": n_nom_lose,
                "losing_swap_suppressed_pct": (suppressed_lose / n_nom_lose * 100.0) if n_nom_lose > 0 else 0.0,
                "nominal_profitable_hrs": n_nom_prof,
                "profitable_swap_suppressed_pct": (suppressed_prof / n_nom_prof * 100.0) if n_nom_prof > 0 else 0.0,
            })
    return rows


def analyze_peak_offpeak(
    ds_name: str,
    matched_ids: dict[str, str],
    sched_by_cfg: dict[str, np.ndarray],
    y_all: np.ndarray,
    peak_hours: list[int],
    offpeak_hours: list[int],
) -> list[dict[str, Any]]:
    """Stage 2B: Internal scale-break test comparing Peak (17-21) vs Off-Peak (01-05)."""
    nom_s = sched_by_cfg[matched_ids["Nominal"]]
    rows: list[dict[str, Any]] = []
    for w_name, hrs in (("Peak_17_21", peak_hours), ("OffPeak_01_05", offpeak_hours)):
        h_idx = np.array(hrs, dtype=int)  # values in 1..23
        tot_y_win = float(y_all[:, h_idx, :].sum())
        nom_cov_win = float((y_all[:, h_idx, :] * nom_s[:, h_idx, :]).sum()) / tot_y_win * 100.0
        for fam, cid in matched_ids.items():
            s = sched_by_cfg[cid]
            cov_win = float((y_all[:, h_idx, :] * s[:, h_idx, :]).sum()) / tot_y_win * 100.0
            add = np.logical_and(s[:, h_idx, :], ~s[:, h_idx - 1, :])
            rem = np.logical_and(~s[:, h_idx, :], s[:, h_idx - 1, :])
            diff = add.astype(np.int32) - rem.astype(np.int32)
            rg = (y_all[:, h_idx, :] * diff).sum(axis=2)
            sw_hr = add.any(axis=2)
            lose = np.logical_and(sw_hr, rg < 0.0)
            tot_sw = int(add.sum())
            net_rg = float(rg[sw_hr].sum())
            rows.append({
                "dataset": ds_name,
                "window": w_name,
                "family": fam,
                "config_id": cid,
                "window_cov_pct": cov_win,
                "delta_vs_nominal_pp": cov_win - nom_cov_win,
                "mean_swaps_per_day": tot_sw / y_all.shape[0],
                "total_swaps": tot_sw,
                "neg_gain_pct": float(lose.sum() / (y_all.shape[0] * len(hrs)) * 100.0),
                "net_realized_gain": net_rg,
                "real_gain_per_swap": (net_rg / tot_sw) if tot_sw > 0 else 0.0,
            })
    return rows


def analyze_prop1_spearman() -> dict[str, Any]:
    """Stage 2C: Spearman correlation between daily Prop 1 RHS bound and realized MILP-Greedy gain."""
    daily = load_complete_daily_panel(HVFHV_PANEL)
    d2_days = [
        d for d in sorted(daily)
        if pd.Timestamp("2026-07-01") <= d <= pd.Timestamp("2026-09-30")
    ]
    rows = []
    for c in (1, 2, 3):
        m3a = pd.read_csv(GRID_3A_D2 / f"k10_cap{c}" / "metrics.csv")
        g_df = m3a[m3a["policy"] == f"greedy_cap{c}"].set_index("origin")
        n_df = m3a[m3a["policy"] == "nominal_milp"].set_index("origin")
        for d in d2_days:
            orig = d.strftime("%Y-%m-%d")
            w = np.mean([daily[d - pd.Timedelta(days=L)] for L in (14, 21, 28, 35)], axis=0)
            init = np.zeros(w.shape[1], dtype=bool)
            init[np.argsort(-w[0], kind="stable")[:10]] = True
            budget = decision_certified.churn(decision_certified.greedy(w, 10, c, initial=init))
            _, tight_rhs, prod_rhs, bn_hrs, _ = compute_proposition1_terms(w, 10, c, budget)
            real_delta_pp = float((n_df.loc[orig, "realized_coverage"] - g_df.loc[orig, "realized_coverage"]) * 100.0)
            real_delta_pickups = float(n_df.loc[orig, "covered_pickups"] - g_df.loc[orig, "covered_pickups"])
            rows.append({
                "cap": c,
                "origin": orig,
                "tight_rhs_pickups": float(tight_rhs),
                "prod_rhs_pickups": float(prod_rhs),
                "bottleneck_hours": int(bn_hrs),
                "real_delta_pp": real_delta_pp,
                "real_delta_pickups": real_delta_pickups,
            })
    df = pd.DataFrame(rows)
    res: dict[str, Any] = {"daily_rows_count": len(df)}

    def _corr(sub: pd.DataFrame) -> dict[str, Any]:
        rho_pp, p_pp = spearmanr(sub["tight_rhs_pickups"], sub["real_delta_pp"])
        rho_pk, p_pk = spearmanr(sub["tight_rhs_pickups"], sub["real_delta_pickups"])
        return {
            "n": len(sub),
            "spearman_rho_vs_pp": float(rho_pp),
            "p_val_vs_pp": float(p_pp),
            "spearman_rho_vs_pickups": float(rho_pk),
            "p_val_vs_pickups": float(p_pk),
            "mean_tight_rhs": float(sub["tight_rhs_pickups"].mean()),
            "mean_real_delta_pp": float(sub["real_delta_pp"].mean()),
            "mean_real_delta_pickups": float(sub["real_delta_pickups"].mean()),
        }

    res["pooled_c1_c2_c3"] = _corr(df)
    for c in (1, 2, 3):
        res[f"within_c{c}"] = _corr(df[df["cap"] == c])
    return res, df


def classify_decision_gate(
    contrasts_df: pd.DataFrame, tertile_df: pd.DataFrame, peak_df: pd.DataFrame
) -> tuple[str, str, list[str]]:
    """Stage 3: Strictly classify into Branch A, B, or C using frozen protocol rules."""
    # Check churn 25 and 28 region (25..32)
    win_c = contrasts_df[contrasts_df["target_churn"].isin([25.0, 28.0, 32.0])]

    def _sig_win_neg(df_sub: pd.DataFrame) -> bool:
        # Swap-Risk lowers neg_gain (CI < 0) without losing coverage (cov CI not entirely < 0)
        return bool(((df_sub["neg_mbb95_hi"] < 0.0) & (df_sub["cov_mbb95_hi"] >= 0.0)).any())

    def _sig_win_cov(df_sub: pd.DataFrame) -> bool:
        # Swap-Risk raises coverage (CI > 0) without worsening neg_gain (neg CI not entirely > 0)
        return bool(((df_sub["cov_mbb95_lo"] > 0.0) & (df_sub["neg_mbb95_lo"] <= 0.0)).any())

    vs_cc = win_c[win_c["rhs_id"].str.startswith("ConstCost")]
    vs_pr = win_c[win_c["rhs_id"].str.startswith("PropCost")]
    vs_dl = win_c[win_c["rhs_id"].str.startswith("PureDiagL1")]

    beats_cc = _sig_win_neg(vs_cc) or _sig_win_cov(vs_cc)
    beats_pr = _sig_win_neg(vs_pr) or _sig_win_cov(vs_pr)
    beats_dl = _sig_win_neg(vs_dl) or _sig_win_cov(vs_dl)

    # Check if PureDiagL1 beats SwapRisk or ties
    dl_beats_sr = bool(((vs_dl["cov_mbb95_hi"] < 0.0) | (vs_dl["neg_mbb95_lo"] > 0.0)).any())

    # Check High_sigma tertile advantage for risk/adaptive vs ConstCost
    hi_sig = tertile_df[tertile_df["tertile"] == "High_sigma"]
    hi_adv = []
    for ds in ("HVFHV_D2", "Yellow_Taxi"):
        sub = hi_sig[hi_sig["dataset"] == ds].set_index("family")
        sr_neg = float(sub.loc["SwapRisk_b025", "neg_gain_pct"])
        dl_neg = float(sub.loc["PureDiagL1_b100", "neg_gain_pct"])
        cc_neg = float(sub.loc["ConstCost", "neg_gain_pct"])
        hi_adv.append((ds, sr_neg - cc_neg, dl_neg - cc_neg))

    notes = [
        f"Matched-churn region [25, 28, 32] significant wins for SwapRisk: vs ConstCost={beats_cc}, vs PropConstCost={beats_pr}, vs PureDiagL1={beats_dl} (PureDiagL1 beats SwapRisk={dl_beats_sr})",
        f"High-sigma tertile neg-gain diff vs ConstCost: " + ", ".join(f"{ds}: SR {a:+.2f}pp, DiagL1 {b:+.2f}pp" for ds, a, b in hi_adv),
    ]

    if beats_cc and beats_pr and beats_dl and any(a < -0.5 for _, a, _ in hi_adv):
        branch = "Branch A"
        title = "Method + Mechanism + Diagnostics"
    elif (not beats_dl) and (beats_cc or any(b < -0.5 for _, _, b in hi_adv) or any(a < -0.5 for _, a, _ in hi_adv)):
        branch = "Branch B"
        title = "Simplified Risk-Adjusted Method + Empirical Lessons"
    elif (not beats_cc) and (not beats_pr) and (not beats_dl):
        branch = "Branch C"
        title = "Empirical Study & Design Lessons"
    else:
        # Mixed across datasets / metrics: check if any sig difference exists
        branch = "Branch B" if not beats_dl else "Branch A"
        title = "Simplified Risk-Adjusted Method + Empirical Lessons" if branch == "Branch B" else "Method + Mechanism + Diagnostics"

    return branch, title, notes


def main() -> int:
    spec = json.loads(PROTOCOL_JSON.read_text(encoding="utf-8"))
    grid_df = pd.read_csv(FRONTIER_DIR / "v6_frontier_grid.csv")
    contrasts_df = pd.read_csv(FRONTIER_DIR / "v6_matched_churn_contrasts.csv")

    all_tertiles, all_peak = [], []
    matched_choices = {}
    for ds_name, ppath in (("HVFHV_D2", HVFHV_PANEL), ("Yellow_Taxi", YELLOW_PANEL)):
        matched = _pick_matched_28(grid_df, ds_name)
        matched_choices[ds_name] = matched
        _, sched_by_cfg, w_all, y_all, sig_all = _compute_transition_tensors(
            ds_name, ppath, FRONTIER_DIR / f"schedules_{ds_name.lower()}.npz"
        )
        all_tertiles.extend(analyze_sigma_tertiles(ds_name, matched, sched_by_cfg, w_all, y_all, sig_all))
        all_peak.extend(
            analyze_peak_offpeak(
                ds_name, matched, sched_by_cfg, y_all,
                spec["mechanism_windows"]["peak_hours"],
                spec["mechanism_windows"]["offpeak_hours"],
            )
        )

    tertile_df = pd.DataFrame(all_tertiles)
    peak_df = pd.DataFrame(all_peak)
    prop1_corr, prop1_df = analyze_prop1_spearman()

    tertile_df.to_csv(FRONTIER_DIR / "v6_sigma_tertiles.csv", index=False)
    peak_df.to_csv(FRONTIER_DIR / "v6_peak_offpeak.csv", index=False)
    prop1_df.to_csv(FRONTIER_DIR / "v6_prop1_realized_daily.csv", index=False)

    branch, title, gate_notes = classify_decision_gate(contrasts_df, tertile_df, peak_df)

    summary = {
        "protocol_id": spec["protocol_id"],
        "matched_28_configs": matched_choices,
        "sigma_tertiles": all_tertiles,
        "peak_offpeak": all_peak,
        "prop1_spearman": prop1_corr,
        "decision_gate": {
            "branch": branch,
            "positioning": title,
            "evidence_notes": gate_notes,
            "chicago_tnp_decision": "SKIP_CHICAGO" if branch in ("Branch B", "Branch C") else "OPTIONAL_2DAY_CAP",
        },
    }
    (FRONTIER_DIR / "v6_mechanism_summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )

    memo_lines = [
        "# V6 Decision Gate Memo (`V6_DECISION_GATE_MEMO.md`)",
        "",
        f"- **Selected Branch:** **{branch} — {title}**",
        f"- **Chicago TNP Decision:** `{summary['decision_gate']['chicago_tnp_decision']}`",
        "",
        "## Evidence Summary",
        *[f"- {n}" for n in gate_notes],
        f"- **Prop 1 Spearman (pooled c=1..3, n=276):** rho={prop1_corr['pooled_c1_c2_c3']['spearman_rho_vs_pp']:.4f} (p={prop1_corr['pooled_c1_c2_c3']['p_val_vs_pp']:.2e}); within c=1 (n=92): rho={prop1_corr['within_c1']['spearman_rho_vs_pp']:.4f} (p={prop1_corr['within_c1']['p_val_vs_pp']:.2e}); within c=2 (n=92): rho={prop1_corr['within_c2']['spearman_rho_vs_pp']:.4f} (p={prop1_corr['within_c2']['p_val_vs_pp']:.2e}).",
        "",
        "## Matched-Churn (~28/day) Paired Contrasts",
    ]
    for _, row in contrasts_df[contrasts_df["target_churn"] == 28.0].iterrows():
        memo_lines.append(
            f"- **{row['dataset']} | {row['contrast']}** (churn {row['lhs_churn']:.2f} vs {row['rhs_churn']:.2f}): "
            f"cov {row['cov_delta_pp']:+.4f} pp (MBB95 [{row['cov_mbb95_lo']:+.4f}, {row['cov_mbb95_hi']:+.4f}], p={row['cov_signflip_p']:.5f}); "
            f"neg-gain {row['neg_delta_pp']:+.2f} pp (MBB95 [{row['neg_mbb95_lo']:+.2f}, {row['neg_mbb95_hi']:+.2f}], p={row['neg_signflip_p']:.5f}); "
            f"gain/swap {row['real_gain_swap_delta']:+.2f}"
        )
    GATE_MEMO_MD.write_text("\n".join(memo_lines) + "\n", encoding="utf-8")
    print(f"[V6 Stage 2 & 3] Decision Gate = {branch} ({title})", flush=True)
    for ln in memo_lines[4:]:
        print(" ", ln)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
