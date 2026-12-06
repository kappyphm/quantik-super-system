from datetime import date, datetime, time, timedelta

import pytest

from app.market_calendar import TradingCalendar
from app.research import data as d
from app.research.model import VN_TZ

CAL = TradingCalendar()


def at(day: date, hh: int, mm: int = 0) -> datetime:
    return datetime.combine(day, time(hh, mm), tzinfo=VN_TZ)


def row(day, close, *, o=None, h=None, lo=None, volume=10_000):
    o = close if o is None else o
    return {"date": day.isoformat(), "open": o, "high": h or max(o, close), "low": lo or min(o, close),
            "close": close, "volume": volume}


def sessions(start: date, n: int) -> list[date]:
    out, day = [], start
    while len(out) < n:
        if CAL.is_trading_day(day):
            out.append(day)
        day += timedelta(days=1)
    return out


class FakeAdapter:
    source = "fake"
    listing_coverage = d.CURRENT_ONLY

    def __init__(self, listings, bars, fail=()):
        self._listings, self._bars, self._fail = listings, bars, set(fail)

    def listings(self):
        return self._listings

    def daily_bars(self, instrument_id, start, end):
        if instrument_id in self._fail:
            raise RuntimeError("down")
        return [r for r in self._bars.get(instrument_id, []) if start.isoformat() <= r["date"] <= end.isoformat()]


MON = date(2026, 3, 2)


def test_daily_bar_is_known_after_close_plus_lag():
    known = d.bar_known_at(MON)
    assert known == at(MON, 15, 30)
    assert known > at(MON, 12) and known <= at(MON, 16)


def test_cutoffs_see_only_bars_known_by_then():
    days = sessions(MON, 3)
    snap = d.load_snapshot(
        FakeAdapter([d.Listing("AAA", "HOSE")], {"AAA": [row(x, 10 + i * 0.1) for i, x in enumerate(days)]}),
        start=days[0], end=days[-1], calendar=CAL,
    )
    last = days[-1]
    assert [b.session for b in snap.bars_as_of("AAA", at(last, 9))] == days[:2]
    assert [b.session for b in snap.bars_as_of("AAA", at(last, 12))] == days[:2]
    assert [b.session for b in snap.bars_as_of("AAA", at(last, 16))] == days


def test_prices_are_taken_as_vnd_without_unit_guessing():
    # Rows are VND by adapter contract (provider normalizes from the
    # source-declared unit). A penny stock at 400 VND must stay 400, never
    # be scaled x1000 by a magnitude heuristic.
    bars, issues = d.clean_bars("PNY", [row(MON, 400)], exchange="UPCOM", calendar=CAL)
    assert not issues and bars[0].close == pytest.approx(400)
    assert bars[0].traded_value == pytest.approx(400 * 10_000)
    bars, issues = d.clean_bars("AAA", [row(MON, 60_600)], exchange="HOSE", calendar=CAL)
    assert not issues and bars[0].close == pytest.approx(60_600)


def test_price_limit_check_skips_gaps_but_flags_adjacent_sessions():
    a, b, c = sessions(MON, 3)
    # +20% after a missing session: accumulated move, not a one-session move.
    bars, issues = d.clean_bars("AAA", [row(a, 10_000), row(c, 12_000)], exchange="HOSE", calendar=CAL)
    assert [bar.session for bar in bars] == [a, c] and not issues
    # The same +20% on the immediately following session is beyond the limit.
    _, issues = d.clean_bars("AAA", [row(a, 10_000), row(b, 12_000)], exchange="HOSE", calendar=CAL)
    assert [i.code for i in issues] == [d.BEYOND_PRICE_LIMIT]


@pytest.mark.parametrize(
    "bad,code",
    [
        (row(MON, 10_000, h=9_000), d.INCONSISTENT_OHLC),
        (row(MON, -1), d.INVALID_PRICE),
        (row(MON, 10_000, volume=-5), d.NEGATIVE_VOLUME),
        (row(date(2026, 3, 7), 10_000), d.NON_TRADING_DAY),
    ],
)
def test_invalid_bars_are_dropped_with_a_reason(bad, code):
    bars, issues = d.clean_bars("AAA", [bad], exchange="HOSE", calendar=CAL)
    assert bars == [] and [i.code for i in issues] == [code]


def test_conflicting_duplicates_are_dropped_identical_ones_kept():
    _, issues = d.clean_bars("AAA", [row(MON, 10_000), row(MON, 10_100)], exchange="HOSE", calendar=CAL)
    assert [i.code for i in issues] == [d.DUPLICATE_SESSION]
    bars, issues = d.clean_bars("AAA", [row(MON, 10_000), row(MON, 10_000)], exchange="HOSE", calendar=CAL)
    assert len(bars) == 1 and not issues


