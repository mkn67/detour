#!/usr/bin/env python3
"""Build a standalone, optionally anonymized Artifact Evaluation bundle for the Stable Top-K paper.

Includes ONLY the decision-optimization engine (`stable_topk/`), V3/V4/V5 scripts & proofs,
frozen protocol JSONs/MDs, manuscript LaTeX sources, data downloader, and pinned container/lockfiles
— completely decoupled from parent thesis Spark/Airflow/Podman infrastructure.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import tarfile
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[4]
DEFAULT_OUT = REPO_ROOT / "dist/stable-topk-artifact"

FORBIDDEN_ANON_PATTERNS = (
    re.compile(r"mkn67", re.IGNORECASE),
    re.compile(r"maikynguyen", re.IGNORECASE),
    re.compile(r"/home/kedora", re.IGNORECASE),
)

PUBLICATION_DIR = (
    REPO_ROOT / "chapters/05_conclusion_future_work/alternative_paper/publication_mdm2027"
)
V5_DOCS_DIR = REPO_ROOT / "chapters/05_conclusion_future_work/alternative_paper/v5"
V4_DOCS_DIR = REPO_ROOT / "chapters/05_conclusion_future_work/alternative_paper/v4"
V3_DOCS_DIR = REPO_ROOT / "chapters/05_conclusion_future_work/alternative_paper/v3"
ALT_SCRIPTS_DIR = REPO_ROOT / "scripts/chapter_05/alternative_paper"

ARTIFACT_PYPROJECT = """[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"

[project]
name = "stable-topk-artifact"
version = "0.2.0"
description = "Risk-Aware Stable Top-K Decision Optimization Engine and Artifact Evaluation Package."
readme = "README.md"
requires-python = ">=3.11"
dependencies = [
    "numpy==2.5.4",
    "pandas==3.0.6",
    "scipy==1.18.1",
    "scikit-learn==1.9.1",
    "pyarrow==26.0.0",
    "duckdb==1.5.6",
]

[project.scripts]
stable-topk = "stable_topk.cli:main"

[tool.setuptools.packages.find]
include = ["stable_topk*"]
"""

ARTIFACT_README = """# Stable Top-K Decision Optimization — Artifact Evaluation Package

Standalone artifact for the paper *"When Does Lookahead Matter in Stable Top-K Hotspot Selection? Bottleneck Theory, Estimand Bias, and Shrinkage Swap-Risk Optimization"*.
This bundle isolates the operations-research solver, theoretical proof, frozen protocols, and verification suite without Spark/Airflow dependencies.

## 1. Quick Verification (No External Data Needed)

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-artifact.lock.txt
.venv/bin/pip install --no-deps -e .

.venv/bin/python scripts/verify_all.py --artifact
```

## 2. Reproducing Full 92-Day Experiments

Download NYC TLC 2026 Parquet files with built-in SHA-256 verification (or place pre-exported `compact_panels/` if supplied alongside the Zenodo archive):

```bash
.venv/bin/python scripts/chapter_05/alternative_paper/v5/download_data.py --dataset all
```

Or using Docker:

```bash
docker build -f Dockerfile.artifact -t stable-topk-artifact .
docker run --rm stable-topk-artifact
```

## 3. Key Contents

- `stable_topk/`: Production `SwapRiskOptimizer` (`active_top_n`, timeout fallback to `Greedy Cap-c`) and CLI.
- `scripts/chapter_05/alternative_paper/{decision.py,v3,v4,v5}/`: Certified MILP solver, Proposition 1 audit (`verify_proposition1_bound.py`), Estimand 2 (`run_wp_a2_estimand2.py`), `Swap-Risk MILP` (`run_wp_a3_swap_risk.py`), rolling horizon (`run_wp_a4_rolling_horizon.py`), and Yellow Taxi out-of-domain evaluator (`run_wp_a4_dataset2_yellow.py`).
- `chapters/05_conclusion_future_work/alternative_paper/v5/PROPOSITION_GREEDY_MILP_BOUND.md`: Full 2-step proof of Proposition 1 and Corollaries 1–3.
- `chapters/05_conclusion_future_work/alternative_paper/v5/protocol_*.json`: Exact frozen protocol specifications checked via SHA-256 at runtime.
- `scripts/verify_all.py`: Unified artifact verification entrypoint (`python scripts/verify_all.py --artifact`).
- `Dockerfile.artifact` & `requirements-artifact.lock.txt`: Exact container & pinned dependency lockfile (`Python 3.12`, `SciPy 1.18.1` / HiGHS).
- `manuscript_src/`: IEEE `main.tex` (with Appendix A full proof) and standalone `supplementary_proof.tex`.
"""


def _ignore_junk(_src: str, names: list[str]) -> list[str]:
    ignored = []
    for n in names:
        if n in ("__pycache__", ".pytest_cache", ".DS_Store", "diagnostics") or n.endswith((".pyc", ".pyo")):
            ignored.append(n)
    return ignored


def _copy_tree(src: Path, dst: Path) -> None:
    if not src.exists():
        raise FileNotFoundError(src)
    shutil.copytree(src, dst, ignore=_ignore_junk, dirs_exist_ok=True)


def _scrub_or_verify_anonymous(bundle_dir: Path) -> list[str]:
    """Sanitize path metadata if needed and verify zero personal identifiers remain."""
    leaks: list[str] = []
    for path in sorted(bundle_dir.rglob("*")):
        if not path.is_file():
            continue
        if path.suffix.lower() in (".png", ".pdf", ".parquet", ".xlsx", ".docx", ".npz"):
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for pat in FORBIDDEN_ANON_PATTERNS:
            if pat.search(text):
                leaks.append(f"{path.relative_to(bundle_dir)} matched {pat.pattern}")
    return leaks


def build_bundle(
    output_dir: Path,
    *,
    anonymous: bool = False,
    panels_dir: Path | None = None,
    make_tarball: bool = True,
) -> dict[str, Any]:
    if output_dir.exists():
        shutil.rmtree(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # 1. Core package & root metadata
    _copy_tree(REPO_ROOT / "stable_topk", output_dir / "stable_topk")
    (output_dir / "pyproject.toml").write_text(ARTIFACT_PYPROJECT, encoding="utf-8")
    (output_dir / "README.md").write_text(ARTIFACT_README, encoding="utf-8")
    shutil.copy2(
        PUBLICATION_DIR / "reproducibility_package/requirements-artifact.lock.txt",
        output_dir / "requirements-artifact.lock.txt",
    )
    shutil.copy2(
        PUBLICATION_DIR / "reproducibility_package/Dockerfile.artifact",
        output_dir / "Dockerfile.artifact",
    )
    shutil.copy2(
        PUBLICATION_DIR / "reproducibility_package/LICENSE",
        output_dir / "LICENSE",
    )

    # 2. Decision / V3 / V4 / V5 scripts + standalone verify_all.py
    scripts_dst = output_dir / "scripts/chapter_05/alternative_paper"
    scripts_dst.mkdir(parents=True, exist_ok=True)
    shutil.copy2(REPO_ROOT / "scripts/verify_all.py", output_dir / "scripts/verify_all.py")
    audits_src = ALT_SCRIPTS_DIR / "audits"
    if (audits_src / "check_decision.py").is_file():
        (scripts_dst / "audits").mkdir(parents=True, exist_ok=True)
        shutil.copy2(audits_src / "check_decision.py", scripts_dst / "audits/check_decision.py")
    for fname in ("decision.py", "features.py", "features_available.py"):
        if (ALT_SCRIPTS_DIR / fname).is_file():
            shutil.copy2(ALT_SCRIPTS_DIR / fname, scripts_dst / fname)
    for sub in ("v3", "v4", "v5"):
        _copy_tree(ALT_SCRIPTS_DIR / sub, scripts_dst / sub)

    # 3. Protocols, Proposition 1 proof, and ledger (keep canonical relative path so all V3-V5 tests resolve)
    proto_dst = output_dir / "chapters/05_conclusion_future_work/alternative_paper"
    _copy_tree(V5_DOCS_DIR, proto_dst / "v5")
    _copy_tree(V4_DOCS_DIR, proto_dst / "v4")
    for fname in ("STAGE_D_PROTOCOL.md", "STAGE_D2_RESULTS.md", "STAGE_D3_SYNTHESIS.md"):
        if (V3_DOCS_DIR / fname).is_file():
            (proto_dst / "v3").mkdir(parents=True, exist_ok=True)
            shutil.copy2(V3_DOCS_DIR / fname, proto_dst / "v3" / fname)
    shutil.copy2(
        PUBLICATION_DIR / "FINAL_RESULTS_LEDGER.csv",
        output_dir / "FINAL_RESULTS_LEDGER.csv",
    )

    # 4. Manuscript LaTeX source
    _copy_tree(PUBLICATION_DIR / "manuscript_src", output_dir / "manuscript_src")

    # 5. Optional compact panels (~4-5 MB)
    if panels_dir is not None:
        _copy_tree(panels_dir, output_dir / "compact_panels")

    # In anonymous mode, omit the bundler and DOCX builder and scrub any accidental repo-root / author mentions in docs
    if anonymous:
        for extra_tool in ("v5/build_artifact_bundle.py", "v5/build_alt_paper_manuscript_docx.py"):
            tool_copy = scripts_dst / extra_tool
            if tool_copy.is_file():
                tool_copy.unlink()
        for md_file in output_dir.rglob("*.md"):
            txt = md_file.read_text(encoding="utf-8")
            cleaned = re.sub(r"/home/kedora/[^\s)`\"']+", "<REPO_ROOT>", txt)
            cleaned = re.sub(r"https?://github\.com/mkn67/[^\s)`\"']+", "<ANONYMIZED_REPO_URL>", cleaned)
            cleaned = re.sub(r"\bmkn67\b", "anonymous-author", cleaned)
            if cleaned != txt:
                md_file.write_text(cleaned, encoding="utf-8")
        leaks = _scrub_or_verify_anonymous(output_dir)
        if leaks:
            raise RuntimeError(f"Anonymous bundle failed leak check: {leaks}")

    tar_path: Path | None = None
    if make_tarball:
        suffix = "-anonymous" if anonymous else ""
        tar_path = output_dir.parent / f"{output_dir.name}{suffix}.tar.gz"
        with tarfile.open(tar_path, "w:gz") as tar:
            tar.add(output_dir, arcname=output_dir.name)

    file_count = sum(1 for p in output_dir.rglob("*") if p.is_file())
    total_bytes = sum(p.stat().st_size for p in output_dir.rglob("*") if p.is_file())
    return {
        "bundle_dir": str(output_dir),
        "anonymous": anonymous,
        "file_count": file_count,
        "total_bytes": total_bytes,
        "tarball": str(tar_path) if tar_path else None,
        "tarball_bytes": tar_path.stat().st_size if tar_path and tar_path.is_file() else None,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--anonymous", action="store_true", help="Verify zero author/local-path leaks.")
    parser.add_argument("--panels-dir", type=Path, default=None, help="Optional compact panels directory.")
    parser.add_argument("--no-tarball", action="store_true")
    args = parser.parse_args(argv)
    report = build_bundle(
        args.output.resolve(),
        anonymous=args.anonymous,
        panels_dir=args.panels_dir.resolve() if args.panels_dir else None,
        make_tarball=not args.no_tarball,
    )
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
