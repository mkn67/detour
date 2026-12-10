#!/usr/bin/env python3
"""Create a coverage–churn frontier and paired-effect plot from audit artifacts."""
import argparse
import hashlib
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import pandas as pd

BASE = Path('data/benchmarks/alternative_pickup_hotspots')


def sha256(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda: f.read(8 * 1024 * 1024), b''):
            h.update(b)
    return h.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    paths = {'May F2': BASE/'may_backtest_20261129_01', 'June F2': BASE/'june_evaluation_20261129_01',
             'June F4 (phụ)': BASE/'june_f4_evaluation_20261129_01'}
    effects = []
    churn_effects = []
    for group, folder in paths.items():
        summary = pd.read_csv(folder/'metrics.csv').set_index('policy')
        ci = json.loads((folder/'bootstrap_ci.json').read_text())['intervals']
        for left, right, key in [('P2_c2','P1_hourly','P2_minus_P1_coverage_pp'),
                                 ('P4_matched','P2_c2','P4_minus_P2_coverage_pp')]:
            effects.append({'group':group, 'contrast':f'{left} − {right}',
                            'estimate_pp':float(summary.loc[left,'coverage_pct']-summary.loc[right,'coverage_pct']),
                            'lower_pp':ci[key]['low'], 'upper_pp':ci[key]['high'],
                            'days':int(summary.loc[left,'days'])})
        interval = ci['P2_churn_reduction_fraction']
        churn_effects.append({'group': group,
                              'reduction_pct': 100*(1-summary.loc['P2_c2','churn']/summary.loc['P1_hourly','churn']),
                              'lower_pct': 100*interval['low'], 'upper_pct': 100*interval['high'],
                              'days': int(summary.loc['P2_c2','days'])})
    effect_df = pd.DataFrame(effects)
    effect_df.to_csv(args.output/'paired_effects.csv',index=False)
    fig, ax = plt.subplots(figsize=(9,5),layout='constrained')
    for i, row in effect_df.iterrows():
        ax.errorbar(row.estimate_pp, i, xerr=[[row.estimate_pp-row.lower_pp],[row.upper_pp-row.estimate_pp]],
                    fmt='o', capsize=3, color='#356782' if 'F4' not in row.group else '#b65f37')
    ax.axvline(0,color='#777777',linewidth=.8)
    ax.set_yticks(range(len(effect_df)), [f'{r.group} · {r.contrast} (n={r.days})' for r in effect_df.itertuples()])
    ax.invert_yaxis()
    ax.set_xlabel('Chênh lệch coverage (điểm phần trăm), CI bootstrap 95%')
    ax.set_title('Hiệu số coverage ghép cặp theo ngày')
    fig.savefig(args.output/'paired_effects_forest.png',dpi=180)
    plt.close(fig)
    churn_df = pd.DataFrame(churn_effects)
    churn_df.to_csv(args.output/'churn_reduction_effects.csv',index=False)
    fig, ax = plt.subplots(figsize=(8,3.5),layout='constrained')
    for i, row in churn_df.iterrows():
        ax.errorbar(row.reduction_pct, i,
                    xerr=[[row.reduction_pct-row.lower_pct],[row.upper_pct-row.reduction_pct]],
                    fmt='o', capsize=3, color='#356782' if 'F4' not in row.group else '#b65f37')
    ax.axvline(20, color='#777777', linewidth=.8, linestyle='--', label='Mục tiêu 20% sau pilot')
    ax.set_yticks(range(len(churn_df)), [f'{r.group} (n={r.days})' for r in churn_df.itertuples()])
    ax.invert_yaxis()
    ax.set_xlabel('Giảm churn của P2 so với P1 (%), CI bootstrap 95%')
    ax.set_title('Hiệu số churn ghép cặp theo ngày')
    ax.legend(frameon=False,fontsize=8)
    fig.savefig(args.output/'churn_reduction_forest.png',dpi=180)
    plt.close(fig)
    summary = pd.read_csv(paths['June F2']/'metrics.csv')
    summary = summary[~summary.policy.str.startswith('O')].copy()
    summary['churn_per_day'] = summary.churn/summary.days
    summary['nondominated'] = [not any((summary.churn_per_day <= row.churn_per_day) &
                                       (summary.coverage_pct >= row.coverage_pct) &
                                       ((summary.churn_per_day < row.churn_per_day) | (summary.coverage_pct > row.coverage_pct)))
                                for row in summary.itertuples()]
    summary.to_csv(args.output/'june_f2_frontier.csv',index=False)
    fig, ax = plt.subplots(figsize=(8,5),layout='constrained')
    for row in summary.itertuples():
        ax.scatter(row.churn_per_day, row.coverage_pct, s=45,
                   label=row.policy, alpha=1 if row.nondominated else .55,
                   edgecolors='black' if row.nondominated else 'none', linewidths=.9)
    ax.set_xlabel('Vùng thêm mới trung bình mỗi ngày')
    ax.set_ylabel('Coverage pooled (%)')
    ax.set_title('Coverage–churn June F2 · viền đen: điểm không bị chi phối')
    ax.legend(loc='center left', bbox_to_anchor=(1.01, .5), fontsize=7, frameon=False)
    fig.savefig(args.output/'june_f2_frontier.png',dpi=180)
    plt.close(fig)
    manifest={'code_sha256':sha256(Path(__file__)),'inputs':{f'{group}/{file}':sha256(folder/file)
              for group,folder in paths.items() for file in ['metrics.csv','bootstrap_ci.json']},
              'frontier':'nondominated among evaluated non-oracle policies only',
              'forest':'paired bootstrap CI from stored artifacts; F4 is secondary'}
    (args.output/'manifest.json').write_text(json.dumps(manifest,indent=2,ensure_ascii=False)+'\n')
    print('Wrote forest and frontier plots')


if __name__ == '__main__': main()
