"""Rank IC, Newey-West t-statistic and ICIR (methodology-spec.md §3.1)."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


def nw_lags(t: int) -> int:
    """Newey-West automatic lag: floor(4 * (T/100)^(2/9))."""
    return int(np.floor(4.0 * (max(t, 1) / 100.0) ** (2.0 / 9.0)))


def nw_variance_of_mean(x: np.ndarray, lags: int) -> float:
    """Bartlett-kernel long-run variance of the sample mean (population autocovariances)."""
    n = len(x)
    e = x - x.mean()
    v = float(e @ e) / n
    for lag in range(1, min(lags, n - 1) + 1):
        w = 1.0 - lag / (lags + 1.0)
        v += 2.0 * w * float(e[lag:] @ e[:-lag]) / n
    return v / n


def nw_t(x: pd.Series | np.ndarray, lags: int | None = None, min_obs: int = 20) -> float:
    """Newey-West t-statistic of the mean of ``x`` (NaN if fewer than ``min_obs`` observations)."""
    a = np.asarray(pd.Series(x).dropna(), dtype=float)
    if len(a) < min_obs:
        return float("nan")
    lg = nw_lags(len(a)) if lags is None else lags
    var = nw_variance_of_mean(a, lg)
    return float(a.mean() / np.sqrt(var)) if var > 1e-24 else float("nan")


def forward_returns(close: pd.DataFrame, horizon: int, lag: int = 1) -> pd.DataFrame:
    """Return from entry at close t+lag to close t+lag+horizon (signal at t uses data <= t only)."""
    return close.shift(-(lag + horizon)) / close.shift(-lag) - 1.0


def ic_series(factor: pd.DataFrame, fwd: pd.DataFrame, min_n: int = 30) -> pd.Series:
    """Per-date cross-sectional Spearman correlation (rows: dates, columns: symbols)."""
    ok = factor.notna() & fwd.notna()
    a, b = factor.where(ok), fwd.where(ok)
    ra, rb = a.rank(axis=1), b.rank(axis=1)
    ra, rb = ra.sub(ra.mean(axis=1), axis=0), rb.sub(rb.mean(axis=1), axis=0)
    num = (ra * rb).sum(axis=1)
    den = np.sqrt((ra**2).sum(axis=1) * (rb**2).sum(axis=1))
    ic = num / den.replace(0.0, np.nan)
    ic[ok.sum(axis=1) < min_n] = np.nan
    return ic


@dataclass(frozen=True, slots=True)
class ICSummary:
    n: int
    mean: float
    std: float
    icir: float  # mean / std per period
    t_ic: float  # icir * sqrt(T)
    nw_t: float
    hit: float


def ic_summary(ic: pd.Series, lags: int | None = None) -> ICSummary:
    x = ic.dropna()
    n = len(x)
    if n < 2:
        nan = float("nan")
        return ICSummary(n, nan, nan, nan, nan, nan, nan)
    m, s = float(x.mean()), float(x.std(ddof=1))
    icir = m / s if s > 1e-12 else float("nan")
    return ICSummary(n, m, s, icir, icir * np.sqrt(n), nw_t(x, lags, min_obs=2), float((x > 0).mean()))
