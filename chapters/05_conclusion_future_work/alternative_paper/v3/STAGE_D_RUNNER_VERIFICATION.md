# Stage D runner and D2 verification

**Updated:** 30 November 2026  
**D-EXEC-001:** APPROVED.  
**D2:** COMPLETE, locked descriptive evaluation of 01 July–30 September 2026.

## Pre-D2 implementation and regression gates

| Requirement | Evidence | Result |
|---|---|---|
| Frozen scientific protocol preserved | `STAGE_D_PROTOCOL.md` fingerprint in Amendment 001; freeze files unchanged | PASS |
| Point-in-time inputs | Forecast source dates and feature timestamp checked; residual history filtered by frozen 8-day availability lag | PASS on development fixtures |
| Holdout-shaped path tested before approval without real targets | Synthetic fixture and fabricated July–September window | PASS |
| Schedule generation isolated from same-origin labels | Test blocks `provider.actual` during generation; future-label perturbation does not change forecast/history commitments | PASS |
| Schedule-first commitment | Per-origin schedule hashes and commitment digest; tampered commitment rejected | PASS |
| Missing-data behavior | Incomplete residual-history date excluded, not imputed as zero; target missingness explicit | PASS on fixtures |
| Pooled primary estimand | Pickup-weighted pooled contrast independently recomputed; test distinguishes it from daily unweighted mean | PASS |
| Hourly-cap remediation | 244 policy-origin replays; 242 affected; 937 legacy violations; corrected outputs obey cap 2 | PASS; original schedule arrays unavailable, so legacy replay was checked against archived metrics |
| Solver verification | Status and objective gaps checked for primary and tie-break; non-optimal mock rejected | PASS |
| Automated checks before approval | Runner 14/14, UAS/cap 4/4, panel-builder 2/2; compile PASS | PASS |

## D2 execution audit

- Schedule-first generation committed 92/92 calendar origins before scoring. No generation exclusions.
- Evaluation scored 92/92 dates for all four frozen policies; 368/368 policy-date records; no target exclusions; common denominator 59,409,097.
- Independently rechecked schedule checksums and feasibility: 368/368 valid, maximum two additions per hourly transition, no daily-budget violation.
- Nominal schedule solver certificates: 92/92. Constrained hindsight oracle certificates: 92/92; optimal status and all stored gap values within the frozen `1e-8` tolerance (serialized oracle primary and secondary gaps are zero).
- Raw July–September checksums, panel checksum, panel manifest, code hashes, configuration hash, protocol hash, D1 freeze hash and amendment hash match the recorded D2 manifests.
- D2 result: Nominal MILP–Greedy Cap-2 pooled coverage difference +0.02241 percentage points (+13,314 observed pickup records covered); descriptive only. See `STAGE_D2_RESULTS.md`.

## Artifact-label note

The frozen runner's output schema retained generic `development` labels in two metadata fields when the locked July–September evaluator ran. The same immutable output records locked holdout scope and the correct D2 window in its schedule commitment. The raw result was preserved; `stage_d2_results_canonical.json` normalizes only those metadata fields, links the raw SHA-256, and does not alter scored metric values. The pre-score execution manifest remains unchanged and represents the state before evaluation, not after it.

## Scope boundary

D2 is a descriptive evaluation on the frozen snapshot and simulated R8 availability rule. It does not establish source-feed timing/completeness, statistical superiority, novelty, causal impact or operational effectiveness. External expert review remains PENDING. For full outputs, see `STAGE_D2_RESULTS.md`, `STAGE_D3_SYNTHESIS.md` and `STAGE_D2_EXECUTION_MANIFEST.json`.
