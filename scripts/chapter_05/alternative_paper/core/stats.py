"""Paired Circular Moving-Block Bootstrap (MBB-7d) inference utilities for V9.5.

Primary protocol operates over all N=92 evaluation days (block_len=7,
n_boot=10000, fixed seed 20261223) with circular wraparound so every day
receives equal weight. Includes step-down Holm-Bonferroni multiplicity control,
block-length/window sensitivity (b in {5, 7, 14}, N=91), and exact 13-week
paired sign-flip permutation testing (2^13 = 8,192 flips).
"""
from __future__ import annotations

from typing import Sequence

import numpy as np

DEFAULT_BLOCK_LEN = 7
DEFAULT_N_BOOT = 10000
DEFAULT_SEED = 20261223


def holm_bonferroni(p_values: Sequence[float]) -> np.ndarray:
    """Step-down Holm-Bonferroni adjusted p-values clipped to [0, 1]."""
    p = np.asarray(p_values, dtype=np.float64)
    if p.ndim != 1:
        raise ValueError(f"Expected 1D p_values array, got shape {p.shape}")
    m = p.size
    if m == 0:
        return p.copy()
    out = np.full(m, np.nan, dtype=np.float64)
    valid_mask = np.isfinite(p)
    pv = p[valid_mask]
    mv = pv.size
    if mv == 0:
        return out
    order = np.argsort(pv, kind="mergesort")
    adj_sorted = np.empty(mv, dtype=np.float64)
    running_max = 0.0
    for rank, idx in enumerate(order):
        val = (mv - rank) * pv[idx]
        if val > running_max:
            running_max = val
        adj_sorted[rank] = min(1.0, max(0.0, running_max))
    adj = np.empty(mv, dtype=np.float64)
    adj[order] = adj_sorted
    out[valid_mask] = adj
    return out


def exact_weekly_sign_flip(diff: np.ndarray, block_len: int = DEFAULT_BLOCK_LEN) -> float:
    """Exact two-sided paired sign-flip test across complete weekly blocks.

    On N=92 with block_len=7, uses the first k=13 complete weeks (days 1..91),
    enumerates all 2^13 = 8,192 sign vectors in {-1, +1}^13, and returns
    P(|s . w| >= |sum(w)|) with floor 2/8192 = 2.4414e-4 for non-zero sums.
    """
    xd = np.asarray(diff, dtype=np.float64)
    if xd.ndim != 1:
        raise ValueError(f"Expected 1D array, got {xd.shape}")
    k = xd.size // block_len
    if k < 1 or k > 20:
        raise ValueError(f"Unsupported number of complete blocks k={k}")
    if not np.all(np.isfinite(xd[: k * block_len])):
        return float("nan")
    w = xd[: k * block_len].reshape(k, block_len).mean(axis=1)
    obs = abs(float(w.sum()))
    if obs <= 1e-15:
        return 1.0
    n_flips = 1 << k
    ints = np.arange(n_flips, dtype=np.uint32)[:, None]
    bits = (ints >> np.arange(k, dtype=np.uint32)[None, :]) & 1
    signs = np.where(bits == 1, 1.0, -1.0)
    totals = np.abs(signs @ w)
    count = int(np.sum(totals >= obs - 1e-12))
    return float(count / n_flips)


def circular_mbb_indices(
    n: int,
    block_len: int = DEFAULT_BLOCK_LEN,
    n_boot: int = DEFAULT_N_BOOT,
    seed: int = DEFAULT_SEED,
) -> np.ndarray:
    """Return integer index matrix of shape ``(n_boot, n)`` using circular blocks."""
    if n < 1 or block_len < 1 or n_boot < 1:
        raise ValueError(f"Invalid MBB parameters: n={n}, block_len={block_len}, n_boot={n_boot}")
    n_blocks = int(np.ceil(n / float(block_len)))
    rng = np.random.default_rng(seed)
    starts = rng.integers(0, n, size=(n_boot, n_blocks))
    offsets = np.arange(block_len, dtype=np.int64)[None, None, :]
    idx = (starts[:, :, None] + offsets) % n
    return idx.reshape(n_boot, n_blocks * block_len)[:, :n]


