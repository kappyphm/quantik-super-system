from datetime import date

import pytest
from hypothesis import given
from hypothesis import strategies as st

from quantik_analysis.derivatives.calendar import (
    TradingCalendar,
    nth_weekday,
    third_thursday,
    year_fraction,
)
from quantik_analysis.derivatives.rules import (
    CW_SPEC,
    VN30F,
    VN100F,
    CalendarRules,
    FuturesSpec,
    SettlementMethod,
    ceil_to_tick,
    cw_price_limits,
    floor_to_tick,
    futures_price_limits,
)


# ---------------------------------------------------------------- rules
def test_defaults_are_configurable_dataclasses():
    assert VN30F.multiplier == 100_000 and VN30F.tick == 0.1
    assert VN30F.initial_margin_rate == 0.17
    assert VN30F.settlement is SettlementMethod.AVG_LAST_30M
    assert VN100F.symbol == "VN100F"
    custom = FuturesSpec(
        "X", initial_margin_rate=0.13, settlement=SettlementMethod.CLOSE
    )
    assert custom.initial_margin_rate == 0.13
    with pytest.raises(AttributeError):
        VN30F.multiplier = 1  # type: ignore[misc]


def test_cost_points_match_research_convention():
    assert VN30F.fee_points_per_side == pytest.approx(0.057)
    assert VN30F.cost_points_per_side == pytest.approx(0.157)
    assert 2 * VN30F.cost_points_per_side == pytest.approx(0.314)


def test_tick_rounding():
    assert floor_to_tick(1233.33, 10) == 1230
    assert ceil_to_tick(766.67, 10) == 770
    assert floor_to_tick(1140.0, 10) == 1140  # khong mat do chinh xac so thuc
    assert ceil_to_tick(860.0, 10) == 860
    assert floor_to_tick(1.1, 0.1) == 1.1


def test_futures_limits():
    ceiling, floor = futures_price_limits(1800.0)
    assert ceiling == 1926.0 and floor == 1674.0
    ceiling, floor = futures_price_limits(1801.3)
    assert ceiling == 1927.3 and floor == 1675.3  # 1927.391 xuong, 1675.209 len


def test_cw_limits_exact_and_rounding():
    assert cw_price_limits(1000, 10_000, 10_700, 9_300, 5) == (1140.0, 860.0)
    # n=3: +-233.33 -> tran xuong, san len
    assert cw_price_limits(1000, 10_000, 10_700, 9_300, 3) == (1230.0, 770.0)


def test_cw_floor_minimum_and_validation():
    _, floor = cw_price_limits(50, 10_000, 10_700, 9_300, 2)
    assert floor == CW_SPEC.min_floor == 10
    with pytest.raises(ValueError):
        cw_price_limits(1000, 10_000, 10_700, 9_300, 0)
    with pytest.raises(ValueError):
        cw_price_limits(1000, 10_000, 9_000, 9_300, 5)


@given(
    ref=st.integers(10, 50_000).map(lambda x: x * 10.0),
    n=st.floats(0.5, 20),
    pct=st.floats(0.01, 0.15),
    u=st.integers(1_000, 200_000).map(float),
)
def test_cw_limits_properties(ref, n, pct, u):
    ceiling, floor = cw_price_limits(ref, u, u * (1 + pct), u * (1 - pct), n)
    assert ceiling <= ref + u * pct / n + 1e-6
    assert ceiling >= ref + u * pct / n - 10 - 1e-6
    assert floor >= 10
    assert floor <= max(ref, 10) + 1e-9
    for v in (ceiling, floor):
        assert abs(v / 10 - round(v / 10)) < 1e-6


# ------------------------------------------------------------- calendar
def test_third_thursday_known():
    assert third_thursday(2026, 12) == date(2026, 12, 17)
    assert third_thursday(2026, 1) == date(2026, 1, 15)  # 1/1/2026 la thu Nam
    assert third_thursday(2027, 3) == date(2027, 3, 18)


