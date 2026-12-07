# Prior-Art Update — 2026-12-07

## Bottom line

The evidence supports an **empirical matched-budget evaluation contribution**, not a new stable-selection or CVaR algorithm. The most direct algorithmic precedent remains Cohen et al.'s stable extension of top-k selection, which explicitly balances fit with changeout cost. Stable Top-K, switching-budget optimization, CVaR, and CVaR regret are therefore not novelty claims for this paper.

The extended source matrix is [PRIOR_ART_MATRIX_EXTENDED_20261207_01.csv](./PRIOR_ART_MATRIX_EXTENDED_20261207_01.csv). It is a bounded source update, not a systematic review. The previous V3 literature ledger remains unchanged.

## Two Mandi sources that must not be conflated

1. **Mandi et al. (2024), JAIR 80, 1623–1701, DOI 10.1613/jair.1.15320** is a published survey/benchmark of decision-focused learning across seven problems. The source record and abstract were verified; publisher full text was not retrievable in this pass. It is not the 2026 CVaR-regret method.
2. **Mandi et al. (2026), arXiv:2611.19575v1** is a preprint proposing RESTRO, an entropy-smoothed CVaR-of-regret objective for decision-focused training using instance-reweighted surrogate gradients. The abstract, introduction, related work, and methodology §§3.1–3.7 were checked; the experimental sections were not fully audited. It is direct conceptual prior art for tail regret, but not a NYC taxi/hotspot policy comparison. It trains a predictor for tail regret, whereas this project evaluates forecast-conditioned schedules and their realized outcomes. The distinction does not justify a novelty claim for CVaR regret itself.

## Implications for this repository

- **Stable Top-K / switching:** Cohen et al. already formulate stable top-k extensions and discuss exact and incremental solutions. The paper's defensible scope is the NYC pickup setting, daily reset protocol, hourly addition cap, matched daily churn budget, and evaluation against observed pickup coverage—not invention of stability-constrained top-k.
- **Risk-sensitive regret:** CVaR of regret has direct prior art. A coverage-CVaR policy objective must be described as an experimental comparator unless it is fully specified, calibrated where claimed, and shown useful under the frozen comparison.
- **UAS-Q:** the current implementation estimates a per-hour, exact-pair lower quantile from 28 PIT residual dates; it does not pool across candidate pairs and has no independent calibration proof. Its own docstring explicitly describes it as a development estimator, not calibrated decision uncertainty. The full K×Cap run can show whether this heuristic occupies a useful empirical coverage/churn point; it cannot establish a new calibrated method.
- **Decision-focused learning:** the current forecasting estimators are trained on predictive targets and then passed to an optimizer. Unless training is changed to optimize a decision loss, call the pipeline forecast-then-optimize / predict-then-optimize, not decision-focused learning.
- **Mobility-hotspot context:** Huang et al. (2022) already study NYC pickup/drop-off hotspot recommendation, albeit with driver-specific recommendation and different objectives. Avoid “first taxi hotspot recommendation” language. State the task-specific difference and do not compare numerical scores across incompatible settings.

## Review limitations and open work

The update source-checks the records listed in the matrix. It does not claim exhaustive citation chaining or the absence of further papers on risk-aware Top-K selection, dependent scenarios, or switching-cost policies. The Mandi 2024 full text and complete experimental/results sections of the Mandi 2026 preprint remain to be reviewed before a final submission literature audit. An independent mathematical or domain-expert review has not occurred.

## Source links

- Cohen et al., arXiv:1302.2137: <https://arxiv.org/abs/1302.2137>
- Cohen et al., DOI: <https://doi.org/10.1145/2963103>
- Mandi et al. (2024), JAIR DOI: <https://doi.org/10.1613/jair.1.15320>
- Mandi et al. (2026), arXiv:2611.19575v1: <https://arxiv.org/abs/2611.19575>
- Existing detailed ledger: [V3 literature ledger](../v3/LITERATURE_LEDGER.md)
