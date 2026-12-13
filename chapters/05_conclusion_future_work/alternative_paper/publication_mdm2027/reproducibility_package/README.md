# WP6 — Reproducibility & Audit Package Index (`reproducibility_package/`)

**Target Venue:** IEEE MDM 2027 (Research Track — Experimental Insights & Reproducibility Alignment)  
**Verified Automated Tests:** `84 / 84 PASS` (`8/8` V2 + `56/56` V3 + `10/10` V4 + `10/10` V5).

---

## 1. Core Scripts & Entrypoints (Relative to Repo Root)

| Component | Script / Protocol Path | Purpose |
| :--- | :--- | :--- |
| **Core Selection & Certified MILP** | [decision.py](../../../../../scripts/chapter_05/alternative_paper/decision.py), [decision_certified.py](../../../../../scripts/chapter_05/alternative_paper/v3/decision_certified.py) | `Greedy Cap-c` and 2-stage certified `Nominal MILP` (`gap <= 1e-8`, `|val-bound| <= 1e-8`) |
| **Exploratory Switching Heuristics** | [uas_q.py](../../../../../scripts/chapter_05/alternative_paper/v3/uas_q.py) | `UAS-Q` (28-day PIT residual pair quantile) and `Fixed-Gain` |
| **Stage D2 Schedule-First Runner** | [stage_d_runner.py](../../../../../scripts/chapter_05/alternative_paper/v3/stage_d_runner.py) | Locked chronological evaluation under `D-EXEC-001` commitment hashing |
| **V4 D2 Post-Hoc Diagnostics** | [analyze_d2_diagnostics.py](../../../../../scripts/chapter_05/alternative_paper/v4/analyze_d2_diagnostics.py) | 13-block exact sign-flip + Holm, MBB (`L=2,3`), calendar exclusion, core Zone `61` split |
| **V4 `3A`/`3B` Robustness Runner** | [run_v4_robustness.py](../../../../../scripts/chapter_05/alternative_paper/v4/run_v4_robustness.py), [r8_forecast_grid.py](../../../../../scripts/chapter_05/alternative_paper/v4/r8_forecast_grid.py) | `F1-R8-lag14`, `F2-R8`, walk-forward `F4-R8`; `3A` (`K × Cap`); `3B` fixed-budget sensitivity |
| **V4 Summary & Audit Generator** | [summarize_v4_robustness.py](../../../../../scripts/chapter_05/alternative_paper/v4/summarize_v4_robustness.py) | Produces `3a_*` and `3b_*` CSV tables & SHA-256 `analysis_manifest.json` |
| **V5 Estimand-2, Swap-Risk, Ablations & Yellow** | [run_wp_a2_estimand2.py](../../../../../scripts/chapter_05/alternative_paper/v5/run_wp_a2_estimand2.py), [swap_risk_milp.py](../../../../../scripts/chapter_05/alternative_paper/v5/swap_risk_milp.py), [run_wp_a3_swap_risk.py](../../../../../scripts/chapter_05/alternative_paper/v5/run_wp_a3_swap_risk.py), [run_wp_a4_dataset2_yellow.py](../../../../../scripts/chapter_05/alternative_paper/v5/run_wp_a4_dataset2_yellow.py), [run_wp_a6_c2_ablation.py](../../../../../scripts/chapter_05/alternative_paper/v5/run_wp_a6_c2_ablation.py) | Estimand-2 DiD, L1 Shrinkage `Swap-Risk MILP`, 92-day rolling, pre-locked zero-shot Dataset #2 Yellow Taxi, C2 ablations & C5 zone audit |
| **Artifact, Tables & Figures** | [build_artifact_bundle.py](../../../../../scripts/chapter_05/alternative_paper/v5/build_artifact_bundle.py), [regen_manuscript_tables.py](../../../../../scripts/chapter_05/alternative_paper/v5/regen_manuscript_tables.py), [plot_manuscript_figures.py](../../../../../scripts/chapter_05/alternative_paper/v5/plot_manuscript_figures.py) | Standalone anonymized tarball + SHA-256 downloaders, pinned [requirements-artifact.lock.txt](requirements-artifact.lock.txt), [Dockerfile.artifact](Dockerfile.artifact), MIT [LICENSE](LICENSE), LaTeX auto-tables & 3 manuscript figures |

---

## 2. Canonical Data Manifests & Verification Commands

```bash
# 1. Regenerate & verify manuscript tables from JSON manifests (zero hand-typed numbers)
make regen-tables && make check-tables

# 2. Run all unit & protocol hash tests
.venv/bin/python -m unittest discover -s scripts/chapter_05/alternative_paper/v4 -p 'test_*.py' -v
.venv/bin/python -m unittest discover -s scripts/chapter_05/alternative_paper/v5 -p 'test_*.py' -v

# 3. Build clean & anonymized standalone artifact bundles
make build-artifact && make build-artifact-anon

# 4. Run full repository verification
make test && make verify
```

### Canonical Output Artifacts
- **Locked Stage D2 (`92` days, `368` rows, `92/92` oracles):** `data/benchmarks/alternative_pickup_hotspots/v3/stage_d_d2_20261130_01/STAGE_D2_RESULT_MANIFEST.json`
- **V4 D2 Diagnostics (`13` blocks, Holm, Calendar, Core):** `data/benchmarks/alternative_pickup_hotspots/v4/d2_diagnostics_20261207_01/analysis_manifest.json`
- **V4 `3A` (`1,377/1,377` certified MILPs):** `data/benchmarks/alternative_pickup_hotspots/v4/robustness_20261207_02/`
- **V4 `3B` (`459/459` certified MILPs, `153/153` oracles):** `data/benchmarks/alternative_pickup_hotspots/v4/robustness_20261207_03/analysis/analysis_manifest.json`
- **V5 `WP-A6` C2 Ablations & C5 Zone Audit:** `data/benchmarks/alternative_pickup_hotspots/v5/wp_a6_posthoc_ablations/wp_a6_c2_ablation_summary.json`

---

## 3. Pre-Submission Archive Checklist (`WP6`)

- [x] Verify official IEEE MDM 2027 CFP deadline (`2027-01-25 AoE`, Hamilton, New Zealand) and live Scopus Sources record for *Proceedings - IEEE International Conference on Mobile Data Management* (ISSN `1551-6245` / e-ISSN `2375-0324`).
- [x] Generate all 3 publication figures (`fig1_d2_weekly_blocks`, `fig2_v4_3a_3b`, `fig3_pareto_frontier`), MIT [LICENSE](LICENSE), pinned env ([requirements-artifact.lock.txt](requirements-artifact.lock.txt), [Dockerfile.artifact](Dockerfile.artifact)), AI Tool Disclosure (`Acknowledgments`), and anonymized standalone bundle (`dist/`).
- [ ] Compile `manuscript_src/main.tex` with `IEEEtran.cls` (`pdflatex` + `bibtex` via Overleaf) and confirm **≤ 10 pages excluding references**.
- [ ] Fill out final author names/affiliations in `manuscript_src/main.tex` before camera-ready upload and deposit standalone tarball on Zenodo for archival DOI.
