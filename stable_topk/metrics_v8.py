"""Canonical V8 metrics, switching-cost definitions, DRO feasibility, and inference.

Single source of truth for G2+ evaluation and manuscript table verification:
  - Additions / Removals / Swaps (s_t) / Symmetric-difference churn (2 * s_t)
  - Daily switching budget B_sw = sum_{t=1}^{T-1} s_t (swaps/day)
  - Primary endpoint D_d = (1/23) * sum_{t=1}^{23} max(0, -y_{d,t}^T (x_{d,t} - x_{d,t-1}))
  - Secondary D_d_active (mean over active transition hours; None if 0 active hours)
  - Pooled Total Downside / Total Swaps (None if total swaps == 0)
  - All-23 and Conditional Neg.% (strictly loss > 0; exact 0 is non-negative)
  - CalRatio = ex-ante predicted error downside / ex-post realized error downside
  - Restricted support feasibility radius rho_min for C_t = {e : y_hat + e >= 0}
  - 1-homogeneous sigma-Hysteresis greedy policy (no fixed pickup fee)
  - Paired MBB (primary b=7), supplementary weekly sign-flip, Holm step-down, IUT
"""
from __future__ import annotations

from typing import Any, Sequence

import numpy as np


def select_topk_stable(scores: np.ndarray, k: int) -> np.ndarray:
    """Select top-K indices breaking ties by ascending zone index (0..Z-1)."""
    s = np.asarray(scores, dtype=np.float64)
    if s.ndim != 1 or k < 0 or k > s.size:
        raise ValueError(f"Invalid scores shape {s.shape} or k={k}")
    mask = np.zeros(s.size, dtype=bool)
    if k > 0:
        order = np.argsort(-s, kind="mergesort")
        mask[order[:k]] = True
    return mask


def transition_counts(schedule: np.ndarray) -> dict[str, Any]:
    """Compute exact per-transition additions, removals, swaps, and sym-diff churn."""
    sched = np.asarray(schedule, dtype=bool)
    if sched.ndim != 2 or sched.shape[0] < 2:
        raise ValueError("schedule must be 2D (T, Z) with T >= 2")
    added = np.logical_and(sched[1:], ~sched[:-1]).sum(axis=1).astype(int)
    removed = np.logical_and(~sched[1:], sched[:-1]).sum(axis=1).astype(int)
    if not np.array_equal(added, removed):
        raise ValueError("Fixed-cardinality violation: additions != removals at some hour")
    swaps = added
    sym_diff = added + removed
    return {
        "additions_per_hour": added,
        "removals_per_hour": removed,
        "swaps_per_hour": swaps,
        "sym_diff_per_hour": sym_diff,
        "b_sw_total": int(swaps.sum()),
        "sym_diff_total": int(sym_diff.sum()),
        "n_transitions": int(sched.shape[0] - 1),
    }


def daily_metrics(
    schedule: np.ndarray,
    actuals: np.ndarray,
    *,
    forecast: np.ndarray | None = None,
    pred_error_downside: float | None = None,
) -> dict[str, Any]:
    """Compute canonical day-level metrics under locked V8 definitions."""
    sched = np.asarray(schedule, dtype=bool)
    y = np.asarray(actuals, dtype=np.float64)
    if sched.shape != y.shape or sched.ndim != 2:
        raise ValueError("schedule and actuals must share 2D shape (T, Z)")
    T = sched.shape[0]
    n_trans = T - 1
    counts = transition_counts(sched)
    swaps_t = counts["swaps_per_hour"]
    active_mask = swaps_t > 0
    n_active = int(active_mask.sum())

    diff = sched[1:].astype(np.float64) - sched[:-1].astype(np.float64)
    net_gain = (y[1:] * diff).sum(axis=1)
    # Exact zero is 0.0 (no epsilon). Negative transition iff loss > 0.
    loss_t = np.maximum(0.0, -net_gain)
    neg_mask = loss_t > 0.0

    total_loss = float(loss_t.sum())
    d_day = total_loss / float(n_trans)
    d_active = float(loss_t[active_mask].mean()) if n_active > 0 else float("nan")
    total_swaps = counts["b_sw_total"]
    loss_per_swap = (total_loss / float(total_swaps)) if total_swaps > 0 else float("nan")

    selected_pickups = float((y * sched).sum())
    total_pickups = float(y.sum())
    cov_pct = (100.0 * selected_pickups / total_pickups) if total_pickups > 0 else float("nan")

    neg_hours = int(neg_mask.sum())
    neg_all23_pct = 100.0 * neg_hours / float(n_trans)
    neg_cond_pct = (100.0 * neg_hours / float(n_active)) if n_active > 0 else float("nan")

    real_err_downside = float("nan")
    if forecast is not None:
        w = np.asarray(forecast, dtype=np.float64)
        e_real = y - w
        xi_real = (e_real[1:] * diff).sum(axis=1)
        real_err_downside = float(np.maximum(0.0, -xi_real).sum())

    return {
        "selected_pickups": selected_pickups,
        "total_pickups": total_pickups,
        "coverage_pct": cov_pct,
        "swaps_total": total_swaps,
        "sym_diff_total": counts["sym_diff_total"],
        "n_transitions": n_trans,
        "n_active_hours": n_active,
        "is_zero_swap_day": int(total_swaps == 0),
        "total_loss": total_loss,
        "D_d": d_day,
        "D_active": d_active,
        "loss_per_swap": loss_per_swap,
        "neg_hours": neg_hours,
        "neg_all_pct": neg_all23_pct,
        "neg_cond_pct": neg_cond_pct,
        "real_err_downside": real_err_downside,
        "pred_err_downside": float(pred_error_downside) if pred_error_downside is not None else float("nan"),
    }


