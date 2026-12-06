"""Point-in-time market data for the quant path.

An adapter supplies listings and daily bars. This module stamps each bar with
the moment it became available, checks it, and serves only what was known at a
cutoff. Everything lives in memory for one run; nothing here is persisted.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from math import isfinite
from typing import Protocol

from app.market_calendar import TradingCalendar
from app.market_rules import PRICE_LIMIT_EPS, PRICE_LIMITS, WIDEST_PRICE_LIMIT, normalize_exchange
from app.research.model import VN_TZ, require_aware

SESSION_CLOSE = time(15, 0)
# Assumption, not a measured source property: a completed daily bar is
# treated as available 30 minutes after the 15:00 close. DNSE publishes
# end-of-day data after the close; the exact publication moment is not
# documented by the source, so the lag is configurable
# (QUANTIK_PUBLICATION_LAG_MINUTES) and must be re-validated per source
# before any gate relies on it. A too-short lag would let a backtest see
# bars that did not exist at the cutoff (look-ahead).
DEFAULT_PUBLICATION_LAG = timedelta(minutes=30)

# Bar issues. A bar with an issue is dropped from the view and reported.
DUPLICATE_SESSION = "DUPLICATE_SESSION"
NON_TRADING_DAY = "NON_TRADING_DAY"
INVALID_PRICE = "INVALID_PRICE"
INCONSISTENT_OHLC = "INCONSISTENT_OHLC"
NEGATIVE_VOLUME = "NEGATIVE_VOLUME"
BEYOND_PRICE_LIMIT = "BEYOND_PRICE_LIMIT"

# Session states for an instrument on a trading day inside its listing period.
TRADED = "TRADED"
NO_TRADE = "NO_TRADE"
MISSING = "MISSING"

# How far the listing source reaches back.
POINT_IN_TIME = "POINT_IN_TIME"
CURRENT_ONLY = "CURRENT_ONLY"


@dataclass(frozen=True)
class Bar:
    session: date
    open: float
    high: float
    low: float
    close: float
    volume: float
    known_at: datetime

    @property
    def traded_value(self) -> float:
        return self.close * self.volume


@dataclass(frozen=True)
class Listing:
    instrument_id: str
    exchange: str | None
    listed_on: date | None = None
    delisted_on: date | None = None

    def listed_at(self, day: date) -> bool:
        if self.listed_on is not None and day < self.listed_on:
            return False
        return self.delisted_on is None or day < self.delisted_on


@dataclass(frozen=True)
class BarIssue:
    instrument_id: str
    session: date
    code: str


class MarketDataAdapter(Protocol):
    source: str
    listing_coverage: str

    def listings(self) -> Sequence[Listing]: ...

    def daily_bars(self, instrument_id: str, start: date, end: date) -> Sequence[Mapping]: ...


def default_publication_lag() -> timedelta:
    """Configured publication lag (QUANTIK_PUBLICATION_LAG_MINUTES, default 30)."""
    from app.config import Settings

    return timedelta(minutes=Settings().publication_lag_minutes)


def bar_known_at(session: date, lag: timedelta | None = None) -> datetime:
    """A completed daily bar is available after the close plus the source's
    publication lag: a 16:00 cutoff sees the day's bar, 09:00 and 12:00 do not.
    ``lag=None`` uses the configured lag (see DEFAULT_PUBLICATION_LAG note)."""
    return datetime.combine(session, SESSION_CLOSE, tzinfo=VN_TZ) + (
        lag if lag is not None else default_publication_lag()
    )


def clean_bars(
    instrument_id: str,
    rows: Sequence[Mapping],
    *,
    exchange: str | None | Mapping[date, str | None],
    calendar: TradingCalendar,
    lag: timedelta | None = None,
) -> tuple[list[Bar], list[BarIssue]]:
    """Stamp availability and drop bars that cannot be real sessions.

    Rows must already be in VND: unit normalisation happens at the provider
    boundary from the source-declared price unit, never inferred from prices
    (a penny stock under 1,000 VND is indistinguishable from thousand-VND
    quotes by magnitude alone). ``exchange`` may map sessions to the exchange
    of the day for an instrument that moved. Returns the kept bars in session
    order and the issues."""
    issues: list[BarIssue] = []
    by_session: dict[date, list[Mapping]] = {}
    for row in rows:
        by_session.setdefault(date.fromisoformat(str(row["date"])[:10]), []).append(row)
    kept: list[Bar] = []
    prev_session: date | None = None
    prev_close: float | None = None
    for session in sorted(by_session):
        group = by_session[session]
        if len(group) > 1 and any(dict(r) != dict(group[0]) for r in group):
            issues.append(BarIssue(instrument_id, session, DUPLICATE_SESSION))
            continue
        row = group[0]
        if not calendar.is_trading_day(session):
            issues.append(BarIssue(instrument_id, session, NON_TRADING_DAY))
            continue
        o, h, lo, c = (float(row[k]) for k in ("open", "high", "low", "close"))
        volume = float(row["volume"])
        if not all(isfinite(v) and v > 0 for v in (o, h, lo, c)):
            issues.append(BarIssue(instrument_id, session, INVALID_PRICE))
            continue
        if not (lo <= min(o, c) and max(o, c) <= h):
            issues.append(BarIssue(instrument_id, session, INCONSISTENT_OHLC))
            continue
        if not isfinite(volume) or volume < 0:
            issues.append(BarIssue(instrument_id, session, NEGATIVE_VOLUME))
            continue
        day_exchange = exchange.get(session) if isinstance(exchange, Mapping) else exchange
        limit = PRICE_LIMITS.get(normalize_exchange(day_exchange) or "", WIDEST_PRICE_LIMIT)
        # Compare against the previous session's close only when this bar is
        # the immediately following trading session. Across a gap (halt,
        # suspension, dropped bar) the accumulated move is not a one-session
        # move, and corporate actions legitimately jump the reference price,
        # so the limit check is skipped instead of rejecting valid bars.
        adjacent = prev_session is not None and calendar.previous_trading_day(session) == prev_session
        if adjacent and prev_close and abs(c / prev_close - 1) > limit + PRICE_LIMIT_EPS:
            issues.append(BarIssue(instrument_id, session, BEYOND_PRICE_LIMIT))
            prev_session, prev_close = session, c
            continue
        kept.append(Bar(session, o, h, lo, c, volume, bar_known_at(session, lag)))
        prev_session, prev_close = session, c
    return kept, issues


def exchange_on(periods: Sequence[Listing], day: date) -> str | None:
    for period in periods:
        if period.listed_at(day):
            return period.exchange
    return None


def session_states(
    bars: Sequence[Bar], periods: Sequence[Listing], start: date, end: date, calendar: TradingCalendar
) -> dict[date, str]:
    """State of each trading day in [start, end] while listed. MISSING means the
    source has no bar; a halt cannot be told apart from a gap without a halt feed."""
    by_session = {bar.session: bar for bar in bars}
    states = {}
    day = start
    while day <= end:
        if calendar.is_trading_day(day) and any(p.listed_at(day) for p in periods):
            bar = by_session.get(day)
            states[day] = MISSING if bar is None else TRADED if bar.volume > 0 else NO_TRADE
        day += timedelta(days=1)
    return states


@dataclass(frozen=True)
class MarketSnapshot:
    """Bars and listings loaded once for a run, sliced by cutoff on demand."""

    source: str
    listing_coverage: str
    listings: Mapping[str, tuple[Listing, ...]]
    bars: Mapping[str, tuple[Bar, ...]]
    issues: tuple[BarIssue, ...] = ()
    failed: Mapping[str, str] = field(default_factory=dict)

    def universe(self, cutoff: datetime) -> tuple[str, ...]:
        require_aware(cutoff)
        day = cutoff.astimezone(VN_TZ).date()
        return tuple(sorted(i for i, periods in self.listings.items() if any(p.listed_at(day) for p in periods)))

    def bars_as_of(self, instrument_id: str, cutoff: datetime) -> tuple[Bar, ...]:
        require_aware(cutoff)
        return tuple(bar for bar in self.bars.get(instrument_id, ()) if bar.known_at <= cutoff)

    def coverage(self, cutoff: datetime) -> dict[str, float]:
        """Share of listed instruments per exchange whose latest known bar is the
        latest session known at the cutoff."""
        members = self.universe(cutoff)
        latest = max(
            (bars[-1].session for i in members if (bars := self.bars_as_of(i, cutoff))), default=None
        )
        totals: dict[str, list[int]] = {}
        for instrument_id in members:
            day = cutoff.astimezone(VN_TZ).date()
            exchange = normalize_exchange(exchange_on(self.listings[instrument_id], day)) or "UNKNOWN"
            known = self.bars_as_of(instrument_id, cutoff)
            counts = totals.setdefault(exchange, [0, 0])
            counts[1] += 1
            counts[0] += int(latest is not None and bool(known) and known[-1].session == latest)
        return {exchange: hit / total for exchange, (hit, total) in sorted(totals.items())}


def load_snapshot(
    adapter: MarketDataAdapter,
    *,
    start: date,
    end: date,
    calendar: TradingCalendar,
    lag: timedelta | None = None,
    instruments: Iterable[str] | None = None,
) -> MarketSnapshot:
    """Fetch listings and bars for [start, end]. A failing instrument is recorded
    in ``failed`` and the rest still load."""
    listings: dict[str, tuple[Listing, ...]] = {}
    for listing in adapter.listings():
        listings[listing.instrument_id] = (*listings.get(listing.instrument_id, ()), listing)
    wanted = sorted(listings if instruments is None else set(instruments) & set(listings))
    bars: dict[str, tuple[Bar, ...]] = {}
    issues: list[BarIssue] = []
    failed: dict[str, str] = {}
    for instrument_id in wanted:
        periods = listings[instrument_id]
        if not any(
            (p.listed_on is None or p.listed_on <= end) and (p.delisted_on is None or p.delisted_on > start)
            for p in periods
        ):
            continue
        try:
            rows = adapter.daily_bars(instrument_id, start, end)
        except Exception as exc:  # noqa: BLE001 - one instrument must not stop the load
            failed[instrument_id] = getattr(exc, "code", type(exc).__name__)
            continue
        sessions = {date.fromisoformat(str(r["date"])[:10]) for r in rows}
        exchange = periods[0].exchange if len(periods) == 1 else {d: exchange_on(periods, d) for d in sessions}
        kept, found = clean_bars(instrument_id, rows, exchange=exchange, calendar=calendar, lag=lag)
        bars[instrument_id] = tuple(kept)
        issues.extend(found)
    return MarketSnapshot(adapter.source, adapter.listing_coverage, listings, bars, tuple(issues), failed)


class VnstockAdapter:
    """Current listings and daily bars from the serving provider. The listing
    source returns today's symbols only, so delisted names are absent and the
    snapshot is marked CURRENT_ONLY."""

    source = "vnstock:DNSE"
    listing_coverage = CURRENT_ONLY

    def __init__(self, provider) -> None:
        self.provider = provider

    def listings(self) -> list[Listing]:
        symbols = self.provider.fetch_universe()
        exchanges = self.provider.exchanges()
        return [Listing(s.upper(), exchanges.get(s.upper())) for s in symbols]

    def daily_bars(self, instrument_id: str, start: date, end: date) -> list[Mapping]:
        lookback = (end - start).days + 1
        rows = self.provider.fetch_bars(instrument_id, lookback=lookback, end=end)
        return [r for r in rows if start.isoformat() <= str(r["date"])[:10] <= end.isoformat()]


class ListingHistoryAdapter:
    """Wraps a bar adapter with a listing history supplied as records, giving a
    POINT_IN_TIME universe. Delisted instruments carry ``delisted_on``; an
    instrument that moved exchange has one record per listing period."""

    listing_coverage = POINT_IN_TIME

    def __init__(self, bars: MarketDataAdapter, history: Iterable[Mapping]) -> None:
        self._bars = bars
        self.source = f"{bars.source}+listing-history"
        self._listings = [
            Listing(
                str(r["instrument_id"]).upper(),
                r.get("exchange"),
                date.fromisoformat(r["listed_on"]) if r.get("listed_on") else None,
                date.fromisoformat(r["delisted_on"]) if r.get("delisted_on") else None,
            )
            for r in history
        ]

    def listings(self) -> list[Listing]:
        return list(self._listings)

    def daily_bars(self, instrument_id: str, start: date, end: date) -> Sequence[Mapping]:
        return self._bars.daily_bars(instrument_id, start, end)
