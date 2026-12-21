from pathlib import Path
import pandas as pd
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[5]
OUT = Path(__file__).resolve().parent
p = ROOT / 'data/benchmarks/alternative_pickup_hotspots/v8/g4_transfer_and_regimes/g4_q3_2025_results.csv'
d = pd.read_csv(p)
colors = {'Greedy-Cap2':'black','24h-Full-Horizon':'#555555','MCF-ConstCost':'#999999','MCF-PureDiagL1':'#222222'}
markers = {'Greedy-Cap2':'o','24h-Full-Horizon':'s','MCF-ConstCost':'^','MCF-PureDiagL1':'D'}
fig, axes = plt.subplots(1, 2, figsize=(7.1, 3.2), constrained_layout=True)
for ax, service in zip(axes, ['HVFHV','Yellow']):
    q = d[d.service.eq(service)]
    order = list(colors)
    x = range(len(order))
    for i, policy in enumerate(order):
        z = q[q.policy.eq(policy)]
        cov = 100*z.selected_pickups.sum()/z.total_pickups.sum()
        dd = z.D_d.mean()
        ax.scatter(cov, dd, s=42, marker=markers[policy], facecolors='white' if policy in ('Greedy-Cap2','MCF-ConstCost') else colors[policy], edgecolors='black', linewidths=1.0, label=policy if service=='HVFHV' else None, zorder=3)
        ax.annotate(str(i+1), (cov,dd), xytext=(4,4), textcoords='offset points', fontsize=8)
    ax.set_title(service)
    ax.set_xlabel('Pooled coverage (%)')
    ax.set_ylabel('Mean transition downside $D_d$')
    ax.grid(axis='both', linestyle=':', color='0.7', linewidth=.6)
    ax.spines[['top','right']].set_visible(False)
axes[0].legend(frameon=False, fontsize=7, loc='best')
fig.savefig(OUT/'coverage_downside_regimes.pdf', bbox_inches='tight')
fig.savefig(OUT/'coverage_downside_regimes.svg', bbox_inches='tight')
