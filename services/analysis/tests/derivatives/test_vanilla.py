import math

import pytest
from hypothesis import assume, given, settings
from hypothesis import strategies as st

from quantik_analysis.derivatives import vanilla as v

spot = st.floats(50, 500)
strike_ratio = st.floats(0.6, 1.6)
tt = st.floats(0.05, 2.0)
vol = st.floats(0.08, 0.8)
rate = st.floats(-0.01, 0.12)
yld = st.floats(0.0, 0.08)


def _well_conditioned(s, k, t, sg, r, q):
    f = s * math.exp((r - q) * t)
    d1 = (math.log(f / k) + 0.5 * sg * sg * t) / (sg * math.sqrt(t))
    return abs(d1) < 3.0


@given(spot, strike_ratio, tt, vol, rate, yld)
def test_put_call_parity(s, kr, t, sg, r, q):
    k = s * kr
    c = v.bsm_price(s, k, t, sg, r, q, True)
    p = v.bsm_price(s, k, t, sg, r, q, False)
    fwd, df = s * math.exp((r - q) * t), math.exp(-r * t)
    assert v.parity_residual(c, p, fwd, k, df) == pytest.approx(0, abs=1e-9 * s)
    assert v.put_from_call(c, fwd, k, df) == pytest.approx(p, abs=1e-9 * s)
    assert v.call_from_put(p, fwd, k, df) == pytest.approx(c, abs=1e-9 * s)


@given(spot, strike_ratio, tt, vol, rate, yld, st.booleans())
def test_no_arbitrage_bounds(s, kr, t, sg, r, q, is_call):
    k = s * kr
    price = v.bsm_price(s, k, t, sg, r, q, is_call)
    fwd, df = s * math.exp((r - q) * t), math.exp(-r * t)
    lo, hi = v.price_bounds(fwd, k, df, is_call)
    assert lo - 1e-12 <= price <= hi + 1e-12


@given(spot, strike_ratio, tt, vol, rate, yld, st.booleans())
def test_black76_equals_bsm_on_forward(s, kr, t, sg, r, q, is_call):
    k = s * kr
    f = s * math.exp((r - q) * t)
    a = v.bsm_price(s, k, t, sg, r, q, is_call)
    b = v.black76_price(f, k, t, sg, r, is_call)
    assert a == pytest.approx(b, rel=1e-12, abs=1e-12)


def _fd(fn, x, h):
    return (fn(x + h) - fn(x - h)) / (2 * h)


@settings(deadline=None)
@given(spot, strike_ratio, tt, vol, rate, yld, st.booleans())
def test_bsm_greeks_match_finite_difference(s, kr, t, sg, r, q, is_call):
    k = s * kr
    assume(_well_conditioned(s, k, t, sg, r, q))
    g = v.bsm_greeks(s, k, t, sg, r, q, is_call)
    price = lambda *a: v.bsm_price(*a, is_call=is_call)
    sc = 1e-5 * s
    ok = {"rel": 1e-4, "abs": 1e-7}
    assert g.price == pytest.approx(price(s, k, t, sg, r, q))
    assert g.delta == pytest.approx(
        _fd(lambda x: price(x, k, t, sg, r, q), s, sc), **ok
    )
    d_up = v.bsm_greeks(s + sc, k, t, sg, r, q, is_call).delta
    d_dn = v.bsm_greeks(s - sc, k, t, sg, r, q, is_call).delta
    assert g.gamma == pytest.approx((d_up - d_dn) / (2 * sc), **ok)
    assert g.vega == pytest.approx(
        _fd(lambda x: price(s, k, t, x, r, q), sg, 1e-5), **ok
    )
    assert g.theta == pytest.approx(
        -_fd(lambda x: price(s, k, x, sg, r, q), t, 1e-5), **ok
    )
    assert g.rho == pytest.approx(
        _fd(lambda x: price(s, k, t, sg, x, q), r, 1e-6), **ok
    )
    vg_up = v.bsm_greeks(s, k, t, sg + 1e-5, r, q, is_call)
    vg_dn = v.bsm_greeks(s, k, t, sg - 1e-5, r, q, is_call)
    assert g.vomma == pytest.approx((vg_up.vega - vg_dn.vega) / 2e-5, **ok)
    assert g.vanna == pytest.approx((vg_up.delta - vg_dn.delta) / 2e-5, **ok)
    c_up = v.bsm_greeks(s, k, t + 1e-5, sg, r, q, is_call).delta
    c_dn = v.bsm_greeks(s, k, t - 1e-5, sg, r, q, is_call).delta
    assert g.charm == pytest.approx(-(c_up - c_dn) / 2e-5, **ok)


