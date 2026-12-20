#!/usr/bin/env python3
"""Generate V6 publication-quality figures (PDF + PNG, 300 dpi):
  1. fig_v6_pareto_frontier.pdf/.png: 2x2 Pareto frontier across all 6 families
     (Coverage vs Churn and Neg-Gain vs Churn on HVFHV D2 & Yellow Taxi).
  2. fig_v6_mechanism_audit.pdf/.png: 1x3 mechanism panel
     (a) High-sigma tertile neg-gain, (b) Peak vs Off-Peak delta, (c) Prop 1 RHS vs realized delta.
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[3]
FRONTIER_DIR = (
    REPO_ROOT / "data/benchmarks/alternative_pickup_hotspots/v6/frontier_20261217"
)
FIG_DIR = (
    REPO_ROOT
    / "chapters/05_conclusion_future_work/alternative_paper/publication_mdm2027/manuscript_src/figures"
)

FAMILY_STYLES = {
    "SwapRisk_b025": ("Swap-Risk (β=0.25)", "#1b6ca8", "o", "-", 2.0, 6.0),
    "PureDiagL1_b100": ("Pure Diag L1 (β=1)", "#2e8b57", "s", "--", 1.8, 5.5),
    "PureSAA_b000": ("Pure SAA (β=0)", "#d95f02", "^", ":", 1.6, 5.2),
    "ConstCost": ("ConstCost (γ)", "#7570b3", "D", "-.", 1.8, 5.2),
    "PropConstCost": ("Prop. ConstCost (κ·ŷ)", "#e7298a", "P", "-", 1.7, 5.8),
    "Hysteresis": ("Hysteresis (τ)", "#666666", "v", ":", 1.3, 4.8),
}


def _save(fig: plt.Figure, stem: str) -> None:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG_DIR / f"{stem}.pdf", bbox_inches="tight", dpi=300)
    fig.savefig(FIG_DIR / f"{stem}.png", bbox_inches="tight", dpi=300)
    plt.close(fig)


def plot_pareto_frontier() -> None:
    df = pd.read_csv(FRONTIER_DIR / "v6_frontier_grid.csv")
    fig, axes = plt.subplots(2, 2, figsize=(10.8, 7.6), sharex="row")

    datasets = [("HVFHV_D2", "NYC HVFHV Benchmark (n=92, 59.4M pickups)"), ("Yellow_Taxi", "NYC Yellow Taxi (n=92, 10.7M pickups)")]
    for row_idx, (ds, ds_title) in enumerate(datasets):
        sub = df[df["dataset"] == ds]
        nom = sub[sub["family"] == "Nominal"].iloc[0]

        for col_idx, (metric_col, ylabel) in enumerate((
            ("pooled_cov_pp", "Pooled Coverage (%)"),
            ("neg_gain_all23_pct", "Negative-Gain Transitions (%) ↓"),
        )):
            ax = axes[row_idx, col_idx]
            for fam, (label, color, marker, ls, lw, ms) in FAMILY_STYLES.items():
                fsub = sub[sub["family"] == fam].copy()
                if fam in ("SwapRisk_b025", "PureDiagL1_b100", "PureSAA_b000", "ConstCost", "PropConstCost"):
                    fsub = pd.concat([sub[sub["family"] == "Nominal"], fsub], ignore_index=True)
                fsub = fsub.sort_values("mean_churn")
                ax.plot(
                    fsub["mean_churn"],
                    fsub[metric_col],
                    linestyle=ls,
                    color=color,
                    marker=marker,
                    linewidth=lw,
                    markersize=ms,
                    alpha=0.92,
                    label=label if (row_idx == 0 and col_idx == 0) else None,
                )

            # Greedy Cap 1-3 markers
            gsub = sub[sub["family"] == "GreedyCap"].sort_values("mean_churn")
            ax.scatter(
                gsub["mean_churn"],
                gsub[metric_col],
                color="#111111",
                marker="*",
                s=85,
                zorder=6,
                label="Greedy Cap 1–3" if (row_idx == 0 and col_idx == 0) else None,
            )
            for _, gr in gsub.iterrows():
                ax.annotate(
                    f"G-c{int(gr['param_val'])}",
                    (gr["mean_churn"], gr[metric_col]),
                    textcoords="offset points",
                    xytext=(4, -9 if col_idx == 0 else 4),
                    fontsize=7.0,
                    color="#111111",
                )

            # Highlight V5 locked point
            sr05 = sub[sub["config_id"] == "SwapRisk_lam0.5"].iloc[0]
            ax.scatter(
                [sr05["mean_churn"]],
                [sr05[metric_col]],
                s=130,
                facecolors="none",
                edgecolors="#c53030",
                linewidths=1.8,
                zorder=7,
                label="Pre-Locked Point (λ=0.5)" if (row_idx == 0 and col_idx == 0) else None,
            )
            ax.scatter([nom["mean_churn"]], [nom[metric_col]], color="#000000", marker="X", s=65, zorder=6)

            ax.set_ylabel(ylabel, fontsize=9.0)
            if row_idx == 1:
                ax.set_xlabel("Mean Daily Churn (additions / day)", fontsize=9.0)
            ax.set_title(f"{ds_title} — {'Coverage vs. Churn' if col_idx == 0 else 'Neg-Gain vs. Churn'}", fontsize=9.2)
            ax.grid(True, linestyle=":", alpha=0.45)

    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(0.5, 1.03), ncol=4, fontsize=8.0, frameon=True)
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    _save(fig, "fig_v6_pareto_frontier")


def plot_mechanism_audit() -> None:
    tert = pd.read_csv(FRONTIER_DIR / "v6_sigma_tertiles.csv")
    peak = pd.read_csv(FRONTIER_DIR / "v6_peak_offpeak.csv")
    prop1 = pd.read_csv(FRONTIER_DIR / "v6_prop1_realized_daily.csv")
    mech = json.loads((FRONTIER_DIR / "v6_mechanism_summary.json").read_text(encoding="utf-8"))

    fig, axes = plt.subplots(1, 3, figsize=(12.2, 3.6))

    # Panel (a): Neg-Gain by Ex-Ante Boundary Sigma Tertile (HVFHV D2)
    ax = axes[0]
    t_sub = tert[tert["dataset"] == "HVFHV_D2"]
    t_order = ["Low_sigma", "Med_sigma", "High_sigma"]
    t_labels = ["Low $\\hat{\\sigma}$", "Med $\\hat{\\sigma}$", "High $\\hat{\\sigma}$"]
    fams = [("Nominal", "Nominal", "#444444"), ("ConstCost", "ConstCost", "#7570b3"), ("PropConstCost", "PropCost", "#e7298a"), ("PureDiagL1_b100", "PureDiagL1", "#2e8b57"), ("SwapRisk_b025", "SwapRisk", "#1b6ca8")]
    x = np.arange(len(t_order))
    width = 0.15
    for idx, (fam, lbl, col) in enumerate(fams):
        vals = [float(t_sub[(t_sub["family"] == fam) & (t_sub["tertile"] == t)]["neg_gain_pct"].iloc[0]) for t in t_order]
        ax.bar(x + (idx - 2) * width, vals, width=width, label=lbl, color=col, alpha=0.9)
    ax.set_xticks(x)
    ax.set_xticklabels(t_labels, fontsize=8.0)
    ax.set_ylabel("Neg-Gain Transitions (%) ↓", fontsize=8.5)
    ax.set_title("(a) HVFHV Neg-Gain by $\\hat{\\sigma}$ Tertile", fontsize=9.0)
    ax.legend(fontsize=6.8, frameon=True, loc="upper left")
    ax.grid(axis="y", linestyle=":", alpha=0.45)

    # Panel (b): Peak vs Off-Peak Swaps/Day Shift vs Nominal (Yellow + HVFHV)
    ax = axes[1]
    p_fams = [("ConstCost", "ConstCost", "#7570b3"), ("PropConstCost", "PropCost", "#e7298a"), ("PureDiagL1_b100", "DiagL1", "#2e8b57"), ("SwapRisk_b025", "SwapRisk", "#1b6ca8")]
    x_pos = np.arange(len(p_fams))
    w_bar = 0.34
    for ds_i, (ds, ds_lbl, hatch) in enumerate((("HVFHV_D2", "HVFHV Peak−OffPeak", ""), ("Yellow_Taxi", "Yellow Peak−OffPeak", "//"))):
        dsub = peak[peak["dataset"] == ds]
        diffs = []
        for fam, _, _ in p_fams:
            pk = float(dsub[(dsub["family"] == fam) & (dsub["window"] == "Peak_17_21")]["mean_swaps_per_day"].iloc[0])
            op = float(dsub[(dsub["family"] == fam) & (dsub["window"] == "OffPeak_01_05")]["mean_swaps_per_day"].iloc[0])
            pk_n = float(dsub[(dsub["family"] == "Nominal") & (dsub["window"] == "Peak_17_21")]["mean_swaps_per_day"].iloc[0])
            op_n = float(dsub[(dsub["family"] == "Nominal") & (dsub["window"] == "OffPeak_01_05")]["mean_swaps_per_day"].iloc[0])
            # Relative swap retention ratio: (pk/pk_n) - (op/op_n)
            diffs.append((pk / pk_n - op / op_n) * 100.0)
        ax.bar(
            x_pos + (ds_i - 0.5) * w_bar,
            diffs,
            width=w_bar,
            label=ds_lbl,
            color="#4a7c59" if ds_i == 0 else "#c05621",
            hatch=hatch,
            alpha=0.88,
        )
    ax.axhline(0.0, color="#222222", linewidth=0.8)
    ax.set_xticks(x_pos)
    ax.set_xticklabels([lbl for _, lbl, _ in p_fams], fontsize=8.0)
    ax.set_ylabel("Peak − OffPeak Retention (% pts)", fontsize=8.5)
    ax.set_title("(b) Scale-Break Retention (Peak vs OffPeak)", fontsize=9.0)
    ax.legend(fontsize=7.0, frameon=True)
    ax.grid(axis="y", linestyle=":", alpha=0.45)

    # Panel (c): Prop 1 RHS Bound vs Realized Lookahead Gain (HVFHV D2 c=1,2,3)
    ax = axes[2]
    for c_val, col, m in ((1, "#c53030", "o"), (2, "#2b6cb0", "s"), (3, "#2e8b57", "^")):
        sub = prop1[prop1["cap"] == c_val]
        ax.scatter(sub["tight_rhs_pickups"], sub["real_delta_pp"], s=16, alpha=0.65, color=col, marker=m, label=f"c={c_val}")
    rho_c1 = mech["prop1_spearman"]["within_c1"]["spearman_rho_vs_pp"]
    rho_c2 = mech["prop1_spearman"]["within_c2"]["spearman_rho_vs_pp"]
    rho_c3 = mech["prop1_spearman"]["within_c3"]["spearman_rho_vs_pp"]
    ax.text(
        0.04, 0.94,
        f"Within-$c$ Spearman $r_s$:\n$c=1$: {rho_c1:.3f} | $c=2$: {rho_c2:.3f} | $c=3$: {rho_c3:.3f}",
        transform=ax.transAxes,
        va="top",
        fontsize=7.3,
        bbox={"facecolor": "white", "alpha": 0.9, "edgecolor": "#cccccc"},
    )
    ax.axhline(0.0, color="#333333", linewidth=0.7, linestyle="--")
    ax.set_xlabel("Obs. 1 Bottleneck Bound $\\text{RHS}_d$ (pickups)", fontsize=8.5)
    ax.set_ylabel("Realized $\\Delta\\text{Cov}$ MILP−Greedy (pp)", fontsize=8.5)
    ax.set_title("(c) Obs. 1 Bound vs. Realized Gain", fontsize=9.0)
    ax.legend(fontsize=7.5, frameon=True, loc="lower right")
    ax.grid(True, linestyle=":", alpha=0.45)

    fig.tight_layout()
    _save(fig, "fig_v6_mechanism_audit")


def main() -> int:
    plot_pareto_frontier()
    plot_mechanism_audit()
    print(f"[V6 Plot] Saved figures to {FIG_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
