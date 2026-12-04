"""Stationary block bootstrap (Politis & Romano 1994), §3.9."""

from __future__ import annotations

import numpy as np


def stationary_indices(n: int, mean_block: float, rng: np.random.Generator) -> np.ndarray:
    """One resample of indices: blocks start uniformly and have geometric lengths (mean ``mean_block``)."""
    p = 1.0 / max(mean_block, 1.0)
    idx = np.empty(n, dtype=int)
    idx[0] = rng.integers(n)
    restart = rng.random(n) < p
    starts = rng.integers(n, size=n)
    for i in range(1, n):
        idx[i] = starts[i] if restart[i] else (idx[i - 1] + 1) % n
    return idx


def bootstrap_mean_ci(
    x: np.ndarray,
    n_boot: int = 1000,
    mean_block: float | None = None,
    alpha: float = 0.05,
    seed: int = 0,
) -> tuple[float, float, float]:
    """(lower, upper, mean) percentile CI of the mean using the stationary bootstrap."""
    a = np.asarray(x, dtype=float)
    a = a[np.isfinite(a)]
    n = len(a)
    if n < 2:
        raise ValueError("need at least 2 observations")
    mb = float(n) ** (1.0 / 3.0) if mean_block is None else mean_block
    rng = np.random.default_rng(seed)
    means = np.array([a[stationary_indices(n, mb, rng)].mean() for _ in range(n_boot)])
    lo, hi = np.quantile(means, [alpha / 2, 1 - alpha / 2])
    return float(lo), float(hi), float(a.mean())
