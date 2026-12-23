"""Fetch the prices of one weekly report, compute it, forget the prices.

Prices live in memory for the call only (decision 0002). Every provider call
goes through the shared rate limiter, one at a time, so a weekly report slows
other requests by at most one call.
"""
from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo

from app import market
from app.config import Settings
from app.market import MarketDataError
from app.scoring import validate_bars
from app.weekly.context import PEER_WINDOW
from app.weekly.measure import ENGINE_BARS, WINDOW, WeeklyError, measure

logger = logging.getLogger(__name__)

VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")
INDEX_SYMBOL = "VNINDEX"
# Friday's bar is final after the closing auction and the put-through session.
WEEK_CLOSE = time(15, 30)
HISTORY_START = date(2013, 1, 1)
PEER_DAYS = 2 * PEER_WINDOW * 2
# Give up on the peers block instead of calling a failing provider 57 times.
MAX_PEER_FAILURES = 3


def _codes(value: str) -> tuple[str, ...]:
    return tuple(x.strip().upper() for x in value.split(",") if x.strip())


@dataclass(frozen=True)
class Sources:
    history: Callable[[str, date], list[dict]] = field(default=market.fetch_history)
    optional_history: Callable[[str, date], list[dict]] = field(default=market.fetch_optional_history)
    exchanges: Callable[[], dict[str, str]] = field(default=market.fetch_exchanges)


@dataclass(frozen=True)
class WeeklyInputs:
    """Everything the computation needs; no I/O happens after this."""

    symbol: str
    exchange: str
    bars: list[dict]
    index: list[dict]
    others: dict[str, tuple[str | None, list[dict]]]


def last_closed_friday(now: datetime) -> date:
    """Friday of the latest trading week that has ended at `now`."""
    local = now.astimezone(VN_TZ)
    friday = local.date() - timedelta(days=(local.weekday() - 4) % 7)
    return friday if local >= datetime.combine(friday, WEEK_CLOSE, VN_TZ) else friday - timedelta(days=7)


def _until(bars: list[dict], end: date) -> list[dict]:
    return [b for b in bars if b["date"] <= end.isoformat()]


def _fetch_others(symbol: str, symbols: tuple[str, ...], exchanges: dict[str, str], end: date,
                  fetch: Callable[[str, date], list[dict]]) -> dict[str, tuple[str | None, list[dict]]]:
    others, failures = {}, 0
    start = end - timedelta(days=PEER_DAYS)
    for other in symbols:
        if other == symbol or other not in exchanges:
            continue
        try:
            others[other] = (exchanges[other], _until(fetch(other, start), end))
            failures = 0
        except MarketDataError as exc:
            failures += 1
            logger.info("weekly peer %s unavailable for %s: %s", other, symbol, exc.code)
            if failures >= MAX_PEER_FAILURES or exc.code in ("VNSTOCK_AUTH_FAILED", "PROVIDER_COOLDOWN"):
                return {}
    return others


def load(symbol: str, now: datetime, settings: Settings, sources: Sources | None = None) -> WeeklyInputs:
    """Fetch the inputs. Raises WeeklyError or MarketDataError."""
    sources = sources or Sources()
    exchanges = sources.exchanges()
    exchange = exchanges.get(symbol)
    if exchange is None:
        raise WeeklyError("EXCHANGE_UNKNOWN", symbol)
    if exchange not in _codes(settings.weekly_exchanges):
        raise WeeklyError("EXCHANGE_NOT_VALIDATED", exchange)
    end = last_closed_friday(now)
    bars = _until(sources.history(symbol, HISTORY_START), end)
    invalid = validate_bars(bars[-ENGINE_BARS:]) if bars else "no session"
    if invalid is not None:
        raise WeeklyError("DATA_QUALITY_FAIL", invalid)
    if len(bars) <= WINDOW:
        raise WeeklyError("INSUFFICIENT_HISTORY", f"{len(bars)} sessions")
    index = _until(sources.history(INDEX_SYMBOL, HISTORY_START), end)
    if not index:
        raise MarketDataError("NO_DATA", INDEX_SYMBOL)
    others = _fetch_others(symbol, _codes(settings.weekly_peer_symbols), exchanges, end, sources.optional_history)
    return WeeklyInputs(symbol, exchange, bars, index, others)


def compute(inputs: WeeklyInputs) -> dict[str, Any]:
    """AnalysisReport payload with the `weekly` block. Pure and CPU bound."""
    deep, weekly = measure(inputs.symbol, inputs.exchange, inputs.bars, inputs.index, inputs.others)
    return {
        "symbol": inputs.symbol,
        "report_type": "weekly",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "bars_count": WINDOW,
        "last_session": inputs.bars[-1]["date"],
        "index_available": True,
        "deep": deep,
        "final_score": deep["final_score"]["score"],
        "rank": deep["final_score"]["rank"],
        "action": deep["action"]["action"],
        "forecast_ret": deep["agreement"]["forecast_ret"],
        "net_forecast_ret": deep["agreement"]["net_forecast_ret"],
        "trade_plan": deep["trade_plan"],
        "radar": deep["radar"],
        "weekly": weekly,
    }


def build_weekly(symbol: str, now: datetime, settings: Settings, sources: Sources | None = None) -> dict[str, Any]:
    return compute(load(symbol, now, settings, sources))
