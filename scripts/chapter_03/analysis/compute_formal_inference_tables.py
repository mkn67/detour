#!/usr/bin/env python3
"""Compute formal non-parametric statistical inference tables (Wilcoxon, Holm, Cliff's delta).

Reads frozen run-level CSVs (S3 10-block, 96-run AQE ablation confirmation, and 32-run
replication pilot) and computes paired ratio bootstrap CIs, exact paired Wilcoxon
signed-rank tests, exact paired sign-flip tests, Holm-Bonferroni adjusted p-values,
and Cliff's delta effect sizes without mutating any frozen benchmark outputs.
"""
from __future__ import annotations

import argparse
import itertools
from pathlib import Path
from typing import Iterable, Sequence

import numpy as np
import pandas as pd
from scipy.stats import wilcoxon

ROOT = Path(__file__).resolve().parents[3]

DEFAULT_S3_RUNS = (
    ROOT
    / "data/benchmarks/phase_c/s3_10block_20261123/retry_1500m"
    / "benchmark_nd3_join_runs_official_standalone_auto_strategy_comparison.csv"
)
DEFAULT_SUPP_RUNS = (
    ROOT
    / "data/benchmarks/phase_c/supplement_pilot_20261125_OQ8HCM/results"
    / "phase_c_supplement_confirmation_20261125T142141Z/runs.csv"
)
DEFAULT_REPL_RUNS = (
    ROOT
    / "data/benchmarks/phase_c/replication_pilot_20261128"
    / "confirmation_20261128T072821Z_GDPsIA/results/runs.csv"
)

SUPPLEMENT_CONTRASTS = [
    ("A0_AQE_NO_COALESCE", "A_SMJ", "A0/A — AQE (no coalesce) vs SMJ", False),
    ("B_AQE_COALESCE", "A0_AQE_NO_COALESCE", "B/A0 — thêm coalescing", True),
    ("C_AQE_COALESCE_SKEW", "B_AQE_COALESCE", "C/B — bật skew optimization", True),
    ("D_SALTING_S8", "A_SMJ", "D/A — Salting so với SMJ", False),
    ("E_SALTING_S8_AQE_COALESCE", "B_AQE_COALESCE", "E/B — thêm Salting vào coalescing", False),
    ("E_SALTING_S8_AQE_COALESCE", "C_AQE_COALESCE_SKEW", "E/C — Salting+coalesce vs AQE skew", True),
]


def holm_adjust(pvalues: Sequence[float]) -> np.ndarray:
    """Apply Holm-Bonferroni step-down adjustment to a family of raw p-values."""
    arr = np.asarray(pvalues, dtype=float)
    if arr.size == 0:
        return arr
    order = np.argsort(arr)
    adjusted = np.empty(arr.size, dtype=float)
    running = 0.0
    total = arr.size
    for rank, idx in enumerate(order):
        running = max(running, (total - rank) * float(arr[idx]))
        adjusted[idx] = min(1.0, running)
    return adjusted


def cliffs_delta(x: Iterable[float], y: Iterable[float]) -> float:
    """Compute non-parametric Cliff's delta P(X > Y) - P(X < Y)."""
    ax = np.asarray(list(x), dtype=float)
    ay = np.asarray(list(y), dtype=float)
    if ax.size == 0 or ay.size == 0:
        raise ValueError("Inputs to cliffs_delta must be non-empty.")
    diff = ax[:, None] - ay[None, :]
    return float((np.sum(diff > 0) - np.sum(diff < 0)) / (ax.size * ay.size))


def cliff_magnitude(delta: float) -> str:
    """Classify |Cliff's delta| using Romano et al. (2006) thresholds."""
    ad = abs(float(delta))
    if ad < 0.147:
        return "negligible"
    if ad < 0.330:
        return "small"
    if ad < 0.474:
        return "medium"
    return "large"


