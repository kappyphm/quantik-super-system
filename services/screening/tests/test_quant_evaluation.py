import random
from datetime import date, datetime, time, timedelta

import pytest

from app.market_calendar import TradingCalendar
from app.research import data as d
from app.research import evaluation as ev
from app.research.model import VN_TZ

CAL = TradingCalendar()


def sessions(start, n):
    out, day = [], start
    while len(out) < n:
        if CAL.is_trading_day(day):
            out.append(day)
        day += timedelta(days=1)
    return out


DAYS = sessions(date(2024, 1, 2), 200)


def walk(n, drift, seed, start=20_000.0):
    rng = random.Random(seed)
    out, c = [], start
    for _ in range(n):
        c *= 1 + drift + rng.gauss(0, 0.01)
        out.append(c)
    return out


def bars(closes, volume=200_000):
    return tuple(d.Bar(day, c, c * 1.005, c * 0.995, c, volume, d.bar_known_at(day)) for day, c in zip(DAYS, closes))


def market(n_names=30, signal=0.0002):
    bench = bars(walk(len(DAYS), 0.0, 99))
    data = {f"S{k:02d}": bars(walk(len(DAYS), (k - n_names / 2) * signal, k)) for k in range(n_names)}
    listings = {i: (d.Listing(i, "HOSE"),) for i in data}
    return d.MarketSnapshot("fake", d.CURRENT_ONLY, listings, data), bench


def test_spearman_handles_ties_and_small_samples():
    assert ev.spearman([1, 2, 3, 4], [10, 20, 30, 40]) == pytest.approx(1.0)
    assert ev.spearman([1, 2, 3, 4], [4, 3, 2, 1]) == pytest.approx(-1.0)
    assert ev.spearman([1, 1, 2], [1, 2, 3]) is not None
    assert ev.spearman([1, 2], [1, 2]) is None


def test_block_bootstrap_brackets_the_mean():
    by_day = {DAYS[i]: [0.01 + 0.001 * ((i % 7) - 3)] for i in range(40)}
    lo, hi = ev.block_bootstrap_ci(by_day)
    assert lo <= 0.01 <= hi
    assert ev.block_bootstrap_ci({DAYS[0]: [0.1]}) is None


def test_study_reports_development_and_holdout_separately():
    snap, bench = market()
    cutoffs = [datetime.combine(day, time(16), tzinfo=VN_TZ) for day in DAYS[100:185]]
    report = ev.run_study(snap, bench, cutoffs, roundtrip_cost=0.003, horizon=5, calibration_days=10)
    assert report.listing_coverage == d.CURRENT_ONLY
    assert report.gate_evidence is False
    assert report.development.cutoffs + report.holdout.cutoffs == len(cutoffs) - 5  # embargo of one horizon
    assert 0 < report.holdout.cutoffs < report.development.cutoffs
    assert all(s.holdout for s in report.scores[-report.holdout.cutoffs:])
    assert report.development.ready > 0
    assert report.development.mean_rank_ic is not None and report.development.mean_rank_ic > 0
    assert 0 <= report.development.interval_coverage <= 1


def test_unmatured_labels_are_not_scored_as_returns():
    snap, bench = market()
    last = [datetime.combine(DAYS[-2], time(16), tzinfo=VN_TZ)]
    report = ev.run_study(snap, bench, last, roundtrip_cost=0.003, horizon=5, calibration_days=10, holdout_fraction=0)
    (score,) = report.scores
    assert score.interval_n == 0 and score.universe_return is None
    assert score.good_return is None or not score.good