def paired_mbb_diff(
    a: np.ndarray,
    b: np.ndarray,
    block_len: int = DEFAULT_BLOCK_LEN,
    n_boot: int = DEFAULT_N_BOOT,
    seed: int = DEFAULT_SEED,
) -> dict[str, float]:
    """Paired circular MBB-7d estimate, 95% percentile CI, and centered two-sided p-value."""
    xa = np.asarray(a, dtype=np.float64)
    xb = np.asarray(b, dtype=np.float64)
    if xa.shape != xb.shape or xa.ndim != 1:
        raise ValueError(f"Expected matching 1D arrays, got {xa.shape} and {xb.shape}")
    diff = xa - xb
    n = diff.size
    mean_diff = float(np.mean(diff))
    if np.allclose(diff, diff[0], atol=1e-15, rtol=0.0):
        # Zero-variance paired difference (e.g., identical schedules).
        p = 1.0 if abs(mean_diff) <= 1e-15 else 1.0 / float(n_boot + 1)
        return {"mean_diff": mean_diff, "ci_lo": mean_diff, "ci_hi": mean_diff, "p_two_sided": p, "n": float(n)}
    idx = circular_mbb_indices(n, block_len=block_len, n_boot=n_boot, seed=seed)
    boot_means = diff[idx].mean(axis=1)
    ci_lo, ci_hi = np.percentile(boot_means, [2.5, 97.5])
    centered = np.abs(boot_means - mean_diff)
    p_val = (1.0 + float(np.sum(centered >= abs(mean_diff)))) / float(n_boot + 1)
    return {
        "mean_diff": mean_diff,
        "ci_lo": float(ci_lo),
        "ci_hi": float(ci_hi),
        "p_two_sided": float(p_val),
        "n": float(n),
    }


def pooled_ratio_mbb(
    num: np.ndarray,
    den: np.ndarray,
    block_len: int = DEFAULT_BLOCK_LEN,
    n_boot: int = DEFAULT_N_BOOT,
    seed: int = DEFAULT_SEED,
) -> dict[str, float]:
    """Circular MBB-7d estimate and 95% CI for pooled ratio sum(num) / sum(den)."""
    xn = np.asarray(num, dtype=np.float64)
    xd = np.asarray(den, dtype=np.float64)
    if xn.shape != xd.shape or xn.ndim != 1:
        raise ValueError(f"Expected matching 1D arrays, got {xn.shape} and {xd.shape}")
    den_sum = float(np.sum(xd))
    if abs(den_sum) <= 1e-15:
        return {"estimate": float("nan"), "ci_lo": float("nan"), "ci_hi": float("nan")}
    est = float(np.sum(xn) / den_sum)
    idx = circular_mbb_indices(xn.size, block_len=block_len, n_boot=n_boot, seed=seed)
    bn = xn[idx].sum(axis=1)
    bd = xd[idx].sum(axis=1)
    valid = np.abs(bd) > 1e-15
    if not np.any(valid):
        return {"estimate": est, "ci_lo": float("nan"), "ci_hi": float("nan")}
    ratios = bn[valid] / bd[valid]
    ci_lo, ci_hi = np.percentile(ratios, [2.5, 97.5])
    return {"estimate": est, "ci_lo": float(ci_lo), "ci_hi": float(ci_hi)}


def paired_ratio_diff_mbb(
    num1: np.ndarray,
    den1: np.ndarray,
    num2: np.ndarray,
    den2: np.ndarray,
    block_len: int = DEFAULT_BLOCK_LEN,
    n_boot: int = DEFAULT_N_BOOT,
    seed: int = DEFAULT_SEED,
) -> dict[str, float]:
    """Circular MBB-7d CI & centered p-value for sum(num1)/sum(den1) - sum(num2)/sum(den2)."""
    n1 = np.asarray(num1, dtype=np.float64)
    d1 = np.asarray(den1, dtype=np.float64)
    n2 = np.asarray(num2, dtype=np.float64)
    d2 = np.asarray(den2, dtype=np.float64)
    if not (n1.shape == d1.shape == n2.shape == d2.shape) or n1.ndim != 1:
        raise ValueError("All four input arrays must share matching 1D shape")
    s1, s2 = float(d1.sum()), float(d2.sum())
    if abs(s1) <= 1e-15 or abs(s2) <= 1e-15:
        return {"diff": float("nan"), "ci_lo": float("nan"), "ci_hi": float("nan"), "p_two_sided": float("nan")}
    est = float(n1.sum() / s1 - n2.sum() / s2)
    idx = circular_mbb_indices(n1.size, block_len=block_len, n_boot=n_boot, seed=seed)
    bd1 = d1[idx].sum(axis=1)
    bd2 = d2[idx].sum(axis=1)
    valid = (np.abs(bd1) > 1e-15) & (np.abs(bd2) > 1e-15)
    if not np.any(valid):
        return {"diff": est, "ci_lo": float("nan"), "ci_hi": float("nan"), "p_two_sided": float("nan")}
    bdiff = (n1[idx].sum(axis=1)[valid] / bd1[valid]) - (n2[idx].sum(axis=1)[valid] / bd2[valid])
    ci_lo, ci_hi = np.percentile(bdiff, [2.5, 97.5])
    p_val = (1.0 + float(np.sum(np.abs(bdiff - est) >= abs(est)))) / float(bdiff.size + 1)
    return {"diff": est, "ci_lo": float(ci_lo), "ci_hi": float(ci_hi), "p_two_sided": float(p_val)}


