"""Probability of Backtest Overfitting via CSCV (Bailey et al. 2017), §3.6."""

from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations

import numpy as np


@dataclass(frozen=True, slots=True)
class PBOResult:
    pbo: float
    logits: np.ndarray
    n_combinations: int


def pbo_cscv(
    returns: np.ndarray, s: int = 16, max_combinations: int | None = None, seed: int = 0
) -> PBOResult:
    """``returns``: T x N matrix of strategy returns. Time is cut into ``s`` equal blocks.

    For each choice of s/2 in-sample blocks the best in-sample Sharpe strategy is ranked
    out of sample; omega = rank/(N+1); PBO = share of combinations with logit(omega) <= 0.
    """
    m = np.asarray(returns, dtype=float)
    if m.ndim != 2 or m.shape[1] < 2:
        raise ValueError("need a T x N matrix with N >= 2")
    if s < 2 or s % 2:
        raise ValueError("s must be even and >= 2")
    nb = m.shape[0] // s
    if nb < 2:
        raise ValueError("not enough observations for the requested number of blocks")
    m = m[: nb * s]
    blocks = m.reshape(s, nb, -1)
    bsum, bsq = blocks.sum(axis=1), (blocks**2).sum(axis=1)  # s x N
    combos = np.array(list(combinations(range(s), s // 2)))
    if max_combinations is not None and len(combos) > max_combinations:
        rng = np.random.default_rng(seed)
        combos = combos[rng.choice(len(combos), max_combinations, replace=False)]
    tot_sum, tot_sq = bsum.sum(axis=0), bsq.sum(axis=0)
    n_is = nb * (s // 2)

    def _sharpe(sm: np.ndarray, sq: np.ndarray, n: int) -> np.ndarray:
        mean = sm / n
        var = np.maximum(sq / n - mean**2, 0.0)
        with np.errstate(all="ignore"):
            return np.where(var > 1e-18, mean / np.sqrt(var), 0.0)

    is_sum, is_sq = bsum[combos].sum(axis=1), bsq[combos].sum(axis=1)  # C x N
    sr_is = _sharpe(is_sum, is_sq, n_is)
    sr_oos = _sharpe(tot_sum - is_sum, tot_sq - is_sq, n_is)
    best = sr_is.argmax(axis=1)
    chosen = sr_oos[np.arange(len(combos)), best]
    rank = (sr_oos < chosen[:, None]).sum(axis=1) + 1 + 0.5 * ((sr_oos == chosen[:, None]).sum(axis=1) - 1)
    omega = rank / (m.shape[1] + 1.0)
    logits = np.log(omega / (1.0 - omega))
    return PBOResult(float((logits <= 0).mean()), logits, len(combos))
