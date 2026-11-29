# Final review — Alternative Paper 5.4

**Review date:** 2026-11-29  
**Outcome:** internal review completed; **not submission-ready and not frozen**. This review checks the repository artifacts and internal consistency. It does not certify external-data completeness, real-time feed availability, or broad research novelty.

## Checklist

| Area | Status | Evidence / blocker |
|---|---|---|
| Literature search scope is documented honestly | **PASS** | `SEARCH_LEDGER.md` records sources, date, exact queries, screening rules, versions and limitations. The work is explicitly a bounded scoping search, not a systematic review. |
| Primary-source comparison for stable top-K | **PASS** | Cohen et al. arXiv v1 §§3, 5.1 and 6; published metadata verified through Crossref/ACM and accepted manuscript landing page at Warwick. Stable top-K and offline aggregate switching budget predate this study. |
| Multistage selection, hotspot forecasting, decision-focused evaluation | **PASS with bounded scope** | Gupta et al. §§1–3, Huang et al. accepted manuscript §3/Algorithms 1–2/§§4.1–4.4, and Elmachtoub–Grigas §§1–5 are compared in `LITERATURE_MATRIX.md` and `LITERATURE_COMPARISON.csv`. |
| Exhaustive/systematic literature review and broad novelty verification | **NEEDS CORRECTION** | Search was single-reviewer and bounded; no exhaustive multi-index search, auditable deduplication, or complete citation chaining. No “first” or new-algorithm claim is permitted. |
| Claim–evidence coverage across the manuscript | **PASS for current claims** | `CLAIM_EVIDENCE.md` maps abstract, introduction, related work, methods, results, discussion, limitations and conclusion. Unverified timezone, feed, completeness and novelty claims are qualified or marked unavailable. |
| May/June chronology and holdout language | **PASS after correction** | `PROTOCOL_HISTORY.md`, frozen manifests, and `CLAIM_EVIDENCE.md`: May was viewed before the corrected June protocol was selected. June is a post-correction temporal evaluation, not an untouched preregistered holdout. |
| Forecast, policy, solver, oracle and bootstrap evidence | **PASS within stored artifacts** | `EVIDENCE_AUDIT.md`; `final_sprint_audit_20261129_01/audit.json`; `bootstrap_recomputed.json`; `oracle_independent_checks.json`; replay manifest. Original O2 schedules are unavailable; the review uses post-hoc replay. |
| Numeric tables and figure consistency | **PASS** | After the paper edits, `audit_manuscript_tables.py` matched all 54 values in the main forecast/policy tables to four-decimal rounding. Figure source manifests are in `final_sprint_figures_20261129_04/` and `june_spatial_20261129_01/`. |
| Internal links and references | **PASS** | Relative links are limited to paper/matrix/source artifacts. Bibliographic metadata were checked against DOI/Crossref or source records; selected contextual citations are not direct baselines. |
| Unit tests and decision/feature checks | **PASS** | After edits: all 8 unit tests passed; `check_decision.py` and `check_features.py` passed. |
| Review package integrity and extracted checks | **PASS** | Package v10 was generated after final edits, ZIP integrity and embedded checksums passed, and unit, decision/feature, and manuscript-table checks passed from a fresh extraction. The external sidecar records the archive SHA-256. |
| Rebuild from raw source using only the review package | **UNAVAILABLE** | Raw TLC/Silver input data are excluded from the package. They are required to rebuild ingestion/panel; source feed completeness is unknown. |
| Provider-verified timezone/DST and origin-time feed availability | **UNAVAILABLE** | Source timestamps are local-naive in the analyzed files; no provider metadata or real-time internal feed evidence is present. Completion-time checks alone do not prove receipt before origin. |
| Operational value, causality, or Manhattan-policy impact | **UNAVAILABLE / out of scope** | No dispatch, unmet demand, wait-time, revenue, driver response, treatment/control, or causal identification data are present. |
| Venue formatting and submission freeze | **NEEDS CORRECTION / NOT DONE** | No venue was supplied; the paper is an internal review draft. Do not label it camera-ready, publication-ready, or frozen. |

## Corrections that affect the research gap and conclusions

1. Cohen et al. already formulate stable top-K and an offline objective equivalent to a total changeout budget. The paper now positions itself as an empirical pickup-zone evaluation with an hourly cap plus daily matched budget; it does not claim algorithmic novelty or superiority.
2. June follows a protocol correction made after May was observed. It is not described as an untouched independent holdout. May F0/F3/F4 original D−1 results remain historical because of completion-time leakage.
3. June F2 P4−P2 is +0.0124 percentage points with a 95% block-bootstrap interval that includes zero; wording is descriptive, not a confirmed realized-coverage gain.
4. Availability of complete historical records at each origin and provider timezone semantics remain assumptions. No production-readiness inference is supported.

## Commands and environment

Final commands and output:

```bash
.venv/bin/python -m unittest discover -s scripts/chapter_05/alternative_paper -p 'test_*.py' -v
.venv/bin/python scripts/chapter_05/alternative_paper/check_decision.py
.venv/bin/python scripts/chapter_05/alternative_paper/check_features.py
.venv/bin/python scripts/chapter_05/alternative_paper/audit_manuscript_tables.py \
  --output data/benchmarks/alternative_pickup_hotspots/final_sprint_audit_20261129_02/manuscript_tables_check.json
```

Review environment: Python 3.12.16; DuckDB 1.5.6; NumPy 2.5.4; pandas 3.0.6; SciPy 1.18.1; scikit-learn 1.9.1; joblib 1.6.0; matplotlib 3.11.2; geopandas 1.2.0. These are observed local versions, not a clean-environment installation test.

## Release record

The prior archive `release/DETOUR_5_4_REVIEW_20261129_v9.zip` was integrity-checked before editing: 202/202 embedded SHA-256 entries matched. It is retained unchanged. Package v10 was generated after final document edits; its ZIP integrity, every embedded checksum, and documented checks from a fresh extraction passed. The external SHA-256 is recorded in `release/DETOUR_5_4_REVIEW_20261129_v10.zip.sha256` to avoid a self-referential checksum inside the package. The new archive is an internal review package only; no final submission freeze is authorized.
