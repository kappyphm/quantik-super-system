import random
from datetime import date, datetime, time, timedelta

import pytest

from app.market_calendar import TradingCalendar
from app.research import data as d
from app.research import factors as f
from app.research.model import VN_TZ
from app.research.study import DecisionEvidence, build_research_boards

CAL = TradingCalendar()


def sessions(start: date, n: int) -> list[date]:
    out, day = [], start
    while len(out) < n:
        if CAL.is_trading_day(day):
            out.append(day)
        day += timedelta(days=1)
    return out


def at(day, hh, mm=0):
    return datetime.combine(day, time(hh, mm), tzinfo=VN_TZ)


def make_bars(days, closes, volume=200_000, opens=None):
    out = []
    for i, (day, c) in enumerate(zip(days, closes)):
        o = opens[i] if opens else c
        out.append(d.Bar(day, o, max(o, c) * 1.001, min(o, c) * 0.999, c, volume, d.bar_known_at(day)))
    return tuple(out)


def walk(n, drift=0.0, seed=1, start=20_000.0):
    rng = random.Random(seed)
    closes, c = [], start
    for _ in range(n):
        c *= 1 + drift + rng.gauss(0, 0.012)
        closes.append(round(c, 1))
    return closes


N = 200  # pit-v2 needs 121 aligned sessions
DAYS = sessions(date(2025, 1, 6), N)


def snapshot(bars_by_id, exchange="HOSE"):
    listings = {i: (d.Listing(i, exchange),) for i in bars_by_id}
    return d.MarketSnapshot("fake", d.CURRENT_ONLY, listings, bars_by_id)


def test_factors_need_enough_aligned_history():
    bench = make_bars(DAYS, walk(N, seed=9))
    short = make_bars(DAYS[-30:], walk(30))
    assert f.factor_values(short, bench) is None
    full = make_bars(DAYS, walk(N))
    values = f.factor_values(full, bench)
    assert values is not None and len(values) == len(f.FACTOR_NAMES)


def test_relative_strength_removes_the_market_move():
    market = walk(N, seed=3)
    bench = make_bars(DAYS, market)
    twin = make_bars(DAYS, [m * 2 for m in market])  # same returns as the market
    rs, *_ = f.factor_values(twin, bench)
    assert rs == pytest.approx(0.0, abs=1e-9)


def test_observation_ignores_bars_published_after_the_cutoff():
    bench = make_bars(DAYS, walk(N, seed=9))
    bars = list(make_bars(DAYS, walk(N)))
    snap_a = snapshot({"AAA": tuple(bars)})
    bars[-1] = d.Bar(DAYS[-1], 1, 1, 1, 1, 1, bars[-1].known_at)  # tamper with the last day
    snap_b = snapshot({"AAA": tuple(bars)})
    cutoff = at(DAYS[-1], 12)  # the last bar is published at 15:30
    a = f.observation_at("AAA", snap_a, bench, cutoff)
    b = f.observation_at("AAA", snap_b, bench, cutoff)
    assert a.values == b.values and a.known_at <= cutoff


def test_entry_timing_per_slot():
    bars = make_bars(DAYS[:5], [100.0, 101, 102, 103, 104], opens=[100.0, 100.5, 101.5, 102.5, 103.5])
    day = DAYS[2]
    morning = f.feasible_entry(bars, at(day, 9), 0.07)
    noon = f.feasible_entry(bars, at(day, 12), 0.07)
    evening = f.feasible_entry(bars, at(day, 16), 0.07)
    assert (morning.session_index, morning.price) == (2, 101.5)
    assert (noon.session_index, noon.price) == (2, 102)
    assert (evening.session_index, evening.price) == (3, 102.5)


def test_ceiling_locked_entry_cannot_fill():
    days = DAYS[:3]
    locked = d.Bar(days[2], 107, 107, 107, 107, 1_000, d.bar_known_at(days[2]))
    bars = make_bars(days[:2], [100.0, 100.0]) + (locked,)
    assert f.feasible_entry(bars, at(days[1], 16), 0.07) is None


def test_label_is_known_only_after_the_exit_bar():
    closes = [100.0 + i for i in range(30)]
    snap = snapshot({"AAA": make_bars(DAYS[:30], closes)})
    cutoff = at(DAYS[5], 16)
    label = f.label_at("AAA", snap, cutoff, horizon=10)
    assert label.entry_at == at(DAYS[6], 9, 15)
    assert label.known_at == d.bar_known_at(DAYS[16])
    assert label.gross_return == pytest.approx(closes[16] / closes[6] - 1)
    assert f.label_at("AAA", snap, at(DAYS[25], 16), horizon=10) is None


def test_illiquid_names_are_not_entry_eligible():
    snap = snapshot({"BIG": make_bars(DAYS[:30], [20_000.0] * 30, volume=100_000),
                     "TINY": make_bars(DAYS[:30], [2_000.0] * 30, volume=100_000)})
    cutoff = at(DAYS[29], 16)
    assert f.entry_eligible("BIG", snap, cutoff) is True
    assert f.entry_eligible("TINY", snap, cutoff) is False


def test_samples_feed_the_research_core_end_to_end():
    """A planted relation between relative strength and future return reaches
    the board through the unchanged research core."""
    n_days, n_names = N, 30
    bench = make_bars(DAYS, walk(n_days, seed=99))
    bars = {}
    for k in range(n_names):
        drift = (k - n_names / 2) * 0.0004
        bars[f"S{k:02d}"] = make_bars(DAYS, walk(n_days, drift=drift, seed=k))
    snap = snapshot(bars)
    cutoffs = [at(day, 16) for day in DAYS[f.MIN_SESSIONS_BY_VERSION[f.FACTOR_VERSION]:]]
    samples = f.build_samples(snap, bench, cutoffs, horizon=5)
    assert all(s.observation.known_at <= s.observation.cutoff_at for s in samples)
    target = cutoffs[-1]
    evidence = [DecisionEvidence(i, target, target - timedelta(hours=1), True, 0.1) for i in snap.universe(target)]
    boards = build_research_boards(samples, [target], evidence, calibration_days=10, roundtrip_cost=0.003)
    board = boards[0].board
    assert boards[0].fold.status == "READY"
    assert len(board.good) <= 5 and not board.avoid
    assert {c.instrument_id for c in board.good} <= {f"S{k:02d}" for k in range(n_names // 2, n_names)}
