"""Purged k-fold with embargo and walk-forward splits (Lopez de Prado 2018), §3.7."""

from __future__ import annotations

import itertools
from collections.abc import Iterator

import numpy as np


def purged_kfold(
    n: int, k: int = 5, horizon: int = 1, embargo: int | None = None
) -> Iterator[tuple[np.ndarray, np.ndarray]]:
    """Yield (train, test) index arrays.

    The label of observation i spans [i, i+horizon]. Training observations whose label
    overlaps the test fold are purged; ``embargo`` observations after the fold are dropped
    (default max(horizon, ceil(0.01 n))).
    """
    if k < 2 or n < k:
        raise ValueError("need 2 <= k <= n")
    emb = max(horizon, int(np.ceil(0.01 * n))) if embargo is None else embargo
    edges = np.linspace(0, n, k + 1).astype(int)
    idx = np.arange(n)
    for a, b in itertools.pairwise(edges):
        test = idx[a:b]
        bad = (idx >= a - horizon) & (idx < b + emb)
        yield idx[~bad], test


def walk_forward(
    n: int, min_train: int, test_size: int, horizon: int = 0, step: int | None = None
) -> Iterator[tuple[np.ndarray, np.ndarray]]:
    """Expanding-window walk-forward: train on [0, s - horizon), test on [s, s + test_size)."""
    if min_train < 1 or test_size < 1:
        raise ValueError("min_train and test_size must be positive")
    st = test_size if step is None else step
    s = min_train
    while s + test_size <= n:
        yield np.arange(0, max(s - horizon, 0)), np.arange(s, s + test_size)
        s += st
