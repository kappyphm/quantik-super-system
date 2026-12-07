"""Covered warrant terms and daily bars from vnstock 6, in memory only.

What vnstock 6.0.2 reads for warrants (from the installed package's route table):

| Need | Call | Sources |
| --- | --- | --- |
| Warrant list with terms | ``Reference(src).warrant.list()`` | ``ssi`` (underlying, strike, ratio, last trading and maturity dates); ``dnse`` lists symbols only |
| Warrant daily bars | ``Market(src).warrant(symbol).ohlcv(...)`` | ``ssi``, ``tcbs`` (DNSE has no warrant bars) |
| Underlying daily bars | ``Market(src).equity(symbol).ohlcv(...)`` | ``dnse``, ``fhsc``, ``ssi``, ``tcbs`` |

Terms and warrant bars therefore come from SSI FastConnect (``SSI_API_KEY`` and
``SSI_API_SECRET``); the underlying comes from DNSE like the rest of Analysis
(``DNSE_API_KEY`` and ``DNSE_API_SECRET``). TCBS needs an OTP session and is not
used. vnstock returns prices in thousands of đồng; this module returns VND.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any

from app.futures.contracts import ExpiryCalendar

from .terms import WarrantTerms, infer_last_trading_date, parse_ratio

TERMS_SOURCE = "ssi"
WARRANT_BARS_SOURCE = "ssi"
UNDERLYING_SOURCE = "dnse"
PRICE_SCALE = {None: 1000.0, "thousand_vnd": 1000.0, "dong": 1.0, "vnd": 1.0}


class WarrantDataError(Exception):
    def __init__(self, code: str, detail: str = ""):
        super().__init__(f"{code}: {detail}" if detail else code)
        self.code = code


@dataclass(frozen=True)
class DailyBar:
    session: date
    open: float
    high: float
    low: float
    close: float
    volume: float


def _records(frame: Any) -> list[dict]:
    if hasattr(frame, "to_dict"):
        return frame.to_dict("records")
    return list(frame or [])


def _scale(frame: Any) -> float:
    unit = (getattr(frame, "attrs", None) or {}).get("price_unit")
    if unit not in PRICE_SCALE:
        raise WarrantDataError("UNEXPECTED_PRICE_UNIT", f"price_unit={unit!r}")
    return PRICE_SCALE[unit]


def _day(raw: Any) -> date | None:
    if raw is None or raw != raw:  # None or NaN/NaT
        return None
    try:
        return date.fromisoformat(str(raw)[:10])
    except ValueError:
        return None


def to_bars(frame: Any) -> list[DailyBar]:
    """Provider rows to VND bars, oldest first. Rows that are not valid bars are dropped."""
    scale = _scale(frame)
    bars: dict[date, DailyBar] = {}
    for row in _records(frame):
        day = _day(row.get("time") or row.get("date") or row.get("trading_date"))
        if day is None:
            continue
        try:
            close = float(row["close"]) * scale
            bar = DailyBar(day, float(row.get("open") or row["close"]) * scale,
                           float(row.get("high") or row["close"]) * scale,
                           float(row.get("low") or row["close"]) * scale, close, float(row.get("volume") or 0))
        except (KeyError, TypeError, ValueError):
            continue
        if close > 0:
            bars[day] = bar
    return [bars[d] for d in sorted(bars)]


def to_terms(row: dict, scale: float, calendar: ExpiryCalendar) -> WarrantTerms:
    """One row of ``Reference().warrant.list()`` to terms; CW_TERMS_MISSING when incomplete."""
    symbol = str(row.get("symbol") or "").strip().upper()
    try:
        underlying = str(row.get("underlying_symbol") or "").strip().upper()
        strike = float(row["exercise_price"]) * scale
        ratio = parse_ratio(row.get("conversion_ratio"))
        maturity = _day(row.get("maturity_date"))
        if not underlying or maturity is None or strike <= 0:
            raise ValueError("underlying, strike and maturity are required")
    except (KeyError, TypeError, ValueError) as exc:
        raise WarrantDataError("CW_TERMS_MISSING", f"{symbol}: {exc}") from exc
    last = _day(row.get("last_trading_date"))
    return WarrantTerms(
        symbol=symbol, underlying=underlying, strike=strike, ratio=ratio, maturity_date=maturity,
        last_trading_date=last or infer_last_trading_date(maturity, calendar),
        last_trading_date_inferred=last is None,
        issuer=(str(row["issuer"]).strip() or None) if row.get("issuer") else None,
        listing_date=_day(row.get("listing_date")),
        exchange=str(row["exchange"]) if row.get("exchange") else None,
        name=str(row["name"]) if row.get("name") else None,
    )


def to_terms_list(frame: Any, calendar: ExpiryCalendar) -> list[WarrantTerms]:
    """All rows with complete terms; incomplete rows are skipped."""
    scale = _scale(frame)
    out = []
    for row in _records(frame):
        try:
            out.append(to_terms(row, scale, calendar))
        except WarrantDataError:
            continue
    return out


def _vnstock():
    try:
        import vnstock
    except ImportError as exc:
        raise WarrantDataError("VNSTOCK_NOT_INSTALLED", str(exc)) from exc
    return vnstock


def _call(fetch, source: str):
    try:
        return fetch()
    except WarrantDataError:
        raise
    except Exception as exc:  # provider errors come in many types
        code = getattr(exc, "code", None) or ""
        message = str(exc)
        if code == "VNSTOCK_CREDENTIAL_MISSING" or "CREDENTIAL_MISSING" in message:
            raise WarrantDataError(f"{source.upper()}_CREDENTIAL_MISSING", message) from exc
        if code == "VNSTOCK_INPUT_SOURCE_PARAM":
            raise WarrantDataError("SOURCE_UNSUPPORTED", message) from exc
        if "AUTH" in code or "auth" in message.lower() or "401" in message or "403" in message:
            raise WarrantDataError("PROVIDER_AUTH_FAILED", message) from exc
        raise WarrantDataError("PROVIDER_ERROR", message) from exc


def fetch_warrant_list(calendar: ExpiryCalendar, underlying: str | None = None) -> list[WarrantTerms]:
    """Listed warrants with terms, optionally for one underlying."""
    vnstock = _vnstock()
    frame = _call(lambda: vnstock.Reference(TERMS_SOURCE).warrant.list(), TERMS_SOURCE)
    terms = to_terms_list(frame, calendar)
    if underlying:
        terms = [t for t in terms if t.underlying == underlying.upper()]
    return terms


def fetch_terms(symbol: str, calendar: ExpiryCalendar) -> WarrantTerms:
    vnstock = _vnstock()
    frame = _call(lambda: vnstock.Reference(TERMS_SOURCE).warrant.list(), TERMS_SOURCE)
    scale = _scale(frame)
    for row in _records(frame):
        if str(row.get("symbol") or "").strip().upper() == symbol.upper():
            return to_terms(row, scale, calendar)
    raise WarrantDataError("UNKNOWN_WARRANT", symbol)


def _ohlcv(group: str, source: str, symbol: str, start: date, end: date) -> list[DailyBar]:
    vnstock = _vnstock()
    frame = _call(lambda: getattr(vnstock.Market(source), group)(symbol).ohlcv(
        start=start.isoformat(), end=end.isoformat(), interval="1D"), source)
    return to_bars(frame)


def fetch_warrant_bars(symbol: str, start: date, end: date) -> list[DailyBar]:
    """Daily bars of the warrant; empty before its first session."""
    return _ohlcv("warrant", WARRANT_BARS_SOURCE, symbol, start, end)


def fetch_underlying_bars(symbol: str, start: date, end: date) -> list[DailyBar]:
    bars = _ohlcv("equity", UNDERLYING_SOURCE, symbol, start, end)
    if not bars:
        raise WarrantDataError("NO_DATA", f"no {symbol} bars between {start} and {end}")
    return bars
