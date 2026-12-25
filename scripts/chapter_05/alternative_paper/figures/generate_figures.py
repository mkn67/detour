#!/usr/bin/env python3
"""Generate 3 publication-grade, grayscale-readable vector PDF figures for FCDS Option A.

Reads strictly from data/benchmarks/alternative_pickup_hotspots/.
Outputs under chapters/05_conclusion_future_work/alternative_paper/manuscript/figures/.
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
V9_DATA = ROOT / "data/benchmarks/alternative_pickup_hotspots"
FIG_DIR = ROOT / "chapters/05_conclusion_future_work/alternative_paper/manuscript/figures"

plt.rcParams.update(
    {
        "font.family": "serif",
        "font.size": 8.5,
        "axes.labelsize": 8.2,
        "axes.titlesize": 8.8,
        "legend.fontsize": 6.4,
        "xtick.labelsize": 7.0,
        "ytick.labelsize": 7.2,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.linewidth": 0.7,
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
    }
)


def make_fig1() -> None:
    """Figure 1: Hybrid Exact (100% IP-opt, primary) vs. Persistent MILP vs. Alg. 1 (heuristic)."""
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
    alg1 = [
        hyb_summ["datasets"][hyb_keys[lbl]]["alg1_s_median"] if lbl in hyb_keys else e[1]["alg1_total_s_median"]
        for lbl, e in zip(labels, entries)
    ]
    milp = [
        hyb_summ["datasets"][hyb_keys[lbl]]["full_milp_s_median"] if lbl in hyb_keys else e[1]["milp_frontier_solve_s_median"]
        for lbl, e in zip(labels, entries)
    ]
    hyb = [
        hyb_summ["datasets"][hyb_keys[lbl]]["hyb_total_s_median"] if lbl in hyb_keys else np.nan
        for lbl in labels
    ]
    hyb_spd = [
        hyb_summ["datasets"][hyb_keys[lbl]]["speedup_hyb_vs_full_median"] if lbl in hyb_keys else np.nan
        for lbl in labels
    ]
    max_ds = [e[1]["max_cycle_ds"] for e in entries]
    m_minus_1 = [e[1]["m_minus_1"] for e in entries]
    gap0 = [e[1]["gap_zero_pct"] for e in entries]

    x = np.arange(len(labels))
    w = 0.27
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.1, 3.15), gridspec_kw={"width_ratios": [1.42, 1.0]})

    # Panel (a): Put Hybrid Exact (100% IP-opt) prominently in dark blue; Alg 1 heuristic lighter.
    hyb_idx = [i for i, v in enumerate(hyb) if np.isfinite(v)]
    alg_x = [x[i] - w if np.isfinite(hyb[i]) else x[i] - 0.5 * w for i in range(len(labels))]
    milp_x = [x[i] + w if np.isfinite(hyb[i]) else x[i] + 0.5 * w for i in range(len(labels))]
    ax1.bar(
        [x[i] for i in hyb_idx],
        [hyb[i] for i in hyb_idx],
        width=w,
        color="#1f4e79",
        edgecolor="black",
        linewidth=0.45,
        label="Hybrid Exact (100% IP-opt, serial)",
        zorder=3,
    )
    ax1.bar(
        milp_x,
        milp,
        width=w,
        color="#d9d9d9",
        edgecolor="black",
        linewidth=0.45,
        hatch="///",
        label="Persistent HiGHS MILP",
        zorder=2,
    )
    ax1.bar(
        alg_x,
        alg1,
        width=w,
        color="#9dbcd4",
        edgecolor="black",
        linewidth=0.45,
        hatch="..",
        label="Alg. 1 (certified heuristic)",
        zorder=2,
    )
    ax1.set_yscale("log")
    ax1.set_ylim(2e-3, 3.0e4)
    ax1.set_xticks(x)
    ax1.set_xticklabels(labels, rotation=32, ha="right", fontsize=6.8)
    ax1.set_ylabel("Median full-frontier time (s, log scale)")
    ax1.set_title("(a) Full-frontier runtime & Hybrid Exact speedup")
    ax1.grid(axis="y", linestyle=":", alpha=0.5, linewidth=0.5)
    ax1.legend(loc="upper left", frameon=True, framealpha=0.92, edgecolor="none", fontsize=5.8)
    for i, sp in enumerate(hyb_spd):
        if np.isfinite(sp):
            txt = f"{sp:.1f}x"
            y_top = max(alg1[i], milp[i], hyb[i])
            ax1.text(x[i], y_top * 1.45, txt, ha="center", va="bottom", fontsize=5.8, fontweight="bold", color="#1f4e79")
        else:
            # Non-hybrid synthetic suites: label heuristic speedup with (h) suffix clearly.
            sp_h = milp[i] / max(alg1[i], 1e-12)
            txt = f"{sp_h:.0f}x(h)" if sp_h >= 10 else f"{sp_h:.1f}x(h)"
            y_top = max(alg1[i], milp[i])
            ax1.text(x[i], y_top * 1.45, txt, ha="center", va="bottom", fontsize=5.1, color="#555555")

    # Panel (b): Max observed cycle delta_s vs worst-case m-1 + exact gap=0% line (0-100%).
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
    """Figure 2: (a) Model-dependent Optimizer's Curse on NYC HVFHV; (b) Cross-city shadow-price deflation."""
    sf_base = pd.read_csv(V9_DATA / "exp2_shadow_prices/exp2_shortfall_summary.csv")
    cal_base = pd.read_csv(V9_DATA / "exp2_shadow_prices/exp2_shadow_calibration.csv")
    sf_up = pd.read_csv(V9_DATA / "exp2_shadow_prices/exp2_upgrades_shortfall.csv")
    cal_up = pd.read_csv(V9_DATA / "exp2_shadow_prices/exp2_upgrades_calibration.csv")

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.1, 3.05))

    # Panel (a): NYC HVFHV shortfall across (B1, B2) from (10,15) to (35,40) (zoomed where curse bites)
    iv_keep = [10, 15, 20, 25, 30, 35]
    iv_labels = [f"({b},{b+5})" for b in iv_keep]
    x = np.arange(len(iv_keep))

    series_a = [
        ("Raw-Lag14 (17.2%)", sf_base[(sf_base.service == "HVFHV") & (sf_base.forecaster == "raw_lag14")], "#8c1d18", "s", "--"),
        ("Same-DOW L=14 (14.6%)", sf_base[(sf_base.service == "HVFHV") & (sf_base.forecaster == "lag14")], "#1f4e79", "o", "-"),
        ("HistGBDT L=14 (14.6%)", sf_up[(sf_up.service == "HVFHV") & (sf_up.forecaster == "ml_hgbt_lag14")], "#2e7d32", "^", "-."),
        ("HistGBDT L=1 (13.1%)", sf_up[(sf_up.service == "HVFHV") & (sf_up.forecaster == "ml_hgbt_lag1")], "#555555", "D", ":"),
    ]
    for lab, sub, col, mk, ls in series_a:
        gp = sub[sub["B1"].isin(iv_keep)].sort_values("B1")
        y = gp["shortfall_pred_minus_real"].to_numpy()
        ax1.plot(x, y, color=col, marker=mk, linestyle=ls, linewidth=1.15, markersize=4.0, label=lab)
    ax1.axhline(0.0, color="black", linewidth=0.7, linestyle=":")
    ax1.set_xticks(x)
    ax1.set_xticklabels(iv_labels, rotation=28, ha="right", fontsize=7.0)
    ax1.set_xlabel("Budget interval $(B_1, B_2)$ (swaps/day)")
    ax1.set_ylabel("Pooled shortfall (pred $-$ real, pickups/swap)")
    ax1.set_title("(a) NYC HVFHV shortfall: naive vs. causal ML")
    ax1.set_ylim(-10, 96)
    ax1.grid(axis="y", linestyle=":", alpha=0.5, linewidth=0.5)
    ax1.legend(loc="upper right", frameon=True, framealpha=0.95, edgecolor="none", fontsize=5.8)
    ax1.annotate(
        "(25,30) real.:\nDOW $-$3.1\nHGBT +9.3 / +4.7",
        xy=(3, 22.3),
        xytext=(0.02, 41.5),
        fontsize=5.1,
        color="#1f4e79",
        bbox=dict(boxstyle="round,pad=0.18", fc="white", ec="none", alpha=0.9),
        arrowprops=dict(arrowstyle="->", lw=0.6, color="#1f4e79", connectionstyle="arc3,rad=-0.1"),
    )

    # Panel (b): Cross-city shadow-price ratio gamma_pred / gamma_oracle
    series_b = [
        ("London Raw-Lag14 (85.0%)", cal_up[(cal_up.service == "London") & (cal_up.forecaster == "raw_lag14")], "#8c1d18", "s", "--"),
        ("London Same-DOW L=14 (71.9%)", cal_up[(cal_up.service == "London") & (cal_up.forecaster == "lag14")], "#1f4e79", "o", "-"),
        ("NYC HVFHV Same-DOW L=14", cal_base[(cal_base.service == "HVFHV") & (cal_base.forecaster == "lag14")], "#2e7d32", "^", "-."),
        ("NYC HVFHV HistGBDT L=1", cal_up[(cal_up.service == "HVFHV") & (cal_up.forecaster == "ml_hgbt_lag1")], "#555555", "D", ":"),
    ]
    for lab, sub, col, mk, ls in series_b:
        gp = sub.sort_values("B")
        ax2.plot(gp["B"], gp["ratio_pred_over_oracle"], color=col, marker=mk, linestyle=ls, linewidth=1.2, markersize=4.1, label=lab)
    ax2.axhline(1.0, color="black", linewidth=0.7, linestyle=":")
    ax2.set_xlabel("Daily switching budget $B$ (swaps/day)")
    ax2.set_ylabel("Shadow-price ratio $\\gamma^-_{\\mathrm{pred}} / \\gamma^-_{\\mathrm{orac}}$")
    ax2.set_ylim(0.0, 1.15)
    ax2.set_xticks([5, 10, 15, 20, 25, 30, 35, 40])
    ax2.set_title("(b) Cross-city shadow-price deflation")
    ax2.grid(axis="y", linestyle=":", alpha=0.5, linewidth=0.5)
    ax2.legend(loc="lower left", frameon=True, framealpha=0.92, edgecolor="none", fontsize=5.8)

    fig.tight_layout(w_pad=1.8)
    fig.savefig(FIG_DIR / "fig2_c2_two_force_paradox.pdf", bbox_inches="tight")
    plt.close(fig)


