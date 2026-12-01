import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import stage_d_runner as stage_d


class TestStageDRunner(unittest.TestCase):
    def _fixture(self, root: Path, origin_value="2026-06-30"):
        protocol = stage_d.Protocol(k=2, cap=2, residual_window=3,
                                    zone_ids=tuple(range(1, 13)))
        artifacts = root / "r8_dev_fixture"
        artifacts.mkdir(parents=True)
        origin = pd.Timestamp(origin_value)
        source_dates = [origin - pd.Timedelta(days=x) for x in (14, 21, 28, 35)]
        forecast_rows, scored_rows = [], []
        for hour in range(24):
            for zone in protocol.zone_ids:
                value = float((zone * (hour + 3)) % 29 + 1)
                forecast_rows.append({
                    "origin": origin, "hour": hour, "zone_id": zone,
                    "F2_R8": value,
                    "feature_source_dates": json.dumps([x.date().isoformat() for x in source_dates]),
                    "feature_max_timestamp": source_dates[0] + pd.Timedelta(hours=23),
                })
                scored_rows.append({
                    "origin": origin, "hour": hour, "zone_id": zone,
                    "F2_R8": value, "snapshot_count": value + 2,
                    "residual": float((hour + zone) % 4 - 1),
                })
        day_offsets = (1, 2, 3, 4) if origin >= pd.Timestamp("2026-07-01") else (4, 5, 6, 7)
        for day_offset in day_offsets:
            history_day = origin - pd.Timedelta(days=day_offset + 8)
            for hour in range(24):
                for zone in protocol.zone_ids:
                    residual = float((hour + zone + day_offset) % 5 - 2)
                    scored_rows.append({
                        "origin": history_day, "hour": hour, "zone_id": zone,
                        "F2_R8": 10.0, "snapshot_count": 10.0 + residual,
                        "residual": residual,
                    })
        pd.DataFrame(forecast_rows).to_parquet(artifacts / stage_d.FORECAST_FILE, index=False)
        pd.DataFrame(scored_rows).to_parquet(artifacts / stage_d.SCORED_FILE, index=False)
        (artifacts / "manifest.json").write_text(
            json.dumps({"scope": "synthetic development fixture; fabricated values"})
        )
        return artifacts, protocol, origin

    def _panel_fixture(self, root: Path, end_date="2026-07-01"):
        artifacts = root / "synthetic_panel"
        artifacts.mkdir(parents=True)
        protocol = stage_d.Protocol(k=2, cap=2, residual_window=28,
                                    zone_ids=tuple(range(1, 13)))
        origin = pd.Timestamp("2026-07-01")
        rows = []
        for day_index, day in enumerate(pd.date_range("2026-04-20", end_date, freq="D")):
            for hour in range(24):
                for zone in protocol.zone_ids:
                    count = float((day_index * 7 + hour * 3 + zone * 11) % 53)
                    rows.append({
                        "local_timestamp": day + pd.Timedelta(hours=hour),
                        "zone_id": zone, "snapshot_count": count,
                    })
        pd.DataFrame(rows).to_parquet(artifacts / "panel.parquet", index=False)
        (artifacts / "manifest.json").write_text(
            json.dumps({"scope": "synthetic development fixture; fabricated temporal panel"})
        )
        return artifacts, protocol, origin

    def test_origin_guard_rejects_holdout_dates(self):
        for value in ("2026-07-01", "2026-09-30", "2025-12-31"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                stage_d._normalize_origin(value)

    def test_provider_rejects_row_group_overlapping_july_before_reading(self):
        with tempfile.TemporaryDirectory() as td:
            artifacts, protocol, _ = self._fixture(Path(td))
            scored_path = artifacts / stage_d.SCORED_FILE
            frame = pd.read_parquet(scored_path)
            extra = frame.iloc[:1].copy()
            extra["origin"] = pd.Timestamp("2026-07-01")
            pd.concat([frame, extra], ignore_index=True).to_parquet(scored_path, index=False)
            with self.assertRaisesRegex(ValueError, "outside the permitted date window"):
                stage_d.PointInTimeHistoricalProvider(artifacts, protocol)

    def test_synthetic_holdout_window_uses_frozen_pit_cutoff_without_real_holdout(self):
        with tempfile.TemporaryDirectory() as td:
            artifacts, protocol, origin = self._panel_fixture(Path(td))
            provider = stage_d.PointInTimeHistoricalProvider(
                artifacts, protocol, synthetic_fixture=True,
                window_start=pd.Timestamp("2026-07-01"),
                window_end=pd.Timestamp("2026-09-30"),
            )
            forecast, metadata = provider.forecast(origin)
            history, days = provider.history(origin)
            self.assertEqual(forecast.shape, (24, 12))
            self.assertEqual(len(history), 28)
            self.assertTrue(all(day + pd.Timedelta(days=8) <= origin for day in days))
            self.assertLess(pd.Timestamp(metadata["feature_max_timestamp"]), origin)
            output = Path(td) / "synthetic_stage_d"
            committed = stage_d.generate_bundle(provider, output, [origin], protocol)
            results = stage_d.evaluate_bundle(provider, output, protocol)
            self.assertIn("synthetic fixture only", committed["scope"])
            self.assertEqual(len(results["daily"]), 4)
            self.assertTrue(all(row["oracle_status"] == "CERTIFIED" for row in results["daily"]))

    def test_real_july_september_artifact_cannot_enter_synthetic_mode(self):
        with tempfile.TemporaryDirectory() as td:
            artifacts, protocol, _ = self._fixture(Path(td))
            (artifacts / "manifest.json").write_text(json.dumps({"scope": "May/June development; not holdout"}))
            with self.assertRaisesRegex(ValueError, "synthetic fixture manifest"):
                stage_d.PointInTimeHistoricalProvider(
                    artifacts, protocol, synthetic_fixture=True,
                    window_start=pd.Timestamp("2026-07-01"), window_end=pd.Timestamp("2026-09-30"),
                )

    def test_real_holdout_mode_refuses_access_without_approved_amendment(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            artifacts, protocol, _ = self._panel_fixture(root)
            approval = root / "amendment.json"
            approval.write_text(json.dumps({
                "amendment_id": "D-EXEC-001", "status": "READY_FOR_RESEARCHER_APPROVAL"
            }))
            with patch.object(stage_d, "AMENDMENT_FILE", approval):
                with self.assertRaisesRegex(ValueError, "requires approved D-EXEC-001"):
                    stage_d.PointInTimeHistoricalProvider(
                        artifacts, protocol, locked_holdout=True,
                        window_start=pd.Timestamp("2026-07-01"),
                        window_end=pd.Timestamp("2026-09-30"),
                    )

    def test_evaluator_excludes_zero_target_after_schedule_commit_and_uses_common_dates(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            artifacts, protocol, _ = self._panel_fixture(root, end_date="2026-07-02")
            panel_path = artifacts / "panel.parquet"
            panel = pd.read_parquet(panel_path)
            zero_day = pd.Timestamp("2026-07-01")
            panel.loc[panel.local_timestamp.dt.normalize().eq(zero_day), "snapshot_count"] = 0
            panel.to_parquet(panel_path, index=False)
            provider = stage_d.PointInTimeHistoricalProvider(
                artifacts, protocol, synthetic_fixture=True,
                window_start=pd.Timestamp("2026-07-01"),
                window_end=pd.Timestamp("2026-07-02"),
            )
            output = root / "two_origin_run"
            committed = stage_d.generate_bundle(
                provider, output, [pd.Timestamp("2026-07-01"), pd.Timestamp("2026-07-02")], protocol
            )
            self.assertEqual(len(committed["origins"]), 2)
            result = stage_d.evaluate_bundle(provider, output, protocol)
            self.assertEqual(result["target_exclusions"], [
                {"origin": "2026-07-01", "reason": "zero_total_target"}
            ])
            self.assertEqual({row["origin"] for row in result["daily"]}, {"2026-07-02"})
            self.assertEqual({row["origins_scored"] for row in result["pooled"]}, {1})

    def test_provider_filters_history_by_availability_cutoff(self):
        with tempfile.TemporaryDirectory() as td:
            artifacts, protocol, origin = self._fixture(Path(td))
            provider = stage_d.PointInTimeHistoricalProvider(artifacts, protocol)
            forecast, metadata = provider.forecast(origin)
            history, days = provider.history(origin)
            self.assertEqual(forecast.shape, (24, 12))
            self.assertEqual(history.shape, (3, 24, 12))
            self.assertTrue(all(day + pd.Timedelta(days=8) <= origin for day in days))
            self.assertEqual(metadata["source_dates"], sorted((origin - pd.Timedelta(days=x)).date().isoformat() for x in (35, 28, 21, 14)))

    def test_missing_incomplete_history_day_is_skipped(self):
        with tempfile.TemporaryDirectory() as td:
            artifacts, protocol, origin = self._fixture(Path(td))
            path = artifacts / stage_d.SCORED_FILE
            rows = pd.read_parquet(path)
            days = sorted(rows["origin"].unique())
            latest_history = pd.Timestamp(days[-2])  # last date is the scored target origin
            keep = ~((rows.origin == latest_history) & (rows.hour == 0) & (rows.zone_id == 1))
            rows.loc[keep].to_parquet(path, index=False)
            provider = stage_d.PointInTimeHistoricalProvider(artifacts, protocol)
            _, selected_days = provider.history(origin)
            self.assertEqual(len(selected_days), 3)
            self.assertNotIn(latest_history.normalize(), selected_days)

    def test_generation_schedules_are_invariant_to_same_origin_label_perturbation(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            a_dir, protocol, origin = self._fixture(root / "a")
            b_dir, _, _ = self._fixture(root / "b")
            b_path = b_dir / stage_d.SCORED_FILE
            b = pd.read_parquet(b_path)
            b.loc[b.origin.eq(origin), "snapshot_count"] += 1_000_000
            # Keep all pre-origin residuals identical; perturb only future outcome labels.
            b.to_parquet(b_path, index=False)
            p_a = stage_d.PointInTimeHistoricalProvider(a_dir, protocol)
            p_b = stage_d.PointInTimeHistoricalProvider(b_dir, protocol)
            a_bundle = stage_d.generate_bundle(p_a, root / "run_a", [origin], protocol)
            b_bundle = stage_d.generate_bundle(p_b, root / "run_b", [origin], protocol)
            self.assertEqual(a_bundle["origins"][0]["schedule_bundle_sha256"], b_bundle["origins"][0]["schedule_bundle_sha256"])
            self.assertEqual(a_bundle["origins"][0]["history_sha256"], b_bundle["origins"][0]["history_sha256"])

    def test_pooled_estimand_weights_by_total_pickups(self):
        rows = [
            {"origin": "d1", "policy": "p", "covered_pickups": 9, "total_pickups": 10},
            {"origin": "d2", "policy": "p", "covered_pickups": 0, "total_pickups": 100},
            {"origin": "d1", "policy": "c", "covered_pickups": 8, "total_pickups": 10},
            {"origin": "d2", "policy": "c", "covered_pickups": 10, "total_pickups": 100},
        ]
        result = stage_d.pooled_coverage_contrast(rows, "p", "c")
        self.assertAlmostEqual(result["pooled_coverage_difference_pp"], 100 * (9 / 110 - 18 / 110))
        self.assertNotAlmostEqual(result["pooled_coverage_difference_pp"], 0.0)

    def test_solver_certificate_checks_absolute_and_relative_gap(self):
        protocol = stage_d.Protocol(k=2, cap=2, residual_window=3,
                                    zone_ids=tuple(range(1, 13)))
        forecast = np.tile(np.arange(12, dtype=float), (24, 1))
        forecast = forecast + np.arange(24, dtype=float)[:, None] * np.roll(np.arange(12), 1)[None, :]
        initial = np.zeros(12, dtype=bool)
        initial[np.argsort(-forecast[0], kind="stable")[:2]] = True
        greedy = stage_d.r8.greedy(forecast, 2, 2, initial=initial)
        schedule, diagnostic = stage_d._solve_nominal(forecast, initial, stage_d.r8.churn(greedy), protocol)
        objective = float((forecast * schedule).sum())
        self.assertTrue(diagnostic["certified"])
        self.assertLessEqual(diagnostic["primary_gap"], protocol.mip_gap_tolerance)
        self.assertLessEqual(abs(-objective - diagnostic["primary_bound"]), 1e-8)

    def test_solver_certificate_failure_is_closed(self):
        protocol = stage_d.Protocol(k=2, cap=2, residual_window=3,
                                    zone_ids=tuple(range(1, 13)))
        bad_secondary = SimpleNamespace(status=0, x=np.ones(1), fun=0.0,
                                        mip_dual_bound=0.0, mip_gap=0.0)
        bad_primary = SimpleNamespace(status=0, x=np.ones(1), fun=-10.0,
                                      mip_dual_bound=-9.0, mip_gap=0.1,
                                      secondary=bad_secondary, message="mock nonoptimal")
        with patch.object(stage_d, "optimize", return_value=(bad_primary, np.ones((24, 12), dtype=bool))):
            with self.assertRaisesRegex(RuntimeError, "certificate gate"):
                stage_d._solve_nominal(np.ones((24, 12)), np.array([True, True] + [False] * 10), 10, protocol)

    def test_generation_commits_before_evaluation_and_tamper_is_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            artifacts, protocol, origin = self._fixture(root)
            provider = stage_d.PointInTimeHistoricalProvider(artifacts, protocol)
            forecast, _ = provider.forecast(origin)
            history, _ = provider.history(origin)
            schedules, _ = stage_d.build_schedules(forecast, history, protocol)
            self.assertEqual(set(schedules), {"nominal_milp", "greedy_cap2", "uas_q", "fixed_gain10"})
            output = root / "run"
            with patch.object(provider, "actual", side_effect=AssertionError("labels read during generation")):
                committed = stage_d.generate_bundle(provider, output, [origin], protocol)
            self.assertEqual(committed["state"], "SCHEDULES_COMMITTED_NOT_SCORED")
            results = stage_d.evaluate_bundle(provider, output, protocol)
            self.assertEqual(len(results["daily"]), 4)
            self.assertTrue(all(row["oracle_status"] == "CERTIFIED" for row in results["daily"]))
            self.assertTrue(all(row["constrained_regret_pp"] >= 0 for row in results["daily"]))
            schedule_file = output / committed["origins"][0]["schedule_file"]
            schedule_file.write_bytes(schedule_file.read_bytes() + b"tamper")
            with self.assertRaisesRegex(ValueError, "checksum mismatch"):
                stage_d.evaluate_bundle(provider, output, protocol)

    def test_generation_requires_chronological_origins(self):
        with tempfile.TemporaryDirectory() as td:
            artifacts, protocol, origin = self._fixture(Path(td))
            provider = stage_d.PointInTimeHistoricalProvider(artifacts, protocol)
            with self.assertRaisesRegex(ValueError, "strictly chronological"):
                stage_d.generate_bundle(
                    provider, Path(td) / "bad_order",
                    [origin, origin - pd.Timedelta(days=1)], protocol,
                )


if __name__ == "__main__":
    unittest.main()
