#!/usr/bin/env python3
"""Generate publication-quality vector PDF and PNG figures for manuscript_src/figures/.

Produces three figures matching the paper's narrative (E5, A1, A8, N4):
  1. fig1_d2_weekly_blocks.pdf/.png: 13 contiguous weekly block coverage deltas
     (Nominal MILP - Greedy Cap-2) on locked HVFHV D2.
  2. fig2_k_cap_grid.pdf/.png: V4 3A K x Cap grid (Dev & D2) with 95% MBB-7d CIs
     using pooled coverage deltas.
  3. fig3_pareto_frontier.pdf/.png: Three-axis Pareto tradeoff (Mean Churn vs. Pooled Coverage,
     markers annotated with Neg-Gain % across all 23 transitions) for ALL comparators
     (Greedy Cap-1/2/3, UAS-Q, Fixed-Gain 10, Hysteresis Matched-Churn, Nominal MILP,
      C2 ablations Pure SAA / Pure Diag L1 / ConstCost MILP, and Swap-Risk MILP) on HVFHV D2 & Yellow Taxi.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE))

from run_wp_a2_estimand2 import mbb_ci  # noqa: E402

FIG_DIR = (
    REPO_ROOT
    / "chapters/05_conclusion_future_work/alternative_paper/publication_mdm2027/manuscript_src/figures"
)
D2_DIAG_DIR = (
    REPO_ROOT / "data/benchmarks/alternative_pickup_hotspots/v4/d2_diagnostics_20261207_01"
)
GRID_3A_DIR = (
    REPO_ROOT / "data/benchmarks/alternative_pickup_hotspots/v4/robustness_20261207_02/3a"
)
D2_CANONICAL_JSON = (
    REPO_ROOT
    / "data/benchmarks/alternative_pickup_hotspots/v3/stage_d_d2_20261130_01/stage_d2_results_canonical.json"
)
WP_A3_JSON = (
    REPO_ROOT / "data/benchmarks/alternative_pickup_hotspots/v5/wp_a3_swap_risk_20261210/wp_a3_summary.json"
)
DS2_JSON = (
    REPO_ROOT
    / "data/benchmarks/alternative_pickup_hotspots/v5/dataset2_yellow_confirmatory_20261210/dataset2_yellow_confirmatory_summary.json"
)
AS2_CSV = (
    REPO_ROOT / "data/market_layer/wp_as2_economic_sensitivity/wp_as2_policy_summary.csv"
)
A6_JSON = (
    REPO_ROOT / "data/benchmarks/alternative_pickup_hotspots/v5/wp_a6_posthoc_ablations/wp_a6_c2_ablation_summary.json"
)


def _save_both(fig: plt.Figure, stem: str) -> None:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG_DIR / f"{stem}.pdf", bbox_inches="tight", dpi=300)
    fig.savefig(FIG_DIR / f"{stem}.png", bbox_inches="tight", dpi=300)
    plt.close(fig)


def plot_fig1_weekly_blocks() -> None:
    df = pd.read_csv(D2_DIAG_DIR / "weekly_block_differences.csv")
    sub = df[(df["primary"] == "nominal_milp") & (df["comparator"] == "greedy_cap2") & (df["metric"] == "coverage")].sort_values("block")
    blocks = sub["block"].to_numpy()
    effects = sub["effect"].to_numpy()
    labels = [f"B{int(b)}\n({s[5:]})" for b, s in zip(blocks, sub["start"])]

    fig, ax = plt.subplots(figsize=(6.8, 2.7))
    ax.bar(blocks, effects, color="#2b6cb0", edgecolor="#1a365d", width=0.68, alpha=0.9, zorder=2)
    ax.axhline(0.0, color="#333333", linewidth=0.8, zorder=1)
    ax.axhline(0.02241, color="#c53030", linestyle="--", linewidth=1.2, zorder=3, label="Pooled D2 Mean (+0.02241 pp)")
    for b, val in zip(blocks, effects):
        ax.text(
            b,
            val + 0.0014,
            f"+{val:.3f}",
            ha="center",
            va="bottom",
            fontsize=6.5,
            color="#1a202c",
            zorder=4,
            bbox={"facecolor": "white", "alpha": 0.88, "edgecolor": "none", "pad": 0.5},
        )
    ax.set_xticks(blocks)
    ax.set_xticklabels(labels, fontsize=6.5)
    ax.set_ylabel("Nominal − Greedy (pp)", fontsize=8.5)
    ax.set_ylim(0, max(effects) * 1.24)
    ax.grid(axis="y", linestyle=":", alpha=0.5, zorder=0)
    ax.legend(fontsize=7.5, frameon=True, loc="upper right")
    _save_both(fig, "fig1_d2_weekly_blocks")


def plot_fig2_k_cap_grid() -> None:
    fig, axes = plt.subplots(1, 2, figsize=(7.0, 2.8), sharey=True)
    caps = [1, 2, 3]
    ks = [5, 10, 15]
    colors = {5: "#4a5568", 10: "#2b6cb0", 15: "#c53030"}
    markers = {5: "s", 10: "o", 15: "^"}

    for ax, (period, title) in zip(axes, (("dev", "HVFHV Dev (May–Jun, n=61)"), ("d2", "HVFHV D2 (Jul–Sep, n=92)"))):
        for k in ks:
            ys, err_lo, err_hi = [], [], []
            for c in caps:
                mpath = GRID_3A_DIR / period / f"k{k:02d}_cap{c}" / "metrics.csv"
                df = pd.read_csv(mpath)
                g_pol = f"greedy_cap{c}"
                g = df[df["policy"] == g_pol].sort_values("origin")
                n = df[df["policy"] == "nominal_milp"].sort_values("origin")
                tot_sum = float(g["total_pickups"].sum())
                pooled_delta = (float(n["covered_pickups"].sum()) - float(g["covered_pickups"].sum())) / tot_sum * 100.0
                daily_delta = (n["realized_coverage"].to_numpy() - g["realized_coverage"].to_numpy()) * 100.0
                weights = g["total_pickups"].to_numpy(dtype=np.float64)
                lo, hi = mbb_ci(daily_delta, weights=weights, block_len=7, replicates=10000, seed=20261210)
                ys.append(pooled_delta)
                err_lo.append(max(0.0, pooled_delta - lo))
                err_hi.append(max(0.0, hi - pooled_delta))
            offset = (k - 10) * 0.03
            ax.errorbar(
                [c + offset for c in caps],
                ys,
                yerr=[err_lo, err_hi],
                marker=markers[k],
                color=colors[k],
                linewidth=1.5,
                capsize=3,
                label=f"K={k}",
            )
        ax.axhline(0.0, color="#333333", linewidth=0.8, linestyle="--")
        ax.set_xticks(caps)
        ax.set_xticklabels(["Cap c=1", "Cap c=2", "Cap c=3"], fontsize=8)
        ax.set_title(title, fontsize=9)
        ax.grid(True, linestyle=":", alpha=0.5)
    axes[0].set_ylabel("Pooled Nominal − Greedy (pp)", fontsize=8.5)
    axes[1].legend(fontsize=7.5, frameon=True, loc="upper right")
    fig.suptitle("Lookahead Advantage vs. Switching Cap c and List Size K (95% MBB-7d CI)", fontsize=9.5, y=1.02)
    _save_both(fig, "fig2_v4_3a_3b")


def plot_fig3_pareto() -> None:
    d2_canon = json.loads(D2_CANONICAL_JSON.read_text())
    wp_a3 = json.loads(WP_A3_JSON.read_text())
    ds2 = json.loads(DS2_JSON.read_text())
    as2 = pd.read_csv(AS2_CSV)
    a6 = json.loads(A6_JSON.read_text())

    # Extract UAS-Q and Fixed-Gain 10 on HVFHV D2 from canonical JSON daily rows
    d2_daily = pd.DataFrame(d2_canon["daily"])
    def _d2_stats(pol_key: str) -> tuple[float, float, float]:
        sub = d2_daily[d2_daily["policy"] == pol_key]
        cov = float(sub["covered_pickups"].sum()) / float(sub["total_pickups"].sum()) * 100.0
        ch = float(sub["churn"].mean())
        neg = float(sub["negative_gain_hours"].sum()) / float(23 * len(sub)) * 100.0
        return ch, cov, neg

    uas_ch, uas_cov, uas_neg = _d2_stats("uas_q")
    fg_ch, fg_cov, fg_neg = _d2_stats("fixed_gain10")

    as2_hvf = as2[as2["dataset"] == "HVFHV_D2"].set_index("policy")
    as2_yel = as2[as2["dataset"] == "Yellow_Taxi_Confirmatory"].set_index("policy")

    h_pareto = {r["policy"]: r for r in wp_a3["d2_greedy_pareto_curve"]}
    y_pareto = {r["policy"]: r for r in ds2["wp_a3_zero_shot_confirmatory"]["greedy_pareto_curve"]}

    h_a6 = a6["hvfhv_d2"]["policies"]
    y_a6 = a6["yellow_taxi"]["policies"]

    hvf_points = [
        ("Greedy Cap-1", h_pareto["Greedy_Cap1"]["d2_mean_churn"], h_pareto["Greedy_Cap1"]["d2_pooled_cov_pp"], h_pareto["Greedy_Cap1"]["d2_neg_gain_pct"], "#718096", "o"),
        ("Greedy Cap-2", h_a6["Greedy_Cap2"]["mean_churn"], h_a6["Greedy_Cap2"]["pooled_cov_pp"], h_a6["Greedy_Cap2"]["neg_gain_all23_pct"], "#4a5568", "o"),
        ("Greedy Cap-3", h_pareto["Greedy_Cap3"]["d2_mean_churn"], h_pareto["Greedy_Cap3"]["d2_pooled_cov_pp"], h_pareto["Greedy_Cap3"]["d2_neg_gain_pct"], "#2d3748", "o"),
        ("UAS-Q", uas_ch, uas_cov, uas_neg, "#805ad5", "D"),
        ("Fixed-Gain 10", fg_ch, fg_cov, fg_neg, "#319795", "v"),
        ("Hysteresis (Matched)", float(as2_hvf.loc["Hysteresis_Greedy_MatchedDay", "mean_daily_churn"]), float(as2_hvf.loc["Hysteresis_Greedy_MatchedDay", "pooled_coverage_pct"]), float(as2_hvf.loc["Hysteresis_Greedy_MatchedDay", "neg_gain_all23_pct"]), "#d69e2e", "P"),
        ("Nominal MILP", h_a6["Nominal_MILP"]["mean_churn"], h_a6["Nominal_MILP"]["pooled_cov_pp"], h_a6["Nominal_MILP"]["neg_gain_all23_pct"], "#2b6cb0", "s"),
        (r"Pure SAA ($\beta=0$)", h_a6["Pure_SAA_M28"]["mean_churn"], h_a6["Pure_SAA_M28"]["pooled_cov_pp"], h_a6["Pure_SAA_M28"]["neg_gain_all23_pct"], "#dd6b20", "^"),
        (r"Pure Diag $L_1$ ($\beta=1$)", h_a6["Pure_Diag_L1"]["mean_churn"], h_a6["Pure_Diag_L1"]["pooled_cov_pp"], h_a6["Pure_Diag_L1"]["neg_gain_all23_pct"], "#b7791f", "<"),
        ("ConstCost MILP", h_a6["ConstCost_MILP"]["mean_churn"], h_a6["ConstCost_MILP"]["pooled_cov_pp"], h_a6["ConstCost_MILP"]["neg_gain_all23_pct"], "#718096", "X"),
        ("Swap-Risk MILP", h_a6["Swap_Risk_MILP"]["mean_churn"], h_a6["Swap_Risk_MILP"]["pooled_cov_pp"], h_a6["Swap_Risk_MILP"]["neg_gain_all23_pct"], "#c53030", "*"),
    ]

    yel_points = [
        ("Greedy Cap-1", y_pareto["Greedy_Cap1"]["mean_churn"], y_pareto["Greedy_Cap1"]["pooled_cov_pp"], y_pareto["Greedy_Cap1"]["neg_gain_pct"], "#718096", "o"),
        ("Greedy Cap-2", y_a6["Greedy_Cap2"]["mean_churn"], y_a6["Greedy_Cap2"]["pooled_cov_pp"], y_a6["Greedy_Cap2"]["neg_gain_all23_pct"], "#4a5568", "o"),
        ("Greedy Cap-3", y_pareto["Greedy_Cap3"]["mean_churn"], y_pareto["Greedy_Cap3"]["pooled_cov_pp"], y_pareto["Greedy_Cap3"]["neg_gain_pct"], "#2d3748", "o"),
        ("Hysteresis (Matched)", float(as2_yel.loc["Hysteresis_Greedy_MatchedDay", "mean_daily_churn"]), float(as2_yel.loc["Hysteresis_Greedy_MatchedDay", "pooled_coverage_pct"]), float(as2_yel.loc["Hysteresis_Greedy_MatchedDay", "neg_gain_all23_pct"]), "#d69e2e", "P"),
        ("Nominal MILP", y_a6["Nominal_MILP"]["mean_churn"], y_a6["Nominal_MILP"]["pooled_cov_pp"], y_a6["Nominal_MILP"]["neg_gain_all23_pct"], "#2b6cb0", "s"),
        (r"Pure SAA ($\beta=0$)", y_a6["Pure_SAA_M28"]["mean_churn"], y_a6["Pure_SAA_M28"]["pooled_cov_pp"], y_a6["Pure_SAA_M28"]["neg_gain_all23_pct"], "#dd6b20", "^"),
        (r"Pure Diag $L_1$ ($\beta=1$)", y_a6["Pure_Diag_L1"]["mean_churn"], y_a6["Pure_Diag_L1"]["pooled_cov_pp"], y_a6["Pure_Diag_L1"]["neg_gain_all23_pct"], "#b7791f", "<"),
        ("ConstCost MILP", y_a6["ConstCost_MILP"]["mean_churn"], y_a6["ConstCost_MILP"]["pooled_cov_pp"], y_a6["ConstCost_MILP"]["neg_gain_all23_pct"], "#718096", "X"),
        ("Swap-Risk MILP", y_a6["Swap_Risk_MILP"]["mean_churn"], y_a6["Swap_Risk_MILP"]["pooled_cov_pp"], y_a6["Swap_Risk_MILP"]["neg_gain_all23_pct"], "#c53030", "*"),
    ]

    fig, axes = plt.subplots(1, 2, figsize=(7.8, 3.7))
    # Explicit non-overlapping label offsets in (dx_pts, dy_pts, ha)
    hvf_offsets = {
        "Greedy Cap-1": (6, 4, "left"),
        "Greedy Cap-2": (-4, -18, "center"),
        "Greedy Cap-3": (4, -24, "right"),
        "UAS-Q": (8, -2, "left"),
        "Fixed-Gain 10": (-8, -26, "right"),
        "Hysteresis (Matched)": (-14, -18, "right"),
        "Nominal MILP": (10, 24, "left"),
        r"Pure SAA ($\beta=0$)": (-2, 24, "center"),
        r"Pure Diag $L_1$ ($\beta=1$)": (-18, 16, "right"),
        "ConstCost MILP": (-16, -6, "right"),
        "Swap-Risk MILP": (4, 38, "center"),
    }
    yel_offsets = {
        "Greedy Cap-1": (6, 4, "left"),
        "Greedy Cap-2": (-6, -18, "center"),
        "Greedy Cap-3": (6, -24, "right"),
        "Hysteresis (Matched)": (-14, -18, "right"),
        "Nominal MILP": (10, 22, "left"),
        r"Pure SAA ($\beta=0$)": (0, -24, "center"),
        r"Pure Diag $L_1$ ($\beta=1$)": (-12, 16, "right"),
        "ConstCost MILP": (-12, -22, "right"),
        "Swap-Risk MILP": (-2, 34, "center"),
    }

    for ax, pts, offsets, title, ylim in zip(
        axes,
        (hvf_points, yel_points),
        (hvf_offsets, yel_offsets),
        ("HVFHV D2 (Post-Hoc, 92d)", "Yellow Taxi (Zero-Shot / Ablations, 92d)"),
        ((13.79, 14.185), (36.40, 38.26)),
    ):
        g_xs = [pts[0][1], pts[1][1], pts[2][1]]
        g_ys = [pts[0][2], pts[1][2], pts[2][2]]
        ax.plot(g_xs, g_ys, "--", color="#718096", linewidth=1.0, zorder=1)
        for name, x, y, neg, col, mk in pts:
            sz = 115 if mk == "*" else 44
            ax.scatter(x, y, color=col, marker=mk, s=sz, zorder=3, edgecolors="#1a202c", linewidths=0.5)
            dx, dy, ha = offsets[name]
            ax.annotate(
                f"{name}\n({neg:.1f}%)",
                (x, y),
                xytext=(dx, dy),
                textcoords="offset points",
                ha=ha,
                va="center",
                fontsize=5.3,
                color="#1a202c",
                zorder=4,
                bbox={"facecolor": "white", "alpha": 0.78, "edgecolor": "none", "pad": 0.35},
                arrowprops={"arrowstyle": "-", "color": "#a0aec0", "lw": 0.6, "shrinkA": 0, "shrinkB": 2},
            )
        ax.set_xlim(18.5, 44.5)
        ax.set_ylim(*ylim)
        ax.set_xlabel("Mean Daily Churn (Additions/Day)", fontsize=8)
        ax.set_title(title, fontsize=8.8)
        ax.grid(True, linestyle=":", alpha=0.5)
    axes[0].set_ylabel("Pooled Realized Coverage (%)", fontsize=8)
    fig.suptitle("Three-Axis Stability–Coverage–NegGain Comparison (Labels Show Neg-Gain % Across 23 Transitions)", fontsize=9, y=1.01)
    plt.tight_layout()
    _save_both(fig, "fig3_pareto_frontier")


def main() -> int:
    plot_fig1_weekly_blocks()
    plot_fig2_k_cap_grid()
    plot_fig3_pareto()
    print("Generated fig1_d2_weekly_blocks, fig2_v4_3a_3b, fig3_pareto_frontier in", FIG_DIR)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
