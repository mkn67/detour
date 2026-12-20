#!/usr/bin/env python3
"""Regenerate and verify LaTeX tables in manuscript_src/main.tex from canonical JSON/CSV outputs."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE))

from run_wp_a2_estimand2 import mbb_ci  # noqa: E402

MAIN_TEX = (
    REPO_ROOT
    / "chapters/05_conclusion_future_work/alternative_paper/publication_mdm2027/manuscript_src/main.tex"
)
PROP1_DIR = (
    REPO_ROOT / "data/benchmarks/alternative_pickup_hotspots/v5/wp_a5_prop1_verification"
)
GRID_3A_DIR = (
    REPO_ROOT / "data/benchmarks/alternative_pickup_hotspots/v4/robustness_20261207_02/3a"
)
D2_CANONICAL_JSON = (
    REPO_ROOT
    / "data/benchmarks/alternative_pickup_hotspots/v3/stage_d_d2_20261130_01/stage_d2_results_canonical.json"
)
WP_A2_DIR = (
    REPO_ROOT / "data/benchmarks/alternative_pickup_hotspots/v5/wp_a2_estimand2_20261210"
)
WP_A3_DIR = (
    REPO_ROOT / "data/benchmarks/alternative_pickup_hotspots/v5/wp_a3_swap_risk_20261210"
)
WP_A4_DIR = (
    REPO_ROOT / "data/benchmarks/alternative_pickup_hotspots/v5/wp_a4_rolling_20261210"
)
DS2_DIR = (
    REPO_ROOT / "data/benchmarks/alternative_pickup_hotspots/v5/dataset2_yellow_confirmatory_20261210"
)
AS2_CSV = (
    REPO_ROOT / "data/market_layer/wp_as2_economic_sensitivity/wp_as2_policy_summary.csv"
)
A6_JSON = (
    REPO_ROOT / "data/benchmarks/alternative_pickup_hotspots/v5/wp_a6_posthoc_ablations/wp_a6_c2_ablation_summary.json"
)

KCAP_BEGIN = "% BEGIN AUTO-GEN: tab:kcap"
KCAP_END = "% END AUTO-GEN: tab:kcap"
PROP1_BEGIN = "% BEGIN AUTO-GEN: tab:prop1"
PROP1_END = "% END AUTO-GEN: tab:prop1"
ESTIMAND_BEGIN = "% BEGIN AUTO-GEN: tab:estimand"
ESTIMAND_END = "% END AUTO-GEN: tab:estimand"
SWAPRISK_BEGIN = "% BEGIN AUTO-GEN: tab:swaprisk"
SWAPRISK_END = "% END AUTO-GEN: tab:swaprisk"


def _fmt_int_comma(val: float, decimals: int = 1) -> str:
    return f"{val:,.{decimals}f}"


def build_kcap_table() -> str:
    """Build Table I (tab:kcap) from V4 3A metrics.csv using pooled estimator + 95% MBB-7d CIs."""
    rows_tex = []
    for k in (5, 10, 15):
        for c in (1, 2, 3):
            vals = {}
            for period in ("dev", "d2"):
                df = pd.read_csv(GRID_3A_DIR / period / f"k{k:02d}_cap{c}" / "metrics.csv")
                g = df[df["policy"] == f"greedy_cap{c}"].sort_values("origin")
                n = df[df["policy"] == "nominal_milp"].sort_values("origin")
                tot = float(g["total_pickups"].sum())
                pooled_delta = (float(n["covered_pickups"].sum()) - float(g["covered_pickups"].sum())) / tot * 100.0
                daily_delta = (n["realized_coverage"].to_numpy() - g["realized_coverage"].to_numpy()) * 100.0
                w = g["total_pickups"].to_numpy(dtype=np.float64)
                lo, hi = mbb_ci(daily_delta, weights=w, block_len=7, replicates=10000, seed=20261210)
                pos_days = int((daily_delta > 0).sum())
                vals[period] = (pooled_delta, lo, hi, pos_days, len(g))
            d_p, d_lo, d_hi, d_pos, d_n = vals["dev"]
            z_p, z_lo, z_hi, z_pos, z_n = vals["d2"]
            sign_d = "+" if d_p >= 0 else ""
            sign_z = "+" if z_p >= 0 else ""
            rows_tex.append(
                f"{k} & {c} & ${sign_d}{d_p:.4f}$ & $[{d_lo:+.4f}, {d_hi:+.4f}]$ & {d_pos}/{d_n} & "
                f"${sign_z}{z_p:.4f}$ & $[{z_lo:+.4f}, {z_hi:+.4f}]$ & {z_pos}/{z_n} \\\\"
            )
        if k != 15:
            rows_tex.append(r"\midrule")

    return "\n".join(
        [
            KCAP_BEGIN,
            r"\begin{table*}[t]",
            r"\centering",
            r"\caption{Pooled Lookahead Advantage (\texttt{Nominal MILP} $-$ \texttt{Greedy Cap-$c$}, pp) Across $K \times c$ (HVFHV Tuning $n{=}61$, Evaluation $n{=}92$; 95\% MBB-7d CI; \textbf{Pos.} counts strictly positive days $\Delta_{\text{daily}} > 0$, omitting exact ties)}",
            r"\label{tab:kcap}",
            r"\scriptsize",
            r"\begin{tabular}{@{}cc|ccc|ccc@{}}",
            r"\toprule",
            r"& & \multicolumn{3}{c|}{\textbf{HVFHV Tuning ($n{=}61$)}} & \multicolumn{3}{c}{\textbf{HVFHV Benchmark ($n{=}92$)}} \\",
            r"\textbf{$K$} & \textbf{$c$} & \textbf{$\Delta_{\text{pool}}$} & \textbf{95\% MBB-7d} & \textbf{Pos.} & \textbf{$\Delta_{\text{pool}}$} & \textbf{95\% MBB-7d} & \textbf{Pos.} \\",
            r"\midrule",
            *rows_tex,
            r"\bottomrule",
            r"\end{tabular}",
            r"\end{table*}",
            KCAP_END,
        ]
    )


def build_prop1_table() -> tuple[str, dict[str, Any]]:
    """Build Proposition 1 table (tab:prop1) from wp_a5_prop1_summary.json and wp_a5_prop1_daily.csv."""
    summary_path = PROP1_DIR / "wp_a5_prop1_summary.json"
    daily_path = PROP1_DIR / "wp_a5_prop1_daily.csv"
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    daily = pd.read_csv(daily_path)
    if len(daily) != 368 or int(summary["total_violations"]) != 0:
        raise RuntimeError("Unexpected Proposition 1 verification summary.")

    total_bn_hours = int(daily["bottleneck_hours"].sum())
    total_starved_hours = int(daily["starved_hours"].sum())

    labels = {
        "F2_c1_matched": r"F2, $c{=}1$, E2",
        "F2_c2_matched": r"F2, $c{=}2$, E2",
        "F1_c2_Estimand1_fixedF2": r"F1, $c{=}2$, E1 (Starved)",
        "F1_c2_Estimand2_ownB": r"F1, $c{=}2$, E2 (Unstarved)",
    }
    by_reg = {row["regime"]: row for row in summary["regime_summary"]}

    rows_tex = []
    for key in (
        "F2_c1_matched",
        "F2_c2_matched",
        "F1_c2_Estimand1_fixedF2",
        "F1_c2_Estimand2_ownB",
    ):
        r = by_reg[key]
        bn_str = f"{r['mean_bottleneck_hours']:.2f}"
        st_val = f"{r['mean_starved_hours']:.2f}"
        st_str = rf"\textbf{{{st_val}}}" if key == "F1_c2_Estimand1_fixedF2" else st_val
        rows_tex.append(
            f"{labels[key]} & {_fmt_int_comma(r['mean_pred_gain_lhs'], 1)} & "
            f"{_fmt_int_comma(r['mean_tight_rhs'], 1)} & {r['pooled_tightness_pct']:.1f}\\% & "
            f"{bn_str} / {st_str} \\\\"
        )

    block = "\n".join(
        [
            PROP1_BEGIN,
            r"\begin{table}[t]",
            r"\centering",
            (
                r"\caption{Diagnostic Decomposition (Observation~1) Numerical Sanity Check on HVFHV Benchmark "
                rf"($368$ Day-Instances $= 92$ Days $\times 4$ Modes; {total_bn_hours:,} Bottleneck Hours; $0/368$ Violations)}}"
            ),
            r"\label{tab:prop1}",
            r"\scriptsize",
            r"\resizebox{\columnwidth}{!}{%",
            r"\begin{tabular}{@{}lcccc@{}}",
            r"\toprule",
            r"\textbf{Regime ($K{=}10$)} & \textbf{Mean $\Delta\hat{J}$} & \textbf{RHS Gap} & \textbf{Tightness} & \textbf{Bn. / Starved Hrs} \\",
            r"\midrule",
            *rows_tex,
            r"\bottomrule",
            r"\end{tabular}%",
            r"}",
            r"\par\smallskip\raggedright\footnotesize\textit{Note:} Day-instances $= 92$ days $\times 4$ modes ($368$ total); a \emph{starved hour} is any transition hour $t \ge 1$ where remaining daily budget reaches zero ($c_t^{\text{rem}} = 0$), even if $d_t = 0$ (accounting for $0.03$~hrs/day under F2, $c{=}2$, E2).",
            r"\end{table}",
            PROP1_END,
        ]
    )
    meta = {
        "total_instances": int(summary["total_instances"]),
        "total_violations": int(summary["total_violations"]),
        "total_bottleneck_hours": total_bn_hours,
        "total_starved_hours": total_starved_hours,
        "by_regime": by_reg,
    }
    return block, meta


def build_estimand_table() -> str:
    """Build Estimand 1 vs 2 table (tab:estimand) from pooled within-model summaries."""
    hvf = pd.read_csv(WP_A2_DIR / "summary_within_model.csv")
    hvf = hvf[hvf["period"] == "d2"].set_index(["estimand", "cap", "model"])
    yel = pd.read_csv(DS2_DIR / "yellow_wp_a2_within_model.csv")
    yel = yel[yel["period"] == "d2"].set_index(["estimand", "cap", "model"])

    order = [
        ("E1_fixed_f2_budget", "E1", 2, "F1-R8-lag14", "F1-R8", False),
        ("E1_fixed_f2_budget", "E1", 2, "F2-R8", "F2-R8", False),
        ("E1_fixed_f2_budget", "E1", 2, "F4-R8", "F4-R8", False),
        None,
        ("E2_policy_specific_budget", "E2", 2, "F1-R8-lag14", "F1-R8", True),
        ("E2_policy_specific_budget", "E2", 2, "F2-R8", "F2-R8", False),
        ("E2_policy_specific_budget", "E2", 2, "F4-R8", "F4-R8", False),
        None,
        ("E2_policy_specific_budget", "E2", 1, "F1-R8-lag14", "F1-R8", False),
        ("E2_policy_specific_budget", "E2", 1, "F2-R8", "F2-R8", False),
        ("E2_policy_specific_budget", "E2", 1, "F4-R8", "F4-R8", False),
    ]

    rows_tex = []
    for item in order:
        if item is None:
            rows_tex.append(r"\midrule")
            continue
        est_key, est_lbl, cap, model_key, model_lbl, bold_delta = item
        hr = hvf.loc[(est_key, cap, model_key)]
        yr = yel.loc[(est_key, cap, model_key)]
        h_d = f"+{hr['delta_pooled_pp']:.4f}"
        y_d = f"+{yr['delta_pooled_pp']:.4f}"
        if bold_delta:
            h_d = rf"\mathbf{{{h_d}}}"
            y_d = rf"\mathbf{{{y_d}}}"
        h_rho = f"{100.0 * hr['rho_oracle_closure_pooled']:.1f}\\%"
        y_rho = f"{100.0 * yr['rho_oracle_closure_pooled']:.1f}\\%"
        rows_tex.append(
            f"{est_lbl} & {cap} & {model_lbl} & ${h_d}$ & {h_rho} & ${y_d}$ & {y_rho} \\\\"
        )

    return "\n".join(
        [
            ESTIMAND_BEGIN,
            r"\begin{table*}[t]",
            r"\centering",
            r"\caption{Pooled Contrast $\Delta_{\text{pool}}$ (pp) Under Estimand~1 (Fixed $F2$ Budget) vs.\ Estimand~2 (Policy-Specific Budget) at $K{=}10$ ($92$ Days Each; $100\%$ Certified; $\phi = \Delta_{\text{pool}} / (O_{2,\text{pool}} - \text{Greedy}_{\text{pool}})$)}",
            r"\label{tab:estimand}",
            r"\scriptsize",
            r"\begin{tabular}{@{}lcc|cc|cc@{}}",
            r"\toprule",
            r"& & & \multicolumn{2}{c|}{\textbf{HVFHV Benchmark ($n{=}92$)}} & \multicolumn{2}{c}{\textbf{Yellow Taxi (Zero-Shot, $n{=}92$)}} \\",
            r"\textbf{Est.} & \textbf{$c$} & \textbf{Model} & \textbf{$\Delta_{\text{pool}}$ (pp)} & \textbf{$\phi$ (Gap)} & \textbf{$\Delta_{\text{pool}}$ (pp)} & \textbf{$\phi$ (Gap)} \\",
            r"\midrule",
            *rows_tex,
            r"\bottomrule",
            r"\end{tabular}",
            r"\par\smallskip\raggedright\footnotesize\textit{Note:} At $c{=}2$, $F1$'s policy-specific budget exceeds $F2$'s fixed budget by $B^{(F1)}{-}B^{(F2)}{=}+4.85$~swaps/day on HVFHV ($41.32$ vs.\ $36.47$) and $+3.70$~swaps/day on Yellow Taxi ($40.74$ vs.\ $37.04$); $\phi$ denotes constrained oracle closure.",
            r"\end{table*}",
            ESTIMAND_END,
        ]
    )


def build_swaprisk_table() -> str:
    """Build full-comparator + C2-ablation + rolling table (tab:swaprisk)."""
    d2_canon = json.loads(D2_CANONICAL_JSON.read_text(encoding="utf-8"))
    d2_daily = pd.DataFrame(d2_canon["daily"])

    def _d2_legacy(pol_key: str) -> tuple[float, float, float]:
        sub = d2_daily[d2_daily["policy"] == pol_key]
        cov = float(sub["covered_pickups"].sum()) / float(sub["total_pickups"].sum()) * 100.0
        ch = float(sub["churn"].mean())
        neg = float(sub["negative_gain_hours"].sum()) / float(23 * len(sub)) * 100.0
        return cov, ch, neg

    uas_cov, uas_ch, uas_neg = _d2_legacy("uas_q")
    fg_cov, fg_ch, fg_neg = _d2_legacy("fixed_gain10")

    a3 = json.loads((WP_A3_DIR / "wp_a3_summary.json").read_text(encoding="utf-8"))
    a4 = json.loads((WP_A4_DIR / "d2_rolling_summary.json").read_text(encoding="utf-8"))
    ds2 = json.loads((DS2_DIR / "dataset2_yellow_confirmatory_summary.json").read_text(encoding="utf-8"))
    as2 = pd.read_csv(AS2_CSV)
    a6 = json.loads(A6_JSON.read_text(encoding="utf-8"))

    as2_h = as2[as2["dataset"] == "HVFHV_D2"].set_index("policy").loc["Hysteresis_Greedy_MatchedDay"]
    as2_y = as2[as2["dataset"] == "Yellow_Taxi_Confirmatory"].set_index("policy").loc["Hysteresis_Greedy_MatchedDay"]

    h_pareto = {r["policy"]: r for r in a3["d2_greedy_pareto_curve"]}
    y_pareto = {r["policy"]: r for r in ds2["wp_a3_zero_shot_confirmatory"]["greedy_pareto_curve"]}
    h_a6 = a6["hvfhv_d2"]["policies"]
    y_a6 = a6["yellow_taxi"]["policies"]
    h_roll = a4["policies"]
    y_roll = ds2["wp_a4_rolling_confirmatory"]["policies"]
    h_hidden = a4["legacy_daily_reset_hidden_midnight_adds_mean"]
    y_hidden = ds2["wp_a4_rolling_confirmatory"]["legacy_daily_reset_hidden_midnight_adds_mean"]

    def _row_opt(
        label: str,
        hc: float | None,
        hch: float | None,
        hn: float | None,
        yc: float | None,
        ych: float | None,
        yn: float | None,
        bold_h: bool = False,
        bold_y_cov: bool = False,
        bold_y_rest: bool = False,
        bold_lbl: bool = False,
    ) -> str:
        lbl = rf"\textbf{{{label}}}" if bold_lbl else label
        hc_s = "--" if hc is None else (rf"\textbf{{{hc:.4f}}}" if bold_h else f"{hc:.4f}")
        hch_s = "--" if hch is None else (rf"\textbf{{{hch:.2f}}}" if bold_h else f"{hch:.2f}")
        hn_s = "--" if hn is None else (rf"\textbf{{{hn:.2f}}}" if bold_h else f"{hn:.2f}")
        yc_s = "--" if yc is None else (rf"\textbf{{{yc:.4f}}}" if bold_y_cov else f"{yc:.4f}")
        ych_s = "--" if ych is None else (rf"\textbf{{{ych:.2f}}}" if bold_y_rest else f"{ych:.2f}")
        yn_s = "--" if yn is None else (rf"\textbf{{{yn:.2f}}}" if bold_y_rest else f"{yn:.2f}")
        return f"{lbl} & {hc_s} & {hch_s} & {hn_s} & {yc_s} & {ych_s} & {yn_s} \\\\"

    rows_tex = [
        _row_opt(
            "Greedy Cap-1",
            h_pareto["Greedy_Cap1"]["d2_pooled_cov_pp"],
            h_pareto["Greedy_Cap1"]["d2_mean_churn"],
            h_pareto["Greedy_Cap1"]["d2_neg_gain_pct"],
            y_pareto["Greedy_Cap1"]["pooled_cov_pp"],
            y_pareto["Greedy_Cap1"]["mean_churn"],
            y_pareto["Greedy_Cap1"]["neg_gain_pct"],
        ),
        _row_opt(
            "Greedy Cap-2",
            h_a6["Greedy_Cap2"]["pooled_cov_pp"],
            h_a6["Greedy_Cap2"]["mean_churn"],
            h_a6["Greedy_Cap2"]["neg_gain_all23_pct"],
            y_a6["Greedy_Cap2"]["pooled_cov_pp"],
            y_a6["Greedy_Cap2"]["mean_churn"],
            y_a6["Greedy_Cap2"]["neg_gain_all23_pct"],
        ),
        _row_opt(
            "Greedy Cap-3",
            h_pareto["Greedy_Cap3"]["d2_pooled_cov_pp"],
            h_pareto["Greedy_Cap3"]["d2_mean_churn"],
            h_pareto["Greedy_Cap3"]["d2_neg_gain_pct"],
            y_pareto["Greedy_Cap3"]["pooled_cov_pp"],
            y_pareto["Greedy_Cap3"]["mean_churn"],
            y_pareto["Greedy_Cap3"]["neg_gain_pct"],
        ),
        _row_opt("UAS-Q (Heuristic)", uas_cov, uas_ch, uas_neg, None, None, None),
        _row_opt("Fixed-Gain 10", fg_cov, fg_ch, fg_neg, None, None, None),
        _row_opt(
            "Hysteresis (Matched)",
            float(as2_h["pooled_coverage_pct"]),
            float(as2_h["mean_daily_churn"]),
            float(as2_h["neg_gain_all23_pct"]),
            float(as2_y["pooled_coverage_pct"]),
            float(as2_y["mean_daily_churn"]),
            float(as2_y["neg_gain_all23_pct"]),
        ),
        _row_opt(
            "Nominal MILP",
            h_a6["Nominal_MILP"]["pooled_cov_pp"],
            h_a6["Nominal_MILP"]["mean_churn"],
            h_a6["Nominal_MILP"]["neg_gain_all23_pct"],
            y_a6["Nominal_MILP"]["pooled_cov_pp"],
            y_a6["Nominal_MILP"]["mean_churn"],
            y_a6["Nominal_MILP"]["neg_gain_all23_pct"],
            bold_y_cov=True,
        ),
        r"\midrule",
        r"\multicolumn{7}{@{}l@{}}{\textit{Component Ablations ($\lambda{=}0.5$, $M{=}28$ except Pure Diag $\lambda{=}0.25$ and ConstCost $\gamma^*{=}15$):}} \\",
        _row_opt(
            r"Pure SAA ($\beta{=}0$)",
            h_a6["Pure_SAA_M28"]["pooled_cov_pp"],
            h_a6["Pure_SAA_M28"]["mean_churn"],
            h_a6["Pure_SAA_M28"]["neg_gain_all23_pct"],
            y_a6["Pure_SAA_M28"]["pooled_cov_pp"],
            y_a6["Pure_SAA_M28"]["mean_churn"],
            y_a6["Pure_SAA_M28"]["neg_gain_all23_pct"],
        ),
        _row_opt(
            r"Pure Diag $L_1$ ($\beta{=}1$)",
            h_a6["Pure_Diag_L1"]["pooled_cov_pp"],
            h_a6["Pure_Diag_L1"]["mean_churn"],
            h_a6["Pure_Diag_L1"]["neg_gain_all23_pct"],
            y_a6["Pure_Diag_L1"]["pooled_cov_pp"],
            y_a6["Pure_Diag_L1"]["mean_churn"],
            y_a6["Pure_Diag_L1"]["neg_gain_all23_pct"],
        ),
        _row_opt(
            r"ConstCost MILP ($\gamma{=}15$)",
            h_a6["ConstCost_MILP"]["pooled_cov_pp"],
            h_a6["ConstCost_MILP"]["mean_churn"],
            h_a6["ConstCost_MILP"]["neg_gain_all23_pct"],
            y_a6["ConstCost_MILP"]["pooled_cov_pp"],
            y_a6["ConstCost_MILP"]["mean_churn"],
            y_a6["ConstCost_MILP"]["neg_gain_all23_pct"],
        ),
        _row_opt(
            "Swap-Risk MILP",
            h_a6["Swap_Risk_MILP"]["pooled_cov_pp"],
            h_a6["Swap_Risk_MILP"]["mean_churn"],
            h_a6["Swap_Risk_MILP"]["neg_gain_all23_pct"],
            y_a6["Swap_Risk_MILP"]["pooled_cov_pp"],
            y_a6["Swap_Risk_MILP"]["mean_churn"],
            y_a6["Swap_Risk_MILP"]["neg_gain_all23_pct"],
            bold_h=True,
            bold_y_rest=True,
            bold_lbl=True,
        ),
        r"\midrule",
        (
            rf"\multicolumn{{7}}{{@{{}}l@{{}}}}{{\textit{{Rolling Horizon (92d continuous, no 00:00 reset; hidden swaps: {h_hidden:.2f} HVFHV / {y_hidden:.2f} Yellow):}}}} \\"
        ),
        _row_opt(
            "Greedy Cap-2 (Roll)",
            h_roll["greedy_cap2_rolling"]["pooled_cov_pp"],
            h_roll["greedy_cap2_rolling"]["mean_daily_churn"],
            h_roll["greedy_cap2_rolling"]["neg_gain_pct"],
            y_roll["greedy_cap2_rolling"]["pooled_cov_pp"],
            y_roll["greedy_cap2_rolling"]["mean_daily_churn"],
            y_roll["greedy_cap2_rolling"]["neg_gain_pct"],
        ),
        _row_opt(
            "Nominal MILP (Roll)",
            h_roll["nominal_milp_rolling"]["pooled_cov_pp"],
            h_roll["nominal_milp_rolling"]["mean_daily_churn"],
            h_roll["nominal_milp_rolling"]["neg_gain_pct"],
            y_roll["nominal_milp_rolling"]["pooled_cov_pp"],
            y_roll["nominal_milp_rolling"]["mean_daily_churn"],
            y_roll["nominal_milp_rolling"]["neg_gain_pct"],
            bold_y_cov=True,
        ),
        _row_opt(
            "Swap-Risk (Roll)",
            h_roll["swap_risk_milp_rolling"]["pooled_cov_pp"],
            h_roll["swap_risk_milp_rolling"]["mean_daily_churn"],
            h_roll["swap_risk_milp_rolling"]["neg_gain_pct"],
            y_roll["swap_risk_milp_rolling"]["pooled_cov_pp"],
            y_roll["swap_risk_milp_rolling"]["mean_daily_churn"],
            y_roll["swap_risk_milp_rolling"]["neg_gain_pct"],
            bold_h=True,
            bold_y_rest=True,
            bold_lbl=True,
        ),
    ]

    return "\n".join(
        [
            SWAPRISK_BEGIN,
            r"\begin{table*}[t]",
            r"\centering",
            r"\caption{Full-263 Pooled Evaluation of \texttt{Swap-Risk MILP} ($\lambda{=}0.5, \beta{=}0.25, M{=}28$), Comparators, and Component Ablations ($K{=}10, c{=}2, F2$-$R8$)}",
            r"\label{tab:swaprisk}",
            r"\scriptsize",
            r"\begin{tabular}{@{}l|ccc|ccc@{}}",
            r"\toprule",
            r"& \multicolumn{3}{c|}{\textbf{HVFHV Benchmark ($59.4\text{M}$)}} & \multicolumn{3}{c}{\textbf{Yellow Taxi (Zero-Shot, $10.7\text{M}$)}} \\",
            r"\textbf{Policy} & \textbf{Cov (\%)} & \textbf{Churn} & \textbf{Neg.\%} & \textbf{Cov (\%)} & \textbf{Churn} & \textbf{Neg.\%} \\",
            r"\midrule",
            *rows_tex,
            r"\bottomrule",
            r"\end{tabular}",
            r"\par\smallskip\raggedright\footnotesize\textit{Note:} Neg.\% uses all $23$ hourly transitions/day ($2,116$ total). Calibration ratios on HVFHV / Yellow: Pure SAA $0.725/0.591$, Pure Diag $L_1$ $2.812/2.981$, \texttt{Swap-Risk} $1.313/1.232$. Dashes (--) mark legacy HVFHV-only heuristics omitted from the zero-shot Yellow Taxi protocol.",
            r"\end{table*}",
            SWAPRISK_END,
        ]
    )


def _replace_marker_block(text: str, begin: str, end: str, replacement: str) -> str:
    pattern = re.compile(rf"{re.escape(begin)}.*?{re.escape(end)}", flags=re.DOTALL)
    if not pattern.search(text):
        raise RuntimeError(f"Missing marker pair {begin} ... {end} in {MAIN_TEX}")
    return pattern.sub(lambda _: replacement, text, count=1)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tex", type=Path, default=MAIN_TEX)
    parser.add_argument(
        "--check",
        action="store_true",
        help="Verify that main.tex matches generated tables without modifying files.",
    )
    args = parser.parse_args(argv)

    tex_path = args.tex.resolve()
    original = tex_path.read_text(encoding="utf-8")

    kcap_block = build_kcap_table()
    prop1_block, prop1_meta = build_prop1_table()
    estimand_block = build_estimand_table()
    swaprisk_block = build_swaprisk_table()

    updated = _replace_marker_block(original, KCAP_BEGIN, KCAP_END, kcap_block)
    updated = _replace_marker_block(updated, PROP1_BEGIN, PROP1_END, prop1_block)
    updated = _replace_marker_block(updated, ESTIMAND_BEGIN, ESTIMAND_END, estimand_block)
    updated = _replace_marker_block(updated, SWAPRISK_BEGIN, SWAPRISK_END, swaprisk_block)

    if args.check:
        if updated != original:
            print("ERROR: Manuscript tables in main.tex are out of sync with JSON/CSV outputs.", file=sys.stderr)
            return 1
        print(
            json.dumps(
                {
                    "status": "OK",
                    "prop1_instances": prop1_meta["total_instances"],
                    "prop1_violations": prop1_meta["total_violations"],
                    "prop1_total_bottleneck_hours": prop1_meta["total_bottleneck_hours"],
                },
                indent=2,
            )
        )
        return 0

    tex_path.write_text(updated, encoding="utf-8")
    print(
        json.dumps(
            {
                "status": "UPDATED",
                "tex": str(tex_path),
                "prop1_instances": prop1_meta["total_instances"],
                "prop1_total_bottleneck_hours": prop1_meta["total_bottleneck_hours"],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
