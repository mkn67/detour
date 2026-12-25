from pathlib import Path
import matplotlib.pyplot as plt
from matplotlib.ticker import FormatStrFormatter, MaxNLocator
import pandas as pd

ROOT = Path(__file__).resolve().parents[5]
OUT = Path(__file__).resolve().parent
G4 = ROOT / "data/benchmarks/alternative_pickup_hotspots/v8/g4_transfer_and_regimes"

plt.rcParams.update({
    "font.size": 8.0,
    "axes.titlesize": 9.0,
    "axes.labelsize": 8.2,
    "xtick.labelsize": 7.5,
    "ytick.labelsize": 7.5,
    "legend.fontsize": 7.0,
    "pdf.fonttype": 42,
    "svg.fonttype": "none",
})


def make_fig1_coverage_downside() -> None:
    """Figure 1: Coverage vs. mean transition downside (Q3/2025, K=10, c=2)."""
    d = pd.read_csv(G4 / "g4_q3_2025_results.csv")
    specs = [
        ("Greedy-Cap2", "Greedy Cap-2", "o", "white", "black"),
        ("24h-Full-Horizon", "24h Full-Horizon", "s", "#4d4d4d", "black"),
        ("MCF-ConstCost", "MCF-ConstCost", "^", "white", "black"),
        ("MCF-PureDiagL1", "MCF-PureDiagL1", "D", "black", "black"),
    ]
    offsets = {
        "HVFHV": {
            "Greedy-Cap2": (6, -3),
            "24h-Full-Horizon": (-10, -4),
            "MCF-ConstCost": (6, 2),
            "MCF-PureDiagL1": (-10, 5),
        },
        "Yellow": {
            "Greedy-Cap2": (6, -3),
            "24h-Full-Horizon": (-10, -4),
            "MCF-ConstCost": (-10, 4),
            "MCF-PureDiagL1": (-10, 4),
        },
    }
    fig, axes = plt.subplots(1, 2, figsize=(7.0, 3.05), constrained_layout=True)
    for ax, service, fmt in zip(axes, ["HVFHV", "Yellow"], ["%.3f", "%.2f"]):
        q = d[d.service.eq(service)]
        for i, (policy, label, marker, fcolor, ecolor) in enumerate(specs, start=1):
            z = q[q.policy.eq(policy)]
            cov = 100.0 * z.selected_pickups.sum() / z.total_pickups.sum()
            dd = float(z.D_d.mean())
            ax.scatter(
                cov,
                dd,
                s=46,
                marker=marker,
                facecolors=fcolor,
                edgecolors=ecolor,
                linewidths=1.0,
                label=f"{i}. {label}" if service == "HVFHV" else None,
                zorder=3,
            )
            dx, dy = offsets[service][policy]
            ax.annotate(
                str(i),
                (cov, dd),
                xytext=(dx, dy),
                textcoords="offset points",
                fontsize=7.5,
                ha="left" if dx >= 0 else "right",
                va="center",
            )
        ax.set_title(service)
        ax.set_xlabel("Pooled coverage (%)")
        ax.set_ylabel(r"Mean transition downside $D_d$")
        ax.xaxis.set_major_locator(MaxNLocator(nbins=4))
        ax.xaxis.set_major_formatter(FormatStrFormatter(fmt))
        ax.yaxis.set_major_locator(MaxNLocator(nbins=5))
        ax.margins(x=0.18, y=0.16)
        ax.grid(axis="both", linestyle=":", color="0.72", linewidth=0.6)
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].legend(frameon=False, loc="lower left", handletextpad=0.35, borderpad=0.2)
    fig.savefig(OUT / "coverage_downside_regimes.pdf", bbox_inches="tight")
    fig.savefig(OUT / "coverage_downside_regimes.svg", bbox_inches="tight")
    plt.close(fig)