def paired_mbb_sensitivity(
    a: np.ndarray,
    b: np.ndarray,
    n_boot: int = DEFAULT_N_BOOT,
    seed: int = DEFAULT_SEED,
) -> dict[str, float]:
    """Primary MBB (N=92, b=7) plus sensitivity (b=5, b=14, N=91 b=7, 13-week sign-flip)."""
    prim = paired_mbb_diff(a, b, block_len=7, n_boot=n_boot, seed=seed)
    p_b5 = paired_mbb_diff(a, b, block_len=5, n_boot=n_boot, seed=seed)["p_two_sided"]
    p_b14 = paired_mbb_diff(a, b, block_len=14, n_boot=n_boot, seed=seed)["p_two_sided"]
    xa = np.asarray(a, dtype=np.float64)
    xb = np.asarray(b, dtype=np.float64)
    n91 = min(91, xa.size)
    p_n91 = paired_mbb_diff(xa[:n91], xb[:n91], block_len=7, n_boot=n_boot, seed=seed)["p_two_sided"]
    p_sf = exact_weekly_sign_flip(xa - xb, block_len=7)
    out = dict(prim)
    out["p_b5"] = float(p_b5)
    out["p_b14"] = float(p_b14)
    out["p_n91"] = float(p_n91)
    out["p_signflip13"] = float(p_sf)
    return out


def paired_ratio_diff_sensitivity(
    num1: np.ndarray,
    den1: np.ndarray,
    num2: np.ndarray,
    den2: np.ndarray,
    n_boot: int = DEFAULT_N_BOOT,
    seed: int = DEFAULT_SEED,
) -> dict[str, float]:
    """Primary ratio-diff MBB (N=92, b=7) plus b=5, b=14, N=91, and 13-week sign-flip."""
    prim = paired_ratio_diff_mbb(num1, den1, num2, den2, block_len=7, n_boot=n_boot, seed=seed)
    p_b5 = paired_ratio_diff_mbb(num1, den1, num2, den2, block_len=5, n_boot=n_boot, seed=seed)["p_two_sided"]
    p_b14 = paired_ratio_diff_mbb(num1, den1, num2, den2, block_len=14, n_boot=n_boot, seed=seed)["p_two_sided"]
    n1 = np.asarray(num1, dtype=np.float64)
    d1 = np.asarray(den1, dtype=np.float64)
    n2 = np.asarray(num2, dtype=np.float64)
    d2 = np.asarray(den2, dtype=np.float64)
    n91 = min(91, n1.size)
    p_n91 = paired_ratio_diff_mbb(n1[:n91], d1[:n91], n2[:n91], d2[:n91], block_len=7, n_boot=n_boot, seed=seed)["p_two_sided"]
    k = n1.size // 7
    p_sf = float("nan")
    if k >= 1:
        bd1 = d1[: k * 7].reshape(k, 7).sum(axis=1)
        bd2 = d2[: k * 7].reshape(k, 7).sum(axis=1)
        if np.all(np.abs(bd1) > 1e-15) and np.all(np.abs(bd2) > 1e-15):
            bn1 = n1[: k * 7].reshape(k, 7).sum(axis=1)
            bn2 = n2[: k * 7].reshape(k, 7).sum(axis=1)
            wk_diff = (bn1 / bd1) - (bn2 / bd2)
            # Treat each weekly block ratio difference as a single block (block_len=1).
            p_sf = exact_weekly_sign_flip(wk_diff, block_len=1)
    out = dict(prim)
    out["p_b5"] = float(p_b5)
    out["p_b14"] = float(p_b14)
    out["p_n91"] = float(p_n91)
    out["p_signflip13"] = float(p_sf)
    return out