def make_fig3() -> None:
    """Figure 3: (a) MPC Horizon-Value Curve across cities/kappas; (b) Causal ML vs. Same-DOW & DiagL1."""
    sd = pd.read_csv(V9_DATA / "exp3_regularized_matrix/exp3_upgrades_mpc_samedow.csv")
    ld = pd.read_csv(V9_DATA / "exp3_regularized_matrix/exp3_upgrades_london_mpc.csv")
    ml = pd.read_csv(V9_DATA / "exp3_regularized_matrix/exp3_upgrades_ml_summary.csv")
    ms = pd.read_csv(V9_DATA / "exp3_regularized_matrix/exp3_matrix_summary.csv")

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.1, 3.05))

    # Panel (a): Horizon-Value Curve (% of 24h gain captured vs H in {1, 2, 4, 6, 24})
    hs = [1, 2, 4, 6, 24]
    hx = np.arange(len(hs))
    hlabs = ["1\n(Myo)", "2", "4", "6", "24\n(Joint)"]
    pols = ["Myopic_Plugin", "MPC_H2", "MPC_H4", "MPC_H6", "Joint_Plugin"]

    def _pct_curve(df: pd.DataFrame, svc: str, kap: float) -> list[float]:
        sub = df[(df["split"] == "Q3_2025") & (df["service"] == svc) & (np.isclose(df["kappa"], kap))]
        mp = {r["policy"]: float(r["pct_of_24h_gain"]) for _, r in sub.iterrows()}
        return [0.0 if p == "Myopic_Plugin" else (100.0 if p == "Joint_Plugin" else mp[p]) for p in pols]

    curves = [
        ("HVFHV $q_{50}$ ($\\kappa=113.8$)", _pct_curve(sd, "HVFHV", 113.8), "#1f4e79", "o", "-"),
        ("HVFHV $q_{90}$ ($\\kappa=1147.4$)", _pct_curve(sd, "HVFHV", 1147.4), "#2e7d32", "^", "-."),
        ("London $q_{90}$ ($\\kappa=80.9$, $Z=810$)", _pct_curve(ld, "London", 80.9), "#555555", "D", ":"),
        ("Yellow $q_{90}$ ($\\kappa=1662.8$)", _pct_curve(sd, "Yellow", 1662.8), "#8c1d18", "s", "--"),
    ]
    for lab, vals, col, mk, ls in curves:
        ax1.plot(hx, vals, label=lab, color=col, marker=mk, linestyle=ls, linewidth=1.25, markersize=4.2)
    ax1.axhline(100.0, color="black", linewidth=0.6, linestyle=":")
    ax1.set_xticks(hx)
    ax1.set_xticklabels(hlabs, fontsize=7.0)
    ax1.set_xlabel("Receding-horizon planning window $H$ (hours)")
    ax1.set_ylabel("Share of 24h gain captured (%)")
    ax1.set_ylim(-5, 136)
    ax1.set_yticks([0, 20, 40, 60, 80, 100])
    ax1.set_title("(a) Horizon-value curve across cost regimes")
    ax1.grid(axis="y", linestyle=":", alpha=0.5, linewidth=0.5)
    ax1.legend(loc="upper left", ncol=2, frameon=True, framealpha=0.95, edgecolor="none", fontsize=4.9, columnspacing=0.9, handlelength=1.8)

    # Panel (b): HVFHV Q3/2025 HistGBDT L=1 vs Same-DOW L=14 across kappa quantiles
    q_labels = ["0", "$q_{25}$", "$q_{50}$", "$q_{75}$", "$q_{90}$", "$\\kappa_{\\mathrm{stat}}$", "1.25$\\kappa_{\\mathrm{stat}}$"]
    qx = np.arange(len(q_labels))

    def _vals_sorted(df: pd.DataFrame, pol: str) -> np.ndarray:
        return df[df["policy"] == pol].sort_values("kappa")["mean_v_net_per_hr"].to_numpy()

    ml_hv1 = ml[(ml["split"] == "Q3_2025") & (ml["service"] == "HVFHV") & (ml["lag"] == 1)]
    sd_hv14 = ms[(ms["split"] == "Q3_2025") & (ms["service"] == "HVFHV") & (ms["lag"] == 14)]

    p_specs = [
        ("Cap-Oracle (HGBT L=1)", _vals_sorted(ml_hv1, "Cap_Oracle"), "#444444", ":", "none", 1.05),
        ("HGBT L=1 Joint Plug-in", _vals_sorted(ml_hv1, "Joint_Plugin"), "#1f4e79", "-", "o", 1.3),
        ("HGBT L=1 Joint DiagL1", _vals_sorted(ml_hv1, "Joint_DiagL1"), "#5b9bd5", "--", "x", 1.15),
        ("HGBT L=1 MPC H=4", _vals_sorted(ml_hv1, "MPC_H4"), "#2e7d32", "-.", "^", 1.1),
        ("Same-DOW L=14 Joint PI", _vals_sorted(sd_hv14, "Joint_Plugin"), "#666666", "--", "d", 0.95),
        ("Same-DOW L=14 Myo H=1", _vals_sorted(sd_hv14, "Myopic_Plugin"), "#8c1d18", ":", "s", 1.1),
    ]
    for lab, ys, col, ls, mk, lw in p_specs:
        ax2.plot(qx, ys, label=lab, color=col, linestyle=ls, marker=mk, linewidth=lw, markersize=3.8)
    ax2.set_xticks(qx)
    ax2.set_xticklabels(q_labels, rotation=24, ha="right", fontsize=6.7)
    ax2.set_xlabel("Switching-cost quantile $\\kappa$")
    ax2.set_ylabel("Mean realized net value (pickups/hour)")
    ax2.set_title("(b) HVFHV Q3/2025: HistGBDT L=1 vs. Same-DOW")
    ax2.grid(axis="y", linestyle=":", alpha=0.5, linewidth=0.5)
    ax2.legend(loc="upper right", frameon=True, framealpha=0.95, edgecolor="none", fontsize=5.5)

    fig.tight_layout(w_pad=1.8)
    fig.savefig(FIG_DIR / "fig3_c3_kappa_regimes.pdf", bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    make_fig1()
    make_fig2()
    make_fig3()
    for f in sorted(FIG_DIR.glob("*.pdf")):
        print(f"Generated {f.name} ({f.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
