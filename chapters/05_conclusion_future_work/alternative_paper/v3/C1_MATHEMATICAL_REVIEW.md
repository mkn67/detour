# C1 — Mathematical Review

**Ngày:** 30/11/2026  
**Scope:** Alternative Paper 5.4, formulation hiện có.  
**Reviewer:** self-review by the implementation agent. This is not an independent expert review.

## 1. Coverage-CVaR

For normalized coverage `C_s(x)`, probabilities `p_s`, tail probability `alpha`,
and risk weight `lambda`, maximize
`(1-lambda) sum_s p_s C_s(x) + lambda LCVaR_alpha(C(x))`.
The lower-tail CVaR linearization is dual in coverage. The implementation
rejects nonpositive scenario totals, positive/finite probabilities not summing
to one, invalid alpha/lambda, and nonfinite inputs. Discrete nonuniform
probabilities are handled as probability mass, not rounded scenario counts.

## 2. Regret-CVaR

For each scenario, `C*_s = max_{u in X} C_s(u)` and
`R_s(x)=C*_s-C_s(x)`. The comparator minimizes
`(1-lambda) sum_s p_s R_s(x)+lambda UCVaR_alpha(R(x))`.
The scenario oracle uses the same feasible set `X`; the realized-label
hindsight oracle is evaluation-only and must not define scenario coverage.
Oracle solves require proven status/gap. Incumbent solutions are not reported
as optimal after timeout or failed certificate.

## 3. Feasible set and boundaries

`X` fixes `T=24`, `K=10`, initial top-K, an hourly cap of at most two additions,
and a daily budget computed before target labels. The implementation also
checks exactly K selections and rejects invalid cap/budget/initial values.
Alpha is a tail probability in `(0,1]`; lambda is in `[0,1]`.
Zero-total scenarios are undefined and fail closed. Tie handling is
deterministic in objective tolerance and rank, but a final tied schedule is
solver-dependent and is not canonical across solver versions.

## 4. Equivalence and counterexamples

If `lambda=0` and scenario oracle coverage `C*_s` is constant over decisions
within `X`, expected regret and expected coverage have the same arg-optimal
set. This is an algebraic equivalence for a fixed feasible set, not a theorem
about realized pickups or a holdout population.

The tail counterexample in `C1_FORMULATION.md` uses:
`A=(0.4,0.4)`, `B=(1.0,0.0)`, equal probabilities and `alpha=0.5`.
Lower-tail coverage favors A; upper-tail regret favors B for the stated
scenario oracle values. The fixture has synthetic tests.

## 5. Solver complexity

Coverage-CVaR has one main MILP plus linear tail variables. Regret-CVaR adds
one scenario oracle solve, or separate equivalent coverage optimizations,
before the main regret solve. Oracle counts and runtime must be reported.
No claim is made from a six-zone-eight-hour or other small pilot about NYC
scaling. Gap, status, incumbent, bound and tie-break must be audited.

## 6. Claims and blocker

- **Mathematical verification:** sufficient for the reviewed sign, normalization,
  weighted-tail, boundary and finite-fixture scope.
- **Methodological novelty:** not established.
- **Independent expert review:** not completed.

**Gate C1:** **CONDITIONAL/PARTIAL**. It is ready for bounded synthetic
verification and development review, but a specialist expert must review the
weighted CVaR linearization, absolute tolerances and solver certificates before
method selection or Stage D freeze.
