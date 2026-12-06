"""Executable universe: VND liquidity floor, price-limit bad bars, ceiling
locks, Vietnamese trading calendar."""
from datetime import date, datetime
from zoneinfo import ZoneInfo

from app.market_calendar import TradingCalendar, parse_holidays
from app.pipeline import count_stale_sessions, expected_session_for, run_screening
from app.scheduler import _next_trigger
from app.scoring import R_BAD_BAR, is_ceiling_locked, rank_results, score_symbol
from tests.test_pipeline_api import FakeProvider
from tests.test_scoring import flat_index, make_bars, uptrend_bars

TZ = ZoneInfo("Asia/Ho_Chi_Minh")


def _trend(n=60, volume=200_000, start=20.0):
    step = start / 200
    return make_bars([start + i * step for i in range(n)], volumes=[volume] * n)


def test_liquidity_floor_is_traded_value_in_vnd():
    # 20 thousand VND x 200k shares = 4 billion VND: passes.
    liquid = score_symbol("AAA", _trend(volume=200_000), flat_index(60))
    assert liquid["hard_pass"] is True
    assert liquid["features"]["traded_value_20_vnd"] > 1_000_000_000
    # Same share volume at 2 thousand VND = 0.4 billion VND: fails.
    penny = score_symbol("PNY", _trend(volume=200_000, start=2.0), flat_index(60))
    assert penny["hard_pass"] is False
    assert "SCREENING_LOW_LIQUIDITY" in penny["rejection_reasons"]


def test_move_beyond_price_limit_marks_bad_bar():
    # A permanent -14% level shift from session 30 on: on HOSE (limit 7%) this
    # is an unadjusted corporate action, not a tradable session.
    closes = [20.0 + i * 0.01 for i in range(60)]
    closes = closes[:30] + [c * 0.86 for c in closes[30:]]
    result = score_symbol("BAD", make_bars(closes), flat_index(60), "HOSE")
    assert R_BAD_BAR in result["rejection_reasons"]
    assert result["ranking_eligible"] is False
    # The same move is legal on UPCOM (limit 15%) only within the allowance.
    upcom = score_symbol("BAD", make_bars(closes), flat_index(60), "UPCOM")
    assert R_BAD_BAR not in upcom["rejection_reasons"]


def test_ceiling_lock_detection_needs_known_exchange():
    closes = [20.0] * 59 + [20.0 * 1.069]
    highs = [c * 1.002 for c in closes]
    highs[-1] = closes[-1]
    bars = make_bars(closes, highs=highs)
    assert is_ceiling_locked(bars, "HOSE") is True
    assert is_ceiling_locked(bars, "HNX") is False  # 6.9% is far from the 10% limit
    assert is_ceiling_locked(bars, None) is None


def test_ceiling_locked_symbol_stays_off_the_buy_board():
    locked_bars = uptrend_bars(60)
    locked_bars[-1]["close"] = locked_bars[-2]["close"] * 1.07
    locked_bars[-1]["high"] = locked_bars[-1]["close"]
    locked = score_symbol("LCK", locked_bars, flat_index(60), "HOSE")
    other = score_symbol("OTH", uptrend_bars(60), flat_index(60), "HOSE")
    assert locked["ceiling_locked"] is True and locked["ranking_eligible"] is True
    ranked = rank_results([locked, other], top_n=5)
    assert [r["symbol"] for r in ranked["overall"]] == ["OTH"]
    assert "LCK" in [r["symbol"] for r in ranked["distribution"]]


def test_calendar_fixed_and_configured_holidays():
    calendar = TradingCalendar(parse_holidays("2027-02-08, 2027-02-09"))
    assert not calendar.is_trading_day(date(2026, 9, 2))  # National Day (Wed)
    assert not calendar.is_trading_day(date(2026, 4, 30))
    assert not calendar.is_trading_day(date(2027, 2, 8))  # configured Tết day
    assert calendar.is_trading_day(date(2027, 2, 10))
    assert calendar.previous_trading_day(date(2027, 2, 10)) == date(2027, 2, 5)


def test_expected_and_stale_sessions_skip_holidays():
    calendar = TradingCalendar()
    # Thu 3 Sep 2026 after close: Wed 2 Sep is a holiday.
    assert expected_session_for(datetime(2026, 9, 3, 9, 0, tzinfo=TZ), "PM", calendar) == "2026-09-01"
    assert count_stale_sessions("2026-09-01", "2026-09-03", calendar) == 1


def test_scheduler_skips_holidays():
    when, slot = _next_trigger(datetime(2026, 9, 1, 16, 0, tzinfo=TZ), TradingCalendar())
    assert (when.date(), slot) == (date(2026, 9, 3), "AM")


def test_run_records_exchange_and_status_metadata():
    class ExchangeProvider(FakeProvider):
        def exchanges(self):
            return {"AAA": "HSX", "BBB": "HNX"}

    summary = run_screening(slot="PM", provider=ExchangeProvider())
    from app.db import session_scope
    from app.models import ScreeningResult, ScreeningRun

    with session_scope() as session:
        run = session.get(ScreeningRun, summary["run_id"])
        assert run.meta["exchange_coverage"] == 1.0
        assert run.meta["listing_status_source"] == "UNAVAILABLE"
        row = session.query(ScreeningResult).filter_by(run_id=run.id, symbol="AAA").one()
        assert row.payload["exchange"] == "HOSE"
        assert row.payload["listing_status"] == "STATUS_UNKNOWN"
