# Stage D Protocol

**Version:** FROZEN 1, 30/11/2026, after researcher approval. **Mode:** descriptive temporal evaluation. Statistical superiority and operational effectiveness are outside the registered claims. The freeze inventory is STAGE_D_FREEZE_MANIFEST.json.

## Research question and method set

Does Nominal MILP improve realized pickup coverage over Greedy Cap-2 under the same forecast, initialization, hourly switching cap and daily budget?

- Primary method: Nominal MILP/P4.
- Primary comparator: Greedy Cap-2/P2.
- Secondary comparators: UAS-Q q=0.20 and Fixed gain10 as in C3.
- Hindsight reference: constrained hindsight oracle on the same feasible set, only when certified.
- No new algorithm or model is introduced.

## Forecast and data rules

Use the audited F2-R8 implementation. At origin D, average matching zone/hour values from D−14, D−21, D−28, D−35. All four days must exist. Use 28 most recent eligible residual days satisfying d+8 ≤ D, computed using the frozen historical forecast procedure. Missing UAS-Q history is NA. No D−7 forecast lag is used.

Freeze LocationID 1–263, panel construction, timestamp semantics, and source mappings. Verify timezone and DST behavior in the panel builder before freeze. Freeze rules for missing hours/zones, duplicates, invalid values, and zero-total dates. Distinguish genuine zero counts from missing cells.

## Schedule constraints and solver

Choose K=10 zones each hour. Initialize from forecast top-10 at hour 0, ties ascending LocationID. At most two additions per transition. Daily budget equals Greedy Cap-2 churn on the same forecast and initialization. Reset churn each day. Nominal MILP maximizes forecast total then minimizes churn within the C3 objective tolerance.

Verify against C3 and freeze Fixed gain10 threshold 10 forecast units, UAS-Q residual window 28 and q20 same-pair/same-hour residual differences, solver version/options, thread settings, tie-break, timeout 30 seconds per stage, optimal status, absolute and relative gap ≤1e−8, objective tolerance 1e−8. A timeout, missing certificate, infeasible schedule, nonfinite output, or failed independent feasibility audit is a method failure. Preserve failures and do not tune after outcomes.

## Outcomes and analysis

The primary estimand is pooled realized coverage difference in percentage points as defined in PRIMARY_ESTIMAND.md. Report pooled coverage, total and covered pickup counts, daily paired differences, churn, negative-gain, certified regret, runtime, solver status/gap, and failures. Keep pooled and mean-daily quantities separate. All methods use common eligible dates.

PRACTICAL_SIGNIFICANCE_POLICY.md defines threshold handling. STATISTICAL_METHOD_VERIFICATION.md defines whether interval inference is allowed. Descriptive mode makes no statistical-superiority claim.

## Execution safeguards

At each eligible origin, load frozen historical data, generate forecast and schedules, save and hash schedules, then independently check feasibility. Only after schedule artifacts are sealed may the evaluation stage read target labels. Score schedules, compute the constrained hindsight oracle, and save certificates and evaluation artifacts. Apply rolling history updates only under the R8 cutoff.

Stop confirmatory interpretation if leakage, changed feasible set, wrong cutoff, or post-label method/rule changes occur. Preserve attempts and document deviations.

## Freeze acceptance

Mark the manifest FROZEN only after the researcher confirms usage history, period and source are verified, settings are audited against C3, estimand/rules are accepted, uncertainty procedure passes or descriptive mode is accepted, and researcher approval is recorded. Until then the manifest remains DRAFT.