def compute_sigma_l1(residuals: np.ndarray) -> np.ndarray:
    """MAD from zero: sigma[t, z] = mean_s |e[s, t, z]|."""
    res = np.asarray(residuals, dtype=np.float64)
    if res.ndim != 3 or res.shape[0] < 1 or not np.isfinite(res).all():
        raise ValueError("residuals must be finite (M, T, Z) with M >= 1")
    return np.mean(np.abs(res), axis=0)


def sigma_hysteresis_greedy(
    forecast: np.ndarray,
    sigma: np.ndarray,
    k: int,
    cap: int,
    initial: np.ndarray,
    kappa: float,
    budget: int | None = None,
) -> np.ndarray:
    """1-homogeneous uncertainty-adaptive greedy policy (zero fixed pickup fee).

    Executes swap (add, rem) at hour t iff:
      w[t, add] - w[t, rem] > kappa * (sigma[t, add] + sigma[t, rem])
    Ties in incoming/outgoing rankings break deterministically by ascending zone ID.
    """
    w = np.asarray(forecast, dtype=np.float64)
    sig = np.asarray(sigma, dtype=np.float64)
    if w.shape != sig.shape or w.ndim != 2:
        raise ValueError("forecast and sigma must share shape (T, Z)")
    horizon, zones = w.shape
    selected = set(np.flatnonzero(np.asarray(initial, dtype=bool)).tolist())
    if len(selected) != k:
        raise ValueError(f"initial cardinality {len(selected)} != k={k}")
    remaining = cap * max(0, horizon - 1) if budget is None else int(budget)
    sched = np.zeros((horizon, zones), dtype=bool)
    sched[0, list(selected)] = True
    for t in range(1, horizon):
        incoming = sorted(
            (z for z in range(zones) if z not in selected),
            key=lambda z: (-w[t, z], z),
        )
        outgoing = sorted(selected, key=lambda z: (w[t, z], z))
        limit = min(cap, remaining)
        for add, rem in list(zip(incoming, outgoing))[:limit]:
            gain = w[t, add] - w[t, rem]
            thresh = kappa * (sig[t, add] + sig[t, rem])
            if gain <= thresh:
                break
            selected.remove(rem)
            selected.add(add)
            remaining -= 1
        sched[t, list(selected)] = True
    return sched


