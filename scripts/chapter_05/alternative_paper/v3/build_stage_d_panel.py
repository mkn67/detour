"""Build the frozen Jan-Sep pickup panel for approved Stage D evaluation.

The script refuses to read July-September values until D-EXEC-001 is APPROVED.
It reproduces the existing Chapter 2 Silver filter for the three raw months.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[4]
V3 = ROOT / "chapters/05_conclusion_future_work/alternative_paper/v3"
FREEZE = V3 / "STAGE_D_FREEZE_MANIFEST.json"
AMENDMENT = V3 / "STAGE_D_EXECUTION_AMENDMENT_001.json"
JAN_MAY = ROOT / "data/benchmarks/alternative_pickup_hotspots/panel_audit_20261129_03/panel_snapshot_classified.parquet"
JAN_MAY_MANIFEST = ROOT / "data/benchmarks/alternative_pickup_hotspots/panel_audit_20261129_03/manifest.json"
JUNE = ROOT / "data/benchmarks/alternative_pickup_hotspots/june_panel_20261129_01/panel.parquet"
JUNE_MANIFEST = ROOT / "data/benchmarks/alternative_pickup_hotspots/june_panel_20261129_01/manifest.json"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def build(output: Path) -> dict:
    amendment = json.loads(AMENDMENT.read_text())
    if amendment.get("amendment_id") != "D-EXEC-001" or amendment.get("status") != "APPROVED":
        raise RuntimeError("refusing to read July-September sources before D-EXEC-001 is approved")
    freeze = json.loads(FREEZE.read_text())
    if freeze.get("status") != "FROZEN" or freeze.get("evaluation_period") != "2026-07-01/2026-09-30":
        raise RuntimeError("Stage D1 freeze does not authorize this evaluation period")
    if output.exists() and any(output.iterdir()):
        raise FileExistsError(f"refusing to overwrite nonempty output: {output}")
    output.mkdir(parents=True, exist_ok=True)

    jan_may_audit = json.loads(JAN_MAY_MANIFEST.read_text())
    june_info = json.loads(JUNE_MANIFEST.read_text())
    if sha256(JAN_MAY) != jan_may_audit.get("classified_panel_sha256"):
        raise ValueError("Jan-May development panel checksum mismatch")
    if sha256(JUNE) != june_info.get("panel_sha256"):
        raise ValueError("June development panel checksum mismatch")

    raw_paths = [ROOT / f"data/raw/fhvhv_tripdata_2026-{month:02d}.parquet" for month in (7, 8, 9)]
    expected_raw = freeze.get("input_source_hashes", {})
    for path in raw_paths:
        relative = str(path.relative_to(ROOT))
        if not path.is_file() or expected_raw.get(relative) != sha256(path):
            raise ValueError(f"frozen raw source identity mismatch: {relative}")

    con = duckdb.connect(config={"threads": 2})
    raw_list = [str(path) for path in raw_paths]
    schema = con.execute(
        "DESCRIBE SELECT pickup_datetime, dropoff_datetime FROM read_parquet(?)", [raw_list]
    ).fetchall()
    if any(row[1] != "TIMESTAMP" for row in schema):
        raise ValueError("July-September pickup/dropoff must be local-naive TIMESTAMP values")

    # Same quality predicates used to construct Chapter 2 Silver and the June panel.
    filter_sql = """
      pickup_datetime IS NOT NULL AND dropoff_datetime IS NOT NULL
      AND PULocationID BETWEEN 1 AND 263 AND DOLocationID BETWEEN 1 AND 263
      AND trip_miles IS NOT NULL AND trip_time IS NOT NULL AND base_passenger_fare IS NOT NULL
      AND dropoff_datetime > pickup_datetime AND trip_time > 0 AND trip_miles > 0
      AND base_passenger_fare > 0 AND base_passenger_fare <= 500
      AND trip_time <= 14400 AND trip_miles <= 100
      AND trip_miles / (trip_time / 3600.0) <= 80
    """
    output_panel = str((output / "panel.parquet").resolve()).replace("'", "''")
    query = f"""
      COPY (
        WITH dev AS (
          SELECT CAST(local_timestamp AS TIMESTAMP) local_timestamp,
                 CAST(zone_id AS INTEGER) zone_id,
                 CAST(snapshot_count AS BIGINT) snapshot_count
          FROM read_parquet('{str(JAN_MAY).replace("'", "''")}')
          UNION ALL
          SELECT CAST(local_timestamp AS TIMESTAMP), CAST(zone_id AS INTEGER),
                 CAST(snapshot_count AS BIGINT)
          FROM read_parquet('{str(JUNE).replace("'", "''")}')
        ), filtered AS (
          SELECT pickup_datetime, CAST(PULocationID AS INTEGER) zone_id
          FROM read_parquet(?) WHERE {filter_sql}
            AND pickup_datetime >= TIMESTAMP '2026-07-01'
            AND pickup_datetime < TIMESTAMP '2026-10-01'
        ), agg AS (
          SELECT date_trunc('hour', pickup_datetime) local_timestamp, zone_id,
                 count(*)::BIGINT snapshot_count
          FROM filtered GROUP BY 1, 2
        ), observed AS (
          SELECT DISTINCT local_timestamp FROM agg
        ), calendar AS (
          SELECT * FROM range(TIMESTAMP '2026-07-01', TIMESTAMP '2026-10-01', INTERVAL 1 HOUR)
            AS t(local_timestamp)
        ), zones AS (SELECT unnest(range(1, 264))::INTEGER zone_id), holdout AS (
          SELECT c.local_timestamp, z.zone_id,
                 CASE WHEN o.local_timestamp IS NULL THEN NULL
                      ELSE coalesce(a.snapshot_count, 0) END::BIGINT snapshot_count
          FROM calendar c CROSS JOIN zones z
          LEFT JOIN observed o USING (local_timestamp)
          LEFT JOIN agg a USING (local_timestamp, zone_id)
        )
        SELECT local_timestamp, zone_id, snapshot_count FROM dev
        UNION ALL
        SELECT local_timestamp, zone_id, snapshot_count FROM holdout
        ORDER BY local_timestamp, zone_id
      ) TO '{output_panel}' (FORMAT PARQUET, COMPRESSION ZSTD)
    """
    con.execute(query, [raw_list])

    panel_stats = con.execute(
        """SELECT count(*) panel_rows, count(DISTINCT local_timestamp) timestamps,
                  min(local_timestamp) min_timestamp, max(local_timestamp) max_timestamp,
                  count(*) FILTER (WHERE local_timestamp >= TIMESTAMP '2026-07-01'
                                    AND local_timestamp < TIMESTAMP '2026-10-01') holdout_zone_hours,
                  count(*) - count(DISTINCT (local_timestamp, zone_id)) duplicate_keys
           FROM read_parquet(?)""",
        [str(output / "panel.parquet")],
    ).fetchone()
    names = ["panel_rows", "timestamps", "min_timestamp", "max_timestamp", "holdout_zone_hour_cells", "duplicate_keys"]
    stats = dict(zip(names, panel_stats))
    if stats["duplicate_keys"] != 0 or stats["holdout_zone_hour_cells"] != 92 * 24 * 263:
        raise AssertionError(f"panel key/universe validation failed: {stats}")

    manifest = {
        "format": "stage-d-panel-v1",
        "scope": "locked holdout July-September with Jan-June PIT history",
        "evaluation_period": "2026-07-01/2026-09-30",
        "execution_amendment_id": "D-EXEC-001",
        "amendment_status": "APPROVED",
        "d1_freeze_manifest_sha256": sha256(FREEZE),
        "d1_protocol_sha256": sha256(V3 / "STAGE_D_PROTOCOL.md"),
        "amendment_sha256": sha256(AMENDMENT),
        "panel_sha256": sha256(output / "panel.parquet"),
        "source_panels": {
            str(JAN_MAY.relative_to(ROOT)): sha256(JAN_MAY),
            str(JUNE.relative_to(ROOT)): sha256(JUNE),
        },
        "raw_sources": [
            {"path": str(path.relative_to(ROOT)), "sha256": sha256(path), "bytes": path.stat().st_size}
            for path in raw_paths
        ],
        "pre_score_label_summary": "not computed; only frozen source checksums and panel structural checks are recorded before schedules",
        "panel_validation": {key: (value.isoformat(sep=" ") if hasattr(value, "isoformat") else value)
                             for key, value in stats.items()},
        "panel_semantics": "local-naive America/New_York; qualifying snapshot zero only within observed source hour; unobserved source hour remains null; no upstream completeness claim",
        "chapter2_filter": "same predicates as prepare_fresh_holdout.py / Silver quality filter",
        "script_sha256": sha256(Path(__file__)),
        "duckdb_version": duckdb.__version__,
    }
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
    con.close()
    print(json.dumps(manifest, indent=2, ensure_ascii=False))
    return manifest


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    build(args.output)
