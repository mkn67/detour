# C3a — Root-Cause Analysis

**Scope:** 61 R8 development origins in May/June 2026.  
**Finding:** joint-day is not shown to improve boundary CRPS in this sample.

## Evidence table

| Issue | Evidence | Hypothesis | Test/conclusion |
|---|---|---|---|
| Residual bias | May/June mean residual -0.874 overall; month mean -0.375 May and -1.389 June | A modest negative mean can shift aggregate totals | Not sufficient to explain dependence behavior; clipping and total-bias effects remain separate. |
| Heteroscedasticity | Forecast decile residual SD rises from 5.449 to 64.140 as forecast level rises | Error scale depends on demand level | Supported descriptively. Cannot infer a single variance model or claim calibration. |
| Hour and zone bias | Hour means range -5.193 to +3.042; zone and borough strata remain heterogeneous | Hour/zone composition may dominate | Descriptive only; no paired control establishes causality. |
| Common shocks | Median zone-to-hour-common-mean correlation 0.455; first row-centered PCA component 17.73% variance | Common demand shock may exist | Evidence supports testing a common factor, but does not prove it is the causal mechanism. |
| Differential residual around Top-K | Rank 8–10 minus rank 11–13 residual mean -0.217, SD 39.543, q10/q90 -39.975/+39.533 | Boundary differences are noisy, and rank membership changes each hour | Negative mean is near zero relative to SD; joint factor benefit is not established. |
| Rank inversion | Boundary CRPS independent 34.9475 vs joint 35.0867; joint better in 26/61 days | Dependence capture may trade aggregate coverage for boundary accuracy | Joint-day is worse in 35/61 days and mean paired difference is +0.139 pickup/cell-hour. |
| Temporal drift | Month residual means differ; lag-1 daily residual autocorrelation 0.444 | Rolling composition/drift may reduce effective history | Effective independent-origin estimate is about 23.49 if a simple AR(1)-style lag-1 formula is applied. This is descriptive, not a confirmatory CI. |
| Clipping | Archived scenario report: negative raw cell fraction about 1.34%, negative mass about 0.09% of forecast | Truncating negative scenario draws changes totals and variance | Joint daily width falls from 80.413 to 79.356; raw/clipped dependence was not independently replayed. |
| Dependence | Joint within-hour group correlation 0.5765, independent near -0.0001, zone-shift -0.0288 | Joint resampling preserves more dependence but may not preserve the top-K boundary | The positive dependence diagnostic does not translate to lower boundary CRPS. |
| Effective sample size | 61 development origins, three seed roots, but seeds share the same origins | Three seeds add sensitivity, not independent days | With lag-1 autocorrelation 0.444, simple effective n is approximately 23.5 origins. |
| Residual availability | 61 origins have complete 24×263 keys; 6312 residual keys per origin | R8 availability can be internally consistent | R8 is a simulated rule; it is not feed receipt or upstream completeness evidence. |
| Denominator | The daily interval denominator is total actual pickups; boundary CRPS uses sign differences for 216 pair-hours | The metrics answer different questions | High aggregate coverage with wide interval does not imply good boundary calibration or policy value. |
| Forecast/residual consistency | F2-R8 and residual replay use the same origin/cutoff in the development run | Availability mismatch should not remain | Code/test checks 24×263 complete origins and same-weekday lags; no verified external receipt timestamp. |

## Hypothesis decomposition

`e[z,t] = g[t] + u[z,t]` remains plausible because a common zone-hour
residual factor is present. However, the boundary result does not support
claiming that subtracting a common factor improves differential uncertainty.
The mean Top-K differential is too small relative to residual SD, and joint-day
does not improve CRPS.

## Decision

Do not add a common-factor scenario generator to the candidate set now.
Continue to collect evidence only as a development diagnostic. The negative
finding is valid and should be reported rather than represented as calibration.

**C3a:** **PARTIAL**; dependence modeling not justified for policy use.