def exact_sign_flip_p(differences: Iterable[float]) -> float:
    """Two-sided exact paired sign-flip permutation p-value on mean difference."""
    diff = np.asarray(list(differences), dtype=float)
    if diff.size == 0:
        raise ValueError("differences must be non-empty.")
    observed = abs(float(np.mean(diff)))
    permuted = [
        abs(float(np.mean(diff * np.array(signs))))
        for signs in itertools.product((-1.0, 1.0), repeat=diff.size)
    ]
    return float(sum(val >= observed - 1e-12 for val in permuted) / len(permuted))


def evaluate_paired_contrast(
    dataset_id: str,
    workload_id: str,
    contrast_label: str,
    numerator_name: str,
    denominator_name: str,
    x_values: Sequence[float],
    y_values: Sequence[float],
    *,
    primary_family: bool,
    bootstrap_resamples: int,
    bootstrap_seed: int,
    use_integers_rng: bool = False,
) -> dict[str, object]:
    """Compute paired inferential statistics for one contrast."""
    x = np.asarray(x_values, dtype=float)
    y = np.asarray(y_values, dtype=float)
    if x.shape != y.shape or x.size < 2:
        raise ValueError(f"Mismatched or tiny paired sample for {contrast_label}: {x.shape} vs {y.shape}")
    ratios = x / y
    diffs = x - y

    rng = np.random.default_rng(bootstrap_seed)
    if use_integers_rng:
        draws = rng.integers(0, ratios.size, size=(bootstrap_resamples, ratios.size))
        sampled = ratios[draws]
    else:
        sampled = rng.choice(ratios, size=(bootstrap_resamples, ratios.size), replace=True)
    lo, hi = np.quantile(np.median(sampled, axis=1), [0.025, 0.975])

    w_ratio = float(wilcoxon(ratios, np.ones_like(ratios), alternative="two-sided", method="exact").pvalue)
    w_diff = float(wilcoxon(diffs, alternative="two-sided", method="exact").pvalue)
    sf_p = exact_sign_flip_p(diffs)
    delta = cliffs_delta(x, y)

    if hi < 0.95:
        margin = "faster (>5%)"
    elif lo > 1.05:
        margin = "slower (>5%)"
    elif lo >= 0.95 and hi <= 1.05:
        margin = "within ±5%"
    else:
        margin = "unresolved (±5%)"

    return {
        "dataset_id": dataset_id,
        "workload_id": workload_id,
        "contrast": contrast_label,
        "numerator": numerator_name,
        "denominator": denominator_name,
        "n_blocks": int(x.size),
        "primary_family": bool(primary_family),
        "median_numerator_s": float(np.median(x)),
        "median_denominator_s": float(np.median(y)),
        "paired_ratio_median": float(np.median(ratios)),
        "ci95_low": float(lo),
        "ci95_high": float(hi),
        "wilcoxon_ratio_p_raw": w_ratio,
        "wilcoxon_diff_p_raw": w_diff,
        "sign_flip_p_raw": sf_p,
        "cliffs_delta": delta,
        "cliff_magnitude": cliff_magnitude(delta),
        "practical_5pct": margin,
    }


def analyze_s3_10block(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path)
    if not df["collector_status"].eq("OK").all() or not df["validation_status"].eq("PASS").all():
        raise ValueError("S3 10-block contains non-OK/PASS rows")
    piv = df.pivot(index="iteration", columns="method", values="wall_clock_duration_s").sort_index()
    rows = []
    for m, label in [
        ("Spark_AQE_Skew_Join", "AQE / Baseline SMJ"),
        ("Salting_Join_S8", "Salting S=8 / Baseline SMJ"),
        ("Spark_AutoJoin_Reference", "Spark tự chọn (BHJ) / Baseline SMJ"),
    ]:
        rows.append(
            evaluate_paired_contrast(
                "s3_10block",
                "nyc_s3_101m",
                label,
                m,
                "Baseline_SMJ",
                piv[m].to_numpy(),
                piv["Baseline_SMJ"].to_numpy(),
                primary_family=True,
                bootstrap_resamples=10_000,
                bootstrap_seed=20261123,
                use_integers_rng=True,
            )
        )
    out = pd.DataFrame(rows)
    out["holm_family_size"] = len(out)
    out["wilcoxon_ratio_holm_p"] = holm_adjust(out["wilcoxon_ratio_p_raw"].to_numpy())
    out["wilcoxon_diff_holm_p"] = holm_adjust(out["wilcoxon_diff_p_raw"].to_numpy())
    out["sign_flip_holm_p"] = holm_adjust(out["sign_flip_p_raw"].to_numpy())
    return out


