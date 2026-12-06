"""Factors and matured labels at a cutoff, from point-in-time bars.

Every value uses only bars whose ``known_at`` is at or before the cutoff. The
label is the gross return of a feasible entry after the cutoff, held for the
horizon, and becomes known when the exit bar is published.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from math import log
from statistics import fmean, pstdev

from app.market_rules import CEILING_LOCK_FRACTION, PRICE_LIMITS, normalize_exchange
from app.research.data import SESSION_CLOSE, Bar, MarketSnapshot, exchange_on
from app.research.model import VN_TZ, FeatureObservation, LabeledObservation, MaturedLabel, require_aware

FACTOR_NAMES = (
    "rs_20",            # 20-session return minus beta x benchmark return
    "return_5",         # short-term reversal input
    "volatility_20",    # stdev of daily returns
    "log_value_20",     # log mean traded value (VND)
    "amihud_20",        # mean |return| per billion VND traded
    "market_return_20",
    "market_volatility_20",
)
FACTOR_VERSION = "pit-v1"

BETA_WINDOW = 60
MIN_SESSIONS = BETA_WINDOW + 1
HORIZON = 10
MIN_ENTRY_VALUE_VND = 1_000_000_000
OPEN_AT = time(9, 15)
AFTERNOON_AT = time(14, 45)


def _returns(bars: Sequence[Bar]) -> list[float]:
    return [bars[i].close / bars[i - 1].close - 1 for i in range(1, len(bars))]


def _beta(asset: Sequence[float], market: Sequence[float]) -> float:
    mx, my = fmean(market), fmean(asset)
    var = sum((m - mx) ** 2 for m in market)
    if var == 0:
        return 1.0
    return sum((m - mx) * (a - my) for m, a in zip(market, asset, strict=True)) / var


def factor_values(bars: Sequence[Bar], benchmark: Sequence[Bar]) -> tuple[float, ...] | None:
    """Factor vector from aligned history, or None when history is too short or
    the instrument and benchmark do not share the last sessions."""
    by_session = {b.session: b for b in benchmark}
    pairs = [(b, by_session[b.session]) for b in bars if b.session in by_session]
    if len(pairs) < MIN_SESSIONS or pairs[-1][0].session != bars[-1].session:
        return None
    pairs = pairs[-MIN_SESSIONS:]
    asset = _returns([a for a, _ in pairs])
    market = _returns([m for _, m in pairs])
    last = [a for a, _ in pairs][-21:]
    mlast = [m for _, m in pairs][-21:]
    ret20 = last[-1].close / last[0].close - 1
    mret20 = mlast[-1].close / mlast[0].close - 1
    ret5 = last[-1].close / last[-6].close - 1
    a20, m20 = asset[-20:], market[-20:]
    values20 = [b.traded_value for b in last[-20:]]
    mean_value = fmean(values20)
    amihud = fmean(abs(r) / (v / 1e9) for r, v in zip(a20, values20, strict=True) if v > 0) if mean_value > 0 else None
    if amihud is None:
        return None
    beta = _beta(asset, market)
    return (
        ret20 - beta * mret20,
        ret5,
        pstdev(a20),
        log(mean_value),
        amihud,
        mret20,
        pstdev(m20),
    )


def observation_at(instrument_id: str, snapshot: MarketSnapshot, benchmark: Sequence[Bar], cutoff: datetime) -> FeatureObservation:
    require_aware(cutoff)
    bars = snapshot.bars_as_of(instrument_id, cutoff)
    bench = [b for b in benchmark if b.known_at <= cutoff]
    values = factor_values(bars, bench) if bars and bench else None
    known = max(bars[-1].known_at, bench[-1].known_at) if bars and bench else cutoff
    return FeatureObservation(instrument_id, cutoff, min(known, cutoff), values)


@dataclass(frozen=True)
class Entry:
    session_index: int
    at: datetime
    price: float


def _ceiling_locked(bar: Bar, prev_close: float, limit: float | None) -> bool:
    return limit is not None and bar.low >= bar.high and bar.close / prev_close - 1 >= CEILING_LOCK_FRACTION * limit


def feasible_entry(bars: Sequence[Bar], cutoff: datetime, limit: float | None) -> Entry | None:
    """First executable buy after the cutoff. Before the morning open the buy is
    at that day's open; during the day at that day's close (afternoon session);
    after the close at the next session's open. A session with no volume or
    locked at the ceiling (low equals high at the limit) cannot fill."""
    local = cutoff.astimezone(VN_TZ)
    for i, bar in enumerate(bars):
        if i == 0:
            continue
        close_at = datetime.combine(bar.session, SESSION_CLOSE, tzinfo=VN_TZ)
        if close_at <= local:
            continue
        open_at = datetime.combine(bar.session, OPEN_AT, tzinfo=VN_TZ)
        if open_at > local:
            at, price = open_at, bar.open
        else:
            at, price = datetime.combine(bar.session, AFTERNOON_AT, tzinfo=VN_TZ), bar.close
        if bar.volume <= 0 or _ceiling_locked(bar, bars[i - 1].close, limit):
            return None
        return Entry(i, at, price)
    return None


def label_at(instrument_id: str, snapshot: MarketSnapshot, cutoff: datetime, horizon: int = HORIZON) -> MaturedLabel | None:
    """Gross return from the feasible entry to the close ``horizon`` sessions
    later. None when the exit is not in the loaded window. A failed fill gives a
    label with no return: the decision produced no position."""
    bars = snapshot.bars.get(instrument_id, ())
    exchange = normalize_exchange(exchange_on(snapshot.listings.get(instrument_id, ()), cutoff.astimezone(VN_TZ).date()))
    entry = feasible_entry(bars, cutoff, PRICE_LIMITS.get(exchange or ""))
    if entry is None:
        nxt = next((b for b in bars if datetime.combine(b.session, SESSION_CLOSE, tzinfo=VN_TZ) > cutoff), None)
        if nxt is None:
            return None
        start = datetime.combine(nxt.session, OPEN_AT, tzinfo=VN_TZ)
        start = max(start, cutoff + timedelta(minutes=1))
        return MaturedLabel(instrument_id, cutoff, start, start, max(nxt.known_at, start), None)
    exit_index = entry.session_index + horizon
    if exit_index >= len(bars):
        return None
    exit_bar = bars[exit_index]
    completed = datetime.combine(exit_bar.session, SESSION_CLOSE, tzinfo=VN_TZ)
    return MaturedLabel(instrument_id, cutoff, entry.at, completed, exit_bar.known_at, exit_bar.close / entry.price - 1)


def entry_eligible(instrument_id: str, snapshot: MarketSnapshot, cutoff: datetime) -> bool:
    """Liquid enough to buy and not locked at the ceiling in the last known session."""
    bars = snapshot.bars_as_of(instrument_id, cutoff)
    if len(bars) < 21:
        return False
    if fmean(b.traded_value for b in bars[-20:]) < MIN_ENTRY_VALUE_VND:
        return False
    exchange = normalize_exchange(exchange_on(snapshot.listings.get(instrument_id, ()), bars[-1].session))
    return not _ceiling_locked(bars[-1], bars[-2].close, PRICE_LIMITS.get(exchange or ""))


def build_samples(snapshot: MarketSnapshot, benchmark: Sequence[Bar], cutoffs: Sequence[datetime], horizon: int = HORIZON) -> list[LabeledObservation]:
    samples = []
    for cutoff in cutoffs:
        for instrument_id in snapshot.universe(cutoff):
            observation = observation_at(instrument_id, snapshot, benchmark, cutoff)
            label = label_at(instrument_id, snapshot, cutoff, horizon)
            samples.append(LabeledObservation(observation, label))
    return samples
