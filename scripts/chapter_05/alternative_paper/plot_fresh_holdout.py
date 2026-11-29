#!/usr/bin/env python3
"""Plot audited June holdout results from saved metric artifacts."""
import argparse
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import pandas as pd


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--policy-metrics', required=True, type=Path)
    p.add_argument('--forecast-metrics', required=True, type=Path)
    p.add_argument('--output', required=True, type=Path)
    args = p.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    policy = pd.read_csv(args.policy_metrics).set_index('policy')
    fig, ax = plt.subplots(figsize=(8, 5), layout='constrained')
    for name, label in [('P1_hourly','P1 hàng giờ'), ('P2_c1','P2 cap 1'), ('P2_c2','P2 cap 2'),
                        ('P2_c4','P2 cap 4'), ('P4_matched','P4 cùng ngân sách')]:
        r = policy.loc[name]
        ax.scatter(r.churn / r.days, r.coverage_pct, s=52, label=label)
    ax.set_xlabel('Số vùng thay mới trung bình mỗi ngày')
    ax.set_ylabel('Coverage tổng hợp (%)')
    ax.set_title('Tháng 06 — Coverage và số lần thay vùng')
    ax.legend(loc='lower right', fontsize=8, frameon=False)
    fig.savefig(args.output / 'coverage_churn_june.png', dpi=180)
    plt.close(fig)
    forecast = pd.read_csv(args.forecast_metrics)
    fig, axes = plt.subplots(1, 2, figsize=(10, 4), layout='constrained')
    axes[0].bar(forecast.method, forecast.WAPE * 100, color='#3b6b86')
    axes[0].set_ylabel('WAPE (%)')
    axes[0].set_title('Sai số dự báo')
    axes[1].bar(forecast.method, forecast.coverage_pct, color='#d29a3c')
    axes[1].set_ylabel('Coverage của P1 (%)')
    axes[1].set_title('Coverage chọn top-10')
    fig.suptitle('Tháng 06 — Dự báo và quyết định')
    fig.savefig(args.output / 'forecast_vs_coverage_june.png', dpi=180)
    plt.close(fig)
    print('Saved June charts')


if __name__ == '__main__':
    main()