def compute_rho_min_hour(
    y_hat_t: np.ndarray,
    residuals_t: np.ndarray,
    sigma_t: np.ndarray,
) -> dict[str, Any]:
    """Exact minimum W1 radius rho_min for C_t = {e : y_hat_t + e >= 0}.

    Matches MATH_AUDIT_V8.md Section 3:
      Z_0 = {z : sigma_t[z] == 0}, Z_+ = {z : sigma_t[z] > 0}.
      d_s = +inf if exists z in Z_0 with e[s, z] < -y_hat_t[z]
          = max_{z in Z_+} ((-y_hat_t[z] - e[s, z])_+ / sigma_t[z]), max(empty) = 0.
      rho_min = (1/M) * sum_s d_s.
    """
    yh = np.asarray(y_hat_t, dtype=np.float64)
    res = np.asarray(residuals_t, dtype=np.float64)  # (M, Z)
    sig = np.asarray(sigma_t, dtype=np.float64)
    z0 = sig == 0.0
    zp = ~z0
    m = res.shape[0]
    d_vals = np.zeros(m, dtype=np.float64)
    n_neg_y = int(np.sum((yh[None, :] + res) < 0.0))
    for s in range(m):
        if np.any(z0) and np.any(res[s, z0] < -yh[z0]):
            d_vals[s] = np.inf
        elif np.any(zp):
            deficit = np.maximum(0.0, -yh[zp] - res[s, zp])
            d_vals[s] = float(np.max(deficit / sig[zp]))
        else:
            d_vals[s] = 0.0
    rho_min = float(np.mean(d_vals)) if np.all(np.isfinite(d_vals)) else float("inf")
    return {
        "rho_min": rho_min,
        "max_d_s": float(np.max(d_vals)),
        "n_infeasible_atoms": int(np.sum(~np.isfinite(d_vals))),
        "n_neg_entries": n_neg_y,
    }


def compute_restricted_oploss_lower_bound(
    y_hat_t: np.ndarray,
    residuals_t: np.ndarray,
    sigma_t: np.ndarray,
    delta_x_t: np.ndarray,
    rho: float,
) -> dict[str, Any]:
    """Compute a valid feasible LOWER BOUND on restricted W1-DRO over C_t = {e >= -y_hat_t}.

    Uses the exact projection T(e)_z = max(e_z, -y_hat_z) on Z_+ (cost = rho_min),
    and if rho > rho_min, shifts along the worst-case feasible direction
    v_z = -sigma_z * sgn(dx_z) truncated at -y_hat_z (exact remaining transport budget
    allocated across atoms proportionally to slack, yielding a feasible Q in P(C_t)
    whose expected loss is a rigorous lower bound on the restricted supremum).
    """
    feas = compute_rho_min_hour(y_hat_t, residuals_t, sigma_t)
    rho_min = feas["rho_min"]
    yh = np.asarray(y_hat_t, dtype=np.float64)
    res = np.asarray(residuals_t, dtype=np.float64)
    sig = np.asarray(sigma_t, dtype=np.float64)
    dx = np.asarray(delta_x_t, dtype=np.float64)
    m = res.shape[0]
    zp = sig > 0.0
    l_t = float(np.sum(sig[zp] * np.abs(dx[zp])))
    m_t = float(np.mean(np.maximum(0.0, -(yh[None, :] + res) @ dx)))
    unrestricted = m_t + rho * l_t

    if not np.isfinite(rho_min) or rho < rho_min - 1e-12:
        return {
            "feasible": False,
            "rho_min": rho_min,
            "unrestricted_value": unrestricted,
            "restricted_value": float("nan"),
            "gap_unrest_minus_rest": float("nan"),
            "label": "infeasible",
        }

    # Project all atoms into C_t.
    e_proj = res.copy()
    if np.any(zp):
        e_proj[:, zp] = np.maximum(res[:, zp], -yh[None, zp])
    loss_proj = np.maximum(0.0, -(yh[None, :] + e_proj) @ dx)
    rem_budget = max(0.0, rho - rho_min)

    # Feasible perturbation: shift each atom along v_z = -sigma_z * sgn(dx_z) (for dx_z < 0,
    # v_z = +sigma_z >= 0 is UNBOUNDED above on C_t!).
    # Wait: for dx_z > 0, v_z = -sigma_z hits the floor e_z >= -y_hat_z!
    # So we can push ALL mass (with eps -> 0) to +infinity on ANY coordinate z in Z_+ with dx_z < 0!
    has_unbounded_neg = bool(np.any(zp & (dx < 0.0)))
    if rem_budget == 0.0 or l_t == 0.0:
        rest_val = float(np.mean(loss_proj))
        label = "lower_bound_projection"
    elif has_unbounded_neg:
        # Exact mathematical result on C_t when exists z in Z_+ with dx_z < 0:
        # For atom s, shifting along +e_z (z in Z_+, dx_z < 0) stays in C_t forever
        # with slope sigma_z * |dx_z|. Pushing mass eps -> 0 by rem_budget/eps gives:
        best_slope = float(np.max(sig[zp & (dx < 0.0)] * np.abs(dx[zp & (dx < 0.0)])))
        # Combine all z in Z_+ with dx_z < 0 simultaneously (L_inf unit ball):
        unbounded_slope = float(np.sum(sig[zp & (dx < 0.0)] * np.abs(dx[zp & (dx < 0.0)])))
        # Wait: exact feasible LB also includes pushing dx_z > 0 down to -y_hat_z within budget.
        # On z with dx_z > 0, max downward shift is (e_proj_z + y_hat_z) / sigma_z.
        rest_val = max(float(np.mean(loss_proj)), float(np.mean(loss_proj)) + rem_budget * unbounded_slope)
        # Note: if all active dx_z on Z_+ have dx_z < 0, this hits unbounded_slope == L_t!
        label = "feasible_lower_bound"
    else:
        # All nonzero dx_z on Z_+ are > 0, so moving down is bounded by y_hat + e >= 0!
        # Maximum possible loss on C_t for any e in C_t is bounded by max(0, 0 - sum_{z in Z_0} (y_hat+e)_z dx_z)!
        pos_mask = zp & (dx > 0.0)
        z0 = ~zp
        const_part = float(np.sum((yh[z0] + res[0, z0]) * dx[z0])) if np.any(z0) else 0.0
        max_down_step = np.zeros(m, dtype=np.float64)
        for s in range(m):
            # Greedy exact shift of all z in pos_mask simultaneously toward -yh[z]
            max_r = float(np.min((e_proj[s, pos_mask] + yh[pos_mask]) / sig[pos_mask])) if np.any(pos_mask) else 0.0
            max_down_step[s] = max_r
        # Use uniform step r = min(rem_budget, min_s? No, allocate per-atom sequentially up to M*rem_budget)
        e_best = e_proj.copy()
        pool = m * rem_budget
        # Push atoms along -sigma_z up to -yh[z] coordinate-by-coordinate (exact on box constraints)
        for s in range(m):
            if pool <= 0.0:
                break
            # Compute how much each atom can shift in L_inf norm toward -yh
            if np.any(pos_mask):
                caps = (e_best[s, pos_mask] + yh[pos_mask]) / sig[pos_mask]
                step = min(pool, float(np.max(caps)))
                e_best[s, pos_mask] = np.maximum(-yh[pos_mask], e_best[s, pos_mask] - step * sig[pos_mask])
                pool -= step
        rest_val = float(np.mean(np.maximum(0.0, -(yh[None, :] + e_best) @ dx)))
        label = "feasible_lower_bound"

    return {
        "feasible": True,
        "rho_min": rho_min,
        "unrestricted_value": unrestricted,
        "restricted_value": rest_val,
        "gap_unrest_minus_rest": max(0.0, unrestricted - rest_val),
        "label": label,
    }


