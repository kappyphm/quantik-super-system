"""Factors and matured labels at a cutoff, from point-in-time bars.

Every value uses only bars whose ``known_at`` is at or before the cutoff. The
label is the gross return of a feasible entry after the cutoff, held for the
horizon, and becomes known when the exit bar is published.
"""

from __future__ import annotations

from collections.abc import Sequence
from collections import defaultdict
from dataclasses import dataclass, replace
from datetime import datetime, time, timedelta
from math import log
from statistics import NormalDist, fmean, pstdev

from app.market_rules import CEILING_LOCK_FRACTION, PRICE_LIMITS, normalize_exchange
from app.research.data import SESSION_CLOSE, Bar, MarketSnapshot, exchange_on
from app.research.model import VN_TZ, FeatureObservation, LabeledObservation, MaturedLabel, require_aware

V1_FACTORS = (
    "rs_20",            # 20-session return minus beta x benchmark return
    "return_5",         # short-term reversal input
    "volatility_20",    # stdev of daily returns
    "log_value_20",     # log mean traded value (VND)
    "amihud_20",        # mean |return| per billion VND traded
    "market_return_20",
    "market_volatility_20",
)
V2_EXTRA_FACTORS = (
    "momentum_120_20",  # return from 120 to 20 sessions ago (medium-term momentum, skips the last month)
    "high_120_gap",     # close / highest close of 120 sessions - 1 (distance to the recent high)
    "idio_vol_60",      # stdev of market-model residuals over 60 sessions
    "max_return_20",    # largest daily return in 20 sessions (lottery demand)
    "value_trend_5_60", # log(mean traded value 5 sessions / 60 sessions)
    "trend_quality_60", # R^2 of log close on time over 60 sessions, signed by the slope
)
FACTOR_SETS = {"pit-v1": V1_FACTORS, "pit-v2": V1_FACTORS + V2_EXTRA_FACTORS}
FACTOR_VERSION = "pit-v2"
FACTOR_NAMES = FACTOR_SETS[FACTOR_VERSION]
# Same value for every instrument at a cutoff: kept raw by the cross-sectional transform.
MARKET_FACTORS = frozenset({"market_return_20", "market_volatility_20"})

BETA_WINDOW = 60
LONG_WINDOW = 120
MIN_SESSIONS = BETA_WINDOW + 1
MIN_SESSIONS_BY_VERSION = {"pit-v1": BETA_WINDOW + 1, "pit-v2": LONG_WINDOW + 1}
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


def _signed_trend_quality(closes: Sequence[float]) -> float:
    """R^2 of log close regressed on time, with the sign of the slope."""
    ys = [log(c) for c in closes]
    xs = range(len(ys))
    mx, my = fmean(xs), fmean(ys)
    sxx = sum((x - mx) ** 2 for x in xs)
    syy = sum((y - my) ** 2 for y in ys)
    if syy == 0:
        return 0.0
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    r2 = sxy * sxy / (sxx * syy)
    return r2 if sxy >= 0 else -r2


def factor_values(
    bars: Sequence[Bar], benchmark: Sequence[Bar], version: str = FACTOR_VERSION
) -> tuple[float, ...] | None:
    """Factor vector from aligned history, or None when history is too short or
    the instrument and benchmark do not share the last sessions."""
    if version not in FACTOR_SETS:
        raise ValueError(f"unknown factor version {version}")
    need = MIN_SESSIONS_BY_VERSION[version]
    by_session = {b.session: b for b in benchmark}
    pairs = [(b, by_session[b.session]) for b in bars if b.session in by_session]
    if len(pairs) < need or pairs[-1][0].session != bars[-1].session:
        return None
    pairs = pairs[-need:]
    window = pairs[-MIN_SESSIONS:]
    asset = _returns([a for a, _ in window])
    market = _returns([m for _, m in window])
    last = [a for a, _ in window][-21:]
    mlast = [m for _, m in window][-21:]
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
    v1 = (
        ret20 - beta * mret20,
        ret5,
        pstdev(a20),
        log(mean_value),
        amihud,
        mret20,
        pstdev(m20),
    )
    if version == "pit-v1":
        return v1

    closes = [a.close for a, _ in pairs]
    alpha = fmean(asset) - beta * fmean(market)
    residuals = [a - alpha - beta * m for a, m in zip(asset, market, strict=True)]
    values = [a.traded_value for a, _ in pairs]
    value5, value60 = fmean(values[-5:]), fmean(values[-60:])
    if value5 <= 0 or value60 <= 0:
        return None
    return v1 + (
        closes[-21] / closes[-LONG_WINDOW - 1] - 1,
        closes[-1] / max(closes[-LONG_WINDOW:]) - 1,
        pstdev(residuals),
        max(a20),
        log(value5 / value60),
        _signed_trend_quality(closes[-60:]),
    )


def _average_ranks(values: Sequence[float]) -> list[float]:
    order = sorted(range(len(values)), key=values.__getitem__)
    ranks = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        for k in range(i, j + 1):
            ranks[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return ranks


def cross_sectional_normalize(
    observations: Sequence[FeatureObservation], names: Sequence[str] = FACTOR_NAMES
) -> list[FeatureObservation]:
    """Replace each instrument factor by its rank-Gaussian score among the
    observations available at the same cutoff.

    Ranks bound outliers and make factors comparable across cutoffs; only data
    of the same cutoff is used, so the transform adds no look-ahead. Market
    factors are identical across instruments and stay raw.
    """
    normal = NormalDist()
    by_cutoff: dict[datetime, list[int]] = defaultdict(list)
    for i, obs in enumerate(observations):
        if obs.available and obs.values is not None:
            by_cutoff[obs.cutoff_at].append(i)
    out = list(observations)
    for indexes in by_cutoff.values():
        n = len(indexes)
        columns = list(zip(*(observations[i].values for i in indexes), strict=True))
        scored = []
        for name, column in zip(names, columns, strict=True):
            if name in MARKET_FACTORS:
                scored.append(column)
            else:
                scored.append(tuple(normal.inv_cdf((r - 0.5) / n) for r in _average_ranks(column)))
        for row, i in enumerate(indexes):
            obs = observations[i]
            out[i] = replace(obs, values=tuple(col[row] for col in scored))
    return out


def observation_at(
    instrument_id: str, snapshot: MarketSnapshot, benchmark: Sequence[Bar], cutoff: datetime,
    version: str = FACTOR_VERSION,
) -> FeatureObservation:
    require_aware(cutoff)
    bars = snapshot.bars_as_of(instrument_id, cutoff)
    bench = [b for b in benchmark if b.known_at <= cutoff]
    values = factor_values(bars, bench, version) if bars and bench else None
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


def build_samples(
    snapshot: MarketSnapshot, benchmark: Sequence[Bar], cutoffs: Sequence[datetime], horizon: int = HORIZON,
    *, version: str = FACTOR_VERSION, cross_sectional: bool | None = None,
) -> list[LabeledObservation]:
    """Labeled observations for every listed instrument at each cutoff.

    ``cross_sectional`` defaults to on for pit-v2 and off for pit-v1.
    """
    if cross_sectional is None:
        cross_sectional = version != "pit-v1"
    observations, labels = [], []
    for cutoff in cutoffs:
        for instrument_id in snapshot.universe(cutoff):
            observations.append(observation_at(instrument_id, snapshot, benchmark, cutoff, version))
            labels.append(label_at(instrument_id, snapshot, cutoff, horizon))
    if cross_sectional:
        observations = cross_sectional_normalize(observations, FACTOR_SETS[version])
    return [LabeledObservation(obs, label) for obs, label in zip(observations, labels, strict=True)]