@given(st.integers(2000, 2100), st.integers(1, 12))
def test_third_thursday_property(y, m):
    d = third_thursday(y, m)
    assert d.weekday() == 3 and 15 <= d.day <= 21 and d.month == m


def test_nth_weekday_overflow():
    with pytest.raises(ValueError):
        nth_weekday(2026, 2, 3, 5)


def test_expiry_shift_previous_and_next():
    hol = {date(2026, 12, 17)}
    cal = TradingCalendar.from_holidays(hol)
    assert cal.expiry_date(2026, 12) == date(2026, 12, 16)
    cal_next = TradingCalendar.from_holidays(hol, CalendarRules(holiday_shift="next"))
    assert cal_next.expiry_date(2026, 12) == date(2026, 12, 18)
    # chuoi nghi lien tiep
    cal2 = TradingCalendar.from_holidays({date(2026, 12, 17), date(2026, 12, 16)})
    assert cal2.expiry_date(2026, 12) == date(2026, 12, 15)
    assert TradingCalendar().expiry_date(2026, 12) == date(2026, 12, 17)


def test_trading_day_helpers():
    cal = TradingCalendar.from_holidays({date(2026, 12, 14)})
    assert not cal.is_trading_day(date(2026, 12, 12))  # thu 7
    assert not cal.is_trading_day(date(2026, 12, 14))
    assert cal.next_trading_day(date(2026, 12, 11)) == date(2026, 12, 15)
    assert cal.next_trading_day(date(2026, 12, 11), inclusive=True) == date(
        2026, 12, 11
    )
    assert cal.prev_trading_day(date(2026, 12, 15)) == date(2026, 12, 11)
    assert cal.prev_trading_day(date(2026, 12, 15), inclusive=True) == date(
        2026, 12, 15
    )
    assert cal.add_trading_days(date(2026, 12, 11), 2) == date(2026, 12, 16)
    assert cal.add_trading_days(date(2026, 12, 16), -2) == date(2026, 12, 11)
    # (10/12, 17/12] : 11, 15, 16, 17 -> 4 (14 nghi)
    assert cal.trading_days_between(date(2026, 12, 10), date(2026, 12, 17)) == 4
    assert cal.trading_days_between(date(2026, 12, 17), date(2026, 12, 10)) == -4
    assert cal.trading_days_between(date(2026, 12, 10), date(2026, 12, 10)) == 0
    assert cal.trading_days(date(2026, 12, 10), date(2026, 12, 16)) == [
        date(2026, 12, 10),
        date(2026, 12, 11),
        date(2026, 12, 15),
        date(2026, 12, 16),
    ]


def test_year_fraction_act365():
    assert year_fraction(date(2026, 1, 1), date(2027, 1, 1)) == 1.0
    assert year_fraction(date(2024, 1, 1), date(2025, 1, 1)) == pytest.approx(366 / 365)
    assert TradingCalendar().year_fraction(
        date(2026, 1, 1), date(2026, 7, 2)
    ) == pytest.approx(182 / 365)
    assert year_fraction(date(2026, 1, 2), date(2026, 1, 1)) < 0


def test_next_expiry_and_range():
    cal = TradingCalendar()
    assert cal.next_expiry(date(2026, 12, 17)) == date(
        2026, 12, 17
    )  # dung ngay dao han van la ky gan
    assert cal.next_expiry(date(2026, 12, 18)) == date(2027, 1, 21)
    assert cal.next_expiry(date(2026, 12, 1), skip=1) == date(2027, 1, 21)
    assert cal.expiries_between(date(2026, 11, 1), date(2027, 1, 31)) == [
        date(2026, 11, 19),
        date(2026, 12, 17),
        date(2027, 1, 21),
    ]
    assert cal.roll_date(date(2026, 12, 17)) == date(2026, 12, 18)
    assert cal.roll_date(date(2026, 12, 17), 0) == date(2026, 12, 17)
