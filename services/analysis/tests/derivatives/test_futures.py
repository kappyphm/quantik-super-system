import math
from datetime import date

import pytest
from hypothesis import given
from hypothesis import strategies as st

from quantik_analysis.derivatives import futures as fut
from quantik_analysis.derivatives.calendar import TradingCalendar
from quantik_analysis.derivatives.curves import DividendSchedule, RateCurve
from quantik_analysis.derivatives.rules import VN30F, FuturesSpec, SettlementMethod

S, R, T = 1800.0, 0.05, 0.5


def test_carry_no_dividend_and_by_hand():
    assert fut.theoretical_futures(S, T, R) == pytest.approx(S * math.exp(R * T))
    divs = [(0.25, 10.0), (0.4, 6.0), (0.9, 100.0)]  # ky cuoi nam sau dao han -> bo qua
    by_hand = (S - 10 * math.exp(-R * 0.25) - 6 * math.exp(-R * 0.4)) * math.exp(R * T)
    assert fut.theoretical_futures(S, T, R, divs) == pytest.approx(by_hand, rel=1e-14)
    assert fut.theoretical_futures(S, T, R, pv_div=15.0) == pytest.approx(
        (S - 15) * math.exp(R * T)
    )
    assert fut.pv_dividends(divs, R, T) == pytest.approx(S - by_hand * math.exp(-R * T))
    assert fut.theoretical_basis(S, T, R, divs) == pytest.approx(by_hand - S)
    assert fut.basis(1810.0, S) == 10.0


def test_carry_validation():
    with pytest.raises(ValueError):
        fut.theoretical_futures(-1, T, R)
    with pytest.raises(ValueError):
        fut.theoretical_futures(S, -1, R)
    with pytest.raises(ValueError):
        fut.theoretical_futures(S, T, R, pv_div=S)


def test_curve_version_matches_flat():
    asof, exp = date(2026, 6, 1), date(2026, 12, 1)
    t = (exp - asof).days / 365
    sched = DividendSchedule.of([(date(2026, 9, 1), 10.0)])
    f = fut.theoretical_futures_from_curve(S, asof, exp, RateCurve.flat(R), sched)
    assert f == pytest.approx(fut.theoretical_futures(S, t, R, [(92 / 365, 10.0)]))
    assert fut.theoretical_futures_from_curve(
        S, asof, exp, RateCurve.flat(R)
    ) == pytest.approx(S * math.exp(R * t))


def test_mispricing_and_implied_dividend():
    f_theo = fut.theoretical_futures(S, T, R)
    assert fut.basis_mispricing(f_theo + 2.5, S, T, R) == pytest.approx(2.5)
    pv, fv = fut.implied_dividend(f_theo - 8.0, S, T, R)
    assert fv == pytest.approx(8.0)
    assert pv == pytest.approx(8.0 * math.exp(-R * T))
    # round trip: dung co tuc ngam dinh de tinh F
    assert fut.theoretical_futures(S, T, R, pv_div=pv) == pytest.approx(f_theo - 8.0)


@given(
    s=st.floats(500, 3000),
    t=st.floats(0.02, 2.0),
    r=st.floats(-0.02, 0.2),
    d1=st.floats(0, 30),
    d2=st.floats(0, 30),
)
def test_implied_carry_roundtrip(s, t, r, d1, d2):
    divs = [(0.3 * t, d1), (0.8 * t, d2)]
    f = fut.theoretical_futures(s, t, r, divs)
    assert fut.implied_carry(f, s, t, divs) == pytest.approx(r, abs=1e-9)


def test_implied_carry_simple_and_errors():
    assert fut.implied_carry(S * math.exp(0.07 * T), S, T) == pytest.approx(0.07)
    with pytest.raises(ValueError):
        fut.implied_carry(S, S, 0)
    with pytest.raises(ValueError):
        fut.implied_carry(-1, S, T)
    with pytest.raises(ValueError):
        fut.implied_carry(10 * S, S, T, [(0.1, 5.0)])  # ngoai khoang tim nghiem