@settings(deadline=None)
@given(spot, strike_ratio, tt, vol, rate, st.booleans())
def test_black76_greeks_match_finite_difference(f, kr, t, sg, r, is_call):
    k = f * kr
    assume(_well_conditioned(f, k, t, sg, r, r))  # forward = f
    g = v.black76_greeks(f, k, t, sg, r, is_call)
    price = lambda *a: v.black76_price(*a, is_call=is_call)
    ok = {"rel": 1e-4, "abs": 1e-7}
    assert g.delta == pytest.approx(
        _fd(lambda x: price(x, k, t, sg, r), f, 1e-5 * f), **ok
    )
    assert g.vega == pytest.approx(_fd(lambda x: price(f, k, t, x, r), sg, 1e-5), **ok)
    assert g.theta == pytest.approx(
        -_fd(lambda x: price(f, k, x, sg, r), t, 1e-5), **ok
    )
    assert g.rho == pytest.approx(_fd(lambda x: price(f, k, t, sg, x), r, 1e-6), **ok)
    vg_up = v.black76_greeks(f, k, t, sg + 1e-5, r, is_call)
    vg_dn = v.black76_greeks(f, k, t, sg - 1e-5, r, is_call)
    assert g.vanna == pytest.approx((vg_up.delta - vg_dn.delta) / 2e-5, **ok)
    c_up = v.black76_greeks(f, k, t + 1e-5, sg, r, is_call).delta
    c_dn = v.black76_greeks(f, k, t - 1e-5, sg, r, is_call).delta
    assert g.charm == pytest.approx(-(c_up - c_dn) / 2e-5, **ok)


def test_scaled_greeks_units():
    g = v.bsm_greeks(100, 100, 1.0, 0.2, 0.05, 0.0)
    sg = g.scaled()
    assert sg.vega == pytest.approx(g.vega / 100)
    assert sg.theta == pytest.approx(g.theta / 365)
    assert sg.rho == pytest.approx(g.rho / 100)
    assert sg.delta == g.delta


def test_known_value():
    # Hull: S=42,K=40,r=10%,sigma=20%,T=0.5 -> call 4.7594, put 0.8086
    assert v.bsm_price(42, 40, 0.5, 0.2, 0.1, 0.0, True) == pytest.approx(
        4.7594, abs=5e-5
    )
    assert v.bsm_price(42, 40, 0.5, 0.2, 0.1, 0.0, False) == pytest.approx(
        0.8086, abs=5e-5
    )


def test_degenerate_expiry_and_zero_vol():
    assert v.bsm_price(100, 90, 0.0, 0.2, 0.05, 0.0, True) == 10
    assert v.bsm_price(100, 110, 0.0, 0.2, 0.05, 0.0, True) == 0
    g = v.bsm_greeks(100, 90, 0.0, 0.2, 0.05, 0.0, True)
    assert g.delta == 1.0 and g.gamma == 0.0
    assert v.bsm_greeks(100, 110, 0.0, 0.2, 0.05, 0.0, True).delta == 0.0
    zv = v.black76_price(100, 90, 1.0, 0.0, 0.05, True)
    assert zv == pytest.approx(math.exp(-0.05) * 10)
    assert v.black76_greeks(100, 110, 1.0, 0.0, 0.05, False).delta < 0


def test_input_validation():
    with pytest.raises(ValueError):
        v.bsm_price(-1, 100, 1, 0.2, 0.05)
    with pytest.raises(ValueError):
        v.bsm_price(100, 100, -1, 0.2, 0.05)
    with pytest.raises(ValueError):
        v.bsm_price(100, 100, 1, -0.2, 0.05)


@settings(deadline=None)
@given(spot, strike_ratio, tt, vol, rate, yld, st.booleans())
def test_iv_roundtrip_bsm(s, kr, t, sg, r, q, is_call):
    k = s * kr
    assume(_well_conditioned(s, k, t, sg, r, q))
    price = v.bsm_price(s, k, t, sg, r, q, is_call)
    assert v.implied_vol_bsm(price, s, k, t, r, q, is_call) == pytest.approx(
        sg, rel=1e-6, abs=1e-7
    )


@settings(deadline=None)
@given(spot, strike_ratio, tt, vol, rate, st.booleans())
def test_iv_roundtrip_black76(f, kr, t, sg, r, is_call):
    k = f * kr
    assume(_well_conditioned(f, k, t, sg, r, r))
    price = v.black76_price(f, k, t, sg, r, is_call)
    assert v.implied_vol_black76(price, f, k, t, r, is_call) == pytest.approx(
        sg, rel=1e-6, abs=1e-7
    )


@pytest.mark.parametrize("is_call", [True, False])
def test_iv_rejects_prices_outside_bounds(is_call):
    s, k, t, r = 100.0, 100.0, 1.0, 0.05
    fwd, df = s * math.exp(r * t), math.exp(-r * t)
    lo, hi = v.price_bounds(fwd, k, df, is_call)
    for bad in (lo, lo - 1, hi, hi + 1, -5.0, float("nan")):
        with pytest.raises(v.PriceBoundsError):
            v.implied_vol_bsm(bad, s, k, t, r, 0.0, is_call)
    assert issubclass(v.PriceBoundsError, ValueError)


def test_iv_extreme_vol_limits_and_args():
    f, k, t, df = 100.0, 100.0, 1.0, 1.0
    near_upper = v.black76_price(f, k, t, 30.0, 0.0)  # IV > vol_max
    with pytest.raises(v.PriceBoundsError):
        v.implied_vol_forward(near_upper, f, k, t, df, True)
    with pytest.raises(v.PriceBoundsError):  # ATM nhung gia < gia tai vol toi thieu
        v.implied_vol_forward(1e-9, f, k, t, df, True)
    with pytest.raises(ValueError):
        v.implied_vol_forward(5.0, f, k, 0.0, df, True)
    with pytest.raises(ValueError):
        v.implied_vol_forward(5.0, -1, k, t, df, True)
