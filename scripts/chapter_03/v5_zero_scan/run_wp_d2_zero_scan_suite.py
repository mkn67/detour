#!/usr/bin/env python3
"""Host orchestrator for DETOUR WP-D2 (Zero-Scan Advisor on 6 new two-regime held-out cells)
and post-hoc architectural ablation on the 6 existing v4 held-out cells."""
from __future__ import annotations

import hashlib
import json
import statistics
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT))

from scripts.chapter_03.track1_v4.create_track1_synthetic_v4 import write_dimension, write_fact
from scripts.chapter_03.v5_zero_scan.zero_scan_metadata_advisor import (
    decide_zero_scan,
    zero_scan_profile,
)

PROTOCOL_JSON = (
    REPO_ROOT
    / "chapters/03_pipeline_skew_benchmarks/track1_v5_zero_scan/protocol_wp_d2_zero_scan.json"
)
EXPECTED_SHA = "8f13060fc9404b5fabbbcb3d1703a7f92a72830296a4064cd51a928ba8587d8e"
V4_RUN_ROOT = REPO_ROOT / "data/benchmarks/phase_c/track1_v4_20261204T073741Z"
RUN_ROOT = REPO_ROOT / "data/benchmarks/phase_c/track1_v5_zero_scan_20261210"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def ensure_spark_cluster() -> None:
    containers = ["spark-master", "spark-worker-1", "spark-worker-2", "spark-driver"]
    subprocess.run(["podman", "start", *containers], check=True)
    time.sleep(6)


