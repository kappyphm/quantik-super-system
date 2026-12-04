"""Cross-sectional factor library (daily panel, trailing windows only).

Each function maps cleaned series of one symbol to a time series whose value at
``t`` depends only on data ``<= t`` (no look-ahead). ``compute_factors`` stacks
them per symbol; ``factor_panel`` pivots to date x symbol frames.

Evidence (equity-factor-backtest.md): ivol63, amihud63, max5 (negative) are
valid out of sample; high52 weak positive; ceil_freq63 negative; mom_12_1,
mom_6_1, trend_q, rev5, cmf20, turn_chg, beta252 did not survive OOS and are
kept for evaluation, not for the default composite.
"""

from __future__ import annotations

from collections.abc import Mapping

import numpy as np
import pandas as pd
from numpy.lib.stride_tricks import sliding_window_view

from .data import Prepared

FACTOR_NAMES = (
    "ivol63",
    "amihud63",
    "max5",
    "high52",
    "ceil_freq63",
    "trend_q",
    "mom_12_1",
    "mom_6_1",
    "rev5",
    "cmf20",
    "beta252",
    "turn_chg",
    "resid_mom",
)
VASICEK_WEIGHT = 0.6  # beta = 0.6 * ols + 0.4 * 1 (methodology-spec.md F6)


def _roll_cov_var(x: pd.Series, m: pd.Series, n: int) -> tuple[pd.Series, pd.Series, pd.Series]:
    """Population rolling cov(x,m), var(m), var(x) over n bars (NaN-strict)."""
    ex, em = x.rolling(n).mean(), m.rolling(n).mean()
    cov = (x * m).rolling(n).mean() - ex * em
    vm = (m * m).rolling(n).mean() - em * em
    vx = (x * x).rolling(n).mean() - ex * ex
    return cov, vm, vx


def ivol(ret: pd.Series, mret: pd.Series, n: int = 63) -> pd.Series:
    cov, vm, vx = _roll_cov_var(ret, mret, n)
    resid = vx - cov**2 / vm.where(vm > 1e-14)
    return np.sqrt(resid.clip(lower=0.0))


def beta(ret: pd.Series, mret: pd.Series, n: int = 252, shrink: float = VASICEK_WEIGHT) -> pd.Series:
    cov, vm, _ = _roll_cov_var(ret, mret, n)
    return shrink * cov / vm.where(vm > 1e-14) + (1.0 - shrink)


def amihud(ret: pd.Series, value: pd.Series, n: int = 63, min_periods: int = 40) -> pd.Series:
    """mean(|r| / value in bn VND); zero-value days are dropped."""
    a = (ret.abs() / (value / 1e9)).replace([np.inf, -np.inf], np.nan)
    return a.rolling(n, min_periods=min_periods).mean()


def max_k_mean(ret: pd.Series, k: int = 5, n: int = 21, min_valid: int = 15) -> pd.Series:
    """Mean of the top-k daily returns in the last n bars."""
    x = ret.to_numpy(dtype=float)
    out = np.full(len(x), np.nan)
    if len(x) >= n:
        w = sliding_window_view(x, n)
        valid = np.isfinite(w).sum(axis=1)
        top = np.partition(np.where(np.isfinite(w), w, -np.inf), n - k, axis=1)[:, n - k :]
        res = top.mean(axis=1)
        res[valid < max(min_valid, k)] = np.nan
        out[n - 1 :] = res
    return pd.Series(out, index=ret.index)


def trend_r2(price: pd.Series, n: int = 126) -> pd.Series:
    """R^2 of OLS ln(P) on time over n bars times sign of slope (signed R^2)."""
    y = np.log(price.to_numpy(dtype=float))
    out = np.full(len(y), np.nan)
    if len(y) >= n:
        w = sliding_window_view(y, n)
        t = np.arange(n, dtype=float)
        tc = t - t.mean()
        yc = w - w.mean(axis=1, keepdims=True)
        sxy = yc @ tc
        syy = (yc**2).sum(axis=1)
        with np.errstate(all="ignore"):
            r2 = sxy**2 / ((tc**2).sum() * syy)
        out[n - 1 :] = np.sign(sxy) * r2
    return pd.Series(out, index=price.index)


def cmf(bars: pd.DataFrame, n: int = 20) -> pd.Series:
    h, lo, c, v = (bars[k].astype(float) for k in ("high", "low", "close", "volume"))
    span = (h - lo).replace(0.0, np.nan)  # H == L (lock) is invalid -> contributes 0
    mfv = (((c - lo) - (h - c)) / span * v).fillna(0.0)
    return mfv.rolling(n).sum() / v.rolling(n).sum().replace(0.0, np.nan)


def resid_mom(ret: pd.Series, mret: pd.Series, n: int = 252, skip: int = 21) -> pd.Series:
    """Residual momentum: sum of market-model residuals over t-n+1..t-skip / their sd."""
    r, m = ret.fillna(0.0), mret.fillna(0.0)
    cov, vm, vx = _roll_cov_var(r, m, n)
    b = cov / vm.where(vm > 1e-14)
    alpha = r.rolling(n).mean() - b * m.rolling(n).mean()
    k = n - skip
    sr = r.rolling(k).sum().shift(skip)
    sm = m.rolling(k).sum().shift(skip)
    eps = sr - b * sm - k * alpha
    ve = (vx - b**2 * vm).clip(lower=1e-12)
    return eps / np.sqrt(ve * k)


def compute_factors(p: Prepared, mret: pd.Series) -> pd.DataFrame:
    """All factor time series for one symbol; ``mret`` is the VNINDEX return aligned by date."""
    m = mret.reindex(p.bars.index)
    r, price, value = p.ret, p.price, p.value
    f = pd.DataFrame(index=p.bars.index)
    f["ivol63"] = ivol(r, m, 63)
    f["amihud63"] = amihud(r, value)
    f["max5"] = max_k_mean(r)
    f["high52"] = price / price.rolling(252, min_periods=200).max()
    f["ceil_freq63"] = p.ceil.astype(float).rolling(63).sum()
    f["trend_q"] = trend_r2(price, 126)
    f["mom_12_1"] = price.shift(21) / price.shift(252) - 1.0
    f["mom_6_1"] = price.shift(21) / price.shift(126) - 1.0
    f["rev5"] = price / price.shift(5) - 1.0
    f["cmf20"] = cmf(p.bars)
    f["beta252"] = beta(r, m)
    f["turn_chg"] = value.rolling(20).mean() / value.rolling(120).mean().replace(0.0, np.nan)
    f["resid_mom"] = resid_mom(r, m)
    return f[list(FACTOR_NAMES)]


def factor_panel(
    prepared: Mapping[str, Prepared], index_close: pd.Series
) -> dict[str, pd.DataFrame]:
    """name -> DataFrame(date x symbol)."""
    mret = index_close.astype(float).pct_change(fill_method=None)
    per = {s: compute_factors(p, mret) for s, p in prepared.items()}
    return {
        name: pd.DataFrame({s: df[name] for s, df in per.items()}) for name in FACTOR_NAMES
    }
