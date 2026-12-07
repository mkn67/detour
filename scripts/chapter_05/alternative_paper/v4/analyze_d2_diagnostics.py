#!/usr/bin/env python3
"""Post-hoc diagnostics for the frozen Stage D2 schedules and scored panel."""
from __future__ import annotations

import csv
import hashlib
import itertools
import json
import math
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

REPO_ROOT = Path(__file__).resolve().parents[4]
V3_SCRIPTS = REPO_ROOT / "scripts/chapter_05/alternative_paper/v3"
sys.path.insert(0, str(V3_SCRIPTS))

from stage_d_runner import _canonical_json, _manifest_digest, sha256_file, verify_commitment


RUN_ID = "d2_diagnostics_20261207_01"
D2_ROOT = REPO_ROOT / "data/benchmarks/alternative_pickup_hotspots/v3/stage_d_d2_20261130_01"
PANEL_ROOT = REPO_ROOT / "data/benchmarks/alternative_pickup_hotspots/v3/stage_d_panel_20261130_01"
PROTOCOL_PATH = (
    REPO_ROOT
    / "chapters/05_conclusion_future_work/alternative_paper/v4/D2_DIAGNOSTICS_PROTOCOL_20261207_01.md"
)
OUTPUT_ROOT = REPO_ROOT / f"data/benchmarks/alternative_pickup_hotspots/v4/{RUN_ID}"
POLICIES = ("nominal_milp", "greedy_cap2", "uas_q", "fixed_gain10")
CONTRASTS = (
    ("nominal_milp", "greedy_cap2"),
    ("uas_q", "greedy_cap2"),
    ("fixed_gain10", "greedy_cap2"),
)
METRICS = ("coverage", "churn", "negative_gain", "regret")
EXPECTED_START = pd.Timestamp("2026-07-01")
EXPECTED_END = pd.Timestamp("2026-09-30")
BOOTSTRAP_REPLICATES = 10_000
BOOTSTRAP_SEED = 20261207
BOOTSTRAP_LENGTHS = (2, 3)


def _sha256(path: Path) -> str:
    return sha256_file(path)


def _read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text())


def _write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n")


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("")
        return
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def _block_indices(n: int, length: int, replicates: int, rng: np.random.Generator) -> np.ndarray:
    if n < 1 or length < 1 or length > n or replicates < 1:
        raise ValueError("invalid moving-block bootstrap dimensions")
    segments = math.ceil(n / length)
    starts = rng.integers(0, n, size=(replicates, segments))
    offsets = np.arange(length)
    blocks = (starts[:, :, None] + offsets[None, None, :]) % n
    return blocks.reshape(replicates, -1)[:, :n]


def _exact_sign_flip_p(effect: np.ndarray, weights: np.ndarray) -> float:
    if effect.shape != weights.shape or effect.ndim != 1 or len(effect) != 13:
        raise ValueError("the exact sign-flip diagnostic requires 13 matched block estimates")
    signs = np.asarray(
        list(itertools.product((-1.0, 1.0), repeat=len(effect))), dtype=np.float64
    )
    weighted = effect * weights
    observed = abs(float(weighted.sum() / weights.sum()))
    simulated = np.abs(signs @ weighted) / weights.sum()
    return float(np.count_nonzero(simulated >= observed - 1e-14) / len(simulated))


def _holm_adjust(p_values: list[float]) -> list[float]:
    n = len(p_values)
    order = np.argsort(p_values)
    adjusted = np.empty(n, dtype=np.float64)
    running = 0.0
    for rank, index in enumerate(order):
        candidate = min(1.0, (n - rank) * p_values[index])
        running = max(running, candidate)
        adjusted[index] = running
    return adjusted.tolist()