def test_move_beyond_the_exchange_limit_is_flagged():
    a, b = sessions(MON, 2)
    rows = [row(a, 10_000), row(b, 10_900)]  # +9%
    _, hose = d.clean_bars("AAA", rows, exchange="HOSE", calendar=CAL)
    _, hnx = d.clean_bars("AAA", rows, exchange="HNX", calendar=CAL)
    assert [i.code for i in hose] == [d.BEYOND_PRICE_LIMIT] and hnx == []


def test_universe_follows_listing_periods_including_delisted():
    days = sessions(MON, 6)
    history = [
        {"instrument_id": "OLD", "exchange": "HOSE", "delisted_on": days[3].isoformat()},
        {"instrument_id": "NEW", "exchange": "HNX", "listed_on": days[2].isoformat()},
        {"instrument_id": "MOV", "exchange": "UPCOM", "delisted_on": days[3].isoformat()},
        {"instrument_id": "MOV", "exchange": "HOSE", "listed_on": days[3].isoformat()},
    ]
    bars = {i: [row(x, 10_000) for x in days] for i in ("OLD", "NEW", "MOV")}
    adapter = d.ListingHistoryAdapter(FakeAdapter([], bars), history)
    snap = d.load_snapshot(adapter, start=days[0], end=days[-1], calendar=CAL)
    assert snap.listing_coverage == d.POINT_IN_TIME
    assert snap.universe(at(days[0], 16)) == ("MOV", "OLD")
    assert snap.universe(at(days[2], 16)) == ("MOV", "NEW", "OLD")
    assert snap.universe(at(days[4], 16)) == ("MOV", "NEW")
    assert d.exchange_on(snap.listings["MOV"], days[0]) == "UPCOM"
    assert d.exchange_on(snap.listings["MOV"], days[4]) == "HOSE"


def test_moved_instrument_uses_the_limit_of_the_day():
    a, b, c = sessions(MON, 3)
    periods = (d.Listing("MOV", "UPCOM", delisted_on=c), d.Listing("MOV", "HOSE", listed_on=c))
    rows = [row(a, 10_000), row(b, 11_200), row(c, 12_400)]  # +12% on UPCOM, then +10.7% on HOSE
    adapter = FakeAdapter(list(periods), {"MOV": rows})
    snap = d.load_snapshot(adapter, start=a, end=c, calendar=CAL)
    assert [b.session for b in snap.bars["MOV"]] == [a, b]
    assert [(i.session, i.code) for i in snap.issues] == [(c, d.BEYOND_PRICE_LIMIT)]


def test_session_states_distinguish_no_trade_and_missing():
    days = sessions(MON, 3)
    bars, _ = d.clean_bars("AAA", [row(days[0], 10_000), row(days[2], 10_000, volume=0)], exchange="HOSE", calendar=CAL)
    states = d.session_states(bars, (d.Listing("AAA", "HOSE"),), days[0], days[2], CAL)
    assert list(states.values()) == [d.TRADED, d.MISSING, d.NO_TRADE]


def test_failed_instrument_is_recorded_and_others_load():
    days = sessions(MON, 2)
    adapter = FakeAdapter(
        [d.Listing("AAA", "HOSE"), d.Listing("BBB", "HNX")],
        {"AAA": [row(x, 10_000) for x in days]},
        fail={"BBB"},
    )
    snap = d.load_snapshot(adapter, start=days[0], end=days[-1], calendar=CAL)
    assert set(snap.bars) == {"AAA"} and snap.failed == {"BBB": "RuntimeError"}
    assert snap.coverage(at(days[-1], 16)) == {"HNX": 0.0, "HOSE": 1.0}


def test_naive_cutoff_is_rejected():
    snap = d.MarketSnapshot("fake", d.CURRENT_ONLY, {}, {})
    with pytest.raises(ValueError):
        snap.universe(datetime(2026, 3, 2, 16))


class FakeProvider:
    def fetch_universe(self):
        return ["aaa", "BBB"]

    def exchanges(self):
        return {"AAA": "HSX"}

    def fetch_bars(self, symbol, lookback=252, end=None):
        return [row(MON - timedelta(days=7), 10_000), row(MON, 10_000)]


def test_vnstock_adapter_is_current_only_and_filters_the_window():
    adapter = d.VnstockAdapter(FakeProvider())
    assert adapter.listing_coverage == d.CURRENT_ONLY
    assert [(x.instrument_id, x.exchange) for x in adapter.listings()] == [("AAA", "HSX"), ("BBB", None)]
    assert [r["date"] for r in adapter.daily_bars("AAA", MON - timedelta(days=2), MON)] == [MON.isoformat()]
