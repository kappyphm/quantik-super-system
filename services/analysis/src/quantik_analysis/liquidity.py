"""Thanh khoản: ADV20, hạng A/B/C/D, cổng giao dịch được."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from quantik_analysis.market_rules import liquidity_tier


@dataclass(frozen=True)
class LiquidityReport:
    adv20_vnd: float
    avg_volume20: float
    traded_days_20: int
    tier: str
    tradable: bool
    reasons: tuple[str, ...]


def analyze_liquidity(ohlcv: pd.DataFrame, min_adv20_vnd: float = 5e9) -> LiquidityReport:
    tail = ohlcv.tail(20)
    value = float((tail["close"] * tail["volume"]).mean())
    avg_vol = float(tail["volume"].mean())
    traded = int((tail["volume"] > 0).sum())
    reasons = []
    if value < min_adv20_vnd:
        reasons.append("ADV20_BELOW_MIN")
    if traded < 15:
        reasons.append("FEWER_THAN_15_TRADED_DAYS")
    return LiquidityReport(value, avg_vol, traded, liquidity_tier(value), not reasons, tuple(reasons))


def adv20_series(ohlcv: pd.DataFrame) -> pd.Series:
    return (ohlcv["close"] * ohlcv["volume"]).rolling(20).mean()