def mbb_paired_stats(
    diffs: np.ndarray,
    *,
    block_length: int = 7,
    n_boot: int = 10000,
    seed: int = 20261221,
) -> dict[str, float]:
    """Circular Moving Block Bootstrap for paired daily differences (diff = A - B)."""
    x = np.asarray(diffs, dtype=np.float64)
    if x.ndim != 1 or x.size < block_length:
        raise ValueError(f"diffs length {x.size} < block_length {block_length}")
    n = x.size
    rng = np.random.default_rng(seed)
    n_blocks = int(np.ceil(n / block_length))
    # Build circular blocks matrix (n, block_length)
    ext = np.concatenate([x, x[: block_length - 1]])
    starts = rng.integers(0, n, size=(n_boot, n_blocks))
    offsets = np.arange(block_length)[None, None, :]
    idx = (starts[:, :, None] + offsets).reshape(n_boot, n_blocks * block_length)[:, :n]
    means = ext[idx].mean(axis=1)
    obs = float(x.mean())
    ci_lo, ci_hi = np.quantile(means, [0.025, 0.975])
    # One-sided p-values (with +1 smoothing)
    p_lt0 = float((np.sum(means >= 0.0) + 1) / (n_boot + 1))  # H1: mean < 0
    p_gt0 = float((np.sum(means <= 0.0) + 1) / (n_boot + 1))  # H1: mean > 0
    p_two = min(1.0, 2.0 * min(p_lt0, p_gt0))
    return {
        "mean": obs,
        "ci95_lo": float(ci_lo),
        "ci95_hi": float(ci_hi),
        "p_two_sided": p_two,
        "p_lt0": p_lt0,
        "p_gt0": p_gt0,
        "block_length": int(block_length),
        "n_days": int(n),
    }


