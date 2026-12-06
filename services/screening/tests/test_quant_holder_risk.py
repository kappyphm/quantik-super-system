from datetime import date, datetime, time, timedelta

import pytest

from app.market_calendar import TradingCalendar
from app.research import data as d
from app.research import holder_risk as h
from app.research.model import VN_TZ

CAL = TradingCalendar()


def sessions(start, n):
    out, day = [], start
    while len(out) < n:
        if CAL.is_trading_day(day):
            out.append(day)
        day += timedelta(days=1)
    return out


DAYS = sessions(date(2025, 1, 6), 140)


def bars_from(closes, locked_floor_at=()):
    out = []
    for i, (day, c) in enumerate(zip(DAYS, closes)):
        if i in locked_floor_at:
            out.append(d.Bar(day, c, c, c, c, 1_000, d.bar_known_at(day)))
        else:
            out.append(d.Bar(day, c, c * 1.01, c * 0.99, c, 200_000, d.bar_known_at(day)))
    return out


def test_steady_stock_has_zero_risk():
    assert h.holder_risk(bars_from([20_000.0] * 100), 0.07) == 0.0


def test_too_little_history_gives_none():
    assert h.holder_risk(bars_from([20_000.0] * 50), 0.07) is None


def test_crash_counts_every_window_that_contains_it():
    closes = [20_000.0] * 100
    for i in range(80, 100):
        closes[i] = 17_000.0  # -15% from day 80 on
    risk = h.holder_risk(bars_from(closes), 0.07)
    # windows starting at 70..79 see the drop from 20,000; later starts are flat at 17,000
    assert risk == pytest.approx(10 / 90)


def test_floor_lock_is_an_event_even_without_a_large_loss():
    closes = [20_000.0] * 100
    closes[50] = 18_600.0  # -7% locked at the floor
    closes[51:] = [18_600.0] * 49
    risk = h.holder_risk(bars_from(closes, locked_floor_at={50}), 0.07)
    assert risk == pytest.approx(10 / 90)


def test_evidence_uses_only_known_bars():
    closes = [20_000.0] * 140
    snap = d.MarketSnapshot("f", d.CURRENT_ONLY, {"AAA": (d.Listing("AAA", "HOSE"),)}, {"AAA": tuple(bars_from(closes))})
    cutoff = datetime.combine(DAYS[100], time(12), tzinfo=VN_TZ)
    (ev,) = h.decision_evidence(snap, cutoff)
    assert ev.known_at == d.bar_known_at(DAYS[99]) and ev.known_at <= cutoff
    assert ev.holder_risk == 0.0 and ev.entry_eligible is True