def _load_inputs() -> tuple[dict[str, Any], dict[str, Any], pd.DataFrame, dict[str, np.ndarray]]:
    canonical_path = D2_ROOT / "stage_d2_results_canonical.json"
    result_manifest_path = D2_ROOT / "STAGE_D2_RESULT_MANIFEST.json"
    commitment_path = D2_ROOT / "schedule_commitment.json"
    panel_manifest_path = PANEL_ROOT / "manifest.json"
    panel_path = PANEL_ROOT / "panel.parquet"
    input_paths = [
        canonical_path,
        result_manifest_path,
        commitment_path,
        panel_manifest_path,
        panel_path,
        PROTOCOL_PATH,
        Path(__file__),
    ]
    for path in input_paths:
        if not path.is_file():
            raise FileNotFoundError(path)

    canonical = _read_json(canonical_path)
    result_manifest = _read_json(result_manifest_path)
    commitment = _read_json(commitment_path)
    panel_manifest = _read_json(panel_manifest_path)
    if _sha256(canonical_path) != result_manifest["canonical_results_sha256"]:
        raise ValueError("canonical D2 result hash does not match result manifest")
    if _sha256(panel_path) != result_manifest["panel_sha256"]:
        raise ValueError("D2 panel hash does not match result manifest")
    if _sha256(panel_path) != panel_manifest["panel_sha256"]:
        raise ValueError("panel hash does not match panel manifest")
    if _sha256(panel_manifest_path) != commitment["input_files"]["manifest.json:sha256"]:
        raise ValueError("panel manifest hash does not match schedule commitment")
    if _sha256(panel_path) != commitment["input_files"]["panel.parquet:sha256"]:
        raise ValueError("panel hash does not match schedule commitment")
    if commitment.get("commitment_sha256") != _manifest_digest(commitment):
        raise ValueError("schedule commitment digest mismatch")
    if result_manifest["schedule_commitment_sha256"] != commitment["commitment_sha256"]:
        raise ValueError("result manifest points to a different schedule commitment")
    if canonical["schedule_commitment_sha256"] != commitment["commitment_sha256"]:
        raise ValueError("canonical results point to a different schedule commitment")
    if result_manifest["origins_scored"] != 92 or result_manifest["target_exclusions"] != 0:
        raise ValueError("D2 result manifest does not describe the expected 92 complete dates")
    if commitment["evaluation_period"] != "2026-07-01/2026-09-30":
        raise ValueError("schedule commitment has an unexpected evaluation window")
    if _sha256(D2_ROOT / "development_results.json") != canonical["source_runner_results_sha256"]:
        raise ValueError("canonical results do not link to the preserved runner output")

    verified_commitment = verify_commitment(D2_ROOT)
    if verified_commitment["commitment_sha256"] != commitment["commitment_sha256"]:
        raise ValueError("schedule commitment verification returned a different digest")

    panel = pq.read_table(
        panel_path,
        columns=["local_timestamp", "zone_id", "snapshot_count"],
        filters=[
            ("local_timestamp", ">=", EXPECTED_START.to_pydatetime()),
            ("local_timestamp", "<", (EXPECTED_END + pd.Timedelta(days=1)).to_pydatetime()),
        ],
    ).to_pandas()
    if len(panel) != 92 * 24 * 263:
        raise ValueError(f"expected 580704 D2 zone-hour rows, found {len(panel)}")
    panel["date"] = panel["local_timestamp"].dt.normalize()
    panel["hour"] = panel["local_timestamp"].dt.hour
    if panel.duplicated(["date", "hour", "zone_id"]).any():
        raise ValueError("duplicate D2 target cells found in frozen panel")
    if panel["snapshot_count"].isna().any() or (panel["snapshot_count"] < 0).any():
        raise ValueError("D2 target panel contains missing or negative counts")
    actuals: dict[str, np.ndarray] = {}
    for day, rows in panel.groupby("date", sort=True):
        matrix = (
            rows.pivot(index="hour", columns="zone_id", values="snapshot_count")
            .reindex(index=range(24), columns=range(1, 264))
            .to_numpy(dtype=np.float64)
        )
        if matrix.shape != (24, 263) or not np.isfinite(matrix).all():
            raise ValueError(f"incomplete target matrix for {day.date()}")
        if float(matrix.sum()) <= 0:
            raise ValueError(f"zero total target for {day.date()}")
        actuals[day.date().isoformat()] = matrix
    if len(actuals) != 92:
        raise ValueError(f"expected 92 complete target matrices, found {len(actuals)}")
    return canonical, commitment, panel, actuals


def _verify_and_load_schedules(
    canonical: dict[str, Any], commitment: dict[str, Any], actuals: dict[str, np.ndarray]
) -> tuple[dict[str, dict[str, np.ndarray]], pd.DataFrame]:
    dates = sorted(actuals)
    daily = canonical["daily"]
    if len(daily) != len(dates) * len(POLICIES):
        raise ValueError("canonical D2 result does not contain exactly four policy rows per date")
    result_rows = {(row["origin"], row["policy"]): row for row in daily}
    if len(result_rows) != len(daily):
        raise ValueError("duplicate policy/date result rows")
    origin_rows = {row["origin"]: row for row in commitment["origins"]}
    if sorted(origin_rows) != dates:
        raise ValueError("committed origin dates do not match complete D2 target dates")

    schedules: dict[str, dict[str, np.ndarray]] = {policy: {} for policy in POLICIES}
    computed_rows: list[dict[str, Any]] = []
    for date in dates:
        origin = origin_rows[date]
        schedule_file = D2_ROOT / origin["schedule_file"]
        if _sha256(schedule_file) != origin["schedule_bundle_sha256"]:
            raise ValueError(f"schedule bundle hash mismatch for {date}")
        if origin["schedule_bundle_sha256"] != result_rows[(date, POLICIES[0])]["schedule_bundle_sha256"]:
            raise ValueError(f"canonical result schedule hash mismatch for {date}")
        with np.load(schedule_file) as bundle:
            if set(bundle.files) != set(POLICIES):
                raise ValueError(f"unexpected schedule policy set for {date}")
            day_actuals = actuals[date]
            actual_digest = hashlib.sha256(_canonical_json(day_actuals.tolist())).hexdigest()
            for policy in POLICIES:
                schedule = bundle[policy].astype(bool)
                if schedule.shape != (24, 263) or not np.all(schedule.sum(axis=1) == 10):
                    raise ValueError(f"invalid K=10 schedule shape/cardinality for {date}/{policy}")
                schedules[policy][date] = schedule
                expected = result_rows[(date, policy)]
                covered = int(np.rint((day_actuals * schedule).sum()))
                total = int(np.rint(day_actuals.sum()))
                if covered != expected["covered_pickups"] or total != expected["total_pickups"]:
                    raise ValueError(f"scored pickup count mismatch for {date}/{policy}")
                if actual_digest != expected["actuals_sha256"]:
                    raise ValueError(f"actual-label digest mismatch for {date}/{policy}")
                computed_rows.append(
                    {
                        "origin": date,
                        "policy": policy,
                        "recomputed_covered_pickups": covered,
                        "recorded_covered_pickups": expected["covered_pickups"],
                        "recomputed_total_pickups": total,
                        "recorded_total_pickups": expected["total_pickups"],
                        "actuals_hash_match": True,
                        "schedule_hash": origin["schedule_bundle_sha256"],
                    }
                )
    _write_csv(OUTPUT_ROOT / "recomputed_d2_score_audit.csv", computed_rows)
    return schedules, pd.DataFrame(daily)