def make_fig2_cap_tightness() -> None:
    """Figure 2: Cap-tightness decay of lookahead coverage gain (K in {5,10,15}, c in {1,2,3})."""
    d = pd.read_csv(G4 / "g4_c2_regimes_recomputed.csv")
    k_styles = [
        (5, ":", "o", "white", "#555555"),
        (10, "--", "s", "#555555", "black"),
        (15, "-", "D", "black", "black"),
    ]
    fig, axes = plt.subplots(1, 2, figsize=(7.0, 2.9), constrained_layout=True)
    for ax, service in zip(axes, ["HVFHV", "Yellow"]):
        q = d[d.service.eq(service)]
        for k_val, ls, marker, fcolor, lcolor in k_styles:
            xs, ys = [], []
            for c_val in (1, 2, 3):
                sub = q[q.K.eq(k_val) & q.c.eq(c_val)]
                fh = sub[sub.method.eq("24h-Full-Horizon")]
                gr = sub[sub.method.eq("Greedy-Cap")]
                if fh.empty or gr.empty:
                    # Fallback lookup in case method names vary slightly
                    meths = sorted(sub.method.unique())
                    fh = sub[sub.method.eq([m for m in meths if "Full" in m or "FH" in m][0])]
                    gr = sub[sub.method.eq([m for m in meths if "Greedy" in m or "Myopic" in m][0])]
                dcov = 100.0 * (
                    fh.selected_pickups.sum() / fh.total_pickups.sum()
                    - gr.selected_pickups.sum() / gr.total_pickups.sum()
                )
                xs.append(c_val)
                ys.append(dcov)
            ax.plot(
                xs,
                ys,
                linestyle=ls,
                color=lcolor,
                linewidth=1.15,
                marker=marker,
                markersize=5.2,
                markerfacecolor=fcolor,
                markeredgecolor="black",
                markeredgewidth=0.9,
                label=f"$K={k_val}$" if service == "HVFHV" else None,
                zorder=3,
            )
        ax.axhline(0.0, color="0.4", linewidth=0.7, linestyle="-")
        ax.set_xticks([1, 2, 3])
        ax.set_xlabel(r"Hourly swap cap $c$ (swaps/h)")
        ax.set_ylabel(r"$\Delta$ pooled coverage (pp)")
        ax.set_title(service)
        ax.yaxis.set_major_locator(MaxNLocator(nbins=5))
        ax.margins(x=0.14, y=0.14)
        ax.grid(axis="y", linestyle=":", color="0.72", linewidth=0.6)
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].legend(frameon=False, loc="upper right", handlelength=2.2)
    fig.savefig(OUT / "cap_tightness_grid.pdf", bbox_inches="tight")
    fig.savefig(OUT / "cap_tightness_grid.svg", bbox_inches="tight")
    plt.close(fig)


def make_fig3_switching_slices() -> None:
    """Figure 3: 1D switching-penalty tradeoff (mean swaps/day vs. mean downside D_d)."""
    d = pd.read_csv(G4 / "g4_slices_1d.csv")
    axis_styles = [
        ("gamma_constcost", "MCF-ConstCost (sweep $\\gamma$)", "--", "^", "white", "#555555"),
        ("lam_diag_M28", "MCF-PureDiagL1 (sweep $\\lambda_{\\mathrm{diag}}$)", "-", "D", "black", "black"),
    ]
    fig, axes = plt.subplots(1, 2, figsize=(7.0, 2.9), constrained_layout=True)
    for ax, service in zip(axes, ["HVFHV", "Yellow"]):
        q = d[d.service.eq(service)]
        for axis_name, label, ls, marker, fcolor, lcolor in axis_styles:
            sub = q[q.slice_axis.eq(axis_name)].sort_values("mean_swaps_per_day")
            ax.plot(
                sub.mean_swaps_per_day,
                sub.mean_D_d,
                linestyle=ls,
                color=lcolor,
                linewidth=1.15,
                marker=marker,
                markersize=4.8,
                markerfacecolor=fcolor,
                markeredgecolor="black",
                markeredgewidth=0.9,
                label=label if service == "HVFHV" else None,
                zorder=3,
            )
        ax.set_xlabel("Mean swaps per day")
        ax.set_ylabel(r"Mean transition downside $D_d$")
        ax.set_title(service)
        ax.xaxis.set_major_locator(MaxNLocator(nbins=5))
        ax.yaxis.set_major_locator(MaxNLocator(nbins=5))
        ax.margins(x=0.10, y=0.12)
        ax.grid(axis="both", linestyle=":", color="0.72", linewidth=0.6)
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].legend(frameon=False, loc="upper left", handlelength=2.2)
    fig.savefig(OUT / "switching_penalty_slices.pdf", bbox_inches="tight")
    fig.savefig(OUT / "switching_penalty_slices.svg", bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    make_fig1_coverage_downside()
    make_fig2_cap_tightness()
    make_fig3_switching_slices()
    print("Generated 3 monochrome vector figures in", OUT)
