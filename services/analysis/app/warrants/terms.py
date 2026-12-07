"""Covered warrant terms on HOSE: settlement window, last trading day and corporate-action adjustment.

Rules (docs/analysis/warrant-spec.md):
- European call, cash settled. Payment per warrant at maturity is
  max(S_settle - K, 0) / N, where N is the conversion ratio (N warrants for one
  underlying share).
- S_settle is the average closing price of the underlying over the five trading
  days before the maturity date, the maturity date excluded. When the underlying
  goes ex-rights inside those five days, the closes before the ex-date are
  adjusted with the exchange's adjustment factor.
- The last trading day is two trading days before the maturity date.
- On an ex-rights date of the underlying, K and N are both multiplied by
  a = adjusted reference price / previous close; K is rounded to the đồng and N
  to four decimals, so the intrinsic value per warrant is unchanged.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping
from dataclasses import dataclass, replace
from datetime import date, timedelta

from app.futures.contracts import ExpiryCalendar

SETTLEMENT_SESSIONS = 5
LAST_TRADING_OFFSET = 2  # trading days between the last trading day and maturity


@dataclass(frozen=True)
class WarrantTerms:
    symbol: str
    underlying: str
    strike: float  # VND per underlying share
    ratio: float  # warrants per underlying share
    maturity_date: date
    last_trading_date: date
    last_trading_date_inferred: bool = False
    issuer: str | None = None
    listing_date: date | None = None
    exchange: str | None = None
    name: str | None = None

    def __post_init__(self) -> None:
        if self.strike <= 0 or self.ratio <= 0:
            raise ValueError("strike and conversion ratio must be positive")


@dataclass(frozen=True)
class CorporateAction:
    """One ex-rights event of the underlying, per existing share."""

    ex_date: date
    cash_dividend: float = 0.0  # VND per share
    stock_ratio: float = 0.0  # new shares per existing share (stock dividend, bonus shares)
    rights_ratio: float = 0.0  # rights shares per existing share
    rights_price: float = 0.0  # VND per rights share


def adjusted_reference(previous_close: float, action: CorporateAction) -> float:
    """Exchange reference price on the ex-date: (P - D + p_r k_r) / (1 + k + k_r)."""
    price = (previous_close - action.cash_dividend + action.rights_price * action.rights_ratio) / (
        1 + action.stock_ratio + action.rights_ratio)
    if price <= 0:
        raise ValueError("adjusted reference price must be positive")
    return price


def adjustment_factor(previous_close: float, action: CorporateAction) -> float:
    if previous_close <= 0:
        raise ValueError("previous close must be positive")
    return adjusted_reference(previous_close, action) / previous_close


def adjust_terms(terms: WarrantTerms, previous_close: float, action: CorporateAction) -> WarrantTerms:
    """Strike and ratio after the underlying goes ex-rights."""
    a = adjustment_factor(previous_close, action)
    return replace(terms, strike=float(round(terms.strike * a)), ratio=round(terms.ratio * a, 4))


def adjust_fixings(closes: Mapping[date, float], previous_close: float,
                   action: CorporateAction) -> dict[date, float]:
    """Closes before the ex-date scaled by the adjustment factor, for the settlement average."""
    a = adjustment_factor(previous_close, action)
    return {day: close * a if day < action.ex_date else close for day, close in closes.items()}


def parse_ratio(value: object) -> float:
    """Conversion ratio as warrants per share: ``5``, ``"5"``, ``"5:1"`` or ``"2,5204:1"``."""
    if isinstance(value, (int, float)):
        ratio = float(value)
    else:
        text = str(value or "").strip().replace(" ", "")
        if not text:
            raise ValueError("empty conversion ratio")
        left, _, right = text.partition(":")
        ratio = float(left.replace(",", ".")) / (float(right.replace(",", ".")) if right else 1.0)
    if not ratio > 0:
        raise ValueError(f"conversion ratio must be positive, got {value!r}")
    return ratio


def infer_last_trading_date(maturity: date, calendar: ExpiryCalendar) -> date:
    day, left = maturity, LAST_TRADING_OFFSET
    while left:
        day -= timedelta(days=1)
        left -= calendar.is_trading_day(day)
    return day


def settlement_window(maturity: date, calendar: ExpiryCalendar, asof: date | None = None,
                      observed: Collection[date] = ()) -> list[date]:
    """The five trading days before maturity, oldest first.

    Days up to ``asof`` count only when they are in ``observed`` (sessions the
    underlying actually traded), so unannounced holidays in the past cannot shift
    the window; later days follow the calendar.
    """
    days: list[date] = []
    day = maturity
    seen = set(observed)
    while len(days) < SETTLEMENT_SESSIONS:
        day -= timedelta(days=1)
        if asof is not None and day <= asof and seen:
            if day in seen:
                days.append(day)
        elif calendar.is_trading_day(day):
            days.append(day)
    return sorted(days)


def settlement_price(closes: Mapping[date, float], window: list[date]) -> float | None:
    """Average of the window closes, ``None`` until all five are known."""
    if len(window) != SETTLEMENT_SESSIONS or any(d not in closes for d in window):
        return None
    return sum(closes[d] for d in window) / SETTLEMENT_SESSIONS


def cash_settlement(settle: float, terms: WarrantTerms) -> float:
    """Payment per warrant at maturity."""
    return max(settle - terms.strike, 0.0) / terms.ratio
