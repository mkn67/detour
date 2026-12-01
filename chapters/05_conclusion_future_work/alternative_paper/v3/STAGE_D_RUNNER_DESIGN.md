# Stage D runner design

**State: design only; implementation gate not passed.** D1 scientific settings remain frozen. No July–September data were accessed for this design.

## Components

1. **Point-in-time provider** accepts an origin and frozen source panel. It exposes only the four F2-R8 source days D−14/21/28/35 and residual rows whose label date plus eight days is no later than D. It must return source-date lineage with every forecast/history object. It rejects any same-origin target access.
2. **Schedule builder** receives forecast and eligible residual history, never an actual target matrix. It derives common initialization and Greedy budget, then creates Greedy, Nominal MILP, UAS-Q and Fixed gain10 schedules. It saves canonical input/config hashes, diagnostics, feasibility results, and per-policy schedule checksums in an immutable origin commit.
3. **Target evaluator** is a separate command and process. It accepts only a frozen manifest, committed schedule records, checksums and target-day data. It verifies origin membership and feasibility before scoring. It cannot mutate schedule artifacts.
4. **Oracle evaluator** runs only after the schedule commit. It uses the same universe, K, initialization, cap and daily budget. It records both solver stages and only returns regret when certificate and independent feasibility checks pass.
5. **Chronological coordinator** advances one origin at a time, invokes schedule generation before target evaluation, and exposes a scored day to later origins only after the R8 maturity cutoff permits it.

## Required commit record

Each origin record needs protocol and input hashes, origin date, forecast source dates, residual source dates, forecast hash, common initialization, Greedy-derived budget, method/config hashes, schedule hashes, feasibility audit, solver status/gap/runtime, and a monotonic commit timestamp. The evaluator verifies the frozen period and checksum set before reading that origin's target.

## Current implementation audit

The C3 loader accepts already-built Jan–May and June panels. Its full-development runner hard-codes May–June origins and loads forecast, residual, and actual cubes from one scored-residual artifact before building schedules. Therefore it is unsuitable as the Stage D schedule-first runner. Reuse the audited forecast/policy functions only after wrapping them behind the restricted provider and separating the target read path.
