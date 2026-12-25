# Alt Paper Codebase — Budgeted Top-$K$ Selection (FCDS)

Clean, self-contained codebase reproducing all theorems, computational benchmarks, statistical analyses, and figures in `chapters/05_conclusion_future_work/alternative_paper/manuscript/main_fcds.pdf`.

## Directory Structure

```text
scripts/chapter_05/alternative_paper/
├── core/
│   ├── chord_cycle_solver.py   # Compact LP, Eisner–Severance chord splitting, Lift-Once DP, Hybrid Exact
│   ├── dag_mcf_exact.py        # Standalone exact integral DAG-MCF (SSP + Johnson potentials)
│   ├── data_loader.py          # Causal hourly loaders (reads data/.../cache/*.parquet)
│   └── stats.py                # Paired circular MBB, Holm–Bonferroni, exact 13-week sign-flip
├── experiments/
│   ├── run_exp1_frontier.py    # Experiment 1: Algorithm 1 vs. persistent HiGHS MILP & scaling
│   ├── run_exp1_hybrid.py      # Experiment 1: serial apples-to-apples Hybrid Exact benchmark
│   ├── run_exp2_shadow.py      # Experiment 2: exact-IP shadow prices & Optimizer's Curse
│   ├── run_exp3_matrix.py      # Experiment 3: 2×3 operational-cost vs. DiagL1 matrix
│   └── run_inference.py        # 5-forecaster spread, Eq. (3) decomposition & Holm inference
├── figures/
│   └── generate_figures.py     # Generates vector PDF Figures 1–3 into manuscript/figures/
└── verification/
    ├── test_solver.py                 # Unit tests: LP↔DAG-MCF, B_5, Theorem 3, data loaders
    ├── verify_b1_exact_matching.py    # Theorem 2 algebraic exact-matching audit (61/61)
    ├── verify_b2_subdeterminants.py   # Theorem 1 det(B_{4m-3})=m exact Fraction audit
    ├── verify_b3_tightness.py         # Theorem 3 tightness & zero-charge separation audit
    └── verify_manuscript.py           # 22-check LaTeX/PDF/numeric cross-check suite
```

## Notes

- All 5 hourly count parquets live under `data/benchmarks/alternative_pickup_hotspots/cache/` (15.15 MB); raw source archives remain under `data/raw_tlc_2025/`, `data/raw_london_2025/`, and `data/raw_yellow/`.
- Legacy main-thesis `scripts/market_layer/` replay helpers are vendored independently under `scripts/market_layer/_legacy_alt_helpers/`.
- Previous exploratory iterations (v2–v8) remain archived in git tag `v9-fcds-pre-cleanup`.