def test_calendar_spread():
    fair = fut.calendar_spread_fair(S, 0.1, 0.2, R, [(0.05, 4.0), (0.15, 6.0)])
    f1 = fut.theoretical_futures(S, 0.1, R, [(0.05, 4.0)])
    f2 = fut.theoretical_futures(S, 0.2, R, [(0.05, 4.0), (0.15, 6.0)])
    assert fair == pytest.approx(f2 - f1)
    assert fut.calendar_spread_mispricing(
        f1, f2 + 1.0, S, 0.1, 0.2, R, [(0.05, 4.0), (0.15, 6.0)]
    ) == pytest.approx(1.0)
    assert fut.calendar_spread_fair(S, 0.1, 0.2, R) > 0
    with pytest.raises(ValueError):
        fut.calendar_spread_fair(S, 0.2, 0.1, R)


def test_roll_schedule_and_front():
    cal = TradingCalendar.from_holidays({date(2026, 12, 18)})
    ev = fut.roll_schedule(date(2026, 12, 1), date(2027, 1, 31), cal)
    assert [e.expiry for e in ev] == [date(2026, 12, 17), date(2027, 1, 21)]
    assert ev[0].roll_date == date(2026, 12, 21)  # 18/12 nghi, 19-20 cuoi tuan
    assert fut.front_expiry(date(2026, 12, 17), cal) == date(2026, 12, 17)
    assert fut.front_expiry(date(2026, 12, 21), cal) == date(2027, 1, 21)


def test_pnl_margin_fees():
    assert fut.pnl_points(1800, 1805, 2) == 10
    assert fut.pnl_points(1800, 1805, -2) == -10
    assert fut.pnl_vnd(1800, 1801.5, 1) == pytest.approx(150_000)
    assert fut.initial_margin(1800, -2) == pytest.approx(2 * 1800 * 100_000 * 0.17)
    cheap = FuturesSpec("T", initial_margin_rate=0.13)
    assert fut.initial_margin(1800, 1, cheap) == pytest.approx(1800 * 100_000 * 0.13)
    assert fut.calendar_nights(date(2026, 12, 11), date(2026, 12, 14)) == 3
    assert fut.overnight_fee_vnd(3, -2) == pytest.approx(3 * 2 * 2550)
    with pytest.raises(ValueError):
        fut.overnight_fee_vnd(-1)
    assert fut.round_trip_cost_points() == pytest.approx(0.314)
    assert fut.roll_cost_points() == pytest.approx(0.314)


def test_net_pnl_matches_research_roundtrip():
    # hoa gia, giu 0 dem -> mat dung 31.400 VND (5.700*2 + 1 tick*2*100.000)
    assert fut.net_pnl_vnd(1800, 1800) == pytest.approx(-31_400)
    assert fut.net_pnl_vnd(
        1800, 1800, nights=2, include_slippage=False
    ) == pytest.approx(-11_400 - 5_100)


def test_limits():
    ceiling, floor = fut.price_limits(1800.0)
    assert (ceiling, floor) == (1926.0, 1674.0)
    assert fut.within_limits(1926.0, 1800.0) and fut.within_limits(1674.0, 1800.0)
    assert not fut.within_limits(1926.1, 1800.0) and not fut.within_limits(
        1673.9, 1800.0
    )


def test_final_settlement():
    prices = [1800.0, 1802.0, 1804.0]
    assert fut.final_settlement_price(prices) == pytest.approx(
        1802.0
    )  # mac dinh AVG_LAST_30M
    close_spec = FuturesSpec("C", settlement=SettlementMethod.CLOSE)
    assert fut.final_settlement_price(prices, 1801.0, close_spec) == 1801.0
    assert fut.final_settlement_price(prices, None, close_spec) == 1804.0
    with pytest.raises(ValueError):
        fut.final_settlement_price([], None, close_spec)
    with pytest.raises(ValueError):
        fut.final_settlement_price([], 1800.0, VN30F)
