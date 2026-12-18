#!/usr/bin/env python3
"""Run repository-wide read-only verification checks across DETOUR and Alt Paper."""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable

ALLOWED_HISTORICAL_LINK_FILES = {
    "chapters/05_conclusion_future_work/alternative_paper/v3/SCENARIO_GATE_DECISION.md",
}


def run_step(name: str, cmd: list[str], *, env_extra: dict[str, str] | None = None) -> tuple[bool, str]:
    import os

    env = os.environ.copy()
    if env_extra:
        env.update(env_extra)
    proc = subprocess.run(cmd, cwd=ROOT, env=env, capture_output=True, text=True)
    ok = proc.returncode == 0
    lines = (proc.stdout + "\n" + proc.stderr).strip().splitlines()
    tail = lines[-1][:140] if lines else ""
    status = "PASS" if ok else f"FAIL(rc={proc.returncode})"
    print(f"[{status}] {name}: {tail}", flush=True)
    if not ok and lines:
        for line in lines[-12:]:
            print(f"    {line}")
    return ok, tail


def check_markdown_links() -> bool:
    pat = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")
    broken: list[tuple[str, str]] = []
    for md in sorted(ROOT.rglob("*.md")):
        rel_path = md.relative_to(ROOT)
        rel = rel_path.as_posix()
        if any(part in rel_path.parts for part in (".venv", ".git", ".kilo")) or rel_path.parts[0] == "data":
            continue
        if rel in ALLOWED_HISTORICAL_LINK_FILES:
            continue
        txt = md.read_text(encoding="utf-8", errors="ignore")
        for _, link in pat.findall(txt):
            if link.startswith(("http://", "https://", "mailto:", "#")):
                continue
            target = link.split("#", 1)[0]
            if not target:
                continue
            if not (md.parent / target).resolve().exists():
                broken.append((rel, link))
    if broken:
        print(f"[FAIL] Markdown links ({len(broken)} broken):", flush=True)
        for rel, link in broken[:20]:
            print(f"    {rel} -> {link}")
        return False
    print("[PASS] Markdown links: 0 broken links across active docs and READMEs", flush=True)
    return True


def check_docx_deliverables() -> bool:
    targets = (
        ROOT / "docs/deliverables/BigData_thesis_final.docx",
        ROOT / "docs/deliverables/ALT_PAPER_FULL_REPORT_V2_V5.docx",
        ROOT
        / "chapters/05_conclusion_future_work/alternative_paper/publication_mdm2027/ALT_PAPER_MANUSCRIPT_MDM2027_V5.docx",
    )
    for path in targets:
        if not path.is_file():
            print(f"[FAIL] Missing deliverable DOCX: {path.relative_to(ROOT)}")
            return False
        with zipfile.ZipFile(path) as zf:
            corrupt = zf.testzip()
            if corrupt is not None:
                print(f"[FAIL] Corrupt DOCX {path.relative_to(ROOT)} at {corrupt}")
                return False
    print(f"[PASS] DOCX ZIP integrity: {len(targets)}/{len(targets)} OK", flush=True)
    return True


