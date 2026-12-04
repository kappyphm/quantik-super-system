"""Long-only quantile portfolios with costs, lock-day entry rule and T+2 (§3.3).

Signal at date t uses data <= t. Entry at close of t+entry_lag; a stock whose entry
day is ceiling-locked is not bought (that slice stays in cash). Exit at close of
entry+hold; a floor-locked exit is pushed to the next unlocked day (max
``max_exit_delay``). ``hold`` must be >= the T+2 settlement minimum.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy import stats

from ..market_rules import DEFAULT_RULES, MarketRules


@dataclass(frozen=True, slots=True)
class BacktestConfig:
    n_quantiles: int = 5
    hold: int = 5
    entry_lag: int = 1
    max_exit_delay: int = 5
    periods_per_year: float = 52.0
    top_n: int | None = None  # also build an equal-weight top-N portfolio
    rules: MarketRules = DEFAULT_RULES


@dataclass(frozen=True, slots=True)
class Perf:
    n: int
    ann_return: float
    ann_vol: float
    sharpe: float
    max_dd: float
    hit_rate: float


@dataclass(frozen=True, slots=True)
class QuantileResult:
    net: pd.DataFrame  # period x quantile (1 = lowest signal)
    gross: pd.DataFrame
    turnover: pd.DataFrame  # one-way (sum of buys) per period
    universe_net: pd.Series  # equal weight of all valid names, same costs
    rho: float  # Spearman rho of mean gross return across quantiles vs quantile number
    topn_net: pd.Series | None = None
    topn_gross: pd.Series | None = None
    topn_turnover: pd.Series | None = None


def perf_stats(r: pd.Series, periods_per_year: float) -> Perf:
    x = r.dropna()
    n = len(x)
    if n < 2:
        nan = float("nan")
        return Perf(n, nan, nan, nan, nan, nan)
    growth = (1.0 + x).cumprod()
    ann = float(growth.iloc[-1] ** (periods_per_year / n) - 1.0)
    vol = float(x.std(ddof=1) * np.sqrt(periods_per_year))
    sr = float(x.mean() / x.std(ddof=1) * np.sqrt(periods_per_year)) if x.std(ddof=1) > 0 else float("nan")
    dd = float((growth / growth.cummax() - 1.0).min())
    return Perf(n, ann, vol, sr, dd, float((x > 0).mean()))


def _exit_index(floor: np.ndarray, x: int, max_delay: int) -> np.ndarray:
    """Exit row per symbol: x, pushed forward while floor-locked (bounded by data end)."""
    t = floor.shape[0]
    ix = np.full(floor.shape[1], min(x, t - 1))
    cols = np.arange(floor.shape[1])
    for _ in range(max_delay):
        lock = floor[ix, cols] & (ix < t - 1)
        if not lock.any():
            break
        ix = np.where(lock, ix + 1, ix)
    return ix


def _simulate(
    weights: list[np.ndarray], rets: list[np.ndarray], slips: list[np.ndarray], rules: MarketRules
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    gross, net, turn = [], [], []
    drift = np.zeros_like(weights[0])
    for w, r, sl in zip(weights, rets, slips, strict=True):
        d = w - drift
        buys, sells = np.clip(d, 0, None), np.clip(-d, 0, None)
        cost = float((buys * (rules.fee_per_side + sl)).sum() + (sells * (rules.fee_per_side + rules.sell_tax + sl)).sum())
        g = float((w * r).sum())
        gross.append(g)
        net.append(g - cost)
        turn.append(float(buys.sum()))
        drift = w * (1.0 + r) / (1.0 + g) if w.sum() > 0 else np.zeros_like(w)
    return np.array(gross), np.array(net), np.array(turn)


def quantile_portfolios(
    signal: pd.DataFrame,
    close: pd.DataFrame,
    ceil: pd.DataFrame,
    floor: pd.DataFrame,
    adv: pd.DataFrame,
    cfg: BacktestConfig | None = None,
) -> QuantileResult:
    """All frames share the same index/columns (date x symbol). ``signal`` NaN = not eligible."""
    cfg = cfg or BacktestConfig()
    if cfg.hold < cfg.rules.settlement_sessions:
        raise ValueError("hold is shorter than the T+2 settlement minimum")
    sig = signal.reindex_like(close)
    c = close.to_numpy(float)
    ce = ceil.reindex_like(close).fillna(False).to_numpy(bool)
    fl = floor.reindex_like(close).fillna(False).to_numpy(bool)
    av = adv.reindex_like(close).to_numpy(float)
    s = sig.to_numpy(float)
    t, n = c.shape
    q = cfg.n_quantiles
    slip_fn = np.vectorize(cfg.rules.slippage)
    wq: list[list[np.ndarray]] = [[] for _ in range(q)]
    wu: list[np.ndarray] = []
    wt: list[np.ndarray] = []
    rets: list[np.ndarray] = []
    slips: list[np.ndarray] = []
    dates = []
    for i in range(0, t, cfg.hold):
        e = i + cfg.entry_lag
        x = e + cfg.hold
        if x >= t:
            break
        xi = _exit_index(fl, x, cfg.max_exit_delay)
        cols = np.arange(n)
        p0, p1 = c[e], c[xi, cols]
        priced = np.isfinite(p0) & np.isfinite(p1) & (p0 > 0)
        elig = np.isfinite(s[i]) & priced
        if elig.sum() < q:
            continue
        buyable = elig & ~ce[e]
        r = np.where(priced, p1 / np.where(priced, p0, 1.0) - 1.0, 0.0)
        pct = pd.Series(np.where(elig, s[i], np.nan)).rank(pct=True).to_numpy()
        bucket = np.where(elig, np.minimum(np.ceil(pct * q), q), 0).astype(int)
        for j in range(q):
            members = bucket == j + 1
            k = int(members.sum())
            w = np.zeros(n)
            if k:
                w[members & buyable] = 1.0 / k
            wq[j].append(w)
        w = np.zeros(n)
        w[buyable] = 1.0 / elig.sum()
        wu.append(w)
        if cfg.top_n:
            order = np.argsort(-np.where(elig, s[i], -np.inf), kind="stable")[: min(cfg.top_n, int(elig.sum()))]
            w = np.zeros(n)
            w[order[buyable[order]]] = 1.0 / len(order)
            wt.append(w)
        rets.append(r)
        slips.append(slip_fn(np.nan_to_num(av[i], nan=0.0)))
        dates.append(sig.index[e])
    if not dates:
        raise ValueError("no valid rebalance periods")
    idx = pd.DatetimeIndex(dates)
    gross, net, turn = {}, {}, {}
    for j in range(q):
        g, nt, tn = _simulate(wq[j], rets, slips, cfg.rules)
        gross[j + 1], net[j + 1], turn[j + 1] = g, nt, tn
    _, un, _ = _simulate(wu, rets, slips, cfg.rules)
    gdf = pd.DataFrame(gross, index=idx)
    means = gdf.mean().to_numpy()
    rho = float("nan")
    if q > 2 and np.ptp(means) > 0:
        rho = float(stats.spearmanr(np.arange(1, q + 1), means).statistic)
    tg = tn_ = tt = None
    if cfg.top_n:
        g_, n_, t_ = _simulate(wt, rets, slips, cfg.rules)
        tg, tn_, tt = pd.Series(g_, index=idx), pd.Series(n_, index=idx), pd.Series(t_, index=idx)
    return QuantileResult(
        pd.DataFrame(net, index=idx), gdf, pd.DataFrame(turn, index=idx), pd.Series(un, index=idx), rho,
        tn_, tg, tt,
    )
