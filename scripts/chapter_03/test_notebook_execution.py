"""Execute Chapter 3 benchmark notebooks non-interactively in pilot mode."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

DEFAULT_NOTEBOOKS = (
    ROOT / "notebooks/chapter_03/02_benchmark_aggregation_salting.ipynb",
    ROOT / "notebooks/chapter_03/03_benchmark_join_skew.ipynb",
)


def run_notebook_cells(nb_path: Path | str, mode: str = "pilot", keep_outputs: bool = False) -> None:
    resolved = Path(nb_path).resolve()
    if not resolved.is_file():
        raise FileNotFoundError(f"Notebook not found: {resolved}")

    print(f"\n{'='*70}")
    print(f">>> TESTING EXECUTION OF: {resolved} (mode={mode})")
    print(f"{'='*70}")

    old_mode = os.environ.get("BENCHMARK_MODE")
    old_mpl = os.environ.get("MPLBACKEND")
    os.environ["BENCHMARK_MODE"] = mode
    os.environ["MPLBACKEND"] = "Agg"
    try:
        import matplotlib
        matplotlib.use("Agg", force=True)
    except Exception:
        pass
    notebook_runs_dirs = (
        ROOT / "data/benchmarks/notebook_runs",
        ROOT / "data/benchmarks/nd2_plans/notebook_runs",
        ROOT / "data/benchmarks/nd3_plans/notebook_runs",
    )
    existed_before = {d: d.exists() for d in notebook_runs_dirs}

    with resolved.open(encoding="utf-8") as f:
        nb = json.load(f)

    code_cells = [c for c in nb["cells"] if c["cell_type"] == "code"]

    def custom_display(obj):
        print(obj)

    global_ctx = {
        "__name__": "__main__",
        "display": custom_display,
    }

    old_cwd = os.getcwd()
    try:
        os.chdir(resolved.parent)
        for i, cell in enumerate(code_cells):
            source = "".join(cell["source"])
            lines = [
                line
                for line in source.splitlines()
                if not line.strip().startswith(("%", "!"))
            ]
            code_to_exec = "\n".join(lines)
            print(f"--- Executing Cell {i+1}/{len(code_cells)} ---")
            exec(code_to_exec, global_ctx)
        print(f"\n>>> NOTEBOOK {resolved.name} EXECUTED TO COMPLETION SUCCESSFULLY!")
    finally:
        spark_obj = global_ctx.get("spark")
        if spark_obj is not None and hasattr(spark_obj, "stop"):
            try:
                spark_obj.stop()
            except Exception:
                pass
        os.chdir(old_cwd)
        if old_mode is None:
            os.environ.pop("BENCHMARK_MODE", None)
        else:
            os.environ["BENCHMARK_MODE"] = old_mode
        if old_mpl is None:
            os.environ.pop("MPLBACKEND", None)
        else:
            os.environ["MPLBACKEND"] = old_mpl
        if not keep_outputs:
            for d, had in existed_before.items():
                if not had and d.exists():
                    shutil.rmtree(d, ignore_errors=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "notebook",
        nargs="?",
        type=Path,
        default=None,
        help="Path to a specific notebook .ipynb file (default: 02_benchmark_aggregation_salting.ipynb)",
    )
    parser.add_argument("--mode", default="pilot", choices=("pilot", "full"))
    parser.add_argument(
        "--all",
        action="store_true",
        help="Execute both Chapter 3 benchmark notebooks (02 and 03).",
    )
    parser.add_argument(
        "--keep-outputs",
        action="store_true",
        help="Retain temporary data/benchmarks/notebook_runs/ output created during the run.",
    )
    args = parser.parse_args(argv)
    targets = DEFAULT_NOTEBOOKS if args.all else (args.notebook or DEFAULT_NOTEBOOKS[0],)
    for target in targets:
        run_notebook_cells(target, mode=args.mode, keep_outputs=args.keep_outputs)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