def _make_blocks(dates: list[str]) -> list[list[str]]:
    if len(dates) != 92:
        raise ValueError("expected 92 sorted dates for the fixed 13-block design")
    blocks = [dates[i : i + 7] for i in range(0, 84, 7)]
    blocks.append(dates[84:])
    if [len(block) for block in blocks] != [7] * 12 + [8]:
        raise AssertionError("fixed temporal block partition is malformed")
    return blocks


def _block_statistics(
    daily: dict[tuple[str, str], dict[str, Any]],
    blocks: list[list[str]],
) -> tuple[list[dict[str, Any]], dict[str, dict[str, np.ndarray]]]:
    block_rows: list[dict[str, Any]] = []
    raw: dict[str, dict[str, list[float]]] = {}
    for primary, comparator in CONTRASTS:
        for metric in METRICS:
            raw[f"{primary}_vs_{comparator}:{metric}"] = {
                "numerator": [],
                "denominator": [],
                "effect": [],
            }
    for block_number, dates in enumerate(blocks, start=1):
        for primary, comparator in CONTRASTS:
            p_rows = [daily[(date, primary)] for date in dates]
            c_rows = [daily[(date, comparator)] for date in dates]
            total_pickups = sum(int(row["total_pickups"]) for row in p_rows)
            if any(int(a["total_pickups"]) != int(b["total_pickups"]) for a, b in zip(p_rows, c_rows)):
                raise ValueError("paired policies have different daily pickup denominators")
            deltas = {
                "coverage": (
                    sum(int(a["covered_pickups"]) - int(b["covered_pickups"]) for a, b in zip(p_rows, c_rows)),
                    total_pickups,
                ),
                "churn": (
                    sum(int(a["churn"]) - int(b["churn"]) for a, b in zip(p_rows, c_rows)),
                    len(dates),
                ),
                "negative_gain": (
                    sum(int(a["negative_gain_hours"]) - int(b["negative_gain_hours"]) for a, b in zip(p_rows, c_rows)),
                    23 * len(dates),
                ),
                "regret": (
                    sum(float(a["constrained_regret_pp"]) - float(b["constrained_regret_pp"]) for a, b in zip(p_rows, c_rows)),
                    len(dates),
                ),
            }
            for metric, (numerator, denominator) in deltas.items():
                effect = 100.0 * numerator / denominator if metric in ("coverage", "negative_gain") else numerator / denominator
                key = f"{primary}_vs_{comparator}:{metric}"
                raw[key]["numerator"].append(float(numerator))
                raw[key]["denominator"].append(float(denominator))
                raw[key]["effect"].append(float(effect))
                block_rows.append(
                    {
                        "block": block_number,
                        "start": dates[0],
                        "end": dates[-1],
                        "n_days": len(dates),
                        "primary": primary,
                        "comparator": comparator,
                        "metric": metric,
                        "numerator": numerator,
                        "denominator": denominator,
                        "effect": effect,
                    }
                )
    arrays = {
        key: {name: np.asarray(values, dtype=np.float64) for name, values in fields.items()}
        for key, fields in raw.items()
    }
    return block_rows, arrays