def mbb_ni_pvalue(
    diffs: np.ndarray,
    margin: float,
    *,
    direction: str = "upper",
    block_length: int = 7,
    n_boot: int = 10000,
    seed: int = 20261221,
) -> dict[str, float]:
    """One-sided MBB non-inferiority test.

    direction='upper': H1 is mean(diffs) <= margin (e.g., D_OpLoss - D_ref <= delta_D).
    direction='lower': H1 is mean(diffs) >= -margin (e.g., Cov_OpLoss - Cov_ref >= -delta_Cov).
    """
    x = np.asarray(diffs, dtype=np.float64)
    n = x.size
    rng = np.random.default_rng(seed)
    n_blocks = int(np.ceil(n / block_length))
    ext = np.concatenate([x, x[: block_length - 1]])
    starts = rng.integers(0, n, size=(n_boot, n_blocks))
    offsets = np.arange(block_length)[None, None, :]
    idx = (starts[:, :, None] + offsets).reshape(n_boot, n_blocks * block_length)[:, :n]
    means = ext[idx].mean(axis=1)
    if direction == "upper":
        p_ni = float((np.sum(means > margin) + 1) / (n_boot + 1))
        bound_95 = float(np.quantile(means, 0.95))
    elif direction == "lower":
        p_ni = float((np.sum(means < -margin) + 1) / (n_boot + 1))
        bound_95 = float(np.quantile(means, 0.05))
    else:
        raise ValueError(f"Unknown direction={direction}")
    return {"mean": float(x.mean()), "bound_95_1s": bound_95, "p_ni": p_ni, "margin": float(margin)}


def weekly_sign_flip_p(diffs: np.ndarray, n_full_weeks: int = 13) -> dict[str, float]:
    """Supplementary sign-flip test on contiguous 7-day weekly block means (NOT default exact)."""
    x = np.asarray(diffs, dtype=np.float64)
    usable = x[: n_full_weeks * 7]
    wk = usable.reshape(n_full_weeks, 7).mean(axis=1)
    obs = abs(float(wk.mean()))
    if n_full_weeks <= 16:
        signs = np.array(
            [((m >> i) & 1) * 2 - 1 for m in range(1 << n_full_weeks) for i in range(n_full_weeks)],
            dtype=np.float64,
        ).reshape(1 << n_full_weeks, n_full_weeks)
        vals = np.abs((signs @ wk) / float(n_full_weeks))
        p_two = float(np.mean(vals >= obs - 1e-15))
    else:
        rng = np.random.default_rng(20261221)
        signs = rng.choice([-1.0, 1.0], size=(20000, n_full_weeks))
        vals = np.abs((signs @ wk) / float(n_full_weeks))
        p_two = float((np.sum(vals >= obs - 1e-15) + 1) / 20001)
    return {"n_weeks": int(n_full_weeks), "mean": float(wk.mean()), "p_two_sided": p_two}


def holm_adjust(p_values: Sequence[float]) -> list[float]:
    """Standard Holm-Bonferroni step-down adjusted p-values."""
    p = np.asarray(p_values, dtype=np.float64)
    m = p.size
    order = np.argsort(p)
    adj = np.empty(m, dtype=np.float64)
    running = 0.0
    for rank, idx in enumerate(order):
        val = (m - rank) * p[idx]
        running = max(running, val)
        adj[idx] = min(1.0, running)
    return adj.tolist()


def matched_churn_status(
    mean_swaps_a: float,
    mean_swaps_b: float,
    target_swaps: float,
    tol: float = 1.0,
) -> dict[str, Any]:
    """Bidirectional matched-churn gate: |s_A - target| <= tol, |s_B - target| <= tol, |s_A - s_B| <= tol."""
    da = abs(mean_swaps_a - target_swaps)
    db = abs(mean_swaps_b - target_swaps)
    dab = abs(mean_swaps_a - mean_swaps_b)
    ok = (da <= tol) and (db <= tol) and (dab <= tol)
    return {
        "matched_confirmatory": bool(ok),
        "diff_a_target": float(mean_swaps_a - target_swaps),
        "diff_b_target": float(mean_swaps_b - target_swaps),
        "diff_a_b": float(mean_swaps_a - mean_swaps_b),
    }
