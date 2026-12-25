"""Schedule-first chronological policy runner for development and locked D2.

Real July--September inputs require an approved execution amendment. Generation
never receives same-origin labels; scoring is a separate committed-bundle step.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import time
import sys
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

HERE = Path(__file__).resolve().parent
PAPER_SCRIPTS = HERE.parent
sys.path.insert(0, str(PAPER_SCRIPTS))

import r8_development as r8
from decision_certified import optimize
from uas_q import uas_greedy

DEV_START = pd.Timestamp("2026-01-01")
DEV_END = pd.Timestamp("2026-06-30")
HOLDOUT_START = pd.Timestamp("2026-07-01")
HOLDOUT_END = pd.Timestamp("2026-09-30")
EXPECTED_ZONES = tuple(range(1, 264))
FORECAST_FILE = "forecasts_no_labels.parquet"
SCORED_FILE = "scored_residuals.parquet"
AMENDMENT_FILE = HERE.parents[3] / "chapters/05_conclusion_future_work/alternative_paper/v3/STAGE_D_EXECUTION_AMENDMENT_001.json"
FREEZE_FILE = HERE.parents[3] / "chapters/05_conclusion_future_work/alternative_paper/v3/STAGE_D_FREEZE_MANIFEST.json"
PROTOCOL_FILE = HERE.parents[3] / "chapters/05_conclusion_future_work/alternative_paper/v3/STAGE_D_PROTOCOL.md"


class InputExclusion(ValueError):
    """A frozen missing/incomplete-data rule excludes an origin before/after scoring."""


@dataclass(frozen=True)
class Protocol:
    k: int = 10
    cap: int = 2
    residual_window: int = 28
    availability_lag_days: int = 8
    alpha: float = 0.20
    fixed_gain: float = 10.0
    solver_time_limit_seconds: float = 30.0
    mip_gap_tolerance: float = 1e-8
    objective_tolerance: float = 1e-8
    zone_ids: tuple[int, ...] = EXPECTED_ZONES
    hours: tuple[int, ...] = tuple(range(24))


DEFAULT_PROTOCOL = Protocol()


def _canonical_json(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _atomic_write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp_name, path)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)


def _normalize_origin(
    value: object, start: pd.Timestamp = DEV_START, end: pd.Timestamp = DEV_END
) -> pd.Timestamp:
    stamp = pd.Timestamp(value)
    if stamp.tz is not None:
        raise ValueError("timezone-aware origins are not supported by the frozen local-time protocol")
    stamp = stamp.normalize()
    if stamp < start or stamp > end:
        raise ValueError(f"origin {stamp.date()} is outside the permitted window {start.date()}..{end.date()}")
    return stamp


class PointInTimeHistoricalProvider:
    """Reads only R8 development forecasts/history available at each origin.

    Forecasts come from the no-label artifact. Historical residual labels are
    filtered in Parquet before materialization and must satisfy d+8 <= origin.
    Same-origin actuals are exposed only by the evaluator's explicit method.
    """

    def __init__(
        self,
        artifact_dir: Path,
        protocol: Protocol = DEFAULT_PROTOCOL,
        *,
        synthetic_fixture: bool = False,
        locked_holdout: bool = False,
        window_start: pd.Timestamp = DEV_START,
        window_end: pd.Timestamp = DEV_END,
    ):
        self.artifact_dir = Path(artifact_dir).resolve()
        self.protocol = protocol
        self.panel_path = self.artifact_dir / "panel.parquet"
        self.synthetic_fixture = bool(synthetic_fixture)
        self.locked_holdout = bool(locked_holdout)
        self.window_start = pd.Timestamp(window_start).normalize()
        self.window_end = pd.Timestamp(window_end).normalize()
        if self.window_start > self.window_end or self.window_start < DEV_START or self.window_end > HOLDOUT_END:
            raise ValueError("provider window must be an ordered Jan--September 2026 date range")
        if self.locked_holdout and (self.window_start != HOLDOUT_START or self.window_end != HOLDOUT_END):
            raise ValueError("locked D2 window must be exactly 2026-07-01 through 2026-09-30")
        if self.locked_holdout:
            amendment = json.loads(AMENDMENT_FILE.read_text())
            if amendment.get("amendment_id") != "D-EXEC-001" or amendment.get("status") != "APPROVED":
                raise ValueError("real holdout access requires approved D-EXEC-001")
            root = HERE.parents[3]
            for rel, expected_hash in amendment.get("new_runner_code_hashes", {}).items():
                code_path = root / rel
                if not code_path.is_file() or sha256_file(code_path) != expected_hash:
                    raise ValueError(f"approved code hash mismatch: {rel}")
        if not self.artifact_dir.is_dir():
            raise FileNotFoundError(self.artifact_dir)
        self.forecast_path = self.artifact_dir / FORECAST_FILE
        self.scored_path = self.artifact_dir / SCORED_FILE
        if self.forecast_path.is_file() and self.scored_path.is_file():
            self.storage_mode = "precomputed_r8_development"
        elif self.locked_holdout and self.panel_path.is_file():
            self.storage_mode = "locked_panel"
        elif self.synthetic_fixture and self.panel_path.is_file():
            self.storage_mode = "panel_fixture"
        else:
            raise FileNotFoundError(
                "provider needs audited forecast+scored development artifacts, or a synthetic panel.parquet fixture"
            )
        manifest_path = self.artifact_dir / "manifest.json"
        if not manifest_path.is_file():
            raise ValueError("refusing unmanifested inputs; a development-scope manifest is required")
        source_manifest = json.loads(manifest_path.read_text())
        scope = str(source_manifest.get("scope", "")).casefold()
        explicitly_non_holdout = any(token in scope for token in ("not holdout", "no holdout", "non-holdout"))
        if self.locked_holdout:
            if "locked holdout" not in scope or source_manifest.get("evaluation_period") != "2026-07-01/2026-09-30":
                raise ValueError("holdout panel manifest does not identify the frozen D2 period")
            if source_manifest.get("execution_amendment_id") != "D-EXEC-001" or source_manifest.get("amendment_status") != "APPROVED":
                raise ValueError("holdout panel is not bound to the approved execution amendment")
            if source_manifest.get("d1_freeze_manifest_sha256") != sha256_file(FREEZE_FILE):
                raise ValueError("holdout panel was not built from the frozen D1 manifest")
            if source_manifest.get("d1_protocol_sha256") != sha256_file(PROTOCOL_FILE):
                raise ValueError("holdout panel protocol fingerprint differs from D1")
            if source_manifest.get("amendment_sha256") != sha256_file(AMENDMENT_FILE):
                raise ValueError("holdout panel was built under a different amendment version")
            frozen = json.loads(FREEZE_FILE.read_text())
            root = HERE.parents[3]
            for source in source_manifest.get("raw_sources", []):
                rel = source.get("path")
                expected = frozen.get("input_source_hashes", {}).get(rel)
                if not expected or source.get("sha256") != expected:
                    raise ValueError(f"holdout source identity is not in frozen D1 manifest: {rel}")
                source_path = root / rel
                if not source_path.is_file() or sha256_file(source_path) != expected:
                    raise ValueError(f"current holdout source checksum differs from D1: {rel}")
            if {x.get("path") for x in source_manifest.get("raw_sources", [])} != set(frozen.get("input_source_hashes", {})):
                raise ValueError("holdout panel manifest does not include all frozen raw source months")
            panel_hash = source_manifest.get("panel_sha256")
            if not panel_hash or sha256_file(self.panel_path) != panel_hash:
                raise ValueError("holdout panel checksum does not match its source manifest")
        elif self.synthetic_fixture:
            if "synthetic" not in scope or "fixture" not in scope:
                raise ValueError("synthetic date windows require an explicitly synthetic fixture manifest")
        elif "development" not in scope or ("holdout" in scope and not explicitly_non_holdout):
            raise ValueError("real inputs are locked to explicitly non-holdout development artifacts")
        self._assert_input_date_bounds()

    def normalize_origin(self, value: object) -> pd.Timestamp:
        return _normalize_origin(value, self.window_start, self.window_end)

    def _assert_input_date_bounds(self) -> None:
        """Reject any input row group outside the explicitly permitted window."""
        input_path = self.scored_path if self.storage_mode == "precomputed_r8_development" else self.panel_path
        parquet = pq.ParquetFile(input_path)
        date_column = "origin" if self.storage_mode == "precomputed_r8_development" else "local_timestamp"
        origin_column = None
        for index in range(parquet.metadata.num_columns):
            column = parquet.metadata.row_group(0).column(index)
            if column.path_in_schema == date_column:
                origin_column = index
                break
        if origin_column is None:
            raise ValueError(f"input parquet has no {date_column} column")
        for group_index in range(parquet.num_row_groups):
            stats = parquet.metadata.row_group(group_index).column(origin_column).statistics
            if stats is None or not stats.has_min_max:
                raise ValueError("cannot prove row-group date bounds from scored residual metadata")
            maximum = pd.Timestamp(stats.max)
            minimum = pd.Timestamp(stats.min)
            data_end = (HOLDOUT_END + pd.Timedelta(days=1) - pd.Timedelta(microseconds=1)
                        if self.locked_holdout else
                        self.window_end + pd.Timedelta(days=1) - pd.Timedelta(microseconds=1)
                        if self.synthetic_fixture and date_column == "local_timestamp" else
                        self.window_end if self.synthetic_fixture else DEV_END)
            if minimum < DEV_START or maximum > data_end:
                raise ValueError(
                    "input row group is outside the permitted date window; refusing to read it"
                )

    def _input_hashes(self) -> dict[str, str]:
        if self.storage_mode == "precomputed_r8_development":
            scored_stat = self.scored_path.stat()
            return {
                FORECAST_FILE: sha256_file(self.forecast_path),
                "scored_residuals.parquet:metadata_identity": sha256_bytes(
                    _canonical_json({"path": str(self.scored_path), "size": scored_stat.st_size,
                                     "mtime_ns": scored_stat.st_mtime_ns})
                ),
            }
        if self.storage_mode == "locked_panel":
            return {
                "panel.parquet:sha256": sha256_file(self.panel_path),
                "manifest.json:sha256": sha256_file(self.artifact_dir / "manifest.json"),
            }
        panel_stat = self.panel_path.stat()
        return {
            "panel.parquet:metadata_identity": sha256_bytes(
                _canonical_json({"path": str(self.panel_path), "size": panel_stat.st_size,
                                 "mtime_ns": panel_stat.st_mtime_ns})
            )
        }

    def _panel_days(self, start: pd.Timestamp, end_exclusive: pd.Timestamp) -> dict[pd.Timestamp, np.ndarray]:
        """Read panel rows in [start, end) only; caller chooses PIT cutoff."""
        table = pq.read_table(
            self.panel_path,
            columns=["local_timestamp", "zone_id", "snapshot_count"],
            filters=[("local_timestamp", ">=", start.to_pydatetime()),
                     ("local_timestamp", "<", end_exclusive.to_pydatetime())],
        )
        rows = table.to_pandas()
        if rows.empty:
            return {}
        rows["local_timestamp"] = pd.to_datetime(rows["local_timestamp"])
        rows["day"] = rows["local_timestamp"].dt.normalize()
        rows["hour"] = rows["local_timestamp"].dt.hour
        result = {}
        for day, group in rows.groupby("day", sort=True):
            matrix = _complete_matrix(
                group.rename(columns={"day": "_date"}), "snapshot_count", self.protocol
            )
            if matrix is not None and np.isfinite(matrix).all() and (matrix >= 0).all():
                result[pd.Timestamp(day)] = matrix
        return result

    def _read(self, path: Path, columns: list[str], filters: list[tuple]):
        table = pq.read_table(path, columns=columns, filters=filters)
        return table.to_pandas()

    def forecast(self, origin: object) -> tuple[np.ndarray, dict]:
        day = self.normalize_origin(origin)
        if self.storage_mode in ("panel_fixture", "locked_panel"):
            first_source = day - pd.Timedelta(days=35)
            available = self._panel_days(first_source, day)
            source_days = [day - pd.Timedelta(days=lag) for lag in (14, 21, 28, 35)]
            absent = [d.date().isoformat() for d in source_days if d not in available]
            if absent:
                raise InputExclusion(f"F2-R8 forecast is NA; incomplete lag dates: {absent}")
            values = np.mean(np.stack([available[d] for d in source_days]), axis=0)
            metadata = {
                "origin": day.date().isoformat(),
                "source_dates": [d.date().isoformat() for d in source_days],
                "feature_max_timestamp": (max(source_days) + pd.Timedelta(hours=23)).isoformat(),
                "forecast_source": "panel-only F2-R8 mean at D-14,D-21,D-28,D-35",
            }
            return values, metadata
        rows = self._read(
            self.forecast_path,
            ["origin", "hour", "zone_id", "F2_R8", "feature_source_dates", "feature_max_timestamp"],
            [("origin", "=", day.to_pydatetime())],
        )
        if rows.empty:
            raise ValueError(f"no forecast rows for {day.date()}")
        rows["origin"] = pd.to_datetime(rows["origin"])
        rows["feature_max_timestamp"] = pd.to_datetime(rows["feature_max_timestamp"])
        expected_keys = pd.MultiIndex.from_product([range(24), self.protocol.zone_ids], names=["hour", "zone_id"])
        if rows.duplicated(["hour", "zone_id"]).any():
            raise ValueError("duplicate forecast hour-zone keys")
        keyed = rows.set_index(["hour", "zone_id"]).reindex(expected_keys)
        values = pd.to_numeric(keyed["F2_R8"], errors="raise").to_numpy(dtype=float).reshape(24, -1)
        if not np.isfinite(values).all() or (values < 0).any():
            raise ValueError("forecast must be finite and nonnegative")
        if keyed["F2_R8"].isna().any():
            raise ValueError("forecast does not cover the frozen hour-zone universe")
        if (rows["feature_max_timestamp"] >= day).any():
            raise ValueError("forecast feature timestamp is not strictly before origin")
        source_sets = rows["feature_source_dates"].dropna().unique().tolist()
        if len(source_sets) != 1:
            raise ValueError("forecast rows do not share one common feature source set")
        source_dates = [pd.Timestamp(x).normalize() for x in json.loads(source_sets[0])]
        expected_dates = [day - pd.Timedelta(days=lag) for lag in (14, 21, 28, 35)]
        if sorted(source_dates) != sorted(expected_dates) or any(d >= day for d in source_dates):
            raise ValueError("F2-R8 feature source dates disagree with the frozen 14/21/28/35-day lags")
        metadata = {
            "origin": day.date().isoformat(),
            "source_dates": [d.date().isoformat() for d in sorted(source_dates)],
            "feature_max_timestamp": rows["feature_max_timestamp"].max().isoformat(),
        }
        return values, metadata

    def history(self, origin: object) -> tuple[np.ndarray, tuple[pd.Timestamp, ...]]:
        day = self.normalize_origin(origin)
        cutoff = day - pd.Timedelta(days=self.protocol.availability_lag_days)
        if self.storage_mode in ("panel_fixture", "locked_panel"):
            available = self._panel_days(DEV_START, cutoff + pd.Timedelta(days=1))
            residuals = {}
            for history_day, actual in sorted(available.items()):
                if history_day + pd.Timedelta(days=self.protocol.availability_lag_days) > day:
                    continue
                lag_days = [history_day - pd.Timedelta(days=lag) for lag in (14, 21, 28, 35)]
                if any(lag_day not in available for lag_day in lag_days):
                    continue
                historical_forecast = np.mean(np.stack([available[d] for d in lag_days]), axis=0)
                residuals[history_day] = actual - historical_forecast
            eligible_days = sorted(residuals)[-self.protocol.residual_window:]
            if len(eligible_days) != self.protocol.residual_window:
                raise InputExclusion(
                    f"need {self.protocol.residual_window} complete PIT residual days; found {len(eligible_days)}"
                )
            return np.stack([residuals[d] for d in eligible_days]), tuple(eligible_days)
        rows = self._read(
            self.scored_path,
            ["origin", "hour", "zone_id", "residual"],
            [("origin", "<=", cutoff.to_pydatetime())],
        )
        rows["origin"] = pd.to_datetime(rows["origin"]).dt.normalize()
        eligible: list[tuple[pd.Timestamp, np.ndarray]] = []
        for history_day, group in rows.groupby("origin", sort=True):
            if history_day + pd.Timedelta(days=self.protocol.availability_lag_days) > day:
                raise AssertionError("provider loaded a residual before its declared availability date")
            matrix = _complete_matrix(group, "residual", self.protocol)
            if matrix is not None:
                eligible.append((pd.Timestamp(history_day), matrix))
        eligible = eligible[-self.protocol.residual_window:]
        if len(eligible) != self.protocol.residual_window:
            raise InputExclusion(f"need {self.protocol.residual_window} complete PIT residual days; found {len(eligible)}")
        days = tuple(item[0] for item in eligible)
        return np.stack([item[1] for item in eligible]), days

    def actual(self, origin: object) -> np.ndarray:
        """Evaluation-only label accessor. Call only after schedule commitment."""
        day = self.normalize_origin(origin)
        if self.storage_mode in ("panel_fixture", "locked_panel"):
            matrices = self._panel_days(day, day + pd.Timedelta(days=1))
            if day not in matrices:
                raise InputExclusion(f"no complete realized target for {day.date()}")
            return matrices[day]
        rows = self._read(
            self.scored_path,
            ["origin", "hour", "zone_id", "snapshot_count"],
            [("origin", "=", day.to_pydatetime())],
        )
        matrix = _complete_matrix(rows, "snapshot_count", self.protocol)
        if matrix is None:
            raise InputExclusion(f"no complete realized target for {day.date()}")
        if not np.isfinite(matrix).all() or (matrix < 0).any():
            raise ValueError("actual pickups must be finite and nonnegative")
        return matrix


def _complete_matrix(rows: pd.DataFrame, value_col: str, protocol: Protocol) -> np.ndarray | None:
    if rows.empty:
        return None
    rows = rows.copy()
    if rows.duplicated(["hour", "zone_id"]).any():
        raise ValueError(f"duplicate hour-zone rows in {value_col}")
    expected = pd.MultiIndex.from_product([protocol.hours, protocol.zone_ids], names=["hour", "zone_id"])
    matrix = rows.set_index(["hour", "zone_id"])[value_col].reindex(expected)
    if matrix.isna().any():
        return None
    values = pd.to_numeric(matrix, errors="raise").to_numpy(dtype=float)
    return values.reshape(len(protocol.hours), len(protocol.zone_ids))


def validate_schedule(schedule: np.ndarray, initial: np.ndarray, budget: int, protocol: Protocol) -> dict:
    schedule = np.asarray(schedule, dtype=bool)
    initial = np.asarray(initial, dtype=bool)
    if schedule.shape != (24, len(protocol.zone_ids)):
        raise ValueError("schedule shape disagrees with protocol")
    if initial.shape != (len(protocol.zone_ids),) or int(initial.sum()) != protocol.k:
        raise ValueError("initial state violates K")
    additions_by_hour = np.logical_and(schedule[1:], ~schedule[:-1]).sum(axis=1)
    additions = int(additions_by_hour.sum())
    if not np.array_equal(schedule[0], initial):
        raise ValueError("schedule does not preserve frozen initial selection")
    if not np.all(schedule.sum(axis=1) == protocol.k):
        raise ValueError("schedule violates daily Top-K")
    if np.any(additions_by_hour > protocol.cap):
        raise ValueError("schedule violates per-hour addition cap")
    if additions > budget:
        raise ValueError("schedule violates matched daily budget")
    return {"feasible": True, "additions": additions, "hourly_additions": additions_by_hour.astype(int).tolist()}


def _solve_nominal(forecast: np.ndarray, initial: np.ndarray, budget: int, protocol: Protocol):
    started = time.perf_counter()
    result, schedule = optimize(
        forecast, protocol.k, protocol.cap, budget, initial,
        time_limit=protocol.solver_time_limit_seconds,
        objective_tolerance=protocol.objective_tolerance,
    )
    elapsed = time.perf_counter() - started
    secondary = getattr(result, "secondary", None)
    primary_bound = getattr(result, "mip_dual_bound", None)
    primary_value = getattr(result, "fun", None)
    secondary_bound = getattr(secondary, "mip_dual_bound", None) if secondary is not None else None
    secondary_value = getattr(secondary, "fun", None) if secondary is not None else None
    primary_abs_gap = (
        abs(float(primary_value) - float(primary_bound))
        if primary_value is not None and primary_bound is not None else None
    )
    secondary_abs_gap = (
        abs(float(secondary_value) - float(secondary_bound))
        if secondary_value is not None and secondary_bound is not None else None
    )
    certified = bool(
        result.status == 0 and result.x is not None and schedule is not None
        and secondary is not None and secondary.status == 0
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
    diagnostics = {
        "status": int(result.status), "message": str(result.message),
        "primary_gap": getattr(result, "mip_gap", None),
        "primary_relative_gap": getattr(result, "mip_gap", None),
        "primary_bound": primary_bound,
        "primary_objective": None if primary_value is None else -float(primary_value),
        "primary_absolute_gap": primary_abs_gap,
        "secondary_status": getattr(secondary, "status", None) if secondary is not None else None,
        "secondary_gap": getattr(secondary, "mip_gap", None) if secondary is not None else None,
        "secondary_relative_gap": getattr(secondary, "mip_gap", None) if secondary is not None else None,
        "secondary_absolute_gap": secondary_abs_gap,
        "certified": certified, "runtime_seconds": elapsed,
    }
    if not certified:
        raise RuntimeError(f"Nominal MILP did not meet the frozen certificate gate: {diagnostics}")
    return schedule, diagnostics


def build_schedules(forecast: np.ndarray, history: np.ndarray, protocol: Protocol = DEFAULT_PROTOCOL) -> tuple[dict[str, np.ndarray], dict]:
    """Generate all policies without accepting or accessing same-day labels."""
    forecast = np.asarray(forecast, dtype=float)
    history = np.asarray(history, dtype=float)
    if forecast.shape != (24, len(protocol.zone_ids)):
        raise ValueError("forecast shape disagrees with protocol")
    if history.shape != (protocol.residual_window, 24, len(protocol.zone_ids)):
        raise ValueError("PIT residual cube shape disagrees with protocol")
    if not np.isfinite(forecast).all() or (forecast < 0).any() or not np.isfinite(history).all():
        raise ValueError("forecast/history must be finite; forecast must be nonnegative")
    initial = np.zeros(len(protocol.zone_ids), dtype=bool)
    initial[np.argsort(-forecast[0], kind="stable")[:protocol.k]] = True
    policy_times = {}
    started = time.perf_counter()
    greedy = r8.greedy(forecast, protocol.k, protocol.cap, initial=initial)
    policy_times["greedy_cap2"] = time.perf_counter() - started
    budget = int(r8.churn(greedy))
    started = time.perf_counter()
    nominal, nominal_solver = _solve_nominal(forecast, initial, budget, protocol)
    policy_times["nominal_milp"] = time.perf_counter() - started
    started = time.perf_counter()
    uas_q = uas_greedy(forecast, history, alpha=protocol.alpha, k=protocol.k,
                       cap=protocol.cap, budget=budget, initial=initial, method="q")
    policy_times["uas_q"] = time.perf_counter() - started
    started = time.perf_counter()
    fixed = uas_greedy(forecast, history, alpha=protocol.alpha, k=protocol.k,
                       cap=protocol.cap, budget=budget, initial=initial,
                       method="fixed", threshold=protocol.fixed_gain)
    policy_times["fixed_gain10"] = time.perf_counter() - started
    schedules = {
        "nominal_milp": nominal,
        "greedy_cap2": greedy,
        "uas_q": uas_q,
        "fixed_gain10": fixed,
    }
    feasibility = {name: validate_schedule(value, initial, budget, protocol) for name, value in schedules.items()}
    return schedules, {
        "initial_zone_ids": [protocol.zone_ids[i] for i in np.flatnonzero(initial)],
        "daily_budget_additions": budget,
        "solver": nominal_solver,
        "policy_runtime_seconds": policy_times,
        "feasibility": feasibility,
        "history_days": [],
    }


def _schedule_bytes(schedule: np.ndarray) -> bytes:
    # NPY preserves exact boolean schedule and is stable for the same NumPy format.
    import io
    buffer = io.BytesIO()
    np.savez_compressed(buffer, **{k: np.asarray(v, dtype=np.uint8) for k, v in schedule.items()})
    return buffer.getvalue()


def _manifest_digest(manifest: dict) -> str:
    body = {k: v for k, v in manifest.items() if k != "commitment_sha256"}
    return sha256_bytes(_canonical_json(body))


def _load_origins(provider: PointInTimeHistoricalProvider, start: object, end: object) -> list[pd.Timestamp]:
    begin, finish = provider.normalize_origin(start), provider.normalize_origin(end)
    if begin > finish:
        raise ValueError("start must be on or before end")
    if provider.storage_mode == "locked_panel":
        return list(pd.date_range(begin, finish, freq="D"))
    table = pq.read_table(provider.forecast_path, columns=["origin"], filters=[
        ("origin", ">=", begin.to_pydatetime()), ("origin", "<=", finish.to_pydatetime())
    ])
    origins = pd.to_datetime(table.column("origin").to_pandas()).dt.normalize().drop_duplicates().sort_values()
    return [pd.Timestamp(x) for x in origins]


def generate_bundle(provider: PointInTimeHistoricalProvider, output: Path, origins: Iterable[object], protocol: Protocol = DEFAULT_PROTOCOL) -> dict:
    output = Path(output)
    if output.exists() and any(output.iterdir()):
        raise FileExistsError(f"refusing to overwrite non-empty run directory: {output}")
    output.mkdir(parents=True, exist_ok=True)
    schedule_dir = output / "schedules"
    schedule_dir.mkdir()
    origin_rows = []
    input_exclusions = []
    normalized_origins = [provider.normalize_origin(value) for value in origins]
    if normalized_origins != sorted(set(normalized_origins)):
        raise ValueError("rolling origins must be unique and strictly chronological")
    for origin in normalized_origins:
        try:
            forecast, forecast_meta = provider.forecast(origin)
            history, history_days = provider.history(origin)
        except InputExclusion as exc:
            input_exclusions.append({"origin": origin.date().isoformat(), "reason": str(exc)})
            continue
        schedules, diagnostics = build_schedules(forecast, history, protocol)
        diagnostics["history_days"] = [x.date().isoformat() for x in history_days]
        file_name = f"{origin.date().isoformat()}.npz"
        path = schedule_dir / file_name
        payload = _schedule_bytes(schedules)
        _atomic_write(path, payload)
        origin_rows.append({
            "origin": origin.date().isoformat(), "schedule_file": f"schedules/{file_name}",
            "schedule_bundle_sha256": sha256_bytes(payload),
            "forecast_sha256": sha256_bytes(_canonical_json({"values": forecast.tolist(), "metadata": forecast_meta})),
            "history_sha256": sha256_bytes(_canonical_json({
                "days": [x.date().isoformat() for x in history_days], "values": history.tolist()
            })),
            "diagnostics": diagnostics,
        })
    if not origin_rows:
        raise ValueError("no rolling origins selected")
    manifest = {
        "format": "stage-d-schedule-first-v1",
        "state": "SCHEDULES_COMMITTED_NOT_SCORED",
        "scope": (
            "synthetic fixture only; fabricated temporal inputs; no real holdout access"
            if provider.synthetic_fixture else "development only; Jan--June 2026; no holdout access"
        ),
        "evaluation_period": "2026-07-01/2026-09-30" if provider.locked_holdout else None,
        "allowed_origin_window": [provider.window_start.date().isoformat(), provider.window_end.date().isoformat()],
        "created_at_utc": pd.Timestamp.now(tz="UTC").isoformat(),
        "artifact_dir": str(provider.artifact_dir),
        "input_files": provider._input_hashes(),
        "protocol": asdict(protocol),
        "protocol_sha256": sha256_bytes(_canonical_json(asdict(protocol))),
        "runner_sha256": sha256_file(Path(__file__)),
        "input_generation_exclusions": input_exclusions,
        "origins": origin_rows,
    }
    if provider.locked_holdout:
        manifest["scope"] = "locked holdout July-September; schedules generated before scoring"
        manifest["execution_amendment_id"] = "D-EXEC-001"
    manifest["commitment_sha256"] = _manifest_digest(manifest)
    _atomic_write(output / "schedule_commitment.json", _canonical_json(manifest) + b"\n")
    return manifest


def verify_commitment(output: Path) -> dict:
    manifest_path = Path(output) / "schedule_commitment.json"
    if not manifest_path.is_file():
        raise FileNotFoundError("schedule commitment is missing")
    manifest = json.loads(manifest_path.read_text())
    if manifest.get("state") != "SCHEDULES_COMMITTED_NOT_SCORED":
        raise ValueError("schedule bundle is not in the committed pre-score state")
    if manifest.get("commitment_sha256") != _manifest_digest(manifest):
        raise ValueError("schedule commitment checksum mismatch")
    for row in manifest["origins"]:
        window = manifest.get("allowed_origin_window", [DEV_START.date().isoformat(), DEV_END.date().isoformat()])
        origin = _normalize_origin(row["origin"], pd.Timestamp(window[0]), pd.Timestamp(window[1]))
        path = Path(output) / row["schedule_file"]
        if sha256_file(path) != row["schedule_bundle_sha256"]:
            raise ValueError(f"schedule checksum mismatch for {origin.date()}")
    return manifest


def _coverage(schedule: np.ndarray, actual: np.ndarray) -> tuple[float, int, int]:
    total = float(actual.sum())
    if total <= 0:
        raise ValueError("daily pickup total is zero; coverage denominator is undefined")
    covered = int(np.rint((actual * schedule).sum()))
    return covered / total, covered, int(np.rint(total))


def pooled_coverage_contrast(daily_rows: list[dict], primary: str, comparator: str) -> dict:
    """Compute the registered pooled coverage difference from summed counts."""
    frame = pd.DataFrame(daily_rows)
    subset = frame[frame["policy"].isin([primary, comparator])]
    by_origin = subset.pivot(index="origin", columns="policy", values="total_pickups")
    if primary not in by_origin or comparator not in by_origin or by_origin.isna().any().any():
        raise ValueError("primary and comparator need matched, complete origin coverage")
    if not (by_origin[primary] == by_origin[comparator]).all():
        raise ValueError("primary and comparator have different daily denominators")
    sums = subset.groupby("policy").agg(covered=("covered_pickups", "sum"), total=("total_pickups", "sum"))
    primary_rate = float(sums.loc[primary, "covered"] / sums.loc[primary, "total"])
    comparator_rate = float(sums.loc[comparator, "covered"] / sums.loc[comparator, "total"])
    return {
        "primary": primary, "comparator": comparator,
        "origins": int(by_origin.shape[0]),
        "primary_covered_pickups": int(sums.loc[primary, "covered"]),
        "comparator_covered_pickups": int(sums.loc[comparator, "covered"]),
        "total_pickups": int(sums.loc[primary, "total"]),
        "primary_pooled_coverage": primary_rate,
        "comparator_pooled_coverage": comparator_rate,
        "pooled_coverage_difference_pp": 100.0 * (primary_rate - comparator_rate),
    }


def _solver_result_record(schedule: np.ndarray | None, diagnostics: dict, actual: np.ndarray,
                           initial: np.ndarray, budget: int, protocol: Protocol) -> tuple[dict, np.ndarray | None]:
    if not diagnostics.get("certified") or schedule is None:
        return ({"status": "NA", "reason": "hindsight oracle did not pass solver certificate gate",
                 "runtime_seconds": diagnostics.get("runtime_seconds"),
                 "solver": diagnostics}, None)
    feasibility = validate_schedule(schedule, initial, budget, protocol)
    coverage, covered, total = _coverage(schedule, actual)
    return ({"status": "CERTIFIED", "feasibility": feasibility, "coverage": coverage,
             "covered_pickups": covered, "total_pickups": total, "solver": diagnostics}, schedule)


def evaluate_bundle(provider: PointInTimeHistoricalProvider, output: Path, protocol: Protocol = DEFAULT_PROTOCOL) -> dict:
    """Score only after independently verifying the immutable schedule commitment."""
    manifest = verify_commitment(output)
    if manifest["input_files"] != provider._input_hashes():
        raise ValueError("evaluation input artifacts do not match the schedule-time commitment")
    if manifest["protocol_sha256"] != sha256_bytes(_canonical_json(asdict(protocol))):
        raise ValueError("evaluation protocol differs from schedule generation protocol")
    if provider.locked_holdout and (
        manifest.get("execution_amendment_id") != "D-EXEC-001"
        or manifest.get("evaluation_period") != "2026-07-01/2026-09-30"
    ):
        raise ValueError("committed schedule bundle is not bound to the approved D2 window")

    daily_rows = []
    solver_rows = []
    target_exclusions = []
    for origin_row in manifest["origins"]:
        origin = provider.normalize_origin(origin_row["origin"])
        forecast, forecast_meta = provider.forecast(origin)
        history, history_days = provider.history(origin)
        forecast_digest = sha256_bytes(_canonical_json({"values": forecast.tolist(), "metadata": forecast_meta}))
        history_digest = sha256_bytes(_canonical_json({
            "days": [x.date().isoformat() for x in history_days], "values": history.tolist()
        }))
        if forecast_digest != origin_row["forecast_sha256"] or history_digest != origin_row["history_sha256"]:
            raise ValueError(f"point-in-time inputs changed since schedule commitment for {origin.date()}")
        artifact = np.load(Path(output) / origin_row["schedule_file"], allow_pickle=False)
        schedules = {name: artifact[name].astype(bool) for name in artifact.files}
        if set(schedules) != {"nominal_milp", "greedy_cap2", "uas_q", "fixed_gain10"}:
            raise ValueError("committed policy set differs from the approved Stage D policy set")
        try:
            actual = provider.actual(origin)
        except InputExclusion as exc:
            target_exclusions.append({"origin": origin.date().isoformat(), "reason": str(exc)})
            continue
        if float(actual.sum()) <= 0:
            target_exclusions.append({"origin": origin.date().isoformat(), "reason": "zero_total_target"})
            continue
        actuals_digest = sha256_bytes(_canonical_json(actual.tolist()))
        diag = origin_row["diagnostics"]
        initial = np.zeros(len(protocol.zone_ids), dtype=bool)
        initial[[protocol.zone_ids.index(int(z)) for z in diag["initial_zone_ids"]]] = True
        budget = int(diag["daily_budget_additions"])
        policy_coverages = {}
        for name, schedule in schedules.items():
            feasible = validate_schedule(schedule, initial, budget, protocol)
            coverage, covered, total = _coverage(schedule, actual)
            policy_coverages[name] = coverage
            daily_rows.append({
                "origin": origin.date().isoformat(), "policy": name,
                "covered_pickups": covered, "total_pickups": total,
                "realized_coverage": coverage, "churn": feasible["additions"],
                "hourly_additions": feasible["hourly_additions"],
                "schedule_bundle_sha256": origin_row["schedule_bundle_sha256"],
                "actuals_sha256": actuals_digest,
                "policy_runtime_seconds": diag["policy_runtime_seconds"][name],
            })

            gains = []
            for hour in range(1, 24):
                old_total = float(actual[hour][schedules[name][hour - 1]].sum())
                new_total = float(actual[hour][schedules[name][hour]].sum())
                gains.append(new_total - old_total)
            negative = [gain for gain in gains if gain < 0]
            daily_rows[-1]["negative_gain_hours"] = len(negative)
            daily_rows[-1]["negative_gain_fraction"] = len(negative) / 23.0
            daily_rows[-1]["negative_gain_magnitude"] = float(sum(negative))

        oracle_schedule, oracle_diag = _solve_nominal(actual, initial, budget, protocol)
        oracle_record, verified_oracle = _solver_result_record(
            oracle_schedule, oracle_diag, actual, initial, budget, protocol
        )
        solver_rows.append({"origin": origin.date().isoformat(), "oracle": oracle_record})
        if verified_oracle is None:
            for row in daily_rows[-len(schedules):]:
                row["constrained_regret_pp"] = None
                row["oracle_status"] = "NA"
        else:
            oracle_coverage, oracle_covered, _ = _coverage(verified_oracle, actual)
            for row in daily_rows[-len(schedules):]:
                regret = 100.0 * (oracle_coverage - row["realized_coverage"])
                if regret < -1e-7:
                    raise RuntimeError("policy exceeded certified constrained hindsight oracle; stopping")
                row["constrained_regret_pp"] = max(0.0, regret)
                row["oracle_covered_pickups"] = oracle_covered
                row["oracle_status"] = "CERTIFIED"

    frame = pd.DataFrame(daily_rows)
    result = {
        "format": "stage-d-development-results-v1",
        "scope": manifest["scope"],
        "schedule_commitment_sha256": manifest["commitment_sha256"],
        "evaluation_mode": "development descriptive; no holdout; no statistical superiority claim",
        "daily": daily_rows,
        "target_exclusions": target_exclusions,
        "oracles": solver_rows,
        "pooled": [],
    }
    for policy, group in frame.groupby("policy", sort=True):
        total = int(group["total_pickups"].sum())
        covered = int(group["covered_pickups"].sum())
        regrets = group["constrained_regret_pp"].dropna()
        result["pooled"].append({
            "policy": policy, "origins_scored": int(group["origin"].nunique()),
            "covered_pickups": covered, "total_pickups": total,
            "pooled_realized_coverage": covered / total if total else None,
            "median_daily_coverage": float(group["realized_coverage"].median()),
            "median_daily_churn": float(group["churn"].median()),
            "median_negative_gain_fraction": float(group["negative_gain_fraction"].median()),
            "median_constrained_regret_pp": float(regrets.median()) if not regrets.empty else None,
            "median_policy_runtime_seconds": float(group["policy_runtime_seconds"].median()),
            "oracle_certified_origins": int(group["oracle_status"].eq("CERTIFIED").sum()),
        })
    result["pooled_contrasts"] = [
        pooled_coverage_contrast(daily_rows, "nominal_milp", "greedy_cap2")
    ]
    _atomic_write(Path(output) / "development_results.json", _canonical_json(result) + b"\n")
    return result


def development_dry_run(artifact_dir: Path, output: Path, origin: object) -> dict:
    provider = PointInTimeHistoricalProvider(artifact_dir)
    manifest = generate_bundle(provider, output, [origin])
    result = evaluate_bundle(provider, output)
    return {"commitment": manifest["commitment_sha256"], "origin_count": len(manifest["origins"]),
            "result": result}


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    generate = sub.add_parser("generate", help="generate and commit schedules without target labels")
    generate.add_argument("--artifacts", type=Path, required=True)
    generate.add_argument("--output", type=Path, required=True)
    generate.add_argument("--start", required=True)
    generate.add_argument("--end", required=True)
    generate.add_argument("--holdout", action="store_true", help="requires approved D-EXEC-001; exact frozen July-September window")
    evaluate = sub.add_parser("evaluate", help="score only a previously committed schedule bundle")
    evaluate.add_argument("--artifacts", type=Path, required=True)
    evaluate.add_argument("--output", type=Path, required=True)
    evaluate.add_argument("--holdout", action="store_true", help="requires approved D-EXEC-001; exact frozen July-September window")
    dry = sub.add_parser("dev-dry-run", help="single-origin Jan--June schedule-first development run")
    dry.add_argument("--artifacts", type=Path, required=True)
    dry.add_argument("--output", type=Path, required=True)
    dry.add_argument("--origin", required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    if args.command == "generate":
        provider = PointInTimeHistoricalProvider(
            args.artifacts,
            locked_holdout=args.holdout,
            window_start=HOLDOUT_START if args.holdout else DEV_START,
            window_end=HOLDOUT_END if args.holdout else DEV_END,
        )
        origins = _load_origins(provider, args.start, args.end)
        manifest = generate_bundle(provider, args.output, origins)
        print(json.dumps({"state": manifest["state"], "origins": len(origins),
                          "commitment_sha256": manifest["commitment_sha256"]}, indent=2))
    elif args.command == "evaluate":
        provider = PointInTimeHistoricalProvider(
            args.artifacts,
            locked_holdout=args.holdout,
            window_start=HOLDOUT_START if args.holdout else DEV_START,
            window_end=HOLDOUT_END if args.holdout else DEV_END,
        )
        results = evaluate_bundle(provider, args.output)
        print(json.dumps({"origins": len(results["daily"]) // 4, "pooled": results["pooled"]}, indent=2))
    else:
        result = development_dry_run(args.artifacts, args.output, args.origin)
        print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
