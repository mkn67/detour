"""Generate and score schedule-first v4 robustness experiments."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import sys
import time
from dataclasses import asdict, replace
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "2")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "2")
os.environ.setdefault("MKL_NUM_THREADS", "2")

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import scipy
import sklearn

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
V3_SCRIPTS = HERE.parent / "v3"
sys.path.insert(0, str(V3_SCRIPTS))

import decision_certified
import r8_development as r8
import stage_d_runner as stage_d
from r8_forecast_grid import (
    AVAILABILITY_LAG_DAYS,
    MIN_TRAIN_DAYS,
    f1_r8_forecast,
    f2_r8_forecast,
    f4_r8_forecast,
)
from uas_q import uas_greedy

V3_DATA = ROOT / "data/benchmarks/alternative_pickup_hotspots/v3"
R8_DATA = V3_DATA / "r8_development_20261129_01"
D2_DATA = V3_DATA / "stage_d_panel_20261130_01"
DEV_START = pd.Timestamp("2026-05-01")
DEV_END = pd.Timestamp("2026-06-30")
D2_START = pd.Timestamp("2026-07-01")
D2_END = pd.Timestamp("2026-09-30")
GRID_K = (5, 10, 15)
GRID_CAP = (1, 2, 3)
CORE_THRESHOLD = 0.90
EXPERIMENT_PROTOCOL = ROOT / "chapters/05_conclusion_future_work/alternative_paper/v4/ROBUSTNESS_PROTOCOL_20261207_01.md"
V3_CODE_FILES = (
    V3_SCRIPTS.parent / "decision.py",
    V3_SCRIPTS / "stage_d_runner.py",
    V3_SCRIPTS / "r8_development.py",
    V3_SCRIPTS / "decision_certified.py",
    V3_SCRIPTS / "uas_q.py",
)
_DEV_SOURCE_ASSET_CACHE: dict[str, Path] | None = None
_INPUT_HASH_CACHE: dict[str, dict[str, str]] = {}


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _canonical_json(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def _write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(_canonical_json(value) + b"\n")


def _manifest_digest(value: dict) -> str:
    body = {key: item for key, item in value.items() if key != "manifest_sha256"}
    return hashlib.sha256(_canonical_json(body)).hexdigest()


def _finite_or_none(value):
    if value is None:
        return None
    numeric = float(value)
    return numeric if np.isfinite(numeric) else None


def _code_hashes() -> dict[str, str]:
    files = (*V3_CODE_FILES, HERE / "r8_forecast_grid.py", Path(__file__))
    return {str(path.relative_to(ROOT)): _sha256(path) for path in files}


class RollingDailyHistory:
    """Incrementally expose only dates through the current R8 label cutoff."""

    def __init__(
        self,
        path: Path | tuple[Path, ...],
        date_column: str,
        *,
        first_date: pd.Timestamp,
        zone_ids: tuple[int, ...],
    ):
        paths = path if isinstance(path, tuple) else (path,)
        self.paths = tuple(Path(item) for item in paths)
        self.date_column = date_column
        self.first_date = pd.Timestamp(first_date).normalize()
        self.next_date = self.first_date
        self.zone_ids = zone_ids
        self.daily: dict[pd.Timestamp, np.ndarray] = {}
        self.incomplete_dates: list[str] = []
        if date_column == "origin":
            self.value_columns = ["origin", "hour", "zone_id", "snapshot_count"]
        elif date_column == "local_timestamp":
            self.value_columns = ["local_timestamp", "zone_id", "snapshot_count"]
        else:
            raise ValueError(f"unsupported date column: {date_column}")

    def advance(self, through_date: pd.Timestamp) -> dict[pd.Timestamp, np.ndarray]:
        end = pd.Timestamp(through_date).normalize()
        if end < self.next_date:
            return self.daily
        frames = []
        for path in self.paths:
            table = pq.read_table(
                path,
                columns=self.value_columns,
                filters=[
                    (self.date_column, ">=", self.next_date.to_pydatetime()),
                    (self.date_column, "<", (end + pd.Timedelta(days=1)).to_pydatetime()),
                ],
            )
            frame_part = table.to_pandas()
            if not frame_part.empty:
                frames.append(frame_part)
        frame = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
        if not frame.empty:
            if self.date_column == "origin":
                frame["day"] = pd.to_datetime(frame["origin"]).dt.normalize()
            else:
                frame["local_timestamp"] = pd.to_datetime(frame["local_timestamp"])
                frame["day"] = frame["local_timestamp"].dt.normalize()
                frame["hour"] = frame["local_timestamp"].dt.hour
            if frame.duplicated(["day", "hour", "zone_id"]).any():
                raise ValueError("duplicate historical zone-hour rows")
            for day, group in frame.groupby("day", sort=True):
                matrix = (
                    group.pivot(index="hour", columns="zone_id", values="snapshot_count")
                    .reindex(index=range(24), columns=self.zone_ids)
                )
                if matrix.shape != (24, len(self.zone_ids)) or matrix.isna().any().any():
                    self.incomplete_dates.append(pd.Timestamp(day).date().isoformat())
                    continue
                values = matrix.to_numpy(dtype=float)
                if not np.isfinite(values).all() or (values < 0).any():
                    raise ValueError(f"invalid historical pickup counts for {pd.Timestamp(day).date()}")
                self.daily[pd.Timestamp(day).normalize()] = values
        self.next_date = end + pd.Timedelta(days=1)
        return self.daily


def _development_provider(protocol: stage_d.Protocol) -> stage_d.PointInTimeHistoricalProvider:
    return stage_d.PointInTimeHistoricalProvider(R8_DATA, protocol)


def _d2_provider(protocol: stage_d.Protocol) -> stage_d.PointInTimeHistoricalProvider:
    return stage_d.PointInTimeHistoricalProvider(
        D2_DATA,
        protocol,
        locked_holdout=True,
        window_start=D2_START,
        window_end=D2_END,
    )


def _development_source_assets() -> dict[str, Path]:
    global _DEV_SOURCE_ASSET_CACHE
    if _DEV_SOURCE_ASSET_CACHE is not None:
        return dict(_DEV_SOURCE_ASSET_CACHE)
    manifest_path = R8_DATA / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    provenance = manifest.get("provenance", {})
    required = ("jan_may_panel", "june_panel", "zone_lookup")
    assets = {"r8_manifest": manifest_path}
    for key in required:
        record = provenance.get(key)
        if not record:
            raise ValueError(f"R8 manifest is missing provenance for {key}")
        source = Path(record["path"])
        if not source.is_file() or _sha256(source) != record["sha256"]:
            raise ValueError(f"R8 source input hash mismatch: {source}")
        assets[key] = source
        if key != "zone_lookup":
            source_manifest = Path(record["manifest"])
            if (
                not source_manifest.is_file()
                or _sha256(source_manifest) != record["manifest_sha256"]
            ):
                raise ValueError(f"R8 source manifest hash mismatch: {source_manifest}")
            assets[f"{key}_manifest"] = source_manifest
    _DEV_SOURCE_ASSET_CACHE = assets
    return dict(assets)


def _forecast_inputs(period: str):
    if period == "dev":
        provider = _development_provider(stage_d.DEFAULT_PROTOCOL)
        source_assets = _development_source_assets()
        history = RollingDailyHistory(
            (source_assets["jan_may_panel"], source_assets["june_panel"]),
            "local_timestamp",
            first_date=pd.Timestamp("2026-01-01"),
            zone_ids=stage_d.EXPECTED_ZONES,
        )
        forecast_path = provider.forecast_path
        return provider, history, forecast_path, (DEV_START, DEV_END)
    if period == "d2":
        provider = _d2_provider(stage_d.DEFAULT_PROTOCOL)
        history = RollingDailyHistory(
            provider.panel_path,
            "local_timestamp",
            first_date=pd.Timestamp("2026-01-01"),
            zone_ids=stage_d.EXPECTED_ZONES,
        )
        return provider, history, None, (D2_START, D2_END)
    raise ValueError(f"unknown period: {period}")


def _load_dev_f2(path: Path, start: pd.Timestamp, end: pd.Timestamp) -> dict[pd.Timestamp, np.ndarray]:
    rows = pd.read_parquet(
        path,
        columns=["origin", "hour", "zone_id", "F2_R8", "feature_source_dates", "feature_max_timestamp"],
    )
    rows["origin"] = pd.to_datetime(rows["origin"]).dt.normalize()
    rows["feature_max_timestamp"] = pd.to_datetime(rows["feature_max_timestamp"])
    rows = rows[(rows["origin"] >= start) & (rows["origin"] <= end)]
    result: dict[pd.Timestamp, np.ndarray] = {}
    expected = pd.MultiIndex.from_product(
        [range(24), stage_d.EXPECTED_ZONES], names=["hour", "zone_id"]
    )
    for origin, group in rows.groupby("origin", sort=True):
        if group.duplicated(["hour", "zone_id"]).any():
            raise ValueError(f"duplicate development forecast rows for {origin.date()}")
        if (group["feature_max_timestamp"] >= origin).any():
            raise ValueError(f"development forecast cutoff violation for {origin.date()}")
        keyed = group.set_index(["hour", "zone_id"]).reindex(expected)
        matrix = pd.to_numeric(keyed["F2_R8"], errors="raise").to_numpy(dtype=float).reshape(24, -1)
        if keyed["F2_R8"].isna().any() or not np.isfinite(matrix).all() or (matrix < 0).any():
            raise ValueError(f"incomplete development F2-R8 forecast for {origin.date()}")
        result[pd.Timestamp(origin)] = matrix
    return result


def prepare_forecasts(
    period: str,
    output: Path,
    origins: list[pd.Timestamp],
    *,
    include_f4: bool,
) -> tuple[dict[pd.Timestamp, dict[str, np.ndarray]], dict[pd.Timestamp, dict]]:
    provider, history, dev_forecast_path, _ = _forecast_inputs(period)
    cached_dev_f2 = (
        _load_dev_f2(dev_forecast_path, min(origins), max(origins))
        if dev_forecast_path is not None
        else {}
    )
    output.mkdir(parents=True, exist_ok=True)
    forecast_dir = output / "forecasts"
    forecast_dir.mkdir(parents=True, exist_ok=True)
    forecast_values: dict[pd.Timestamp, dict[str, np.ndarray]] = {}
    metadata_rows: dict[pd.Timestamp, dict] = {}
    forecast_rows = []
    start_clock = time.perf_counter()
    for origin in sorted(origins):
        cutoff = origin - pd.Timedelta(days=AVAILABILITY_LAG_DAYS)
        daily = history.advance(cutoff)
        f1, f1_meta = f1_r8_forecast(origin, daily, stage_d.EXPECTED_ZONES)
        recomputed_f2, f2_meta = f2_r8_forecast(origin, daily, stage_d.EXPECTED_ZONES)
        if period == "dev":
            f2 = cached_dev_f2.get(origin)
            if f2 is None:
                f2_meta = {"status": "NA", "reason": "no audited F2-R8 forecast row for origin"}
            elif recomputed_f2 is None:
                raise ValueError(f"R8 source rows cannot replay stored F2 for {origin.date()}")
            elif not np.array_equal(f2, recomputed_f2):
                max_diff = float(np.max(np.abs(f2 - recomputed_f2)))
                raise ValueError(f"stored and recomputed F2-R8 disagree on {origin.date()}: {max_diff}")
        else:
            f2 = recomputed_f2
        f4, f4_meta = (
            f4_r8_forecast(origin, daily, stage_d.EXPECTED_ZONES)
            if include_f4
            else (None, {"status": "NOT_REQUESTED"})
        )
        values = {}
        for name, value in (("f1_r8_lag14", f1), ("f2_r8", f2), ("f4_r8", f4)):
            if value is not None:
                array = np.asarray(value, dtype=float)
                if array.shape != (24, len(stage_d.EXPECTED_ZONES)):
                    raise ValueError(f"{name} has unexpected shape at {origin.date()}")
                if not np.isfinite(array).all() or (array < 0).any():
                    raise ValueError(f"{name} has invalid values at {origin.date()}")
                values[name] = array
        path = forecast_dir / f"{origin.date().isoformat()}.npz"
        np.savez_compressed(path, **values)
        row = {
            "origin": origin.date().isoformat(),
            "forecast_file": str(path.relative_to(output)),
            "forecast_file_sha256": _sha256(path),
            "forecast_status": {
                "f1_r8_lag14": f1_meta,
                "f2_r8": f2_meta,
                "f4_r8": f4_meta,
            },
            "history_cutoff": cutoff.date().isoformat(),
            "history_dates_available": len(daily),
        }
        forecast_values[origin] = values
        metadata_rows[origin] = row
        forecast_rows.append(row)
    forecast_manifest = {
        "format": "v4-r8-no-label-forecast-cache-v1",
        "period": period,
        "scope": "May-June development" if period == "dev" else "July-September post-hoc D2 robustness",
        "evaluation_window": [min(origins).date().isoformat(), max(origins).date().isoformat()],
        "r8_availability_rule": "label day + 8 calendar days <= forecast origin",
        "f1_definition": "same hour from D-14; D-7 is not R8-eligible",
        "f2_definition": "mean same hour from D-14, D-21, D-28, D-35",
        "f4_definition": {
            "estimator": "HistGradientBoostingRegressor",
            "loss": "poisson",
            "max_iter": 60,
            "max_leaf_nodes": 31,
            "learning_rate": 0.1,
            "l2_regularization": 1.0,
            "early_stopping": False,
            "random_state": 20261129,
            "training_label_cutoff": "D-8 inclusive",
            "min_training_days": MIN_TRAIN_DAYS,
        },
        "forecast_generation_seconds": time.perf_counter() - start_clock,
        "incomplete_historical_dates": sorted(set(history.incomplete_dates)),
        "environment": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "pandas": pd.__version__,
            "pyarrow": __import__("pyarrow").__version__,
            "scipy": scipy.__version__,
            "scikit_learn": sklearn.__version__,
        },
        "input_files": _input_hashes(period),
        "code_hashes": _code_hashes(),
        "origins": forecast_rows,
    }
    forecast_manifest["manifest_sha256"] = _manifest_digest(forecast_manifest)
    _write_json(output / "forecast_commitment.json", forecast_manifest)
    return forecast_values, metadata_rows


def _input_paths(period: str) -> dict[str, Path]:
    if period == "dev":
        paths = {
            "r8_forecasts_no_labels": R8_DATA / "forecasts_no_labels.parquet",
            "r8_scored_residuals": R8_DATA / "scored_residuals.parquet",
            "r8_manifest": R8_DATA / "manifest.json",
        }
        paths.update(_development_source_assets())
        return paths
    if period == "d2":
        return {
            "d2_panel": D2_DATA / "panel.parquet",
            "d2_panel_manifest": D2_DATA / "manifest.json",
            "d1_freeze_manifest": stage_d.FREEZE_FILE,
            "d1_protocol": stage_d.PROTOCOL_FILE,
            "execution_amendment": stage_d.AMENDMENT_FILE,
        }
    raise ValueError(f"unknown period: {period}")


def _input_hashes(period: str) -> dict[str, str]:
    if period not in _INPUT_HASH_CACHE:
        _INPUT_HASH_CACHE[period] = {
            str(path.relative_to(ROOT)): _sha256(path)
            for path in _input_paths(period).values()
        }
    return dict(_INPUT_HASH_CACHE[period])


def _solver_record(result, schedule: np.ndarray | None, protocol: stage_d.Protocol) -> dict:
    secondary = getattr(result, "secondary", None)
    primary_bound = getattr(result, "mip_dual_bound", None)
    primary_value = getattr(result, "fun", None)
    secondary_bound = getattr(secondary, "mip_dual_bound", None) if secondary is not None else None
    secondary_value = getattr(secondary, "fun", None) if secondary is not None else None
    primary_abs_gap = (
        abs(float(primary_value) - float(primary_bound))
        if primary_value is not None and primary_bound is not None
        else None
    )
    secondary_abs_gap = (
        abs(float(secondary_value) - float(secondary_bound))
        if secondary_value is not None and secondary_bound is not None
        else None
    )
    certified = bool(
        result.status == 0
        and schedule is not None
        and secondary is not None
        and secondary.status == 0
        and getattr(result, "mip_gap", None) is not None
        and result.mip_gap <= protocol.mip_gap_tolerance
        and primary_abs_gap is not None
        and np.isfinite(primary_abs_gap)
        and primary_abs_gap <= protocol.mip_gap_tolerance
        and getattr(secondary, "mip_gap", None) is not None
        and secondary.mip_gap <= protocol.mip_gap_tolerance
        and secondary_abs_gap is not None
        and np.isfinite(secondary_abs_gap)
        and secondary_abs_gap <= protocol.mip_gap_tolerance
    )
    return {
        "status": int(result.status),
        "message": str(result.message),
        "primary_relative_gap": _finite_or_none(getattr(result, "mip_gap", None)),
        "primary_bound": _finite_or_none(primary_bound),
        "primary_objective": None if primary_value is None else _finite_or_none(-float(primary_value)),
        "primary_absolute_gap": _finite_or_none(primary_abs_gap),
        "secondary_status": getattr(secondary, "status", None) if secondary is not None else None,
        "secondary_relative_gap": (
            _finite_or_none(getattr(secondary, "mip_gap", None)) if secondary is not None else None
        ),
        "secondary_absolute_gap": _finite_or_none(secondary_abs_gap),
        "certified": certified,
    }


def _solve(weights, initial, budget: int, protocol: stage_d.Protocol):
    result, schedule = decision_certified.optimize(
        weights,
        protocol.k,
        protocol.cap,
        budget,
        initial,
        time_limit=protocol.solver_time_limit_seconds,
        objective_tolerance=protocol.objective_tolerance,
    )
    diagnostics = _solver_record(result, schedule, protocol)
    if not diagnostics["certified"]:
        return None, diagnostics
    stage_d.validate_schedule(schedule, initial, budget, protocol)
    return schedule, diagnostics


def _schedule_payload(schedules: dict[str, np.ndarray]) -> bytes:
    import io

    buffer = io.BytesIO()
    np.savez_compressed(
        buffer,
        **{name: np.asarray(value, dtype=np.uint8) for name, value in schedules.items()},
    )
    return buffer.getvalue()


def _write_schedule(path: Path, schedules: dict[str, np.ndarray]) -> str:
    payload = _schedule_payload(schedules)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(payload)
    return hashlib.sha256(payload).hexdigest()


def _new_output(path: Path) -> None:
    if path.exists() and any(path.iterdir()):
        raise FileExistsError(f"refusing to overwrite non-empty output: {path}")
    path.mkdir(parents=True, exist_ok=True)


def _origins(period: str, *, pilot: bool = False) -> list[pd.Timestamp]:
    if period == "dev":
        frame = pd.read_parquet(
            R8_DATA / "forecasts_no_labels.parquet",
            columns=["origin"],
        )
        dates = pd.to_datetime(frame["origin"]).dt.normalize().drop_duplicates().sort_values()
        dates = dates[(dates >= DEV_START) & (dates <= DEV_END)]
        return [pd.Timestamp(value) for value in dates]
    if period == "d2":
        dates = pd.date_range(D2_START, D2_END, freq="D")
        return list(dates[:7] if pilot else dates)
    raise ValueError(f"unknown period: {period}")


def _generate_3a_cell(
    output: Path,
    period: str,
    origins: list[pd.Timestamp],
    forecasts: dict[pd.Timestamp, dict[str, np.ndarray]],
    forecast_metadata: dict[pd.Timestamp, dict],
    k: int,
    cap: int,
    history_provider=None,
    history_cache: dict[pd.Timestamp, np.ndarray] | None = None,
) -> dict:
    protocol = replace(stage_d.DEFAULT_PROTOCOL, k=k, cap=cap)
    _new_output(output)
    schedule_dir = output / "schedules"
    rows = []
    clock = time.perf_counter()
    for origin in origins:
        available = forecasts.get(origin, {})
        f2 = available.get("f2_r8")
        f2_meta = forecast_metadata.get(origin, {}).get("forecast_status", {}).get("f2_r8", {})
        if f2 is None:
            rows.append({"origin": origin.date().isoformat(), "status": "NA", "reason": f2_meta.get("reason", "F2 unavailable")})
            continue
        initial = np.zeros(len(protocol.zone_ids), dtype=bool)
        initial[np.argsort(-f2[0], kind="stable")[:k]] = True
        started = time.perf_counter()
        greedy = r8.greedy(f2, k, cap, initial=initial)
        budget = r8.churn(greedy)
        greedy_time = time.perf_counter() - started
        schedules = {f"greedy_cap{cap}": greedy}
        policy_records = {
            f"greedy_cap{cap}": {"status": "OK", "runtime_seconds": greedy_time}
        }
        started = time.perf_counter()
        nominal, solver = _solve(f2, initial, budget, protocol)
        nominal_time = time.perf_counter() - started
        if nominal is not None:
            schedules["nominal_milp"] = nominal
        policy_records["nominal_milp"] = {
            **solver,
            "runtime_seconds": nominal_time,
            "status": "OK" if nominal is not None else "NA",
        }
        if k == 10:
            try:
                if history_cache is not None and origin in history_cache:
                    residual_history = history_cache[origin]
                else:
                    if history_provider is None:
                        raise RuntimeError("UAS-Q generation requires a point-in-time history provider")
                    residual_history, _ = history_provider.history(origin)
                    if history_cache is not None:
                        history_cache[origin] = residual_history
                started = time.perf_counter()
                uasq = uas_greedy(
                    f2,
                    residual_history,
                    alpha=protocol.alpha,
                    k=k,
                    cap=cap,
                    budget=budget,
                    initial=initial,
                    method="q",
                )
                uasq_time = time.perf_counter() - started
                stage_d.validate_schedule(uasq, initial, budget, protocol)
                schedules["uas_q20"] = uasq
                policy_records["uas_q20"] = {"status": "OK", "runtime_seconds": uasq_time}
            except stage_d.InputExclusion as exc:
                policy_records["uas_q20"] = {"status": "NA", "reason": str(exc)}
        schedule_file = schedule_dir / f"{origin.date().isoformat()}.npz"
        schedule_hash = _write_schedule(schedule_file, schedules)
        rows.append(
            {
                "origin": origin.date().isoformat(),
                "status": "COMMITTED",
                "forecast_sha256": forecast_metadata[origin]["forecast_file_sha256"],
                "schedule_file": str(schedule_file.relative_to(output)),
                "schedule_sha256": schedule_hash,
                "initial_zone_ids": [protocol.zone_ids[index] for index in np.flatnonzero(initial)],
                "daily_budget_additions": int(budget),
                "policies": policy_records,
            }
        )
    manifest = {
        "format": "v4-robustness-schedule-commitment-v1",
        "state": "SCHEDULES_COMMITTED_NOT_SCORED",
        "experiment": "3A_KxCap",
        "period": period,
        "scope": "May-June development" if period == "dev" else "July-September post-hoc robustness; D2 labels were previously opened",
        "protocol_file": str(EXPERIMENT_PROTOCOL.relative_to(ROOT)),
        "protocol_sha256": _sha256(EXPERIMENT_PROTOCOL),
        "grid": {"k": k, "cap": cap},
        "schedule_protocol": asdict(protocol),
        "core_threshold": CORE_THRESHOLD,
        "forecast_definition": "F2-R8",
        "input_files": _input_hashes(period),
        "code_hashes": _code_hashes(),
        "generation_runtime_seconds": time.perf_counter() - clock,
        "origins": rows,
    }
    manifest["manifest_sha256"] = _manifest_digest(manifest)
    _write_json(output / "schedule_commitment.json", manifest)
    return manifest


def _generate_3b(
    output: Path,
    period: str,
    origins: list[pd.Timestamp],
    forecasts: dict[pd.Timestamp, dict[str, np.ndarray]],
    forecast_metadata: dict[pd.Timestamp, dict],
) -> dict:
    protocol = replace(stage_d.DEFAULT_PROTOCOL, k=10, cap=2)
    _new_output(output)
    schedule_dir = output / "schedules"
    rows = []
    clock = time.perf_counter()
    for origin in origins:
        available = forecasts.get(origin, {})
        f2 = available.get("f2_r8")
        if f2 is None:
            rows.append({"origin": origin.date().isoformat(), "status": "NA", "reason": "F2-R8 unavailable"})
            continue
        initial = np.zeros(len(protocol.zone_ids), dtype=bool)
        initial[np.argsort(-f2[0], kind="stable")[:protocol.k]] = True
        budget = r8.churn(r8.greedy(f2, protocol.k, protocol.cap, initial=initial))
        missing_models = [
            model_name
            for model_name in ("f1_r8_lag14", "f2_r8", "f4_r8")
            if model_name not in available
        ]
        if missing_models:
            rows.append(
                {
                    "origin": origin.date().isoformat(),
                    "status": "NA",
                    "reason": "not a common forecast-eligible origin",
                    "missing_forecasts": missing_models,
                    "daily_budget_additions": int(budget),
                }
            )
            continue
        policy_rows = {}
        for model_name in ("f1_r8_lag14", "f2_r8", "f4_r8"):
            forecast = available.get(model_name)
            model_meta = forecast_metadata[origin]["forecast_status"].get(model_name, {})
            if forecast is None:
                policy_rows[model_name] = {
                    "status": "NA",
                    "reason": model_meta.get("reason", "forecast unavailable"),
                }
                continue
            started = time.perf_counter()
            greedy = r8.greedy(
                forecast,
                protocol.k,
                protocol.cap,
                budget=budget,
                initial=initial,
            )
            greedy_seconds = time.perf_counter() - started
            started = time.perf_counter()
            nominal, solver = _solve(forecast, initial, budget, protocol)
            nominal_seconds = time.perf_counter() - started
            schedules = {f"greedy_{model_name}": greedy}
            if nominal is not None:
                schedules[f"nominal_{model_name}"] = nominal
            file_path = schedule_dir / model_name / f"{origin.date().isoformat()}.npz"
            file_hash = _write_schedule(file_path, schedules)
            policy_rows[model_name] = {
                "status": "COMMITTED",
                "schedule_file": str(file_path.relative_to(output)),
                "schedule_sha256": file_hash,
                "forecast_sha256": forecast_metadata[origin]["forecast_file_sha256"],
                "forecast_status": model_meta,
                "greedy_runtime_seconds": greedy_seconds,
                "nominal_runtime_seconds": nominal_seconds,
                "nominal_solver": solver,
            }
        rows.append(
            {
                "origin": origin.date().isoformat(),
                "status": "COMMITTED",
                "f2_reference_sha256": forecast_metadata[origin]["forecast_file_sha256"],
                "initial_zone_ids": [protocol.zone_ids[index] for index in np.flatnonzero(initial)],
                "daily_budget_additions": int(budget),
                "models": policy_rows,
            }
        )
    manifest = {
        "format": "v4-robustness-schedule-commitment-v1",
        "state": "SCHEDULES_COMMITTED_NOT_SCORED",
        "experiment": "3B_forecast_error_and_regret",
        "period": period,
        "scope": "May-June development" if period == "dev" else "July-September post-hoc robustness; D2 labels were previously opened",
        "protocol_file": str(EXPERIMENT_PROTOCOL.relative_to(ROOT)),
        "protocol_sha256": _sha256(EXPERIMENT_PROTOCOL),
        "forecast_models": ["f1_r8_lag14", "f2_r8", "f4_r8"],
        "common_constraints": {
            "k": protocol.k,
            "cap": protocol.cap,
            "initialization": "Top-10 of F2-R8 forecast at hour 00, stable ascending LocationID ties",
            "daily_budget": "Greedy Cap-2 churn under F2-R8; identical across forecast models",
            "oracle": "one actual-label oracle per origin under the same initial set, cap, and budget",
        },
        "forecast_error_metrics": {
            "global": "WAPE over all common zone-hour cells",
            "boundary": "WAPE over F2-R8 forecast ranks 8-13 at each hour, a common mask for all models",
        },
        "input_files": _input_hashes(period),
        "code_hashes": _code_hashes(),
        "generation_runtime_seconds": time.perf_counter() - clock,
        "origins": rows,
    }
    manifest["manifest_sha256"] = _manifest_digest(manifest)
    _write_json(output / "schedule_commitment.json", manifest)
    return manifest


def _load_forecast(path: Path, name: str) -> np.ndarray:
    with np.load(path, allow_pickle=False) as archive:
        if name not in archive:
            raise KeyError(f"forecast {name} missing from {path}")
        return archive[name].astype(float)


def _verify_manifest(output: Path, filename: str = "schedule_commitment.json") -> dict:
    manifest = json.loads((output / filename).read_text())
    if manifest.get("state") != "SCHEDULES_COMMITTED_NOT_SCORED":
        raise ValueError("schedule commitment is not in the pre-score state")
    if manifest.get("manifest_sha256") != _manifest_digest(manifest):
        raise ValueError("schedule commitment checksum mismatch")
    for key, expected in manifest["input_files"].items():
        path = ROOT / key
        if not path.is_file() or _sha256(path) != expected:
            raise ValueError(f"input file changed after schedule commitment: {key}")
    if manifest.get("protocol_sha256") != _sha256(EXPERIMENT_PROTOCOL):
        raise ValueError("robustness protocol changed after schedule commitment")
    for key, expected in manifest.get("code_hashes", {}).items():
        path = ROOT / key
        if not path.is_file() or _sha256(path) != expected:
            raise ValueError(f"runner code changed after schedule commitment: {key}")
    return manifest


def _verify_forecast_commitment(cache_root: Path, period: str) -> dict:
    path = cache_root / "forecast_commitment.json"
    manifest = json.loads(path.read_text())
    if manifest.get("manifest_sha256") != _manifest_digest(manifest):
        raise ValueError(f"forecast commitment checksum mismatch: {path}")
    if manifest.get("period") != period:
        raise ValueError(f"forecast cache period mismatch: {path}")
    if manifest.get("input_files") != _input_hashes(period):
        raise ValueError(f"forecast inputs changed after commitment: {path}")
    for key, expected in manifest.get("code_hashes", {}).items():
        code_path = ROOT / key
        if not code_path.is_file() or _sha256(code_path) != expected:
            raise ValueError(f"forecast code changed after commitment: {key}")
    for row in manifest["origins"]:
        forecast_path = cache_root / row["forecast_file"]
        if not forecast_path.is_file() or _sha256(forecast_path) != row["forecast_file_sha256"]:
            raise ValueError(f"forecast cache changed after commitment: {forecast_path}")
    return manifest


def _actual_for_origin(period: str, provider, origin: pd.Timestamp) -> np.ndarray:
    actual = provider.actual(origin)
    if actual.shape != (24, len(stage_d.EXPECTED_ZONES)):
        raise ValueError(f"target shape mismatch for {origin.date()}")
    if not np.isfinite(actual).all() or (actual < 0).any():
        raise ValueError(f"invalid target values for {origin.date()}")
    if float(actual.sum()) <= 0:
        raise stage_d.InputExclusion(f"zero total target for {origin.date()}")
    return actual


def _policy_metrics(
    origin: pd.Timestamp,
    policy: str,
    schedule: np.ndarray,
    actual: np.ndarray,
    initial: np.ndarray,
    budget: int,
    protocol: stage_d.Protocol,
    runtime_seconds: float | None,
    oracle_coverage: float | None,
    oracle_status: str,
    core_mask: np.ndarray,
) -> dict:
    feasibility = stage_d.validate_schedule(schedule, initial, budget, protocol)
    total = int(np.rint(actual.sum()))
    covered = int(np.rint((actual * schedule).sum()))
    core_total = float(actual[:, core_mask].sum())
    marginal_mask = ~core_mask
    marginal_total = float(actual[:, marginal_mask].sum())
    core_covered = float((actual[:, core_mask] * schedule[:, core_mask]).sum())
    marginal_covered = float((actual[:, marginal_mask] * schedule[:, marginal_mask]).sum())
    negative_gains = []
    for hour in range(1, 24):
        old_count = float(actual[hour][schedule[hour - 1]].sum())
        new_count = float(actual[hour][schedule[hour]].sum())
        negative_gains.append(new_count - old_count)
    negative = [gain for gain in negative_gains if gain < 0]
    regret = None if oracle_coverage is None else 100 * (oracle_coverage - covered / total)
    return {
        "origin": origin.date().isoformat(),
        "policy": policy,
        "status": "OK",
        "covered_pickups": covered,
        "total_pickups": total,
        "realized_coverage": covered / total,
        "core_zone_count": int(core_mask.sum()),
        "core_coverage": None if core_total <= 0 else core_covered / core_total,
        "marginal_coverage": None if marginal_total <= 0 else marginal_covered / marginal_total,
        "core_covered_pickups": core_covered,
        "marginal_covered_pickups": marginal_covered,
        "churn": feasibility["additions"],
        "hourly_additions": feasibility["hourly_additions"],
        "negative_gain_hours": len(negative),
        "negative_gain_fraction": len(negative) / 23,
        "negative_gain_magnitude": float(-sum(negative)),
        "oracle_status": oracle_status,
        "constrained_regret_pp": regret,
        "runtime_seconds": runtime_seconds,
    }


def _na_policy_metric(origin: pd.Timestamp, policy: str, reason: str) -> dict:
    return {
        "origin": origin.date().isoformat(),
        "policy": policy,
        "status": "NA",
        "reason": reason,
        "covered_pickups": None,
        "total_pickups": None,
        "realized_coverage": None,
        "core_zone_count": None,
        "core_coverage": None,
        "marginal_coverage": None,
        "core_covered_pickups": None,
        "marginal_covered_pickups": None,
        "churn": None,
        "hourly_additions": None,
        "negative_gain_hours": None,
        "negative_gain_fraction": None,
        "negative_gain_magnitude": None,
        "oracle_status": None,
        "constrained_regret_pp": None,
        "runtime_seconds": None,
    }


def _summary(frame: pd.DataFrame) -> dict:
    result = {"policies": []}
    scored = frame[frame["status"] == "OK"]
    for policy, group in scored.groupby("policy", sort=True):
        regret = group["constrained_regret_pp"].dropna()
        runtime = group["runtime_seconds"].dropna()
        result["policies"].append(
            {
                "policy": policy,
                "origins": int(group["origin"].nunique()),
                "pooled_coverage": float(group["covered_pickups"].sum() / group["total_pickups"].sum()),
                "coverage_mean": float(group["realized_coverage"].mean()),
                "coverage_median": float(group["realized_coverage"].median()),
                "coverage_min": float(group["realized_coverage"].min()),
                "coverage_max": float(group["realized_coverage"].max()),
                "core_coverage_mean": (
                    None if group["core_coverage"].dropna().empty
                    else float(group["core_coverage"].mean())
                ),
                "marginal_coverage_mean": (
                    None if group["marginal_coverage"].dropna().empty
                    else float(group["marginal_coverage"].mean())
                ),
                "churn_mean": float(group["churn"].mean()),
                "churn_median": float(group["churn"].median()),
                "regret_mean_pp": None if regret.empty else float(regret.mean()),
                "regret_median_pp": None if regret.empty else float(regret.median()),
                "regret_min_pp": None if regret.empty else float(regret.min()),
                "regret_max_pp": None if regret.empty else float(regret.max()),
                "negative_gain_fraction_mean": float(group["negative_gain_fraction"].mean()),
                "negative_gain_magnitude_mean": float(group["negative_gain_magnitude"].mean()),
                "runtime_median_seconds": None if runtime.empty else float(runtime.median()),
            }
        )
    paired = []
    successful = frame[frame["status"] == "OK"]
    for policy in sorted(successful["policy"].unique()):
        if policy == "nominal_milp":
            baseline = next(
                (name for name in successful["policy"].unique() if name.startswith("greedy_cap")),
                None,
            )
        elif policy.startswith("nominal_"):
            baseline = f"greedy_{policy.removeprefix('nominal_')}"
        else:
            continue
        if baseline is None or baseline not in set(successful["policy"]):
            continue
        left = successful[successful["policy"] == policy].set_index("origin")
        right = successful[successful["policy"] == baseline].set_index("origin")
        common = left.index.intersection(right.index)
        if common.empty:
            continue
        delta_coverage = 100 * (
            left.loc[common, "realized_coverage"] - right.loc[common, "realized_coverage"]
        )
        delta_pickups = left.loc[common, "covered_pickups"] - right.loc[common, "covered_pickups"]
        paired.append(
            {
                "comparison": f"{policy} - {baseline}",
                "matched_origins": len(common),
                "coverage_delta_pp_mean": float(delta_coverage.mean()),
                "coverage_delta_pp_median": float(delta_coverage.median()),
                "coverage_delta_pp_min": float(delta_coverage.min()),
                "coverage_delta_pp_max": float(delta_coverage.max()),
                "covered_pickups_delta_mean": float(delta_pickups.mean()),
                "covered_pickups_delta_median": float(delta_pickups.median()),
                "covered_pickups_delta_min": float(delta_pickups.min()),
                "covered_pickups_delta_max": float(delta_pickups.max()),
            }
        )
    result["paired_comparisons"] = paired
    return result


def _core_mask(f2: np.ndarray) -> np.ndarray:
    reference = r8.greedy(f2, k=10, cap=2)
    return reference.mean(axis=0) >= CORE_THRESHOLD


def _score_3a(output: Path, period: str, provider=None) -> dict:
    manifest = _verify_manifest(output)
    forecast_root = output
    while forecast_root != ROOT and not (forecast_root / "forecast_cache" / period).exists():
        forecast_root = forecast_root.parent
    if not (forecast_root / "forecast_cache" / period).exists():
        raise FileNotFoundError(f"no forecast cache found for {period} under {output}")
    forecast_commitment = _verify_forecast_commitment(
        forecast_root / "forecast_cache" / period, period
    )
    protocol = stage_d.Protocol(**{
        **manifest["schedule_protocol"],
        "zone_ids": tuple(manifest["schedule_protocol"]["zone_ids"]),
        "hours": tuple(manifest["schedule_protocol"]["hours"]),
    })
    if provider is None:
        provider = _development_provider(protocol) if period == "dev" else _d2_provider(protocol)
    metrics = []
    exclusions = []
    for row in manifest["origins"]:
        origin = pd.Timestamp(row["origin"])
        if row.get("status") != "COMMITTED":
            exclusions.append({"origin": row["origin"], "reason": row.get("reason", "forecast NA")})
            continue
        try:
            actual = _actual_for_origin(period, provider, origin)
        except stage_d.InputExclusion as exc:
            exclusions.append({"origin": row["origin"], "reason": str(exc)})
            continue
        schedule_path = output / row["schedule_file"]
        if _sha256(schedule_path) != row["schedule_sha256"]:
            raise ValueError(f"schedule changed after commitment for {origin.date()}")
        with np.load(schedule_path, allow_pickle=False) as archive:
            schedules = {name: archive[name].astype(bool) for name in archive.files}
        forecast_path = (
            forecast_root / "forecast_cache" / period / "forecasts"
            / f"{origin.date().isoformat()}.npz"
        )
        if _sha256(forecast_path) != row["forecast_sha256"]:
            raise ValueError(f"forecast changed after commitment for {origin.date()}")
        f2 = _load_forecast(forecast_path, "f2_r8")
        core_mask = _core_mask(f2)
        initial = np.zeros(len(protocol.zone_ids), dtype=bool)
        initial[[protocol.zone_ids.index(int(z)) for z in row["initial_zone_ids"]]] = True
        budget = int(row["daily_budget_additions"])
        policy_times = {
            name: details.get("runtime_seconds")
            for name, details in row["policies"].items()
        }
        for policy, schedule in schedules.items():
            metrics.append(
                _policy_metrics(
                    origin,
                    policy,
                    schedule,
                    actual,
                    initial,
                    budget,
                    protocol,
                    policy_times.get(policy),
                    None,
                    "NOT_REQUIRED_FOR_3A",
                    core_mask,
                )
            )
        for policy, details in row["policies"].items():
            if details.get("status") == "NA":
                metrics.append(
                    _na_policy_metric(origin, policy, details.get("message", details.get("reason", "policy unavailable")))
                )
    frame = pd.DataFrame(metrics)
    frame.to_csv(output / "metrics.csv", index=False, float_format="%.12g")
    _write_json(
        output / "solver_diagnostics.json",
        {
            "rows": [
                {"origin": row["origin"], "nominal_milp": row["policies"].get("nominal_milp")}
                for row in manifest["origins"]
                if row.get("status") == "COMMITTED"
            ],
            "exclusions": exclusions,
        },
    )
    summary = {
        "period": period,
        "scope": manifest["scope"],
        "experiment": manifest["experiment"],
        "schedule_commitment_sha256": manifest["manifest_sha256"],
        "forecast_commitment_sha256": forecast_commitment["manifest_sha256"],
        "scored_origins": int(frame["origin"].nunique()) if not frame.empty else 0,
        "target_exclusions": exclusions,
        **(_summary(frame) if not frame.empty else {"policies": []}),
    }
    _write_json(output / "summary.json", summary)
    return summary


def _score_3b(output: Path, period: str, provider=None) -> dict:
    manifest = _verify_manifest(output)
    forecast_root = output
    while forecast_root != ROOT and not (forecast_root / "forecast_cache" / period).exists():
        forecast_root = forecast_root.parent
    if not (forecast_root / "forecast_cache" / period).exists():
        raise FileNotFoundError(f"no forecast cache found for {period} under {output}")
    forecast_commitment = _verify_forecast_commitment(
        forecast_root / "forecast_cache" / period, period
    )
    protocol = stage_d.Protocol(
        k=10,
        cap=2,
        zone_ids=stage_d.EXPECTED_ZONES,
        hours=tuple(range(24)),
    )
    if provider is None:
        provider = _development_provider(protocol) if period == "dev" else _d2_provider(protocol)
    metrics = []
    forecast_scores = []
    solver_rows = []
    exclusions = []
    for row in manifest["origins"]:
        if row.get("status") != "COMMITTED":
            exclusions.append({"origin": row["origin"], "reason": row.get("reason", "F2 unavailable")})
            continue
        origin = pd.Timestamp(row["origin"])
        try:
            actual = _actual_for_origin(period, provider, origin)
        except stage_d.InputExclusion as exc:
            exclusions.append({"origin": row["origin"], "reason": str(exc)})
            continue
        forecast_path = (
            forecast_root / "forecast_cache" / period / "forecasts"
            / f"{origin.date().isoformat()}.npz"
        )
        with np.load(forecast_path, allow_pickle=False) as archive:
            forecasts = {name: archive[name].astype(float) for name in archive.files}
        f2 = forecasts["f2_r8"]
        core_mask = _core_mask(f2)
        initial = np.zeros(len(protocol.zone_ids), dtype=bool)
        initial[np.argsort(-f2[0], kind="stable")[:protocol.k]] = True
        budget = int(row["daily_budget_additions"])
        oracle, oracle_diag = _solve(actual, initial, budget, protocol)
        oracle_status = "CERTIFIED" if oracle is not None else "NA"
        oracle_coverage = (
            float((actual * oracle).sum() / actual.sum()) if oracle is not None else None
        )
        solver_rows.append({"origin": row["origin"], "oracle": oracle_diag, "oracle_status": oracle_status})
        if oracle is not None:
            _write_schedule(
                output / "oracle_schedules" / f"{origin.date().isoformat()}.npz",
                {"constrained_oracle": oracle},
            )
        boundary_mask = np.zeros_like(f2, dtype=bool)
        boundary_indices = np.argsort(-f2, axis=1, kind="stable")[:, 7:13]
        boundary_mask[np.arange(24)[:, None], boundary_indices] = True
        forecast_rows = row["models"]
        for model_name in ("f1_r8_lag14", "f2_r8", "f4_r8"):
            forecast = forecasts.get(model_name)
            model_record = forecast_rows.get(model_name, {})
            if forecast is None or model_record.get("status") != "COMMITTED":
                continue
            absolute_error = np.abs(actual - forecast)
            forecast_scores.append(
                {
                    "origin": row["origin"],
                    "forecast": model_name,
                    "wape_global": float(absolute_error.sum() / actual.sum()),
                    "wape_boundary_rank_8_13": (
                        float(absolute_error[boundary_mask].sum() / actual[boundary_mask].sum())
                        if actual[boundary_mask].sum() > 0 else None
                    ),
                    "mae_global": float(absolute_error.mean()),
                    "boundary_cells": int(boundary_mask.sum()),
                    "boundary_actual_pickups": float(actual[boundary_mask].sum()),
                    "wape_core": (
                        float(absolute_error[:, core_mask].sum() / actual[:, core_mask].sum())
                        if actual[:, core_mask].sum() > 0 else None
                    ),
                    "wape_marginal": (
                        float(absolute_error[:, ~core_mask].sum() / actual[:, ~core_mask].sum())
                        if actual[:, ~core_mask].sum() > 0 else None
                    ),
                    "core_zone_count": int(core_mask.sum()),
                }
            )
            schedule_path = output / model_record["schedule_file"]
            if _sha256(schedule_path) != model_record["schedule_sha256"]:
                raise ValueError(f"schedule changed after commitment for {origin.date()} / {model_name}")
            with np.load(schedule_path, allow_pickle=False) as archive:
                schedules = {name: archive[name].astype(bool) for name in archive.files}
            for policy, schedule in schedules.items():
                runtime_key = (
                    "greedy_runtime_seconds" if policy.startswith("greedy_")
                    else "nominal_runtime_seconds"
                )
                metrics.append(
                    _policy_metrics(
                        origin,
                        policy,
                        schedule,
                        actual,
                        initial,
                        budget,
                        protocol,
                        model_record.get(runtime_key),
                        oracle_coverage,
                        oracle_status,
                        core_mask,
                    )
                )
            for model_policy in (
                f"greedy_{model_name}",
                f"nominal_{model_name}",
            ):
                if model_policy not in schedules:
                    solver_reason = model_record.get("nominal_solver", {}).get(
                        "message", "solver did not produce a certified schedule"
                    )
                    metrics.append(_na_policy_metric(origin, model_policy, solver_reason))
    frame = pd.DataFrame(metrics)
    forecast_frame = pd.DataFrame(forecast_scores)
    frame.to_csv(output / "metrics.csv", index=False, float_format="%.12g")
    forecast_frame.to_csv(output / "forecast_error.csv", index=False, float_format="%.12g")
    _write_json(
        output / "solver_diagnostics.json",
        {
            "rows": [
                {
                    "origin": score_row["origin"],
                    "oracle": score_row["oracle"],
                    "oracle_status": score_row["oracle_status"],
                    "nominal_by_forecast": {
                        name: model.get("nominal_solver")
                        for name, model in next(
                            row["models"] for row in manifest["origins"]
                            if row["origin"] == score_row["origin"]
                        ).items()
                    },
                }
                for score_row in solver_rows
            ],
            "exclusions": exclusions,
        },
    )
    summary = {
        "period": period,
        "scope": manifest["scope"],
        "experiment": manifest["experiment"],
        "schedule_commitment_sha256": manifest["manifest_sha256"],
        "forecast_commitment_sha256": forecast_commitment["manifest_sha256"],
        "scored_origins": int(frame["origin"].nunique()) if not frame.empty else 0,
        "target_exclusions": exclusions,
        "solver_certified_origins": sum(row["oracle_status"] == "CERTIFIED" for row in solver_rows),
        "policy_metrics": _summary(frame)["policies"] if not frame.empty else [],
        "paired_comparisons": _summary(frame)["paired_comparisons"] if not frame.empty else [],
        "forecast_error_summary": [],
    }
    if not forecast_frame.empty:
        for forecast, group in forecast_frame.groupby("forecast", sort=True):
            boundary_wape = group["wape_boundary_rank_8_13"].dropna()
            core_wape = group["wape_core"].dropna()
            marginal_wape = group["wape_marginal"].dropna()
            summary["forecast_error_summary"].append(
                {
                    "forecast": forecast,
                    "origins": int(group["origin"].nunique()),
                    "wape_global_mean": float(group["wape_global"].mean()),
                    "wape_global_median": float(group["wape_global"].median()),
                    "wape_boundary_mean": None if boundary_wape.empty else float(boundary_wape.mean()),
                    "wape_boundary_median": None if boundary_wape.empty else float(boundary_wape.median()),
                    "wape_boundary_min": None if boundary_wape.empty else float(boundary_wape.min()),
                    "wape_boundary_max": None if boundary_wape.empty else float(boundary_wape.max()),
                    "wape_core_mean": None if core_wape.empty else float(core_wape.mean()),
                    "wape_marginal_mean": None if marginal_wape.empty else float(marginal_wape.mean()),
                    "wape_global_min": float(group["wape_global"].min()),
                    "wape_global_max": float(group["wape_global"].max()),
                    "mae_global_mean": float(group["mae_global"].mean()),
                }
            )
    _write_json(output / "summary.json", summary)
    return summary


def generate(period: str, kind: str, output: Path) -> dict:
    output = Path(output)
    _new_output(output)
    origins = _origins(period, pilot=kind == "pilot")
    if kind == "pilot":
        forecast_dir = output / "forecast_cache" / period
        forecasts, metadata = prepare_forecasts(period, forecast_dir, origins, include_f4=True)
        history_provider = _development_provider(stage_d.DEFAULT_PROTOCOL) if period == "dev" else _d2_provider(stage_d.DEFAULT_PROTOCOL)
        history_cache: dict[pd.Timestamp, np.ndarray] = {}
        cell = output / "3a" / "k10_cap2"
        _generate_3a_cell(
            cell, period, origins, forecasts, metadata, 10, 2,
            history_provider, history_cache,
        )
        _generate_3b(output / "3b", period, origins, forecasts, metadata)
        return {
            "kind": "pilot",
            "period": period,
            "origins": len(origins),
            "forecast_commitment": str((forecast_dir / "forecast_commitment.json").relative_to(output)),
            "3a_commitment": "3a/k10_cap2/schedule_commitment.json",
            "3b_commitment": "3b/schedule_commitment.json",
        }
    if kind == "3a":
        results = []
        for period_name in ("dev", "d2"):
            period_origins = _origins(period_name)
            forecast_dir = output / "forecast_cache" / period_name
            forecasts, metadata = prepare_forecasts(
                period_name, forecast_dir, period_origins, include_f4=False
            )
            history_provider = (
                _development_provider(stage_d.DEFAULT_PROTOCOL)
                if period_name == "dev"
                else _d2_provider(stage_d.DEFAULT_PROTOCOL)
            )
            history_cache: dict[pd.Timestamp, np.ndarray] = {}
            for k in GRID_K:
                for cap in GRID_CAP:
                    target = output / "3a" / period_name / f"k{k:02d}_cap{cap}"
                    results.append(
                        _generate_3a_cell(
                            target, period_name, period_origins, forecasts, metadata, k, cap,
                            history_provider, history_cache,
                        )
                    )
        return {"kind": "3a", "runs": len(results), "output": str(output)}
    if kind == "3b":
        results = []
        for period_name in ("dev", "d2"):
            period_origins = _origins(period_name)
            forecast_dir = output / "forecast_cache" / period_name
            forecasts, metadata = prepare_forecasts(
                period_name, forecast_dir, period_origins, include_f4=True
            )
            results.append(
                _generate_3b(
                    output / "3b" / period_name,
                    period_name,
                    period_origins,
                    forecasts,
                    metadata,
                )
            )
        return {"kind": "3b", "runs": len(results), "output": str(output)}
    raise ValueError(f"unknown experiment kind: {kind}")


def score(period: str, kind: str, output: Path) -> dict:
    output = Path(output)
    protocol = stage_d.DEFAULT_PROTOCOL
    provider = _development_provider(protocol) if period == "dev" else _d2_provider(protocol)
    if kind == "pilot":
        return {
            "3a": _score_3a(output / "3a" / "k10_cap2", period, provider),
            "3b": _score_3b(output / "3b", period, provider),
        }
    if kind == "3a":
        results = []
        for k in GRID_K:
            for cap in GRID_CAP:
                results.append(
                    _score_3a(
                        output / "3a" / period / f"k{k:02d}_cap{cap}",
                        period,
                        provider,
                    )
                )
        return {"kind": "3a", "period": period, "summaries": results}
    if kind == "3b":
        return _score_3b(output / "3b" / period, period, provider)
    raise ValueError(f"unknown experiment kind: {kind}")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    generate_parser = sub.add_parser("generate")
    generate_parser.add_argument("--kind", choices=("pilot", "3a", "3b"), required=True)
    generate_parser.add_argument("--period", choices=("dev", "d2"), default="d2")
    generate_parser.add_argument("--output", type=Path, required=True)
    score_parser = sub.add_parser("score")
    score_parser.add_argument("--kind", choices=("pilot", "3a", "3b"), required=True)
    score_parser.add_argument("--period", choices=("dev", "d2"), default="d2")
    score_parser.add_argument("--output", type=Path, required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    result = (
        generate(args.period, args.kind, args.output)
        if args.action == "generate"
        else score(args.period, args.kind, args.output)
    )
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
