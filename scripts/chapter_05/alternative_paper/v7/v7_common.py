#!/usr/bin/env python3
"""Shared V7 residual construction and W1-DRO dual helpers."""
from __future__ import annotations

import numpy as np

from swap_risk_milp import compute_sigma_l1

VARIANTS = ("e_add", "e_mult_m1", "e_mult_m2")


def compute_m_hat(actuals: np.ndarray, forecast: np.ndarray, eps: float = 1e-9) -> np.ndarray:
    """Return the scalar citywide anomaly scale for every forecast hour."""
    y = np.asarray(actuals, dtype=np.float64)
    w = np.asarray(forecast, dtype=np.float64)
    if y.shape != w.shape or y.ndim != 2:
        raise ValueError("actuals and forecast must share shape (T, Z)")
    return y.sum(axis=1) / np.maximum(w.sum(axis=1), eps)


def make_residual(actuals: np.ndarray, forecast: np.ndarray, variant: str) -> np.ndarray:
    """Build additive or multiplicative-shock residuals for one day."""
    y = np.asarray(actuals, dtype=np.float64)
    w = np.asarray(forecast, dtype=np.float64)
    if variant == "e_add":
        return y - w
    m_hat = compute_m_hat(y, w)[:, None]
    if variant == "e_mult_m1":
        return y - m_hat * w
    if variant == "e_mult_m2":
        return y / np.maximum(m_hat, 0.1) - w
    raise ValueError(f"unknown residual variant: {variant}")


def wdro_dual_bound(schedule: np.ndarray, residuals: np.ndarray, rho: float) -> float:
    """Compute the normalized W1-DRO dual bound for a boolean schedule."""
    sched = np.asarray(schedule, dtype=bool)
    res = np.asarray(residuals, dtype=np.float64)
    diff = sched[1:].astype(np.float64) - sched[:-1].astype(np.float64)
    xi = np.einsum("mtz,tz->mt", res[:, 1:, :], diff)
    saa = float(np.maximum(0.0, -xi).mean(axis=0).sum())
    sigma = compute_sigma_l1(res)[1:]
    return saa + float(rho) * float((sigma * np.abs(diff)).sum())


def normalized_lipschitz(schedule: np.ndarray, residuals: np.ndarray) -> np.ndarray:
    """Return per-transition L_t(x) = sum_z sigma_hat |x_t - x_{t-1}|."""
    sched = np.asarray(schedule, dtype=bool)
    res = np.asarray(residuals, dtype=np.float64)
    diff = np.abs(sched[1:].astype(np.float64) - sched[:-1].astype(np.float64))
    return (compute_sigma_l1(res)[1:] * diff).sum(axis=1)