def analyze_supplement_96(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path)
    if not df["collector_status"].eq("OK").all() or not df["validation_status"].eq("PASS").all():
        raise ValueError("Supplement 96 contains non-OK/PASS rows")
    rows = []
    for wid, sub in df.groupby("workload_id", sort=True):
        piv = sub.pivot(index="block", columns="method", values="wall_clock_duration_s").sort_index()
        for num, den, label, primary in SUPPLEMENT_CONTRASTS:
            rows.append(
                evaluate_paired_contrast(
                    "supplement_96",
                    str(wid),
                    label,
                    num,
                    den,
                    piv[num].to_numpy(),
                    piv[den].to_numpy(),
                    primary_family=primary,
                    bootstrap_resamples=100_000,
                    bootstrap_seed=20261125,
                    use_integers_rng=False,
                )
            )
    out = pd.DataFrame(rows)
    out["holm_family_size"] = int(out["primary_family"].sum())
    out["wilcoxon_ratio_holm_p"] = np.nan
    out["wilcoxon_diff_holm_p"] = np.nan
    out["sign_flip_holm_p"] = np.nan
    mask = out["primary_family"]
    out.loc[mask, "wilcoxon_ratio_holm_p"] = holm_adjust(out.loc[mask, "wilcoxon_ratio_p_raw"].to_numpy())
    out.loc[mask, "wilcoxon_diff_holm_p"] = holm_adjust(out.loc[mask, "wilcoxon_diff_p_raw"].to_numpy())
    out.loc[mask, "sign_flip_holm_p"] = holm_adjust(out.loc[mask, "sign_flip_p_raw"].to_numpy())
    out["wilcoxon_ratio_holm_all12_p"] = holm_adjust(out["wilcoxon_ratio_p_raw"].to_numpy())
    return out


