# Stage D status — 30/11/2026

## Current gate

- **D1: FROZEN.** Researcher declaration, July–September eligibility decision, descriptive estimand and protocol remain unchanged in the original freeze artifacts.
- **D-EXEC-001: APPROVED.** All stated conditions were checked before target access. Hourly-cap repair restored the frozen constraint and did not alter method objectives or thresholds. Corrected C3b still supports the frozen Nominal MILP selection within development evidence.
- **D2: COMPLETE — locked descriptive evaluation.** 92/92 calendar dates (01/07–30/09/2026) scored for Nominal MILP, Greedy Cap-2, UAS-Q and Fixed gain10. Schedules were committed before scoring; no date exclusions; all hindsight oracles certified.
- **D3: COMPLETE — result synthesis.** See `STAGE_D3_SYNTHESIS.md` and `STAGE_D2_RESULTS.md`.
- **External expert review: PENDING.** No reviewer response is represented as received.

## D2 current result

Nominal MILP pooled coverage is **14,0587%**, Greedy Cap-2 **14,0363%**; primary difference **+0,02241 percentage points** (+13.314 observed pickup records covered). This is descriptive only. The paired daily difference is positive on 71/92 dates and negative on 21/92; do not claim statistical superiority. Median constrained regret is 0,3743 pp for Nominal; oracle certificates passed 92/92. Full metrics, monthly breakdown, feasibility, runtime, checksums and artifact caveat are in `STAGE_D2_RESULTS.md`.

## Integrity and source state

- The frozen D1 protocol and freeze manifest were not modified.
- Code, configuration, raw data and panel hashes are recorded in `data/benchmarks/alternative_pickup_hotspots/v3/stage_d_d2_20261130_01/STAGE_D2_RESULT_MANIFEST.json` (SHA-256: `689e8422aeaaec560a7dd20c4b39a893bb5d086456940d7a52d7fc6db29bdcc8`).
- The pre-score `stage_d_execution_manifest.json` remains unchanged and correctly records that scoring had not occurred **at schedule-commit time**. Final post-score identities are in `STAGE_D2_RESULT_MANIFEST.json`.
- Runner result JSON contains an inherited generic `development` label despite the locked scope. The raw file is preserved; `stage_d2_results_canonical.json` changes metadata labels only and links its source hash.
- D2 is descriptive for the frozen snapshot and assumptions. No statistical superiority, novelty, causal effect or operational-effectiveness claim is made.
