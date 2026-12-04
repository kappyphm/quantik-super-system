"""Price source protocol, OHLCV validation and cleaning.

The engine never stores prices: it receives DataFrames from a ``PriceSource``
and returns scores. Prices are in VND, volume in shares, index is a
``DatetimeIndex`` of trading sessions.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol

import numpy as np
import pandas as pd

from .market_rules import DEFAULT_RULES, Exchange, MarketRules

OHLCV_COLUMNS = ("open", "high", "low", "close", "volume")


@dataclass(frozen=True, slots=True)
class Listing:
    symbol: str
    exchange: Exchange
    sector: str | None = None


class PriceSource(Protocol):
    """Source of market data. Implementations may call the network; the core does not."""

    def listing(self) -> Sequence[Listing]: ...

    def fetch_ohlcv(
        self, symbols: Sequence[str], end: dt.date
    ) -> Mapping[str, pd.DataFrame]:
        """OHLCV per symbol with data up to and including ``end``. Missing symbols may be absent."""
        ...

    def fetch_index(self, end: dt.date) -> pd.DataFrame:
        """VNINDEX frame with at least a ``close`` column, data up to ``end``."""
        ...


@dataclass(frozen=True, slots=True)
class Validation:
    ok: bool
    reasons: tuple[str, ...]


def validate_ohlcv(df: pd.DataFrame) -> Validation:
    """Check structural validity of an OHLCV frame (no mutation)."""
    reasons: list[str] = []
    missing = [c for c in OHLCV_COLUMNS if c not in df.columns]
    if missing:
        return Validation(False, (f"MISSING_COLUMNS:{','.join(missing)}",))
    if len(df) == 0:
        return Validation(False, ("EMPTY",))
    if not isinstance(df.index, pd.DatetimeIndex):
        return Validation(False, ("INDEX_NOT_DATETIME",))
    if not df.index.is_unique:
        reasons.append("DUPLICATE_DATES")
    if not df.index.is_monotonic_increasing:
        reasons.append("INDEX_NOT_INCREASING")
    vals = df[list(OHLCV_COLUMNS)].to_numpy(dtype=float)
    if not np.isfinite(vals).all():
        reasons.append("NON_FINITE_VALUES")
        return Validation(False, tuple(reasons))
    o, h, lo, c, v = (df[k].to_numpy(dtype=float) for k in OHLCV_COLUMNS)
    if (np.minimum.reduce([o, h, lo, c]) <= 0).any():
        reasons.append("NON_POSITIVE_PRICE")
    if (h < np.maximum(o, c)).any() or (lo > np.minimum(o, c)).any() or (h < lo).any():
        reasons.append("HIGH_LOW_DO_NOT_ENCLOSE")
    if (v < 0).any():
        reasons.append("NEGATIVE_VOLUME")
    if "raw_close" in df.columns:
        rc = df["raw_close"].to_numpy(dtype=float)
        if not (np.isfinite(rc) & (rc > 0)).all():
            reasons.append("INVALID_RAW_CLOSE")
    return Validation(not reasons, tuple(reasons))


def flag_lock_days(
    df: pd.DataFrame,
    returns: pd.Series,
    exchange: Exchange | str,
    rules: MarketRules = DEFAULT_RULES,
) -> tuple[pd.Series, pd.Series]:
    """Ceiling/floor lock flags: close==high & r >= limit-tol (ceiling), close==low & r <= -(limit-tol)."""
    thr = rules.limit(exchange) - rules.lock_tolerance
    ceil = (df["close"] >= df["high"] - 1e-9) & (returns >= thr)
    floor = (df["close"] <= df["low"] + 1e-9) & (returns <= -thr)
    return ceil.fillna(False).astype(bool), floor.fillna(False).astype(bool)


@dataclass(frozen=True, slots=True)
class Prepared:
    """Validated and cleaned bars for one symbol."""

    symbol: str
    exchange: Exchange
    bars: pd.DataFrame  # validated OHLCV
    ret: pd.Series  # cleaned simple returns (errors set to 0, first bar NaN)
    price: pd.Series  # price index rebuilt from cleaned returns (continuous)
    error_flag: pd.Series  # |r| above error threshold
    ceil: pd.Series
    floor: pd.Series
    value: pd.Series  # close * volume in VND


def prepare(
    symbol: str,
    bars: pd.DataFrame,
    exchange: Exchange | str,
    rules: MarketRules = DEFAULT_RULES,
) -> Prepared:
    """Validate and clean; raises ``ValueError`` listing the reasons when invalid."""
    v = validate_ohlcv(bars)
    if not v.ok:
        raise ValueError(";".join(v.reasons))
    ex = Exchange(exchange)
    close = bars["close"].astype(float)
    raw = close.pct_change(fill_method=None)
    err = (raw.abs() > rules.error_threshold).fillna(False)
    ret = raw.mask(err, 0.0)
    price = (1.0 + ret.fillna(0.0)).cumprod()
    ceil, floor = flag_lock_days(bars, ret, ex, rules)
    value = close * bars["volume"].astype(float)
    return Prepared(symbol, ex, bars, ret, price, err, ceil, floor, value)
