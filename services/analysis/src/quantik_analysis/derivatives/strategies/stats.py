"""Thong ke danh gia chien luoc: Sharpe, Newey-West t, stationary bootstrap, DSR, max drawdown."""

from __future__ import annotations

import math
from collections.abc import Callable
from typing import NamedTuple

import numpy as np
from scipy import stats as st

EULER_GAMMA = 0.5772156649015329


def sharpe(x: np.ndarray, periods: int = 252) -> float:
    x = np.asarray(x, float)
    sd = x.std()
    return float(x.mean() / sd * math.sqrt(periods)) if sd > 0 else 0.0


def nw_t(x: np.ndarray, lag: int = 5) -> float:
    """t-stat cua trung binh voi phuong sai Newey-West (Bartlett)."""
    x = np.asarray(x, float)
    n = len(x)
    if n < 2:
        raise ValueError("can it nhat 2 quan sat")
    lag = min(lag, n - 1)
    e = x - x.mean()
    v = float(e @ e) / n
    for k in range(1, lag + 1):
        v += 2.0 * (1.0 - k / (lag + 1)) * float(e[k:] @ e[:-k]) / n
    if v <= 0:
        return 0.0
    return float(x.mean() / math.sqrt(v / n))


def stationary_bootstrap_indices(
    n: int, reps: int, mean_block: float, rng: np.random.Generator
) -> np.ndarray:
    """Chi so stationary bootstrap (Politis-Romano), shape (reps, n), vector hoa."""
    if mean_block < 1:
        raise ValueError("mean_block >= 1")
    jump = rng.random((reps, n)) < 1.0 / mean_block
    jump[:, 0] = True
    pos = np.arange(n)
    last = np.maximum.accumulate(np.where(jump, pos, 0), axis=1)
    base = rng.integers(0, n, size=(reps, n))
    start = np.take_along_axis(base, last, axis=1)
    return (start + (pos - last)) % n


def bootstrap_ci(
    x: np.ndarray,
    stat: Callable[[np.ndarray], float] = sharpe,
    reps: int = 2000,
    mean_block: float = 10.0,
    alpha: float = 0.05,
    seed: int | None = 1,
) -> tuple[float, float]:
    """Khoang tin cay percentile cua ``stat`` bang stationary bootstrap."""
    x = np.asarray(x, float)
    rng = np.random.default_rng(seed)
    idx = stationary_bootstrap_indices(len(x), reps, mean_block, rng)
    samples = x[idx]
    vals = np.array([stat(s) for s in samples])
    lo, hi = np.percentile(vals, [100 * alpha / 2, 100 * (1 - alpha / 2)])
    return float(lo), float(hi)


class DSR(NamedTuple):
    probability: float  # P(SR that > SR0) sau hieu chinh chon loc
    sr0_annual: (
        float  # nguong SR ky vong cua gia tri lon nhat trong N lan thu (nam hoa)
    )
    sr_annual: float


def expected_max_sharpe(n_trials: int, sr_variance: float) -> float:
    """SR0 (theo ky) = E[max SR] khi tat ca gia tri that = 0 (Bailey & Lopez de Prado)."""
    if n_trials < 2:
        raise ValueError("n_trials >= 2")
    g = EULER_GAMMA
    return math.sqrt(sr_variance) * (
        (1 - g) * st.norm.ppf(1 - 1.0 / n_trials)
        + g * st.norm.ppf(1 - 1.0 / (n_trials * math.e))
    )


def deflated_sharpe(
    returns: np.ndarray, n_trials: int, sr_variance: float, periods: int = 252
) -> DSR:
    """Deflated Sharpe Ratio. ``sr_variance`` = phuong sai SR THEO KY giua cac lan thu."""
    x = np.asarray(returns, float)
    t = len(x)
    if t < 3 or x.std() == 0:
        raise ValueError("can >= 3 quan sat va do lech chuan > 0")
    sr = float(x.mean() / x.std())
    skew = float(st.skew(x))
    kurt = float(st.kurtosis(x, fisher=False))
    sr0 = expected_max_sharpe(n_trials, sr_variance)
    denom = 1.0 - skew * sr + (kurt - 1.0) / 4.0 * sr * sr
    if denom <= 0:
        raise ValueError("mau so DSR khong duong (phan phoi qua lech)")
    z = (sr - sr0) * math.sqrt(t - 1) / math.sqrt(denom)
    return DSR(float(st.norm.cdf(z)), sr0 * math.sqrt(periods), sr * math.sqrt(periods))


def returns_on_margin(
    pnl_points: np.ndarray, price: np.ndarray | float, margin_rate: float
) -> np.ndarray:
    """Loi nhuan tren ky quy: pnl diem / (ty le ky quy * gia)."""
    return np.asarray(pnl_points, float) / (margin_rate * np.asarray(price, float))


def max_drawdown(returns: np.ndarray) -> float:
    """Max drawdown (am) cua chuoi loi nhuan cong don (don vi cua ``returns``)."""
    c = np.cumsum(np.asarray(returns, float))
    peak = np.maximum.accumulate(np.concatenate(([0.0], c)))[1:]
    return float((c - peak).min()) if len(c) else 0.0


def max_drawdown_on_margin(
    pnl_points: np.ndarray, price: np.ndarray | float, margin_rate: float
) -> float:
    """Max drawdown tinh tren ky quy (ty le cua von ky quy)."""
    return max_drawdown(returns_on_margin(pnl_points, price, margin_rate))
