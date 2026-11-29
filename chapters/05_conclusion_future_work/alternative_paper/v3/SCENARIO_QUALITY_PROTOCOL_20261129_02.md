# Protocol C3 — scenario quality extension (exploratory)

**Frozen before run:** 2026-11-29  
**Run ID:** `scenario_quality_audit_20261129_01`  
**Purpose:** extend the prior joint-day versus independent diagnostic with aggregate/dependence checks, negative controls and random-seed sensitivity. This is a retrospective, exploratory diagnostic, not validation of a policy, calibrated uncertainty, a holdout, or operational availability.

## Input and eligibility

- Sole residual source: `data/benchmarks/alternative_pickup_hotspots/v3/characterization_20261129_01/residual_exploratory.parquet`, SHA-256 `6805930d454f1694eb3be8fbdb9fe1ca1638cc58e90480192dcf222ba902ac1b`. It contains F2 May/June residuals already viewed; 61 origin days, 24 hours, 263 zones, 385,032 rows, no missing values in the required fields.
- Forecast/panel provenance remains that in `characterization_20261129_01/manifest.json`; its input files are historical snapshots, not proof of receipt before origin. Do not infer the origin-time feed from `feature_max_timestamp`.
- Apply only the simulated R8 rule: a residual target day `d` is eligible at origin `o` iff `d + 8 days <= o`; use the most recent 28 eligible whole days. R8 is an assumption, not measured feed arrival. A day with fewer than 28 eligible complete residual days is cold start and is not scored. Expected counts from the previous artifact are 26 scored origins and 35 cold starts; verify them from data.
- For each eligible origin, use the same F2 forecast, zone/hour universe and residual history for each method. Actual labels are used only after ensembles are generated. No model training, no label-based seed/method selection, and no policy optimization.

## Methods, controls and configuration

- `joint_day`: sample one eligible historical day-vector for all hours and zones.
- `independent_cell`: independently sample an eligible historical day for each hour-zone cell. This is a dependence-destroying negative control; it preserves each cell's empirical source distribution but not cross-cell co-movement.
- `zone_shift_control`: sample a common base day and circularly offset the history day index by a fixed zone-specific offset, shared across the 24 hours of that zone. This preserves each zone-hour's finite-history marginal and within-zone daily vector while disrupting synchronized cross-zone dates; it is a second negative control, not a candidate model.
- Generate 100 scenarios per origin, method and seed. Use seed roots `[20261129, 20261209, 20261219]`, with each origin's sorted row index added to the root. Use equal scenario probabilities. Keep seed and sample count common across methods.
- Construct scenario counts as `max(0, F2 + residual)`. Retain raw pre-clipping arrays long enough to report clipped-cell fraction, probability of any clipping, and removed negative mass relative to forecast total. Do not score negative values as counts.

## Metrics

For each origin/method/seed, report:

1. Cell-level marginal q10–q90 coverage and mean width (24 × 263 cells).
2. Whole-day total q10–q90 coverage and width (one total per origin).
3. Hourly aggregate total q10–q90 coverage and width (24 totals per origin).
4. Borough/service-group total q10–q90 coverage and width over the six groups present in the input (`Bronx`, `Brooklyn`, `EWR`, `Manhattan`, `Queens`, `Staten Island`).
5. Normalized finite-ensemble energy score on the full vector, and dependence diagnostics: standard deviation of daily residual totals; mean lag-1 correlation of hourly aggregate residual totals; mean within-hour cross-group correlation. Compare scenario diagnostics to the 28-day eligible history without interpreting small-sample correlations as stable estimates.
6. Clipping fraction/mass, number of scored origins/cold starts, seed-to-seed range. Keep 26 unique origin days as the evaluation sample size; three seed replications are Monte Carlo sensitivity, not 78 independent days.

Publish per-origin, per-method, per-seed metrics. Bootstrap confidence intervals are **not** a gate or primary result because prior AR(1) experiments showed under-coverage. Metrics unavailable because of insufficient variation or group membership are `NA`, not zero.

## Baselines, interpretation and stop criteria

The comparison baseline is `independent_cell`; `zone_shift_control` is a dependence negative control. The prior 100-scenario `joint_scenario_diagnostic_20261129_01` is a reproducibility/context reference, not a baseline selected from outcomes. Report differences descriptively on the same origin/forecast/history/seed roots. Do not pick a method or tune alpha/threshold on May/June.

The nominal marginal interval is q10–q90 (80%); report observed values without claiming calibration. A very wide aggregate interval may contain the total but is not evidence of useful calibration; include width and energy score. If metrics disagree, label scenario quality unresolved. The policy-validation gate is **NO-GO** regardless of a single favorable score unless there is (a) a new, untouched evaluation period and frozen protocol, (b) sufficient validated scenario quality under a stated availability rule, and (c) solver/runtime gates. This run cannot satisfy (a), and R8 cannot satisfy verified feed receipt.

## Missingness and provenance

Fail on duplicate origin-hour-zone keys, non-finite forecast/residual/actual, incomplete 24×263 panels, inconsistent borough mapping, or an input hash mismatch. Do not fill missing values. Record run timestamp, protocol/code/input/lookup hashes, seed roots, versions, counts, output checksums and command. Preserve earlier V2/V3 artifacts unchanged. No C3 NYC policy evaluation is authorized by this protocol.
