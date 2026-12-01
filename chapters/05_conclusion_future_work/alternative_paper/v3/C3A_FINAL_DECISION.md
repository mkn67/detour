# C3a Final Decision

**Gate:** **NO-GO for joint-day as the primary scenario method**.

Joint-day, independent-cell and zone-shift remain diagnostic controls.
In 61 viewed origins:

- Independent-cell boundary CRPS: 34.9475.
- Joint-day boundary CRPS: 35.0867.
- Joint-day worse in 35/61 origins and better in 26/61.
- Mean paired joint-minus-independent CRPS: +0.1391 pickup/cell-hour.
- Origin bootstrap 95% interval: [-0.0923, 0.3744].
- Seven-block bootstrap 95% interval: [-0.0522, 0.3340].
- Sign test p=0.3057.

Interval-score replay:

- Independent-cell: 241.383.
- Joint-day: 244.300.
- Joint-day is worse in interval score as well.

Denominator differences are explicit: boundary coverage and CRPS use
pair-hour differences, while daily coverage divides by all daily pickups.
The daily result is not a boundary-calibration measure.

Evidence on residual differences shows negative mean, heteroscedasticity,
rank inversion and a weak effective sample size. No common-factor generator
is justified. Coverage-CVaR remains an experimental comparator only.
