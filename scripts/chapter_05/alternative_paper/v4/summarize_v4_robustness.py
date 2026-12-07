#!/usr/bin/env python3
"""Build paired, descriptive summaries from committed V4 robustness runs."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import pandas as pd


PERIODS = ("dev", "d2")
K_VALUES = (5, 10, 15)
CAP_VALUES = (1, 2, 3)
FORECASTS = ("f1_r8_lag14", "f2_r8", "f4_r8")
SUMMARY_METRICS = (
    "realized_coverage",
    "churn",
    "constrained_regret_pp",
    "negative_gain_fraction",
    "negative_gain_magnitude",
    "runtime_seconds",
)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _read_metrics(
    path: Path, inputs: dict[str, str], *, require_status: bool = True
) -> pd.DataFrame:
    if not path.is_file():
        raise FileNotFoundError(path)
    inputs[str(path)] = _sha256(path)
    frame = pd.read_csv(path)
    if frame.empty:
        raise ValueError(f"metrics are empty: {path}")
    if require_status and not frame["status"].eq("OK").all():
        raise ValueError(f"metrics contain non-OK rows: {path}")
    return frame


def _series_summary(values: pd.Series) -> dict[str, float | int | None]:
    values = pd.to_numeric(values, errors="coerce").dropna()
    if values.empty:
        return {"n": 0, "mean": None, "median": None, "min": None, "max": None}
    return {
        "n": int(len(values)),
        "mean": float(values.mean()),
        "median": float(values.median()),
        "min": float(values.min()),
        "max": float(values.max()),
    }


def _summarize_3a(run: Path, inputs: dict[str, str]) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    policy_rows = []
    paired_rows = []
    frames: dict[tuple[str, int, int], pd.DataFrame] = {}
    for period in PERIODS:
        for k in K_VALUES:
            for cap in CAP_VALUES:
                cell = run / "3a" / period / f"k{k:02d}_cap{cap}"
                frame = _read_metrics(cell / "metrics.csv", inputs)
                frames[(period, k, cap)] = frame
                summary_path = cell / "summary.json"
                inputs[str(summary_path)] = _sha256(summary_path)
                summary = json.loads(summary_path.read_text())
                if summary["scored_origins"] != frame["origin"].nunique():
                    raise ValueError(f"origin count mismatch in {summary_path}")
                if summary["target_exclusions"]:
                    raise ValueError(f"target exclusions present in {summary_path}")
                for policy, group in frame.groupby("policy", sort=True):
                    row: dict[str, object] = {
                        "period": period,
                        "k": k,
                        "cap": cap,
                        "policy": policy,
                        "origins": int(group["origin"].nunique()),
                    }
                    for metric in SUMMARY_METRICS:
                        stats = _series_summary(group[metric])
                        for statistic in ("mean", "median", "min", "max"):
                            row[f"{metric}_{statistic}"] = stats[statistic]
                    policy_rows.append(row)

                greedy_name = f"greedy_cap{cap}"
                pivot = frame.pivot(index="origin", columns="policy")
                if greedy_name not in pivot["realized_coverage"] or "nominal_milp" not in pivot["realized_coverage"]:
                    raise ValueError(f"missing paired policies in {cell}")
                coverage_delta = 100 * (
                    pivot[("realized_coverage", "nominal_milp")]
                    - pivot[("realized_coverage", greedy_name)]
                )
                churn_delta = (
                    pivot[("churn", "nominal_milp")] - pivot[("churn", greedy_name)]
                )
                row = {
                    "period": period,
                    "k": k,
                    "cap": cap,
                    "matched_origins": int(len(coverage_delta)),
                    "positive_coverage_origins": int((coverage_delta > 0).sum()),
                    "negative_coverage_origins": int((coverage_delta < 0).sum()),
                    "tied_coverage_origins": int((coverage_delta == 0).sum()),
                }
                for name, values in (
                    ("coverage_delta_pp", coverage_delta),
                    ("churn_delta", churn_delta),
                ):
                    stats = _series_summary(values)
                    for statistic in ("mean", "median", "min", "max"):
                        row[f"{name}_{statistic}"] = stats[statistic]
                paired_rows.append(row)

    match_rows = []
    for period in PERIODS:
        frames_for_period = {
            cap: frames[(period, 10, cap)].pivot(index="origin", columns="policy")
            for cap in CAP_VALUES
        }
        for uas_cap in CAP_VALUES:
            uas = frames_for_period[uas_cap]
            for greedy_cap in CAP_VALUES:
                greedy = frames_for_period[greedy_cap]
                origins = uas.index.intersection(greedy.index)
                same_churn = (
                    uas.loc[origins, ("churn", "uas_q20")].to_numpy()
                    == greedy.loc[origins, ("churn", f"greedy_cap{greedy_cap}")].to_numpy()
                )
                coverage_delta = 100 * (
                    uas.loc[origins, ("realized_coverage", "uas_q20")].to_numpy()
                    - greedy.loc[origins, ("realized_coverage", f"greedy_cap{greedy_cap}")].to_numpy()
                )
                matched = pd.Series(coverage_delta[same_churn])
                stats = _series_summary(matched)
                match_rows.append({
                    "period": period,
                    "uas_q_cap": uas_cap,
                    "greedy_cap": greedy_cap,
                    "origins_compared": int(len(origins)),
                    "exact_equal_churn_origins": int(same_churn.sum()),
                    "coverage_delta_pp_mean_at_exact_churn": stats["mean"],
                    "coverage_delta_pp_median_at_exact_churn": stats["median"],
                    "coverage_delta_pp_min_at_exact_churn": stats["min"],
                    "coverage_delta_pp_max_at_exact_churn": stats["max"],
                })
    return (
        pd.DataFrame(policy_rows),
        pd.DataFrame(paired_rows),
        pd.DataFrame(match_rows),
    )


def _summarize_3b(
    run: Path, inputs: dict[str, str]
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, dict[str, dict]]:
    policy_rows = []
    forecast_rows = []
    forecast_delta_rows = []
    policy_delta_rows = []
    audits: dict[str, dict] = {}

    for period in PERIODS:
        period_dir = run / "3b" / period
        metrics = _read_metrics(period_dir / "metrics.csv", inputs)
        forecast_errors = _read_metrics(
            period_dir / "forecast_error.csv", inputs, require_status=False
        )
        summary_path = period_dir / "summary.json"
        inputs[str(summary_path)] = _sha256(summary_path)
        summary = json.loads(summary_path.read_text())
        if summary["target_exclusions"]:
            raise ValueError(f"target exclusions present in {summary_path}")
        if summary["scored_origins"] != metrics["origin"].nunique():
            raise ValueError(f"origin count mismatch in {summary_path}")
        audits[period] = {
            "scored_origins": summary["scored_origins"],
            "solver_certified_origins": summary["solver_certified_origins"],
            "target_exclusions": len(summary["target_exclusions"]),
            "metrics_rows": int(len(metrics)),
            "metrics_status_counts": metrics["status"].value_counts().to_dict(),
        }

        for policy, group in metrics.groupby("policy", sort=True):
            row: dict[str, object] = {
                "period": period,
                "policy": policy,
                "origins": int(group["origin"].nunique()),
            }
            for metric in SUMMARY_METRICS:
                stats = _series_summary(group[metric])
                for statistic in ("mean", "median", "min", "max"):
                    row[f"{metric}_{statistic}"] = stats[statistic]
            row["realized_coverage_p10"] = (
                float(group["realized_coverage"].quantile(0.10))
                if group["realized_coverage"].notna().any() else None
            )
            row["constrained_regret_pp_p90"] = (
                float(group["constrained_regret_pp"].dropna().quantile(0.90))
                if group["constrained_regret_pp"].notna().any() else None
            )
            policy_rows.append(row)

        for forecast, group in forecast_errors.groupby("forecast", sort=True):
            row = {"period": period, "forecast": forecast, "origins": int(group["origin"].nunique())}
            for metric in ("wape_global", "wape_boundary_rank_8_13", "wape_core", "wape_marginal"):
                stats = _series_summary(group[metric])
                for statistic in ("mean", "median", "min", "max"):
                    row[f"{metric}_{statistic}"] = stats[statistic]
            forecast_rows.append(row)

        forecast_pivot = forecast_errors.pivot(index="origin", columns="forecast")
        required_forecast_columns = [
            (metric, forecast)
            for metric in ("wape_global", "wape_boundary_rank_8_13")
            for forecast in FORECASTS
        ]
        if forecast_pivot[required_forecast_columns].isna().any().any():
            raise ValueError(f"incomplete forecast-error panel for {period}")
        for metric in ("wape_global", "wape_boundary_rank_8_13"):
            for model in ("f1_r8_lag14", "f4_r8"):
                delta = 100 * (
                    forecast_pivot[(metric, model)] - forecast_pivot[(metric, "f2_r8")]
                )
                stats = _series_summary(delta)
                forecast_delta_rows.append({
                    "period": period,
                    "metric": metric,
                    "comparison": f"{model} - f2_r8",
                    "matched_origins": int(len(delta)),
                    **{f"delta_pp_{key}": stats[key] for key in ("mean", "median", "min", "max")},
                })

        policy_pivot = metrics.pivot(index="origin", columns="policy")
        required_policy_columns = [
            (metric, policy)
            for metric in ("realized_coverage", "churn", "constrained_regret_pp")
            for policy in metrics["policy"].unique()
        ]
        if policy_pivot[required_policy_columns].isna().any().any():
            raise ValueError(f"incomplete policy panel for {period}")
        for model in FORECASTS:
            greedy = f"greedy_{model}"
            nominal = f"nominal_{model}"
            delta = 100 * (
                policy_pivot[("realized_coverage", nominal)]
                - policy_pivot[("realized_coverage", greedy)]
            )
            stats = _series_summary(delta)
            policy_delta_rows.append({
                "period": period,
                "forecast": model,
                "matched_origins": int(len(delta)),
                "positive_origins": int((delta > 0).sum()),
                "negative_origins": int((delta < 0).sum()),
                "tied_origins": int((delta == 0).sum()),
                **{f"coverage_delta_pp_{key}": stats[key] for key in ("mean", "median", "min", "max")},
                "greedy_regret_mean_pp": float(policy_pivot[("constrained_regret_pp", greedy)].mean()),
                "nominal_regret_mean_pp": float(policy_pivot[("constrained_regret_pp", nominal)].mean()),
            })

    return (
        pd.DataFrame(policy_rows),
        pd.DataFrame(forecast_rows),
        pd.DataFrame(forecast_delta_rows),
        pd.DataFrame(policy_delta_rows),
        audits,
    )


def summarize(run_3a: Path, run_3b: Path, output: Path) -> dict:
    run_3a, run_3b, output = run_3a.resolve(), run_3b.resolve(), output.resolve()
    if output.exists() and any(output.iterdir()):
        raise FileExistsError(f"analysis output directory is not empty: {output}")
    inputs: dict[str, str] = {}

    tables_3a = _summarize_3a(run_3a, inputs)
    tables_3b = _summarize_3b(run_3b, inputs)
    output.mkdir(parents=True, exist_ok=True)
    table_names_3a = (
        "3a_policy_summary.csv",
        "3a_nominal_vs_greedy_paired.csv",
        "3a_uas_q_exact_churn_matches.csv",
    )
    for name, table in zip(table_names_3a, tables_3a, strict=True):
        table.to_csv(output / name, index=False, float_format="%.12g")

    table_names_3b = (
        "3b_policy_summary.csv",
        "3b_forecast_error_summary.csv",
        "3b_forecast_paired_deltas.csv",
        "3b_policy_paired_deltas.csv",
    )
    for name, table in zip(table_names_3b, tables_3b[:4], strict=True):
        table.to_csv(output / name, index=False, float_format="%.12g")

    manifest = {
        "format": "v4-robustness-derived-summary-v1",
        "run_3a": str(run_3a),
        "run_3b": str(run_3b),
        "period_labels": {
            "dev": "May-June development; previously viewed",
            "d2": "July-September post-hoc robustness; labels previously opened",
        },
        "analysis_code_sha256": _sha256(Path(__file__)),
        "input_sha256": inputs,
        "3b_audit": tables_3b[4],
        "outputs": {
            name: _sha256(output / name)
            for name in (*table_names_3a, *table_names_3b)
        },
    }
    manifest_path = output / "analysis_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-3a", type=Path, required=True)
    parser.add_argument("--run-3b", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    result = summarize(args.run_3a, args.run_3b, args.output)
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
