"""Deflated Sharpe Ratio (Bailey & Lopez de Prado 2014), methodology-spec.md §3.5."""

from __future__ import annotations

import numpy as np
from scipy import stats

EULER_GAMMA = 0.5772156649015329


def expected_max_sharpe(var_sr: float, n_trials: float) -> float:
    """SR* = sqrt(V) * ((1-g) Phi^-1(1-1/N) + g Phi^-1(1-1/(N e)))."""
    if n_trials <= 1 or var_sr <= 0:
        return 0.0
    n = float(n_trials)
    return float(
        np.sqrt(var_sr)
        * (
            (1.0 - EULER_GAMMA) * stats.norm.ppf(1.0 - 1.0 / n)
            + EULER_GAMMA * stats.norm.ppf(1.0 - 1.0 / (n * np.e))
        )
    )


def probabilistic_sharpe(sr: float, sr_star: float, t: int, skew: float, kurt: float) -> float:
    """Phi((SR - SR*) sqrt(T-1) / sqrt(1 - g3 SR + (g4-1)/4 SR^2)); ``kurt`` is non-excess."""
    denom = 1.0 - skew * sr + (kurt - 1.0) / 4.0 * sr**2
    if t < 2 or denom <= 0:
        return float("nan")
    return float(stats.norm.cdf((sr - sr_star) * np.sqrt(t - 1.0) / np.sqrt(denom)))


def sharpe(returns: np.ndarray) -> float:
    """Per-period Sharpe (mean / sd, ddof=1), rf = 0."""
    r = np.asarray(returns, dtype=float)
    s = r.std(ddof=1)
    return float(r.mean() / s) if s > 0 else float("nan")


def deflated_sharpe(returns: np.ndarray, var_sr: float, n_trials: float) -> float:
    """DSR of one return series given the cross-trial Sharpe variance and (effective) trial count."""
    r = np.asarray(returns, dtype=float)
    r = r[np.isfinite(r)]
    sr = sharpe(r)
    skew = float(stats.skew(r, bias=True))
    kurt = float(stats.kurtosis(r, fisher=False, bias=True))
    return probabilistic_sharpe(sr, expected_max_sharpe(var_sr, n_trials), len(r), skew, kurt)