def main() -> None:
    t0 = time.perf_counter()
    actual_sha = sha256_file(PROTOCOL_JSON)
    if actual_sha != EXPECTED_SHA:
        raise RuntimeError(f"WP-D2 protocol SHA mismatch: {actual_sha} != {EXPECTED_SHA}")
    spec = json.loads(PROTOCOL_JSON.read_text(encoding="utf-8"))
    model = spec["dev_calibrated_model"]
    gates = spec["gates"]

    inputs_dir = RUN_ROOT / "inputs"
    grid_dir = RUN_ROOT / "grid"
    inputs_dir.mkdir(parents=True, exist_ok=True)
    grid_dir.mkdir(parents=True, exist_ok=True)
    # Copy verified frozen protocol into RUN_ROOT (mounted as /opt/spark/data/...)
    (RUN_ROOT / "protocol_wp_d2_zero_scan.json").write_bytes(PROTOCOL_JSON.read_bytes())

    # 1. Generate 6 brand-new two-regime confirmatory cells (cache shared dimensions by dim_mib)
    cells = spec["new_confirmatory_held_out_cells"]
    dim_paths: dict[int, Path] = {}
    dim_meta: dict[int, dict[str, Any]] = {}
    cell_manifests = []

    print("[WP-D2] Generating 6 brand-new two-regime held-out Parquet cells...", flush=True)
    for c in cells:
        dim_mib = int(c["dim_mib"])
        if dim_mib not in dim_paths:
            dp = inputs_dir / f"dim_{dim_mib}mib.parquet"
            if not dp.exists():
                dim_meta[dim_mib] = write_dimension(dp, dim_mib * 1024 * 1024, seed=9000 + dim_mib)
            else:
                dim_meta[dim_mib] = {"path": dp.name, "actual_parquet_bytes": dp.stat().st_size, "sha256": sha256_file(dp)}
            dim_paths[dim_mib] = dp
        fp = inputs_dir / f"fact_{c['cell_id']}.parquet"
        if not fp.exists():
            fmeta = write_fact(fp, int(c["fact_rows"]), float(c["zipf"]), int(c["seed"]))
        else:
            fmeta = {"path": fp.name, "bytes": fp.stat().st_size, "sha256": sha256_file(fp)}
        prof = zero_scan_profile(fp, dim_paths[dim_mib])
        dec = decide_zero_scan(
            prof,
            slope=float(model["slope"]),
            intercept=float(model["intercept"]),
            effective_safe_limit_bytes=int(model["effective_safe_limit_bytes"]),
            fallback_strategy=str(model["fallback_safe_strategy"]),
        )
        cell_manifests.append(
            {
                **c,
                "fact_file": fp.name,
                "dim_file": dim_paths[dim_mib].name,
                "fact_meta": fmeta,
                "dim_meta": dim_meta[dim_mib],
                "host_zero_scan_profile": prof,
                "host_zero_scan_decision": dec,
            }
        )
        print(
            f"  cell={c['cell_id']} ({c['expected_regime']}): "
            f"prof={prof['profile_wall_seconds']*1000:.2f}ms -> {dec['chosen_strategy']} "
            f"(est_jvm={dec['estimated_broadcast_jvm_bytes']/1048576:.1f} MiB)",
            flush=True,
        )

    # 2. Start Spark Standalone cluster and execute all 6 cells (unless --summarize-only)
    summarize_only = "--summarize-only" in sys.argv
    if not summarize_only:
        print("[WP-D2] Starting Podman Spark Standalone cluster...", flush=True)
        ensure_spark_cluster()

    summary_rows = []
    for cm in cell_manifests:
        cid = cm["cell_id"]
        c_out = grid_dir / cid
        c_out.mkdir(parents=True, exist_ok=True)
        if not summarize_only:
            cmd = [
                "podman",
                "exec",
                "spark-driver",
                "/opt/spark/bin/spark-submit",
                "--master",
                "spark://spark-master:7077",
                "--deploy-mode",
                "client",
                "--driver-memory",
                "1500m",
                "--executor-memory",
                "1500m",
                "--executor-cores",
                "2",
                "--conf",
                "spark.cores.max=4",
                "--conf",
                "spark.sql.shuffle.partitions=200",
                "--conf",
                "spark.executorEnv.PYTHONHASHSEED=0",
                "/opt/spark/scripts/chapter_03/v5_zero_scan/run_wp_d2_cell.py",
                "--fact",
                f"/opt/spark/data/benchmarks/phase_c/{RUN_ROOT.name}/inputs/{cm['fact_file']}",
                "--dimension",
                f"/opt/spark/data/benchmarks/phase_c/{RUN_ROOT.name}/inputs/{cm['dim_file']}",
                "--protocol",
                f"/opt/spark/data/benchmarks/phase_c/{RUN_ROOT.name}/protocol_wp_d2_zero_scan.json",
                "--cell-id",
                cid,
                "--output",
                f"/opt/spark/data/benchmarks/phase_c/{RUN_ROOT.name}/grid/{cid}",
                "--iterations",
                "3",
            ]
            log_path = c_out / "spark_submit.log"
            print(f"[WP-D2] Running Spark cell {cid}...", flush=True)
            with log_path.open("w", encoding="utf-8") as lf:
                proc = subprocess.run(cmd, stdout=lf, stderr=subprocess.STDOUT, text=True)
            if proc.returncode != 0:
                raise RuntimeError(f"Spark cell {cid} failed (rc={proc.returncode}); see {log_path}")

        recs = [
            json.loads(line)
            for line in (c_out / "run_records.jsonl").read_text().splitlines()
            if line.strip()
        ]
        measured = [r for r in recs if r["run_type"] == "MEASURED"]
        by_s: dict[str, list[dict[str, Any]]] = {}
        for r in measured:
            by_s.setdefault(r["strategy"], []).append(r)

        def _med(s: str) -> float | None:
            ok = [r["wall_clock_seconds"] for r in by_s.get(s, []) if r["run_status"] == "OK" and r["validation_status"] == "PASS"]
            return statistics.median(ok) if len(ok) == 3 else None

        smj_t = _med("SMJ")
        aqe_t = _med("AQE-Skew")
        fbc_t = _med("Forced-Broadcast")
        zsa_t = _med("Zero-Scan-Advisor")
        zsa_prof = statistics.median([r["profile_wall_seconds"] for r in by_s["Zero-Scan-Advisor"]])
        zsa_choice = by_s["Zero-Scan-Advisor"][0]["chosen_strategy"]
        fbc_status = by_s["Forced-Broadcast"][0]["run_status"]

        valid_times = [t for t in (smj_t, aqe_t, fbc_t) if t is not None]
        oracle_best = min(valid_times)
        regret_vs_oracle = (zsa_t - oracle_best) / oracle_best * 100.0 if zsa_t is not None else None
        regret_vs_aqe = (zsa_t - aqe_t) / aqe_t * 100.0 if (zsa_t is not None and aqe_t is not None) else None
        regret_vs_fbc = (zsa_t - fbc_t) / fbc_t * 100.0 if (zsa_t is not None and fbc_t is not None) else None
        prof_pct = (zsa_prof / zsa_t * 100.0) if zsa_t else None

        row = {
            "cell_id": cid,
            "expected_regime": cm["expected_regime"],
            "zipf": cm["zipf"],
            "dim_mib": cm["dim_mib"],
            "fact_rows": cm["fact_rows"],
            "smj_median_s": smj_t,
            "aqe_skew_median_s": aqe_t,
            "forced_bc_median_s": fbc_t,
            "forced_bc_status": fbc_status,
            "zero_scan_choice": zsa_choice,
            "zero_scan_e2e_median_s": zsa_t,
            "zero_scan_profile_median_s": zsa_prof,
            "profile_overhead_pct": prof_pct,
            "hindsight_oracle_s": oracle_best,
            "regret_vs_oracle_pct": regret_vs_oracle,
            "regret_vs_aqe_skew_pct": regret_vs_aqe,
            "regret_vs_forced_bc_pct": regret_vs_fbc,
        }
        summary_rows.append(row)
        print(
            f"  DONE {cid}: SMJ={smj_t:.2f}s AQE={aqe_t:.2f}s FBC={fbc_t if fbc_t else fbc_status} "
            f"ZSA({zsa_choice})={zsa_t:.2f}s (prof={zsa_prof*1000:.2f}ms, reg_oracle={regret_vs_oracle:+.2f}%)",
            flush=True,
        )

    # 3. Post-hoc architectural ablation on the 6 existing v4 held-out cells
    v4_regret = pd.read_csv(V4_RUN_ROOT / "reports/held_out_advisor_regret.csv")
    v4_ablation = {
        "v4_sampling_advisor_median_profile_s": float(v4_regret["profile_seconds"].median()),
        "v4_sampling_advisor_median_regret_pct": float(v4_regret["relative_regret_vs_fixed"].median() * 100.0),
        "new_zero_scan_median_profile_s": float(statistics.median([r["zero_scan_profile_median_s"] for r in summary_rows])),
        "speedup_factor_profiling": float(
            v4_regret["profile_seconds"].median()
            / max(statistics.median([r["zero_scan_profile_median_s"] for r in summary_rows]), 1e-9)
        ),
    }

    # 4. Evaluate Confirmatory Gates G1, G2, G3
    below = [r for r in summary_rows if r["expected_regime"] == "below_boundary"]
    above = [r for r in summary_rows if r["expected_regime"] == "above_boundary"]
    g1_pass = bool(
        all(r["zero_scan_e2e_median_s"] is not None for r in summary_rows)
        and all(r["forced_bc_status"] == "MEMORY_GUARD_REFUSED" for r in above)
        and all(r["zero_scan_choice"] == "Forced-Broadcast" for r in below)
        and all(r["zero_scan_choice"] == "AQE-Skew" for r in above)
    )
    med_prof_s = statistics.median([r["zero_scan_profile_median_s"] for r in summary_rows])
    med_prof_pct = statistics.median([r["profile_overhead_pct"] for r in summary_rows])
    g2_pass = bool(
        med_prof_s < float(gates["max_profile_seconds"])
        and med_prof_pct < float(gates["max_profile_overhead_pct"])
    )
    med_reg_fbc_below = statistics.median([r["regret_vs_forced_bc_pct"] for r in below])
    med_reg_oracle_all = statistics.median([r["regret_vs_oracle_pct"] for r in summary_rows])
    med_reg_aqe_all = statistics.median([r["regret_vs_aqe_skew_pct"] for r in summary_rows])
    g3_pass = bool(
        med_reg_fbc_below < float(gates["max_regret_vs_forced_bc_below_boundary_pct"])
        and med_reg_oracle_all < float(gates["max_regret_vs_hindsight_oracle_pct"])
        and med_reg_aqe_all <= 0.0
    )

    df = pd.DataFrame(summary_rows)
    df.to_csv(RUN_ROOT / "wp_d2_confirmatory_heldout_summary.csv", index=False)
    report = {
        "protocol_id": spec["protocol_id"],
        "protocol_sha256": actual_sha,
        "v4_vs_v5_profiling_ablation": v4_ablation,
        "confirmatory_6_cell_summary": {
            "median_profile_seconds": med_prof_s,
            "median_profile_overhead_pct": med_prof_pct,
            "below_boundary_4cells_median_regret_vs_forced_bc_pct": med_reg_fbc_below,
            "all_6cells_median_regret_vs_hindsight_oracle_pct": med_reg_oracle_all,
            "all_6cells_median_regret_vs_always_aqe_skew_pct": med_reg_aqe_all,
            "above_boundary_2cells_forced_bc_refused_count": sum(
                r["forced_bc_status"] == "MEMORY_GUARD_REFUSED" for r in above
            ),
            "zero_scan_correct_regime_count": sum(
                (r["expected_regime"] == "below_boundary" and r["zero_scan_choice"] == "Forced-Broadcast")
                or (r["expected_regime"] == "above_boundary" and r["zero_scan_choice"] == "AQE-Skew")
                for r in summary_rows
            ),
        },
        "gates": {
            "G1_zero_failures_and_two_regime_routing": g1_pass,
            "G2_profile_overhead_under_1pct_and_10ms": g2_pass,
            "G3_regret_under_5pct_and_beats_safe_fixed": g3_pass,
            "ALL_GATES_PASS": bool(g1_pass and g2_pass and g3_pass),
        },
        "cells": summary_rows,
        "runtime_seconds": time.perf_counter() - t0,
    }
    (RUN_ROOT / "wp_d2_zero_scan_report.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n"
    )
    # Clean up large temporary synthetic input parquets after hashing & completion
    for p in inputs_dir.glob("*.parquet"):
        p.unlink()
    print("\n=== DETOUR WP-D2 ZERO-SCAN CONFIRMATORY SUMMARY ===")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