def analyze_replication_32(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path)
    status_col = "validation_status" if "validation_status" in df.columns else "duckdb_status"
    level_col = "replication_level" if "replication_level" in df.columns else "level"
    if not df["collector_status"].eq("OK").all() or not df[status_col].eq("PASS").all():
        raise ValueError("Replication 32 contains non-OK/PASS rows")
    piv = df.pivot(index="block", columns=[level_col, "method"], values="wall_clock_duration_s").sort_index()
    r_low = (piv[("low", "E_SALTING_S8_AQE_COALESCE")] / piv[("low", "B_AQE_COALESCE")]).to_numpy()
    r_high = (piv[("high", "E_SALTING_S8_AQE_COALESCE")] / piv[("high", "B_AQE_COALESCE")]).to_numpy()

    rows = [
        evaluate_paired_contrast(
            "replication_32",
            "synth_10m_replication",
            "E/B mức thấp",
            "E_low",
            "B_low",
            piv[("low", "E_SALTING_S8_AQE_COALESCE")].to_numpy(),
            piv[("low", "B_AQE_COALESCE")].to_numpy(),
            primary_family=True,
            bootstrap_resamples=100_000,
            bootstrap_seed=20261128,
        ),
        evaluate_paired_contrast(
            "replication_32",
            "synth_10m_replication",
            "E/B mức cao",
            "E_high",
            "B_high",
            piv[("high", "E_SALTING_S8_AQE_COALESCE")].to_numpy(),
            piv[("high", "B_AQE_COALESCE")].to_numpy(),
            primary_family=True,
            bootstrap_resamples=100_000,
            bootstrap_seed=20261128,
        ),
        evaluate_paired_contrast(
            "replication_32",
            "synth_10m_replication",
            "(E/B cao) / (E/B thấp)",
            "ratio_high",
            "ratio_low",
            r_high,
            r_low,
            primary_family=True,
            bootstrap_resamples=100_000,
            bootstrap_seed=20261128,
        ),
    ]
    out = pd.DataFrame(rows)
    out["holm_family_size"] = len(out)
    out["wilcoxon_ratio_holm_p"] = holm_adjust(out["wilcoxon_ratio_p_raw"].to_numpy())
    out["wilcoxon_diff_holm_p"] = holm_adjust(out["wilcoxon_diff_p_raw"].to_numpy())
    out["sign_flip_holm_p"] = holm_adjust(out["sign_flip_p_raw"].to_numpy())
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--s3-runs", type=Path, default=DEFAULT_S3_RUNS)
    ap.add_argument("--supp-runs", type=Path, default=DEFAULT_SUPP_RUNS)
    ap.add_argument("--repl-runs", type=Path, default=DEFAULT_REPL_RUNS)
    ap.add_argument(
        "--output-csv",
        type=Path,
        default=ROOT / "data/benchmarks/phase_c/formal_inference_summary.csv",
    )
    ap.add_argument(
        "--output-md",
        type=Path,
        default=ROOT / "data/benchmarks/phase_c/formal_inference_summary.md",
    )
    args = ap.parse_args()

    s3_df = analyze_s3_10block(args.s3_runs)
    supp_df = analyze_supplement_96(args.supp_runs)
    repl_df = analyze_replication_32(args.repl_runs)
    combined = pd.concat([s3_df, supp_df, repl_df], ignore_index=True)

    args.output_csv.parent.mkdir(parents=True, exist_ok=True)
    combined.to_csv(args.output_csv, index=False)

    md_lines = [
        "# Formal Non-Parametric Statistical Inference Summary (DETOUR Chapter 4)",
        "",
        "- Exact two-sided Wilcoxon signed-rank test on paired ratios vs 1.0 (`wilcoxon_ratio_p_raw`) and paired differences (`wilcoxon_diff_p_raw`), plus exact sign-flip permutation (`sign_flip_p_raw`).",
        "- Holm–Bonferroni correction applied within each experiment's declared primary family (`m = 3` for S3 10-block; `m = 6` for 96-run primary family, plus `wilcoxon_ratio_holm_all12_p` across all 12 contrasts; `m = 3` for 32-run replication).",
        "- Cliff's delta (`cliffs_delta`) magnitude follows Romano et al. (2006): `<0.147` negligible, `<0.330` small, `<0.474` medium, `>=0.474` large.",
        "- Attainable exact two-sided minimum p-value bounds: `2 / 2^10 = 0.001953` (`n = 10` blocks) and `2 / 2^8 = 0.0078125` (`n = 8` blocks).",
        "",
        "## S3 10-Block (NYC Real, n = 10 paired blocks)",
        "",
        s3_df.to_markdown(index=False, floatfmt=".4f"),
        "",
        "## Supplement Confirmation 96 Runs (Synthetic 2M & 10M, n = 8 paired blocks)",
        "",
        supp_df.to_markdown(index=False, floatfmt=".4f"),
        "",
        "## Replication Pilot 32 Runs (n = 8 paired blocks)",
        "",
        repl_df.to_markdown(index=False, floatfmt=".4f"),
        "",
    ]
    args.output_md.write_text("\n".join(md_lines), encoding="utf-8")
    print(f"Wrote {len(combined)} inferential contrast rows -> {args.output_csv}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
