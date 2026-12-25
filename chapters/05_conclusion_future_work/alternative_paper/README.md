# Exact Subdeterminants, Complexity, and Certified Frontiers for Budgeted Top-$K$ Selection

Companion publication bundle for *Foundations of Computing and Decision Sciences* (FCDS).

## Layout

- `manuscript/`
  - `main_fcds.tex`, `refs.bib`, `fcds.sty`, `figures/` — single-source LaTeX submission
  - `main_fcds.pdf` — compiled manuscript (27 pages, 0 Overfull `\hbox`)
  - `main_fcds_overleaf.zip` — self-contained Overleaf upload archive
- `notes/`
  - `MATH_SPEC.md` — formal proofs & exact arithmetic notes for Theorems 1–3 and Proposition 1
  - `PRIOR_ART_AUDIT.md` — verified prior-art comparison
  - `EXP1_RESULTS_SUMMARY.md`, `EXP2_RESULTS_SUMMARY.md`, `EXP3_RESULTS_SUMMARY.md` — archived result summaries

Code lives under `../../../scripts/chapter_05/alternative_paper/` and cached/output artifacts live under `../../../data/benchmarks/alternative_pickup_hotspots/`.

> Historical drafts (v2–v8 and review bundles) remain safely recoverable in git tag `v9-fcds-pre-cleanup`.

## Quick Verification

```bash
.venv/bin/python -m unittest discover -s scripts/chapter_05/alternative_paper/verification -p "test_*.py" -v
.venv/bin/python scripts/chapter_05/alternative_paper/verification/verify_b1_exact_matching.py
.venv/bin/python scripts/chapter_05/alternative_paper/verification/verify_b2_subdeterminants.py
.venv/bin/python scripts/chapter_05/alternative_paper/verification/verify_b3_tightness.py
.venv/bin/python scripts/chapter_05/alternative_paper/figures/generate_figures.py
.venv/bin/python scripts/chapter_05/alternative_paper/verification/verify_manuscript.py
```
