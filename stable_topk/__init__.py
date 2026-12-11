"""Production-oriented Stable Top-K Decision Optimization Engine (`stable_topk`).

Provides constrained Greedy Cap-c, Hysteresis/Threshold Greedy (matched-churn baseline),
and Shrinkage Joint Downside Swap-Risk MILP with active-set pruning and anytime SLA fallback.
"""

from .solver import (
    SolveResult,
    SwapRiskOptimizer,
    compute_churn,
    compute_ex_ante_penalty,
    compute_ex_post_downside,
    compute_sigma_l1,
    negative_gain_metrics,
    solve_greedy_cap,
    solve_hysteresis_for_target_churn,
    validate_schedule,
)

__all__ = [
    "SolveResult",
    "SwapRiskOptimizer",
    "compute_churn",
    "compute_ex_ante_penalty",
    "compute_ex_post_downside",
    "compute_sigma_l1",
    "negative_gain_metrics",
    "solve_greedy_cap",
    "solve_hysteresis_for_target_churn",
    "validate_schedule",
]
__version__ = "0.2.0"
