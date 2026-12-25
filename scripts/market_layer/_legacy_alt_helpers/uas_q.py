"""Decision-relevant, PIT UAS-Q and UAS-SD switching heuristics."""

from __future__ import annotations

import numpy as np


K = 10
CAP = 2


def validate_inputs(forecast, history, k=K, cap=CAP):
    forecast = np.asarray(forecast, dtype=float)
    history = np.asarray(history, dtype=float)
    if (
        forecast.ndim != 2
        or forecast.shape[0] != 24
        or forecast.shape[1] == 0
        or not np.isfinite(forecast).all()
        or (forecast < 0).any()
    ):
        raise ValueError("forecast must be a finite nonnegative 24-by-zone matrix")
    if (
        history.ndim != 3
        or history.shape[1:] != forecast.shape
        or not np.isfinite(history).all()
    ):
        raise ValueError("history must be a finite S-by-24-by-zone cube")
    if not 1 <= k <= forecast.shape[1] or not 0 <= cap <= k:
        raise ValueError("invalid k or cap")
    return forecast, history


def margin_bin(margin):
    margin = float(margin)
    if margin < -20:
        return "lt_-20"
    if margin < 0:
        return "m20_0"
    if margin < 5:
        return "0_5"
    if margin < 20:
        return "5_20"
    return "gte_20"


def pooled_delta_quantile(history, hour, add_zone, remove_zone, alpha,
                          forecast=None, target_margin=None,
                          minimum_sample=28):
    """Estimate a PIT residual-difference quantile for one exact zone pair.

    The 28 eligible residual origins are the pooled PIT sample for this pair
    and hour. Cross-pair pooling is not used until the evidence supports a
    stable conditioning rule. This is a development estimator, not a claim of
    calibrated decision uncertainty.
    """
    if not 0 < alpha <= 1:
        raise ValueError("alpha must be a tail probability in (0, 1]")
    if forecast is None or target_margin is None:
        raise ValueError("forecast and target_margin are required for pooling")

    samples = history[:, hour, add_zone] - history[:, hour, remove_zone]
    pair_specific = np.asarray(samples, dtype=float)
    if len(pair_specific) < minimum_sample:
        return np.nan, 0.0
    quantile = float(np.quantile(pair_specific, alpha, method="linear"))
    shrinkage = 0.0
    return quantile, shrinkage


def uas_greedy(forecast, history, alpha=0.20, k=K, cap=CAP, budget=None,
               initial=None, method="q", threshold=0.0):
    """Run UAS-Q or UAS-SD as a PIT greedy switch heuristic.

    UAS-Q is `predicted_gain + q_alpha(delta_error)`.
    UAS-SD is `predicted_gain / max(sd(delta_error), floor)`.
    Fixed gain threshold is exposed through `method='fixed'` and `threshold`.
    """
    forecast, history = validate_inputs(forecast, history, k, cap)
    horizon, zones = forecast.shape
    if initial is None:
        selected = set(np.argsort(-forecast[0], kind="stable")[:k])
    else:
        initial = np.asarray(initial, dtype=bool)
        if initial.shape != (zones,) or int(initial.sum()) != k:
            raise ValueError("invalid initial set")
        selected = set(np.flatnonzero(initial))

    remaining = cap * max(0, horizon - 1) if budget is None else int(budget)
    if remaining < 0:
        raise ValueError("budget must be nonnegative")
    schedule = np.zeros((horizon, zones), dtype=bool)
    schedule[0, sorted(selected)] = True

    for hour in range(1, horizon):
        hour_additions = 0
        incoming = sorted(
            (zone for zone in range(zones) if zone not in selected),
            key=lambda zone: (-forecast[hour, zone], zone),
        )
        outgoing = sorted(
            selected,
            key=lambda zone: (forecast[hour, zone], -zone),
        )
        for add in incoming:
            if remaining <= 0 or hour_additions >= cap:
                break
            for remove in outgoing:
                if remove in selected:
                    pass
                margin = float(forecast[hour, add] - forecast[hour, remove])
                if method == "fixed":
                    score = margin
                elif method == "q":
                    delta_q, _ = pooled_delta_quantile(
                        history, hour, add, remove, alpha,
                        forecast=forecast, target_margin=margin,
                    )
                    if not np.isfinite(delta_q):
                        continue
                    score = margin + delta_q
                elif method == "sd":
                    delta = history[:, hour, add] - history[:, hour, remove]
                    sd = float(np.std(delta, ddof=1)) if len(delta) > 1 else 0.0
                    score = margin / max(sd, 1.0)
                else:
                    raise ValueError("method must be q, sd or fixed")

                if score <= threshold:
                    continue
                if remove not in selected:
                    continue
                selected.remove(remove)
                selected.add(add)
                remaining -= 1
                hour_additions += 1
                break
        schedule[hour, sorted(selected)] = True
    return schedule
