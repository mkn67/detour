# Clean-room D1–D5 report

**Artifact:** `main_fcds.tex`, a single authored LaTeX source with local bibliography, local FCDS style, and generated vector figure. **Audit date:** 2026-12-21. **Scope:** frozen C1+C2 manuscript with C3 reported as Exploratory / Post-hoc.

## D1 — Freeze and input provenance

- Protocol file SHA-256 observed: `f26b9dd91ce36cb8bb3c994ef01f51439f3e1f83daafc9633f0ea60d210e427f`, matching the supplied frozen value.
- G1 input manifest records 61 Tuning days per service, a 60-second per-call/day/configuration wall-clock limit, `g_opt` tolerance `1e-8`, and `benchmark_or_q3_2025_read=false`.
- G2 Tuning summary records 2026-05-01 through 2026-06-30 only, 61 days/service, and `benchmark_or_q3_2025_read=false`.
- G4 output manifest has 60 listed files. Recomputed byte counts and SHA-256 values matched all 60 entries. The manifest's protocol SHA matches the protocol file. No experiment was run by the manuscript checks.

## D2 — Table reproduction

Command: `.venv/bin/python scripts/chapter_05/alternative_paper/v8/verify_manuscript_tables.py`

**PASS: 158 numeric/table checks, 0 failures.** The checker reads G1 solver summaries, G2 master/contrast/outer-bound outputs, G4 daily and inference outputs, the G4 estimand summary and London summary JSON. It checks displayed tokens inside their labeled LaTeX table, not merely anywhere in the manuscript. It recomputes pooled New York coverage from selected and total pickups, rather than averaging daily percentages. The LP/IP witness and determinant are also cross-checked against the mathematical audit file; that witness is an algebraic audit artifact rather than a G1/G2/G4 data row.

## D3 — Editorial and claim lint

Command: `.venv/bin/python scripts/chapter_05/alternative_paper/v8/audit_manuscript_lint.py --venue fcds`

**PASS: 15 checks, 0 failures.** Checks cover forbidden internal labels, overclaim terms, Unicode dash use, citation resolution, fixed-fee/scale wording, pooled coverage terminology, separate units for swaps/churn/compute/gap, image alt text and monochrome distinction, long unbreakable `texttt` strings, declarations, C3 evidence tier, and the prohibition on inferring NP-hardness from a non-TU matrix or LP gap.

## D4 — Compilation and layout

The official FCDS archive at `https://fcds.cs.put.poznan.pl/FCDS/Files/fcds.zip` was fetched successfully (HTTP 200; 1,383 bytes). It contains `fcds.sty`, copied to this directory. Archive SHA-256: `537209a76c1965e9de4652b50a4aa98f513dc95c77e3991fc2a1786ea09f65c6`; style SHA-256: `5b76281d0f1a31c5263a0a342d684cba04ab25ec52e929cd8fe5841dcf863a25`.

**PDF compilation was not performed.** `pdflatex`, `latexmk`, `tectonic`, and `bibtex` are unavailable in this environment. Consequently there is no PDF, page count, visual inspection, or compiled-log check for `Overfull \\hbox`. The requested 18–22 page target and the journal's 28-page ceiling remain unverified. Vector SVG and PDF figure files exist; their placement in a compiled paper has not been inspected.

## D5 — References, declarations, and claim boundary

All citation keys used by the manuscript resolve in `refs_fcds.bib`. `plainnat` is selected to produce numeric bracket citations with alphabetic bibliography sorting. The bibliography contains all five compared prior-art groups and references for network flows/TU, Wasserstein DRO, block resampling, NYC TLC records, and TfL data. Bampis–Escoffier–Teiller 2019 and 2022, and Cai–Sha–Wong 2001 entries were checked against publisher/institutional bibliographic records. The exact assumption-level relation to those papers remains cautiously described; a full-text prior-art review is still needed before asserting a precise gap.

The manuscript explicitly says that pickups are not revenue, causal utility, or unmet demand; it reports no causal interpretation. It distinguishes exact unrestricted-support supremum equality from attainment, restricted-support feasibility from outer bounds, and the risk branch from confirmatory evidence. Named author, postal affiliation, funding/COI confirmations, public repository URL, and prior-submission status are intentionally left for the authors to verify.

## Gate result

D1–D3 and the source/bibliography portions of D5 pass. D4 is **NOT RUN** because no TeX toolchain is installed. The manuscript is **not yet ready for submission** until authors verify the placeholders and submission history, finish full-text prior-art checking, compile and inspect the PDF, and confirm the final page count and layout.
