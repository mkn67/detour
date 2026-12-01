# C2 — NYC Integration Test Report

**Run date:** 30/11/2026  
**Environment:** Python 3.15.2, NumPy 2.5.5, pandas 3.0.6, SciPy 1.18.0.

## Test command

```sh
python -m unittest discover -s scripts/chapter_05/alternative_paper/v3 -p 'test_*.py' -v
python -m py_compile scripts/chapter_05/alternative_paper/v3/test_c2_nyc_integration.py
```

Result: **36/36 PASS** in the rerun.

## Integration scope

Three added integration checks verify:

1. Future-label perturbation changes labels but not the forecast F2-R8 field.
2. Two saved NYC exploratory origins retain exactly 10 selected zones per hour
   for each constrained policy artifact.
3. R8 residual replay equals `snapshot_count - F2_R8`, all 61 May/June origins
   contain 24×263 complete keys, and no missing-key fill is used.

The existing suite also covers probability weights, ties, zero totals,
alpha/lambda boundaries, timeout/gap failure, oracle failure, no-lookahead,
weighted tail and exhaustive small fixtures.

## Solver evidence

Saved 11/05 and 21/05 exploratory schedules have 21/21 feasible constrained
schedules in the audit scope. Hindsight primary and tie-break solves have
status 0 and gap zero in the retrospective certificate. This certifies the
saved numerical artifacts under the locked protocol/tolerances; it is not
an external expert solver review or proof for a holdout.

**C2 gate:** **PASS, synthetic and development integration only**.