def run_artifact_mode() -> int:
    """Run standalone checks inside the decoupled Stable Top-K Artifact Evaluation bundle."""
    env_th = {"OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1"}
    checks: list[tuple[str, list[str], dict[str, str] | None]] = [
        ("Syntax compileall (stable_topk, scripts)", [PY, "-m", "compileall", "-q", "stable_topk", "scripts"], None),
        ("Market SDK Unit Tests (stable_topk)", [PY, "-m", "unittest", "discover", "-s", "stable_topk/tests", "-p", "test_*.py", "-v"], None),
        ("Methodology & Identity Tests (v4)", [PY, "-m", "unittest", "discover", "-s", "scripts/chapter_05/alternative_paper/v4", "-p", "test_*.py", "-v"], env_th),
        ("Swap-Risk, Rolling & Zero-Shot Tests (v5)", [PY, "-m", "unittest", "discover", "-s", "scripts/chapter_05/alternative_paper/v5", "-p", "test_*.py", "-v"], env_th),
        ("Frontier Invariance Tests (v6)", [PY, "-m", "unittest", "discover", "-s", "scripts/chapter_05/alternative_paper/v6", "-p", "test_*.py", "-v"], env_th),
        ("W1-DRO & Multiplicative-Shock Tests (v7)", [PY, "-m", "unittest", "discover", "-s", "scripts/chapter_05/alternative_paper/v7", "-p", "test_*.py", "-v"], env_th),
        ("Decision Determinism & Constraint Check", [PY, "scripts/chapter_05/alternative_paper/audits/check_decision.py"], None),
        ("CLI Serving SLA Quick Benchmark", [PY, "-m", "stable_topk.cli", "benchmark-sla", "--trials", "2"], None),
    ]
    if (ROOT / "data/benchmarks/alternative_pickup_hotspots/v5/wp_a5_prop1_verification/wp_a5_prop1_summary.json").is_file():
        checks.append(
            ("Proposition 1 Numerical Bound (368 instances)", [PY, "scripts/chapter_05/alternative_paper/v5/verify_proposition1_bound.py", "--verify-only"], None)
        )
    all_ok = True
    for name, cmd, env_extra in checks:
        ok, _ = run_step(name, cmd, env_extra=env_extra)
        all_ok = all_ok and ok
    print("=" * 72)
    print(f"ARTIFACT EVALUATION VERIFICATION: {'ALL PASSED' if all_ok else 'FAILURES DETECTED'}")
    return 0 if all_ok else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--artifact",
        action="store_true",
        help="Run only standalone Stable Top-K Artifact Evaluation checks (no Spark/Ch.2 DuckDB required).",
    )
    parser.add_argument(
        "--with-spark",
        action="store_true",
        help="Also execute live Spark Chapter 3 pilot notebooks 02 and 03 headless.",
    )
    args = parser.parse_args(argv)
    if args.artifact:
        return run_artifact_mode()

    checks: list[tuple[str, list[str], dict[str, str] | None]] = [
        ("Syntax compileall (scripts, stable_topk, analytics)", [PY, "-m", "compileall", "-q", "scripts", "stable_topk", "analytics"], None),
        (
            "Market SDK Unit Tests (stable_topk)",
            [PY, "-m", "unittest", "discover", "-s", "stable_topk/tests", "-p", "test_*.py", "-v"],
            None,
        ),
        (
            "Market Analytics Unit Tests (analytics)",
            [PY, "-m", "unittest", "discover", "-s", "analytics/tests", "-p", "test_*.py", "-v"],
            None,
        ),
        (
            "Market Layer Methodology Tests (WP-AS1 anti-leakage)",
            [PY, "-m", "unittest", "discover", "-s", "scripts/market_layer", "-p", "test_*.py", "-v"],
            None,
        ),
        (
            "Ch.3 Zero-Scan & Proxy Unit Tests",
            [PY, "-m", "unittest", "discover", "-s", "scripts/chapter_03", "-p", "test_*.py", "-v"],
            None,
        ),
        (
            "Alt Paper V2 Unit Tests",
            [PY, "-m", "unittest", "discover", "-s", "scripts/chapter_05/alternative_paper", "-p", "test_*.py", "-v"],
            {"OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1"},
        ),
        (
            "Alt Paper V3 Unit Tests",
            [PY, "-m", "unittest", "discover", "-s", "scripts/chapter_05/alternative_paper/v3", "-p", "test_*.py", "-v"],
            {"OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1"},
        ),
        (
            "Alt Paper V4 Unit Tests",
            [PY, "-m", "unittest", "discover", "-s", "scripts/chapter_05/alternative_paper/v4", "-p", "test_*.py", "-v"],
            {"OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1"},
        ),
        (
            "Alt Paper V5 Unit Tests",
            [PY, "-m", "unittest", "discover", "-s", "scripts/chapter_05/alternative_paper/v5", "-p", "test_*.py", "-v"],
            {"OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1"},
        ),
        (
            "Alt Paper V6 Unit Tests",
            [PY, "-m", "unittest", "discover", "-s", "scripts/chapter_05/alternative_paper/v6", "-p", "test_*.py", "-v"],
            {"OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1"},
        ),
        (
            "Alt Paper V7 Unit Tests",
            [PY, "-m", "unittest", "discover", "-s", "scripts/chapter_05/alternative_paper/v7", "-p", "test_*.py", "-v"],
            {"OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1"},
        ),
        ("Ch.2 DuckDB Filter Audit", [PY, "scripts/chapter_02/02c_audit_filter_duckdb.py"], None),
        ("Ch.2 Congestion Fee Audit", [PY, "scripts/chapter_02/audit_cbd_congestion_fee.py"], None),
        ("Ch.2 Zone Boundary Audit", [PY, "scripts/chapter_02/02b_zone_boundary_check.py"], None),
        (
            "Ch.3 Track1 Event Audit (held_out)",
            [
                PY,
                "scripts/chapter_03/track1_v4/audit_track1_spark_events.py",
                "--run-root",
                "data/benchmarks/phase_c/track1_v4_20261204T073741Z",
                "--split",
                "held_out",
            ],
            None,
        ),
        ("Alt Paper check_decision", [PY, "scripts/chapter_05/alternative_paper/audits/check_decision.py"], None),
        ("Alt Paper check_features", [PY, "scripts/chapter_05/alternative_paper/audits/check_features.py"], None),
        ("Alt Paper check_forecasts", [PY, "scripts/chapter_05/alternative_paper/audits/check_forecasts.py"], None),
        ("Alt Paper audit_pooled_scores", [PY, "scripts/chapter_05/alternative_paper/audits/audit_pooled_scores.py"], None),
        ("Alt Paper audit_forecast_scores", [PY, "scripts/chapter_05/alternative_paper/audits/audit_forecast_scores.py"], None),
        ("Alt Paper audit_sprint_evidence", [PY, "scripts/chapter_05/alternative_paper/audits/audit_sprint_evidence.py"], None),
        ("Alt Paper audit_manuscript_tables", [PY, "scripts/chapter_05/alternative_paper/audits/audit_manuscript_tables.py"], None),
        ("Alt Paper audit_oracle_replay (--verify-only)", [PY, "scripts/chapter_05/alternative_paper/audits/audit_oracle_replay.py", "--verify-only"], None),
        ("Alt Paper verify_oracle_schedules", [PY, "scripts/chapter_05/alternative_paper/audits/verify_oracle_schedules.py"], None),
        ("Alt Paper V3 review_saved_oracle", [PY, "scripts/chapter_05/alternative_paper/v3/review_saved_oracle.py"], None),
        ("Alt Paper V3 audit_r8_development", [PY, "scripts/chapter_05/alternative_paper/v3/audit_r8_development.py"], None),
        ("Alt Paper V3 audit_two_day_hindsight_oracle", [PY, "scripts/chapter_05/alternative_paper/v3/audit_two_day_hindsight_oracle.py"], None),
        ("Alt Paper V3 audit_gap_diagnostic", [PY, "scripts/chapter_05/alternative_paper/v3/audit_gap_diagnostic.py"], None),
        ("Alt Paper V3 audit_c3b_hourly_cap_regression", [PY, "scripts/chapter_05/alternative_paper/v3/audit_c3b_hourly_cap_regression.py", "--verify-only"], None),
        ("Alt Paper V3 audit_scenario_quality", [PY, "scripts/chapter_05/alternative_paper/v3/audit_scenario_quality.py"], None),
        (
            "Alt Paper V5 Proposition 1 Numerical Bound (368 instances)",
            [PY, "scripts/chapter_05/alternative_paper/v5/verify_proposition1_bound.py", "--verify-only"],
            None,
        ),
    ]

    if args.with_spark:
        checks.append(
            ("Ch.3 Live Spark Notebooks 02+03", [PY, "scripts/chapter_03/spatial_and_viz/test_notebook_execution.py", "--all"], None)
        )

    all_ok = True
    for name, cmd, env_extra in checks:
        ok, _ = run_step(name, cmd, env_extra=env_extra)
        all_ok = all_ok and ok

    all_ok = check_markdown_links() and all_ok
    all_ok = check_docx_deliverables() and all_ok

    print("=" * 72)
    print(f"FINAL REPOSITORY VERIFICATION: {'ALL PASSED' if all_ok else 'FAILURES DETECTED'}")
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
