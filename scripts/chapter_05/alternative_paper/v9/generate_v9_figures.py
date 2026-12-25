#!/usr/bin/env python3
"""Generate 3 publication-grade, grayscale-readable vector PDF figures for FCDS V9.5.

Reads strictly from data/benchmarks/alternative_pickup_hotspots/v9/.
Outputs under chapters/05_conclusion_future_work/alternative_paper/publication_fcds_v9/figures/.
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[4]
V9_DATA = ROOT / "data/benchmarks/alternative_pickup_hotspots/v9"
FIG_DIR = ROOT / "chapters/05_conclusion_future_work/alternative_paper/publication_fcds_v9/figures"

# Colorblind- & grayscale-safe high-contrast styling (distinct luminance + markers + hatches).
plt.rcParams.update(
    {
        "font.family": "serif",
        "font.size": 8.5,
        "axes.labelsize": 8.5,
        "axes.titlesize": 9.0,
        "legend.fontsize": 7.2,
        "xtick.labelsize": 7.5,
        "ytick.labelsize": 7.5,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.linewidth": 0.7,
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
    }
)


def make_fig1() -> None:
    summ = json.loads((V9_DATA / "exp1_frontier_scaling/exp1_frontier_summary.json").read_text())
    hyb_summ = json.loads((V9_DATA / "exp1_frontier_scaling/exp1_fair_hybrid_summary.json").read_text())
    hyb_keys = {
        "HVFHV": "NYC_HVFHV_2025",
        "Yellow": "NYC_Yellow_2025",
        "London": "London_2025",
        "B5-m10": "ChainedB5_m10",
        "B5-m22": "ChainedB5_m22",
        "B5-m46": "ChainedB5_m46",
    }
    entries = [
        ("HVFHV", summ["real_panels"]["NYC_HVFHV_2025"]),
        ("Yellow", summ["real_panels"]["NYC_Yellow_2025"]),
        ("London", summ["real_panels"]["London_2025"]),
        ("Z=2000", summ["stress_panels"]["Synth_Z2000_T24_K10_c2"]),
        ("T=48", summ["stress_panels"]["Synth_Z810_T48_K10_c2"]),
        ("K=20", summ["stress_panels"]["Synth_Z810_T24_K20_c3"]),
        ("B5-m10", summ["stress_panels"]["ChainedB5_m10"]),
        ("B5-m22", summ["stress_panels"]["ChainedB5_m22"]),
        ("B5-m46", summ["stress_panels"]["ChainedB5_m46"]),
    ]
    labels = [e[0] for e in entries]
    alg1 = [e[1]["alg1_total_s_median"] for e in entries]
    milp = [e[1]["milp_frontier_solve_s_median"] for e in entries]
    spd = [e[1]["speedup_median"] for e in entries]
    hyb = [
        hyb_summ["datasets"][hyb_keys[lbl]]["hyb_total_s_median"] if lbl in hyb_keys else np.nan
        for lbl in labels
    ]
    max_ds = [e[1]["max_cycle_ds"] for e in entries]
    m_minus_1 = [e[1]["m_minus_1"] for e in entries]
    gap0 = [e[1]["gap_zero_pct"] for e in entries]

    x = np.arange(len(labels))
    w = 0.27
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.1, 3.15), gridspec_kw={"width_ratios": [1.4, 1.0]})

    # Panel (a): Full-frontier runtime (log scale) + Hybrid Exact (serial verified suites) + speedup annotations.
    ax1.bar(x - w, alg1, width=w, color="#1f4e79", edgecolor="black", linewidth=0.45, label="Alg. 1 (certified heuristic)")
    hyb_idx = [i for i, v in enumerate(hyb) if np.isfinite(v)]
    ax1.bar(
        [x[i] for i in hyb_idx],
        [hyb[i] for i in hyb_idx],
        width=w,
        color="#7fa8cc",
        edgecolor="black",
        linewidth=0.45,
        hatch="..",
        label="Hybrid Exact (100% IP-opt, serial)",
    )
    milp_x = [x[i] + w if np.isfinite(hyb[i]) else x[i] for i in range(len(labels))]
    ax1.bar(milp_x, milp, width=w, color="#d9d9d9", edgecolor="black", linewidth=0.45, hatch="///", label="Persistent HiGHS MILP")
    ax1.set_yscale("log")
    ax1.set_ylim(2e-3, 3.0e4)
    ax1.set_xticks(x)
    ax1.set_xticklabels(labels, rotation=32, ha="right", fontsize=6.8)
    ax1.set_ylabel("Median full-frontier time (s, log scale)")
    ax1.set_title("(a) Full-frontier solve time & Alg. 1 speedup")
    ax1.grid(axis="y", linestyle=":", alpha=0.5, linewidth=0.5)
    ax1.legend(loc="upper left", frameon=True, framealpha=0.9, edgecolor="none", fontsize=5.8)
    for i, sp in enumerate(spd):
        txt = f"{sp:.0f}x" if sp >= 100 else f"{sp:.1f}x"
        y_top = max(alg1[i], milp[i], hyb[i] if np.isfinite(hyb[i]) else 0.0)
        ax1.text(i, y_top * 1.42, txt, ha="center", va="bottom", fontsize=5.7, fontweight="bold")

    # Panel (b): Max observed cycle delta_s vs worst-case m-1 + exact gap=0% line on twin axis (0-100%).
    wb = 0.36
    ax2.bar(x - wb / 2, m_minus_1, width=wb, color="#efefef", edgecolor="#444444", linewidth=0.5, hatch="...", label="Worst-case bound $m-1$")
    ax2.bar(x + wb / 2, max_ds, width=wb, color="#2f2f2f", edgecolor="black", linewidth=0.5, label="Observed max $|\\Delta s(C)|$")
    ax2.set_xticks(x)
    ax2.set_xticklabels(labels, rotation=32, ha="right", fontsize=6.8)
    ax2.set_ylabel("Hub-arc cycle length (swaps)")
    ax2.set_ylim(0, 76)
    ax2.set_title("(b) Cycle length vs. $m-1$ & exact rate")
    ax2.grid(axis="y", linestyle=":", alpha=0.5, linewidth=0.5)

    ax2b = ax2.twinx()
    ax2b.spines["top"].set_visible(False)
    ax2b.plot(x, gap0, color="#b22222", linestyle="--", marker="o", markersize=3.8, linewidth=1.1, label="Gap = 0 vs. LP (%)")
    ax2b.set_ylabel("Exact gap=0 vs. LP (%)", color="#b22222")
    ax2b.tick_params(axis="y", labelcolor="#b22222")
    ax2b.set_ylim(0, 112)
    ax2b.set_yticks([0, 20, 40, 60, 80, 100])

    h1, l1 = ax2.get_legend_handles_labels()
    h2, l2 = ax2b.get_legend_handles_labels()
    ax2.legend(h1 + h2, l1 + l2, loc="upper right", frameon=True, framealpha=0.95, edgecolor="none", fontsize=5.6)

    fig.tight_layout(w_pad=1.8)
    fig.savefig(FIG_DIR / "fig1_c1_frontier_scaling.pdf", bbox_inches="tight")
    plt.close(fig)


def make_fig2() -> None:
    sf = pd.read_csv(V9_DATA / "exp2_shadow_prices/exp2_shortfall_summary.csv")
    cal = pd.read_csv(V9_DATA / "exp2_shadow_prices/exp2_shadow_calibration.csv")
    if "forecaster" in sf.columns:
        sf = sf[sf["forecaster"] == "lag14"].copy()
    else:
        sf = sf[sf["lag"] == 14].copy()
    if "forecaster" in cal.columns:
        cal = cal[cal["forecaster"] == "lag14"].copy()
    else:
        cal = cal[cal["lag"] == 14].copy()

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.0, 2.95))

    # Panel (a): Optimizer's Curse — Realization ratio & Shortfall for HVFHV & Yellow (B1,B2)
    iv_labels = [f"({int(a)},{int(b)})" for a, b in zip(sf[sf["service"] == "HVFHV"]["B1"], sf[sf["service"] == "HVFHV"]["B2"])]
    x = np.arange(len(iv_labels))
    for svc, col, mk, ls, off in [
        ("HVFHV", "#1f4e79", "o", "-", -0.08),
        ("Yellow", "#c0504d", "s", "--", 0.08),
    ]:
        sub = sf[sf["service"] == svc].sort_values("B1")
        y = sub["shortfall_pred_minus_real"].to_numpy()
        yerr_lo = y - sub["sf_ci_lo"].to_numpy()
        yerr_hi = sub["sf_ci_hi"].to_numpy() - y
        ax1.errorbar(
            x + off,
            y,
            yerr=[yerr_lo, yerr_hi],
            color=col,
            marker=mk,
            linestyle=ls,
            linewidth=1.1,
            markersize=4.2,
            capsize=2.5,
            label=f"{svc} shortfall (pred $-$ real)",
        )
    ax1.axhline(0.0, color="black", linewidth=0.7, linestyle=":")
    ax1.set_xticks(x)
    ax1.set_xticklabels(iv_labels, rotation=28, ha="right", fontsize=7.0)
    ax1.set_xlabel("Budget interval $(B_1, B_2)$ (swaps/day)")
    ax1.set_ylabel("Pooled shortfall (pickups/swap)")
    ax1.set_title("(a) Optimizer's Curse: pooled swap-value shortfall")
    ax1.grid(axis="y", linestyle=":", alpha=0.5, linewidth=0.5)
    ax1.legend(loc="upper right", frameon=False)
    ax1.annotate("HVFHV (25,30)\nreal = $-$3.1", xy=(5 - 0.08, 22.3), xytext=(3.8, 125),
                 fontsize=6.2, arrowprops=dict(arrowstyle="->", lw=0.6, color="#1f4e79"), color="#1f4e79")

    # Panel (b): Forecast Smoothing — Shadow-price ratio gamma_pred / gamma_oracle
    for svc, col, mk, ls in [
        ("HVFHV", "#1f4e79", "o", "-"),
        ("Yellow", "#c0504d", "s", "--"),
    ]:
        sub = cal[cal["service"] == svc].sort_values("B")
        ax2.plot(
            sub["B"],
            sub["ratio_pred_over_oracle"],
            color=col,
            marker=mk,
            linestyle=ls,
            linewidth=1.3,
            markersize=4.5,
            label=f"{svc} ($\\gamma^-_{{\\mathrm{{pred}}}} / \\gamma^-_{{\\mathrm{{orac}}}}$)",
        )
    ax2.axhline(1.0, color="black", linewidth=0.7, linestyle=":")
    ax2.set_xlabel("Daily switching budget $B$ (swaps/day)")
    ax2.set_ylabel("Shadow-price ratio $\\gamma^-_{\\mathrm{pred}} / \\gamma^-_{\\mathrm{orac}}$")
    ax2.set_ylim(0.0, 1.12)
    ax2.set_xticks([5, 10, 15, 20, 25, 30, 35, 40])
    ax2.set_title("(b) Forecast smoothing: shadow-price deflation")
    ax2.grid(axis="y", linestyle=":", alpha=0.5, linewidth=0.5)
    ax2.legend(loc="lower left", frameon=False)

    fig.tight_layout(w_pad=1.8)
    fig.savefig(FIG_DIR / "fig2_c2_two_force_paradox.pdf", bbox_inches="tight")
    plt.close(fig)


def make_fig3() -> None:
    ms = pd.read_csv(V9_DATA / "exp3_regularized_matrix/exp3_matrix_summary.csv")
    ms = ms[(ms["split"] == "Q3_2025") & (ms["lag"] == 14)].copy()

    fig, axes = plt.subplots(1, 2, figsize=(7.0, 3.05), sharey=False)
    specs = [
        ("Cap_Oracle", "Cap-Oracle ($\\kappa$)", "#555555", ":", "none", 1.1),
        ("Joint_DiagL1", "Joint $\\kappa$+DiagL1", "#1f4e79", "-", "o", 1.35),
        ("Joint_Plugin", "Joint Plug-in", "#4f81bd", "--", "^", 1.05),
        ("Static_Hourly", "Static-Hourly (cap-$c$)", "#666666", "-.", "d", 1.0),
        ("Myopic_TunedFee", "Myopic Tuned-Fee", "#c0504d", "--", "s", 1.05),
        ("Myopic_Plugin", "Myopic Plug-in", "#800000", ":", "x", 1.15),
        ("Static_24h", "Static-24h (0 swaps)", "#000000", "-", "none", 0.9),
    ]
    for ax, svc in zip(axes, ("HVFHV", "Yellow")):
        sub = ms[ms["service"] == svc]
        kappas = sorted(sub["kappa"].unique().tolist())
        x = np.arange(len(kappas))
        klabs = [f"{k:.0f}" if k >= 100 else f"{k:.1f}" for k in kappas]
        for pol, lab, col, ls, mk, lw in specs:
            gp = sub[sub["policy"] == pol].sort_values("kappa")
            ax.plot(
                x,
                gp["mean_v_net_per_hr"].to_numpy(),
                label=lab,
                color=col,
                linestyle=ls,
                marker=mk,
                linewidth=lw,
                markersize=3.8,
            )
        ax.set_xticks(x)
        ax.set_xticklabels(klabs, rotation=28, ha="right", fontsize=6.8)
        ax.set_xlabel("Operational switching cost $\\kappa$ (pickups/swap)")
        ax.set_title(f"{svc} — NYC Q3/2025 (lag 14)")
        ax.grid(axis="y", linestyle=":", alpha=0.5, linewidth=0.5)
    axes[0].set_ylabel("Mean realized net value (pickups/hour)")
    axes[0].legend(loc="lower left", frameon=True, framealpha=0.9, edgecolor="none", fontsize=6.3)

    # Annotate dominant Joint vs Myopic gap at q75 on HVFHV
    h_q75 = ms[(ms["service"] == "HVFHV") & (ms["kappa"] == sorted(ms[ms["service"] == "HVFHV"]["kappa"].unique())[3])]
    jpi = float(h_q75[h_q75["policy"] == "Joint_Plugin"]["mean_v_net_per_hr"].iloc[0])
    mpi = float(h_q75[h_q75["policy"] == "Myopic_Plugin"]["mean_v_net_per_hr"].iloc[0])
    axes[0].annotate(
        "",
        xy=(3, jpi),
        xytext=(3, mpi),
        arrowprops=dict(arrowstyle="<->", color="#1f4e79", lw=1.0),
    )
    axes[0].text(
        3.16,
        0.5 * (jpi + mpi) + 55,
        f"+{jpi - mpi:.0f}\npickups/hr",
        fontsize=5.8,
        color="#1f4e79",
        va="center",
        ha="left",
        bbox=dict(boxstyle="round,pad=0.18", facecolor="white", edgecolor="#1f4e79", linewidth=0.4, alpha=0.95),
    )

    fig.tight_layout(w_pad=1.6)
    fig.savefig(FIG_DIR / "fig3_c3_kappa_regimes.pdf", bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    make_fig1()
    make_fig2()
    make_fig3()
    for f in sorted(FIG_DIR.glob("*.pdf")):
        print(f"Generated {f.name} ({f.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