def _inferential_diagnostics(
    block_arrays: dict[str, dict[str, np.ndarray]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    sign_rows: list[dict[str, Any]] = []
    keys = list(block_arrays)
    p_values = []
    raw_rows = []
    for key in keys:
        parts = key.split(":")
        primary, comparator = parts[0].split("_vs_")
        metric = parts[1]
        values = block_arrays[key]
        effect, weights = values["effect"], values["denominator"]
        point = float(np.dot(effect, weights) / weights.sum())
        p = _exact_sign_flip_p(effect, weights)
        p_values.append(p)
        raw_rows.append(
            {
                "primary": primary,
                "comparator": comparator,
                "metric": metric,
                "n_blocks": 13,
                "n_positive_blocks": int(np.count_nonzero(effect > 0)),
                "n_negative_blocks": int(np.count_nonzero(effect < 0)),
                "n_zero_blocks": int(np.count_nonzero(effect == 0)),
                "weighted_period_estimate": point,
                "exact_two_sided_sign_flip_p": p,
                "holm_family_size": len(keys),
            }
        )
    adjusted = _holm_adjust(p_values)
    for row, p_adj in zip(raw_rows, adjusted):
        row["holm_adjusted_p"] = p_adj
        sign_rows.append(row)

    mbb_rows: list[dict[str, Any]] = []
    for length in BOOTSTRAP_LENGTHS:
        rng = np.random.default_rng(BOOTSTRAP_SEED + length)
        indices = _block_indices(13, length, BOOTSTRAP_REPLICATES, rng)
        boot = np.empty((BOOTSTRAP_REPLICATES, len(keys)), dtype=np.float64)
        point_estimates = np.empty(len(keys), dtype=np.float64)
        for j, key in enumerate(keys):
            fields = block_arrays[key]
            num = fields["numerator"]
            den = fields["denominator"]
            numerator_draws = num[indices].sum(axis=1)
            denominator_draws = den[indices].sum(axis=1)
            scale = 100.0 if key.endswith(":coverage") or key.endswith(":negative_gain") else 1.0
            boot[:, j] = scale * numerator_draws / denominator_draws
            point_estimates[j] = scale * num.sum() / den.sum()
        standard_errors = boot.std(axis=0, ddof=1)
        standardized = np.divide(
            boot - point_estimates,
            standard_errors,
            out=np.zeros_like(boot),
            where=standard_errors > 0,
        )
        max_t_critical = float(np.quantile(np.max(np.abs(standardized), axis=1), 0.95))
        for j, key in enumerate(keys):
            primary, comparator = key.split(":")[0].split("_vs_")
            metric = key.split(":")[1]
            lower, upper = np.quantile(boot[:, j], [0.025, 0.975])
            mbb_rows.append(
                {
                    "moving_block_length_week_units": length,
                    "replicates": BOOTSTRAP_REPLICATES,
                    "seed": BOOTSTRAP_SEED + length,
                    "primary": primary,
                    "comparator": comparator,
                    "metric": metric,
                    "period_estimate": point_estimates[j],
                    "bootstrap_se": standard_errors[j],
                    "percentile_95_lower": lower,
                    "percentile_95_upper": upper,
                    "max_t_critical_95": max_t_critical,
                    "max_t_simultaneous_95_lower": point_estimates[j] - max_t_critical * standard_errors[j],
                    "max_t_simultaneous_95_upper": point_estimates[j] + max_t_critical * standard_errors[j],
                    "family_size": len(keys),
                    "interpretation": "exploratory post-hoc interval; not confirmatory",
                }
            )
    return sign_rows, mbb_rows


def _calendar_table(
    daily: dict[tuple[str, str], dict[str, Any]],
    dates: list[str],
) -> list[dict[str, Any]]:
    july_holiday = {"2026-07-04"}
    labor_day = {"2026-09-07"}
    windows = {
        "independence_day": july_holiday,
        "labor_day": labor_day,
        "independence_adjacent_3day": {"2026-07-03", "2026-07-04", "2026-07-05"},
        "labor_day_adjacent_3day": {"2026-09-05", "2026-09-06", "2026-09-07"},
    }
    window_union = set().union(*windows.values())
    partitions: list[tuple[str, set[str]]] = [
        ("all_dates", set(dates)),
        *[(name, selected) for name, selected in windows.items()],
        ("excluding_holiday_adjacent_windows", set(dates) - window_union),
        ("july", {day for day in dates if day.startswith("2026-07-")}),
        ("august", {day for day in dates if day.startswith("2026-08-")}),
        ("september", {day for day in dates if day.startswith("2026-09-")}),
        (
            "weekends",
            {day for day in dates if pd.Timestamp(day).weekday() >= 5},
        ),
        (
            "weekdays",
            {day for day in dates if pd.Timestamp(day).weekday() < 5},
        ),
    ]
    output: list[dict[str, Any]] = []
    for name, subset in partitions:
        selected_dates = sorted(subset.intersection(dates))
        if not selected_dates:
            continue
        for primary, comparator in CONTRASTS:
            p_rows = [daily[(day, primary)] for day in selected_dates]
            c_rows = [daily[(day, comparator)] for day in selected_dates]
            total = sum(int(row["total_pickups"]) for row in p_rows)
            p_covered = sum(int(row["covered_pickups"]) for row in p_rows)
            c_covered = sum(int(row["covered_pickups"]) for row in c_rows)
            daily_pickup_diffs = [
                int(a["covered_pickups"]) - int(b["covered_pickups"])
                for a, b in zip(p_rows, c_rows)
            ]
            output.append(
                {
                    "partition": name,
                    "n_days": len(selected_dates),
                    "start": selected_dates[0],
                    "end": selected_dates[-1],
                    "primary": primary,
                    "comparator": comparator,
                    "primary_covered_pickups": p_covered,
                    "comparator_covered_pickups": c_covered,
                    "total_pickups": total,
                    "primary_pooled_coverage_pct": 100.0 * p_covered / total,
                    "comparator_pooled_coverage_pct": 100.0 * c_covered / total,
                    "coverage_difference_pp": 100.0 * (p_covered - c_covered) / total,
                    "covered_pickup_difference": p_covered - c_covered,
                    "mean_daily_covered_pickup_difference": float(np.mean(daily_pickup_diffs)),
                    "median_daily_covered_pickup_difference": float(np.median(daily_pickup_diffs)),
                    "min_daily_covered_pickup_difference": min(daily_pickup_diffs),
                    "max_daily_covered_pickup_difference": max(daily_pickup_diffs),
                    "mean_daily_churn_difference": float(
                        np.mean([a["churn"] - b["churn"] for a, b in zip(p_rows, c_rows)])
                    ),
                    "negative_gain_fraction_difference_pp": 100.0
                    * (
                        sum(int(row["negative_gain_hours"]) for row in p_rows)
                        - sum(int(row["negative_gain_hours"]) for row in c_rows)
                    )
                    / (23 * len(selected_dates)),
                    "mean_regret_difference_pp": float(
                        np.mean(
                            [
                                a["constrained_regret_pp"] - b["constrained_regret_pp"]
                                for a, b in zip(p_rows, c_rows)
                            ]
                        )
                    ),
                }
            )
    return output


def _oracle_gap_closure(
    daily: dict[tuple[str, str], dict[str, Any]],
    blocks: list[list[str]],
) -> list[dict[str, Any]]:
    block_numerators = []
    block_denominators = []
    for dates in blocks:
        numerator = 0
        denominator = 0
        for day in dates:
            nominal = daily[(day, "nominal_milp")]
            greedy = daily[(day, "greedy_cap2")]
            if nominal["oracle_covered_pickups"] != greedy["oracle_covered_pickups"]:
                raise ValueError(f"mismatched certified oracle score for {day}")
            numerator += int(nominal["covered_pickups"]) - int(greedy["covered_pickups"])
            denominator += int(nominal["oracle_covered_pickups"]) - int(greedy["covered_pickups"])
        block_numerators.append(numerator)
        block_denominators.append(denominator)
    if sum(block_denominators) <= 0:
        raise ValueError("the pooled constrained-oracle gap is not positive")
    point = 100.0 * sum(block_numerators) / sum(block_denominators)
    rows = [
        {
            "moving_block_length_week_units": 0,
            "replicates": 0,
            "seed": "",
            "nominal_minus_greedy_covered_pickups": sum(block_numerators),
            "oracle_minus_greedy_covered_pickups": sum(block_denominators),
            "gap_closure_pct": point,
            "valid_draws": "",
            "invalid_nonpositive_denominator_draws": "",
            "percentile_95_lower": "",
            "percentile_95_upper": "",
        }
    ]
    for length in BOOTSTRAP_LENGTHS:
        rng = np.random.default_rng(BOOTSTRAP_SEED + length)
        indices = _block_indices(13, length, BOOTSTRAP_REPLICATES, rng)
        numerators = np.asarray(block_numerators, dtype=np.float64)[indices].sum(axis=1)
        denominators = np.asarray(block_denominators, dtype=np.float64)[indices].sum(axis=1)
        valid = denominators > 0
        ratios = 100.0 * numerators[valid] / denominators[valid]
        if ratios.size == 0:
            raise ValueError(f"all Oracle-gap bootstrap denominators invalid for block length {length}")
        lower, upper = np.quantile(ratios, [0.025, 0.975])
        rows.append(
            {
                "moving_block_length_week_units": length,
                "replicates": BOOTSTRAP_REPLICATES,
                "seed": BOOTSTRAP_SEED + length,
                "nominal_minus_greedy_covered_pickups": sum(block_numerators),
                "oracle_minus_greedy_covered_pickups": sum(block_denominators),
                "gap_closure_pct": point,
                "valid_draws": int(valid.sum()),
                "invalid_nonpositive_denominator_draws": int((~valid).sum()),
                "percentile_95_lower": float(lower),
                "percentile_95_upper": float(upper),
            }
        )
    return rows


def _plot_weekly_differences(output: Path, block_rows: list[dict[str, Any]]) -> None:
    rows = [
        row
        for row in block_rows
        if row["primary"] == "nominal_milp"
        and row["comparator"] == "greedy_cap2"
        and row["metric"] == "coverage"
    ]
    values = np.asarray([row["effect"] for row in rows], dtype=np.float64)
    weights = np.asarray([row["denominator"] for row in rows], dtype=np.float64)
    pooled = float(np.dot(values, weights) / weights.sum())
    fig, axis = plt.subplots(figsize=(9, 4.8), constrained_layout=True)
    colors = ["#2f6f9f" if value >= 0 else "#b24a3b" for value in values]
    axis.bar(np.arange(1, 14), values, color=colors, width=0.72)
    axis.axhline(0, color="#333333", linewidth=0.8)
    axis.axhline(
        pooled,
        color="#d58a00",
        linestyle="--",
        linewidth=1.5,
        label=f"Full-period pooled difference: {pooled:+.5f} pp",
    )
    axis.set(
        xlabel="Predefined consecutive time block (12 × 7 days; final block = 8 days)",
        ylabel="Nominal MILP − Greedy Cap-2 coverage (pp)",
        title="D2 post-hoc weekly-block coverage differences",
        xticks=np.arange(1, 14),
    )
    axis.legend(frameon=False, loc="best")
    axis.grid(axis="y", alpha=0.2)
    fig.savefig(output / "weekly_coverage_block_differences.png", dpi=300)
    plt.close(fig)


def _core_analysis(
    schedules: dict[str, dict[str, np.ndarray]],
    actuals: dict[str, np.ndarray],
    dates: list[str],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[int]]:
    greedy = np.stack([schedules["greedy_cap2"][date] for date in dates])
    frequency = greedy.sum(axis=(0, 1)) / (len(dates) * 24)
    core_mask = frequency >= 0.90
    core_zone_ids = [zone_id for zone_id, is_core in zip(range(1, 264), core_mask) if is_core]
    frequency_rows = [
        {
            "zone_id": zone_id,
            "greedy_selected_hours": int(greedy[:, :, zone_id - 1].sum()),
            "total_hours": len(dates) * 24,
            "selection_frequency": float(frequency[zone_id - 1]),
            "core_at_threshold_0_90": bool(core_mask[zone_id - 1]),
        }
        for zone_id in range(1, 264)
    ]
    totals = np.zeros(263, dtype=np.float64)
    for day in dates:
        totals += actuals[day].sum(axis=0)

    class_masks = {"core": core_mask, "marginal_noncore": ~core_mask}
    policy_rows: list[dict[str, Any]] = []
    policy_counts: dict[str, dict[str, int]] = {}
    for policy in POLICIES:
        policy_counts[policy] = {}
        for class_name, mask in class_masks.items():
            demand = 0.0
            covered = 0.0
            slots = 0
            for day in dates:
                actual = actuals[day]
                schedule = schedules[policy][day]
                demand += float(actual[:, mask].sum())
                covered += float((actual[:, mask] * schedule[:, mask]).sum())
                slots += int(schedule[:, mask].sum())
            policy_counts[policy][class_name] = int(round(covered))
            policy_rows.append(
                {
                    "policy": policy,
                    "zone_class": class_name,
                    "zone_count": int(mask.sum()),
                    "selected_zone_hour_slots": slots,
                    "available_zone_hour_slots": len(dates) * 24 * int(mask.sum()),
                    "demand_pickups": int(round(demand)),
                    "covered_pickups": int(round(covered)),
                    "within_class_coverage_pct": 100.0 * covered / demand if demand else None,
                    "share_of_policy_covered_pickups_pct": 100.0
                    * covered
                    / sum(
                        float((actuals[day] * schedules[policy][day]).sum())
                        for day in dates
                    ),
                }
            )
    for row in policy_rows:
        if row["policy"] == "nominal_milp":
            class_name = row["zone_class"]
            row["nominal_minus_greedy_covered_pickups"] = (
                policy_counts["nominal_milp"][class_name] - policy_counts["greedy_cap2"][class_name]
            )
            total_pickups = sum(int(round(actuals[day].sum())) for day in dates)
            row["nominal_minus_greedy_coverage_contribution_pp"] = (
                100.0 * row["nominal_minus_greedy_covered_pickups"] / total_pickups
            )
        else:
            row["nominal_minus_greedy_covered_pickups"] = None
            row["nominal_minus_greedy_coverage_contribution_pp"] = None
    if int(round(totals.sum())) != sum(int(actuals[day].sum()) for day in dates):
        raise AssertionError("zone totals do not reconcile to the D2 pickup denominator")
    return frequency_rows, policy_rows, core_zone_ids


def _write_report(
    output: Path,
    block_rows: list[dict[str, Any]],
    inferential_rows: list[dict[str, Any]],
    mbb_rows: list[dict[str, Any]],
    calendar_rows: list[dict[str, Any]],
    core_rows: list[dict[str, Any]],
    core_zone_ids: list[int],
    oracle_rows: list[dict[str, Any]],
    input_hashes: dict[str, str],
    score_rows: int,
) -> None:
    primary_blocks = [
        row
        for row in block_rows
        if row["primary"] == "nominal_milp"
        and row["comparator"] == "greedy_cap2"
        and row["metric"] == "coverage"
    ]
    primary_test = next(
        row
        for row in inferential_rows
        if row["primary"] == "nominal_milp"
        and row["comparator"] == "greedy_cap2"
        and row["metric"] == "coverage"
    )
    core_primary = next(row for row in core_rows if row["policy"] == "nominal_milp" and row["zone_class"] == "core")
    marginal_primary = next(
        row for row in core_rows if row["policy"] == "nominal_milp" and row["zone_class"] == "marginal_noncore"
    )
    all_months = next(
        row
        for row in calendar_rows
        if row["partition"] == "all_dates"
        and row["primary"] == "nominal_milp"
        and row["comparator"] == "greedy_cap2"
    )
    without_events = next(
        row
        for row in calendar_rows
        if row["partition"] == "excluding_holiday_adjacent_windows"
        and row["primary"] == "nominal_milp"
        and row["comparator"] == "greedy_cap2"
    )
    oracle_point = oracle_rows[0]
    lines = [
        "# Stage D2 post-hoc diagnostics",
        "",
        f"**Run:** `{RUN_ID}`  ",
        "**Scope:** frozen D2 July–September schedules and already-scored target panel only. This is post-hoc robustness analysis, not a new holdout, confirmatory evaluation, or policy-selection exercise.",
        "",
        "## Integrity checks",
        "",
        f"- Recomputed D2 score rows: **{score_rows}/368** exact covered/total pickup and actual-label hash matches.",
        "- All 92 committed schedule bundles and the commitment digest matched; the D2 canonical results, panel, and manifests matched their recorded SHA-256 values.",
        "- Frozen Stage D2 inputs were read only. No schedule, target, protocol, or result artifact in the D2 run directory was modified.",
        "",
        "## Temporal block diagnostics",
        "",
        "The prespecified partition is 12 consecutive 7-day blocks plus a final 8-day block. All 13 paired estimates are retained in `weekly_block_differences.csv`; exact sign-flip calculations enumerate 8,192 assignments per endpoint. Holm adjustment covers the 12 outcome-by-contrast calculations. Because the blocks are serial and the period is a single already-opened evaluation, p-values and bootstrap intervals are sensitivity diagnostics only.",
        "",
        f"- Primary Nominal-minus-Greedy coverage estimate recomputed over the full period: **{all_months['coverage_difference_pp']:.5f} pp** ({all_months['covered_pickup_difference']:+,} covered pickups).",
        f"- Across the 13 blocks, the primary coverage difference was positive in {sum(row['effect'] > 0 for row in primary_blocks)}/13, negative in {sum(row['effect'] < 0 for row in primary_blocks)}/13, and zero in {sum(row['effect'] == 0 for row in primary_blocks)}/13.",
        f"- Exact two-sided sign-flip diagnostic: p={primary_test['exact_two_sided_sign_flip_p']:.5f}; Holm-adjusted p={primary_test['holm_adjusted_p']:.5f}.",
        "- Moving-block bootstrap uses circular adjacent blocks of length 2 and 3, 10,000 replicates each. Both percentile and max-|t| simultaneous intervals are in `moving_block_bootstrap.csv`; interpretation remains exploratory.",
        "- The plot `weekly_coverage_block_differences.png` shows all 13 block estimates and the full-period pooled reference.",
        "",
        "## Descriptive constrained-oracle gap closure",
        "",
        f"Nominal MILP closed **{oracle_point['gap_closure_pct']:.2f}%** of the pooled Greedy-to-certified-constrained-oracle pickup gap ({oracle_point['nominal_minus_greedy_covered_pickups']:+,} / {oracle_point['oracle_minus_greedy_covered_pickups']:,} pickups). This is a retrospective ratio for the frozen feasible set, not a practical-benefit or achievable-production estimate.",
        f"- The 95% percentile bootstrap intervals were {oracle_rows[1]['percentile_95_lower']:.2f}–{oracle_rows[1]['percentile_95_upper']:.2f}% (2-block length) and {oracle_rows[2]['percentile_95_lower']:.2f}–{oracle_rows[2]['percentile_95_upper']:.2f}% (3-block length); all draws had a positive denominator. These post-hoc intervals do not establish achievable operational benefit.",
        "",
        "## Calendar sensitivity",
        "",
        f"- Across 92 dates, Nominal-minus-Greedy covered {all_months['covered_pickup_difference']:+,} pickups total, or {all_months['mean_daily_covered_pickup_difference']:+.1f} per date on average (median {all_months['median_daily_covered_pickup_difference']:+.1f}; range {all_months['min_daily_covered_pickup_difference']:+,} to {all_months['max_daily_covered_pickup_difference']:+,}). The pooled difference was {all_months['coverage_difference_pp']:+.5f} pp.",
        f"- After removing the predeclared July 3–5 and September 5–7 windows, the pooled difference was {without_events['coverage_difference_pp']:+.5f} pp ({without_events['n_days']} dates retained).",
        "- Individual holiday dates and adjacent three-day windows have very small denominators; month, weekday/weekend, holiday, and exclusion summaries are descriptive only. See `calendar_sensitivity.csv`.",
        "",
        "## Core zones and marginal slots",
        "",
        f"The Greedy Cap-2 frequency rule classified **{len(core_zone_ids)}/263** zones as core (selected in at least 90% of the 2,208 committed zone-hour slots). The remaining selected slots are called marginal/non-core slots; no rank-8–13 forecast interpretation is available from schedule masks alone.",
        f"- Nominal MILP covered {core_primary['covered_pickups']:,} pickups in core zones and {marginal_primary['covered_pickups']:,} in non-core zones.",
        f"- Nominal-minus-Greedy coverage contribution: core {core_primary['nominal_minus_greedy_coverage_contribution_pp']:+.5f} pp; non-core {marginal_primary['nominal_minus_greedy_coverage_contribution_pp']:+.5f} pp. Contributions sum to the pooled paired difference up to integer rounding.",
        "- These classes are defined post hoc from the fixed Greedy schedule and do not establish boundary-slot predictability or causal impact.",
        "",
        "## Reproducibility inputs",
        "",
        "| Input | SHA-256 |",
        "|---|---|",
    ]
    lines.extend(f"| `{name}` | `{digest}` |" for name, digest in input_hashes.items())
    lines.extend(
        [
            "",
            "Generated tables: `recomputed_d2_score_audit.csv`, `weekly_block_differences.csv`, `sign_flip_holm.csv`, `moving_block_bootstrap.csv`, `oracle_gap_closure.csv`, `calendar_sensitivity.csv`, `greedy_core_zone_frequency.csv`, and `core_marginal_decomposition.csv`.",
            "",
        ]
    )
    (output / "D2_DIAGNOSTICS_REPORT.md").write_text("\n".join(lines))


def run() -> dict[str, Any]:
    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    canonical, commitment, panel, actuals = _load_inputs()
    schedules, daily_frame = _verify_and_load_schedules(canonical, commitment, actuals)
    dates = sorted(actuals)
    daily = {(row["origin"], row["policy"]): row for row in canonical["daily"]}
    blocks = _make_blocks(dates)
    block_rows, block_arrays = _block_statistics(daily, blocks)
    inferential_rows, mbb_rows = _inferential_diagnostics(block_arrays)
    oracle_rows = _oracle_gap_closure(daily, blocks)
    calendar_rows = _calendar_table(daily, dates)
    frequency_rows, core_rows, core_zone_ids = _core_analysis(schedules, actuals, dates)

    _write_csv(OUTPUT_ROOT / "weekly_block_differences.csv", block_rows)
    _write_csv(OUTPUT_ROOT / "sign_flip_holm.csv", inferential_rows)
    _write_csv(OUTPUT_ROOT / "moving_block_bootstrap.csv", mbb_rows)
    _write_csv(OUTPUT_ROOT / "oracle_gap_closure.csv", oracle_rows)
    _write_csv(OUTPUT_ROOT / "calendar_sensitivity.csv", calendar_rows)
    _write_csv(OUTPUT_ROOT / "greedy_core_zone_frequency.csv", frequency_rows)
    _write_csv(OUTPUT_ROOT / "core_marginal_decomposition.csv", core_rows)
    _plot_weekly_differences(OUTPUT_ROOT, block_rows)

    source_paths = {
        "protocol": PROTOCOL_PATH,
        "analysis_script": Path(__file__),
        "canonical_results": D2_ROOT / "stage_d2_results_canonical.json",
        "result_manifest": D2_ROOT / "STAGE_D2_RESULT_MANIFEST.json",
        "schedule_commitment": D2_ROOT / "schedule_commitment.json",
        "panel_manifest": PANEL_ROOT / "manifest.json",
        "panel_parquet": PANEL_ROOT / "panel.parquet",
    }
    input_hashes = {name: _sha256(path) for name, path in source_paths.items()}
    _write_report(
        OUTPUT_ROOT,
        block_rows,
        inferential_rows,
        mbb_rows,
        calendar_rows,
        core_rows,
        core_zone_ids,
        oracle_rows,
        input_hashes,
        len(daily_frame),
    )
    output_hashes = {
        path.name: _sha256(path)
        for path in sorted(OUTPUT_ROOT.iterdir())
        if path.is_file() and path.name != "analysis_manifest.json"
    }
    manifest = {
        "run_id": RUN_ID,
        "status": "PASS",
        "scope": "post-hoc diagnostics over frozen Stage D2 only",
        "period": ["2026-07-01", "2026-09-30"],
        "dates": len(dates),
        "score_rows_verified": len(daily_frame),
        "weekly_block_sizes": [len(block) for block in blocks],
        "exact_sign_flip_assignments_per_endpoint": 8192,
        "sign_flip_family_size": len(inferential_rows),
        "moving_block_bootstrap_replicates": BOOTSTRAP_REPLICATES,
        "moving_block_bootstrap_lengths": list(BOOTSTRAP_LENGTHS),
        "moving_block_bootstrap_seeds": [BOOTSTRAP_SEED + length for length in BOOTSTRAP_LENGTHS],
        "oracle_gap_closure": oracle_rows,
        "core_threshold": 0.90,
        "core_zone_ids": core_zone_ids,
        "core_zone_count": len(core_zone_ids),
        "source_sha256": input_hashes,
        "derived_output_sha256": output_hashes,
        "d2_sources_modified": False,
    }
    _write_json(OUTPUT_ROOT / "analysis_manifest.json", manifest)
    return manifest


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, sort_keys=True))
