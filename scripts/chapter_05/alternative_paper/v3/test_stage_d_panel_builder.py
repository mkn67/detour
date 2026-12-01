import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_stage_d_panel as builder


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class TestStageDPanelBuilder(unittest.TestCase):
    def _fixture(self, root):
        raw_paths = []
        for month, timestamp in ((7, "2026-07-01 01:00:00"),
                                 (8, "2026-08-01 02:00:00"),
                                 (9, "2026-09-01 03:00:00")):
            path = root / f"data/raw/fhvhv_tripdata_2026-{month:02d}.parquet"
            path.parent.mkdir(parents=True, exist_ok=True)
            pd.DataFrame([{
                "pickup_datetime": pd.Timestamp(timestamp),
                "dropoff_datetime": pd.Timestamp(timestamp) + pd.Timedelta(minutes=5),
                "PULocationID": 1, "DOLocationID": 2, "trip_miles": 1.0,
                "trip_time": 300, "base_passenger_fare": 10.0,
            }]).to_parquet(path, index=False)
            raw_paths.append(path)

        jan_may = root / "jan_may.parquet"
        june = root / "june.parquet"
        for path, date in ((jan_may, "2026-01-01"), (june, "2026-06-30")):
            pd.DataFrame([{
                "local_timestamp": pd.Timestamp(date), "zone_id": 1,
                "snapshot_count": 1, "quality_flag": "test",
            }]).to_parquet(path, index=False)
        jan_manifest = root / "jan_manifest.json"
        june_manifest = root / "june_manifest.json"
        jan_manifest.write_text(json.dumps({"classified_panel_sha256": digest(jan_may)}))
        june_manifest.write_text(json.dumps({"panel_sha256": digest(june)}))
        freeze = root / "freeze.json"
        freeze.write_text(json.dumps({
            "status": "FROZEN", "evaluation_period": "2026-07-01/2026-09-30",
            "input_source_hashes": {
                str(p.relative_to(root)): digest(p) for p in raw_paths
            },
        }))
        amendment = root / "amendment.json"
        amendment.write_text(json.dumps({"amendment_id": "D-EXEC-001", "status": "APPROVED"}))
        protocol = root / "STAGE_D_PROTOCOL.md"
        protocol.write_text("synthetic test protocol\n")
        return {
            "root": root, "raw_paths": raw_paths, "jan_may": jan_may,
            "june": june, "jan_manifest": jan_manifest,
            "june_manifest": june_manifest, "freeze": freeze,
            "amendment": amendment, "protocol": protocol,
        }

    def test_pending_amendment_blocks_panel_build_before_source_read(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            amendment = root / "amendment.json"
            amendment.write_text(json.dumps({
                "amendment_id": "D-EXEC-001", "status": "READY_FOR_RESEARCHER_APPROVAL"
            }))
            with patch.object(builder, "AMENDMENT", amendment), \
                 patch.object(builder, "FREEZE", root / "must_not_read.json"):
                with self.assertRaisesRegex(RuntimeError, "before D-EXEC-001 is approved"):
                    builder.build(root / "out")
            self.assertFalse((root / "out").exists())

    def test_approved_synthetic_raw_build_preserves_zero_and_unobserved_semantics(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            f = self._fixture(root)
            with patch.object(builder, "ROOT", root), \
                 patch.object(builder, "FREEZE", f["freeze"]), \
                 patch.object(builder, "AMENDMENT", f["amendment"]), \
                 patch.object(builder, "V3", root), \
                 patch.object(builder, "JAN_MAY", f["jan_may"]), \
                 patch.object(builder, "JAN_MAY_MANIFEST", f["jan_manifest"]), \
                 patch.object(builder, "JUNE", f["june"]), \
                 patch.object(builder, "JUNE_MANIFEST", f["june_manifest"]):
                output = root / "panel_out"
                manifest = builder.build(output)
            self.assertEqual(manifest["panel_validation"]["duplicate_keys"], 0)
            self.assertEqual(manifest["panel_validation"]["holdout_zone_hour_cells"], 92 * 24 * 263)
            panel = pd.read_parquet(output / "panel.parquet")
            observed = panel[(panel.local_timestamp == pd.Timestamp("2026-07-01 01:00:00"))]
            self.assertEqual(int(observed.loc[observed.zone_id.eq(1), "snapshot_count"].iloc[0]), 1)
            self.assertEqual(int(observed.loc[observed.zone_id.eq(2), "snapshot_count"].iloc[0]), 0)
            unobserved = panel[panel.local_timestamp == pd.Timestamp("2026-07-01 00:00:00")]
            self.assertTrue(unobserved.snapshot_count.isna().all())


if __name__ == "__main__":
    unittest.main()
