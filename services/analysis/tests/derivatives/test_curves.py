import math
from datetime import date

import pytest

from quantik_analysis.derivatives.curves import Dividend, DividendSchedule, RateCurve


def test_flat_curve():
    c = RateCurve.flat(0.05)
    assert c.zero_rate(0.3) == 0.05 and c.zero_rate(10) == 0.05
    assert c.discount(2.0) == pytest.approx(math.exp(-0.1))
    assert c.forward_rate(1.0, 2.0) == pytest.approx(0.05)
    with pytest.raises(ValueError):
        c.discount(-1)
    with pytest.raises(ValueError):
        c.forward_rate(2, 1)


def test_interpolated_curve():
    c = RateCurve.from_points([0.25, 1.0], [0.04, 0.06])
    assert c.zero_rate(0.1) == 0.04  # ngoai suy phang
    assert c.zero_rate(2.0) == 0.06
    assert c.zero_rate(0.625) == pytest.approx(0.05)
    assert c.forward_rate(0.25, 1.0) == pytest.approx((0.06 - 0.04 * 0.25) / 0.75)


@pytest.mark.parametrize(
    "times,rates",
    [((), ()), ((1.0,), (0.1, 0.2)), ((1.0, 1.0), (0.1, 0.1)), ((-1.0,), (0.1,))],
)
def test_curve_validation(times, rates):
    with pytest.raises(ValueError):
        RateCurve(times, rates)


def test_dividend_schedule_pv_by_hand():
    asof = date(2026, 6, 1)
    sched = DividendSchedule.of(
        [(date(2026, 9, 1), 10.0), (date(2026, 6, 15), 5.0), (date(2027, 6, 1), 99.0)]
    )
    curve = RateCurve.flat(0.06)
    until = date(2026, 12, 1)
    t1, t2 = 14 / 365, 92 / 365
    expect = 5 * math.exp(-0.06 * t1) + 10 * math.exp(-0.06 * t2)
    assert sched.present_value(asof, until, curve) == pytest.approx(expect)
    assert len(sched.between(asof, until)) == 2
    t = 183 / 365
    assert sched.future_value(asof, until, curve) == pytest.approx(
        expect * math.exp(0.06 * t)
    )
    q = sched.equivalent_yield(1800.0, asof, until, curve)
    assert 1800 * math.exp(-q * t) == pytest.approx(1800 - expect)
    assert sched.equivalent_yield(1800.0, asof, asof, curve) == 0.0
    with pytest.raises(ValueError):
        sched.equivalent_yield(10.0, asof, until, curve)


def test_dividend_validation():
    with pytest.raises(ValueError):
        Dividend(date(2026, 1, 1), -1.0)
