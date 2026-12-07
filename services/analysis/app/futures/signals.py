"""Daily trend signals on a front-month futures series.

The series rolls from one contract to the next, so prices are not comparable
across a roll. Signals use an adjusted series built from returns inside one
contract only: close to close on ordinary days, open to close on the first day
of a new contract. The jump between two contracts never shows up as a move.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from math import isfinite, sqrt
from statistics import pstdev


@dataclass(frozen=True)
class FuturesBar:
    session: date
    contract: str  # instrument code, constant until the roll
    open: float
    high: float
    low: float
    close: float
    volume: float = 0.0

    def __post_init__(self) -> None:
        values = (self.open, self.high, self.low, self.close)
        if not all(isfinite(v) and v > 0 for v in values):
            raise ValueError("prices must be positive and finite")
        if self.high < max(self.open, self.close) or self.low > min(self.open, self.close):
            raise ValueError("high/low must bound open and close")


def validate_series(bars: Sequence[FuturesBar]) -> None:
    for prev, cur in zip(bars, bars[1:]):
        if cur.session <= prev.session:
            raise ValueError("bars must be in strictly increasing session order")


def daily_returns(bars: Sequence[FuturesBar]) -> list[float]:
    """Return of each bar inside its own contract; the first bar has none (0)."""
    out = [0.0]
    for prev, cur in zip(bars, bars[1:]):
        base = prev.close if cur.contract == prev.contract else cur.open
        out.append(cur.close / base - 1)
    return out


def adjusted_closes(bars: Sequence[FuturesBar]) -> list[float]:
    """Price index that compounds within-contract returns, anchored at the last close."""
    if not bars:
        return []
    growth = [1.0]
    for r in daily_returns(bars)[1:]:
        growth.append(growth[-1] * (1 + r))
    scale = bars[-1].close / growth[-1]
    return [g * scale for g in growth]


def true_ranges(bars: Sequence[FuturesBar]) -> list[float]:
    out = []
    for i, bar in enumerate(bars):
        if i and bars[i - 1].contract == bar.contract:
            prev = bars[i - 1].close
            out.append(max(bar.high - bar.low, abs(bar.high - prev), abs(bar.low - prev)))
        else:
            out.append(bar.high - bar.low)
    return out


def atr(bars: Sequence[FuturesBar], window: int = 14) -> float | None:
    """Average true range in index points over the last ``window`` bars."""
    if len(bars) < window:
        return None
    ranges = true_ranges(bars)[-window:]
    return sum(ranges) / window


def realized_vol(bars: Sequence[FuturesBar], window: int = 20) -> float | None:
    """Annualized stdev of within-contract daily returns (250 sessions a year)."""
    returns = daily_returns(bars)[1:]
    if len(returns) < window:
        return None
    return pstdev(returns[-window:]) * sqrt(250)


def ema(values: Sequence[float], span: int) -> list[float]:
    alpha = 2 / (span + 1)
    out: list[float] = []
    for v in values:
        out.append(v if not out else alpha * v + (1 - alpha) * out[-1])
    return out


@dataclass(frozen=True)
class TrendParams:
    fast: int = 20
    slow: int = 50
    breakout: int = 20
    momentum: int = 10
    agreement: float = 2 / 3  # minimum |mean vote| to hold a position
    max_vol: float | None = 0.45  # annualized; above it the signal stands aside
    vol_window: int = 20

    def __post_init__(self) -> None:
        if not 1 < self.fast < self.slow or self.breakout < 2 or self.momentum < 1:
            raise ValueError("windows must satisfy 1 < fast < slow, breakout >= 2, momentum >= 1")
        if not 0 < self.agreement <= 1:
            raise ValueError("agreement must be within (0, 1]")

    @property
    def warmup(self) -> int:
        return max(self.slow, self.breakout + 1, self.momentum + 1, self.vol_window + 1)


@dataclass(frozen=True)
class Signal:
    session: date
    direction: int  # +1 long, -1 short, 0 flat
    votes: tuple[int, int, int]  # ema cross, breakout, momentum
    reason: str


def trend_signals(bars: Sequence[FuturesBar], params: TrendParams = TrendParams()) -> list[Signal]:
    """Signal at the close of every bar after warm-up, using bars up to that close only."""
    validate_series(bars)
    closes = adjusted_closes(bars)
    if not closes:
        return []
    # Anchoring at the last close rescales all prices by one constant: every rule
    # below compares prices of the same series, so the scale never matters and
    # no later price leaks into an earlier decision.
    fast, slow = ema(closes, params.fast), ema(closes, params.slow)
    returns = daily_returns(bars)
    out = []
    breakout_state = 0
    for i in range(len(bars)):
        if i >= params.breakout:
            window = closes[i - params.breakout:i]
            if closes[i] > max(window):
                breakout_state = 1
            elif closes[i] < min(window):
                breakout_state = -1
        if i + 1 < params.warmup:
            continue
        votes = (
            1 if fast[i] > slow[i] else -1,
            breakout_state,
            1 if closes[i] > closes[i - params.momentum] else -1,
        )
        score = sum(votes) / 3
        vol = pstdev(returns[i - params.vol_window + 1:i + 1]) * sqrt(250)
        if params.max_vol is not None and vol > params.max_vol:
            out.append(Signal(bars[i].session, 0, votes, "VOLATILITY_TOO_HIGH"))
        elif abs(score) + 1e-12 >= params.agreement:
            out.append(Signal(bars[i].session, 1 if score > 0 else -1, votes, "TREND"))
        else:
            out.append(Signal(bars[i].session, 0, votes, "NO_AGREEMENT"))
    return out
