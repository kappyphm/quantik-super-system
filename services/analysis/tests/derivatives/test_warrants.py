import math
from datetime import date

import numpy as np
import pytest
from hypothesis import assume, given, settings
from hypothesis import strategies as st

from quantik_analysis.derivatives import warrants as w
from quantik_analysis.derivatives.calendar import TradingCalendar
from quantik_analysis.derivatives.vanilla import PriceBoundsError, bsm_price

S, K, SIG, R, Q, T = 100.0, 100.0, 0.4, 0.05, 0.02, 0.25
DAY = 1.0 / 365.0
TIMES = tuple(T - DAY * (4 - i) * 1.4 for i in range(5))  # 5 phien cuoi
FIX = w.FixingSet(TIMES)
CALL = w.Warrant(K, 1.0)


@given(
    s=st.floats(20, 200),
    kr=st.floats(0.7, 1.4),
    sg=st.floats(0.1, 0.8),
    t=st.floats(0.05, 1.5),
    ratio=st.floats(1, 10),
    call=st.booleans(),
    r=st.floats(0, 0.1),
    q=st.floats(0, 0.05),
)
def test_single_fixing_equals_european_over_ratio(s, kr, sg, t, ratio, call, r, q):
    k = s * kr
    war = w.Warrant(k, ratio, call)
    fx = w.FixingSet((t,))
    expect = bsm_price(s, k, t, sg, r, q, call) / ratio
    assert w.mm_price(war, s, sg, r, q, t, fx) == pytest.approx(
        expect, rel=1e-10, abs=1e-12
    )
    assert w.geometric_asian_price(war, s, sg, r, q, t, fx) == pytest.approx(
        expect, rel=1e-10, abs=1e-12
    )
    assume(expect * ratio > 1e-3 * s)  # MC bat luc khi payoff hiem (khong mau nao ITM)
    res = w.mc_price(war, s, sg, r, q, t, fx, n_paths=2000)
    assert res.price == pytest.approx(
        expect, abs=max(5 * res.stderr, 1e-8) + 1e-6 * expect
    )


@pytest.mark.parametrize("is_call", [True, False])
def test_moment_matching_vs_monte_carlo_within_3se(is_call):
    war = w.Warrant(K, 2.0, is_call)
    mm = w.mm_price(war, S, SIG, R, Q, T, FIX)
    mc = w.mc_price(
        war, S, SIG, R, Q, T, FIX, n_paths=400_000, seed=11, control_variate=True
    )
    assert abs(mm - mc.price) <= 3 * mc.stderr + 1e-12
    plain = w.mc_price(
        war, S, SIG, R, Q, T, FIX, n_paths=400_000, seed=12, control_variate=False
    )
    assert abs(mm - plain.price) <= 3 * plain.stderr
    assert mc.stderr < plain.stderr / 5


def test_known_fixings_handled_exactly():
    known = w.FixingSet(TIMES[2:], (98.0, 103.0))
    for call in (True, False):
        war = w.Warrant(101.0, 1.0, call)
        mm = w.mm_price(war, S, SIG, R, Q, T, known)
        mc = w.mc_price(war, S, SIG, R, Q, T, known, n_paths=300_000, seed=3)
        assert abs(mm - mc.price) <= 3 * mc.stderr + 1e-9
    # tat ca fixing da biet -> gia tri xac dinh
    done = w.FixingSet((), (100.0, 102.0, 104.0, 99.0, 105.0))
    assert w.mm_price(CALL, S, SIG, R, Q, T, done) == pytest.approx(
        math.exp(-R * T) * 2.0
    )
    assert w.mm_price(w.Warrant(K, 1.0, False), S, SIG, R, Q, T, done) == 0.0
    assert w.mc_price(CALL, S, SIG, R, Q, T, done).stderr == 0.0
    assert w.geometric_asian_price(CALL, S, SIG, R, Q, T, done) == pytest.approx(
        math.exp(-R * T) * (math.exp(np.mean(np.log([100, 102, 104, 99, 105]))) - K)
    )


def test_certain_in_the_money_when_adjusted_strike_negative():
    fx = w.FixingSet((T,), (200.0, 200.0, 200.0, 200.0))  # A >= 160 luon > K=100
    war = w.Warrant(100.0, 1.0)
    df = math.exp(-R * T)
    exp_forward = S * math.exp((R - Q) * T)
    assert w.mm_price(war, S, SIG, R, Q, T, fx) == pytest.approx(
        df * ((800 + exp_forward) / 5 - 100)
    )
    assert w.mm_price(w.Warrant(100.0, 1.0, False), S, SIG, R, Q, T, fx) == 0.0
    mc = w.mc_price(war, S, SIG, R, Q, T, fx, n_paths=2000)
    assert mc.price == pytest.approx(
        df * ((800 + exp_forward) / 5 - 100), abs=5 * mc.stderr + 1e-9
    )


def test_antithetic_reduces_variance():
    n = 2000
    plain = [
        w.mc_price(
            CALL,
            S,
            SIG,
            R,
            Q,
            T,
            FIX,
            n_paths=n,
            seed=s,
            antithetic=False,
            control_variate=False,
        ).price
        for s in range(60)
    ]
    anti = [
        w.mc_price(
            CALL,
            S,
            SIG,
            R,
            Q,
            T,
            FIX,
            n_paths=n,
            seed=s,
            antithetic=True,
            control_variate=False,
        ).price
        for s in range(60)
    ]
    assert np.var(anti) < np.var(plain)


def test_control_variate_reduces_variance_and_stderr_is_honest():
    n = 2000
    kw = {"n_paths": n, "antithetic": True}
    plain = [
        w.mc_price(CALL, S, SIG, R, Q, T, FIX, seed=s, control_variate=False, **kw)
        for s in range(80)
    ]
    cv = [
        w.mc_price(CALL, S, SIG, R, Q, T, FIX, seed=s, control_variate=True, **kw)
        for s in range(80)
    ]
    assert np.var([r.price for r in cv]) < 0.1 * np.var([r.price for r in plain])
    # stderr bao cao khop do lech chuan thuc nghiem giua cac seed (trong 40%)
    assert np.mean([r.stderr for r in cv]) == pytest.approx(
        np.std([r.price for r in cv], ddof=1), rel=0.4
    )
    assert np.mean([r.stderr for r in plain]) == pytest.approx(
        np.std([r.price for r in plain], ddof=1), rel=0.4
    )
    assert all(0.9 < r.beta < 1.1 for r in cv)


def test_mc_inputs_and_crn():
    z = np.random.default_rng(0).standard_normal((100, 5))
    a = w.mc_price(CALL, S, SIG, R, Q, T, FIX, z=z)
    b = w.mc_price(CALL, S, SIG, R, Q, T, FIX, z=z)
    assert a == b
    with pytest.raises(ValueError):
        w.mc_price(CALL, S, SIG, R, Q, T, FIX, z=z[:, :3])
    with pytest.raises(ValueError):
        w.mc_price(CALL, -1, SIG, R, Q, T, FIX)
    with pytest.raises(ValueError):
        w.mc_price(CALL, S, SIG, R, Q, T / 2, FIX)  # t_expiry < fixing cuoi
    with pytest.raises(ValueError):
        w.mc_price(CALL, S, -0.1, R, Q, T, FIX)
    # khong CV, khong antithetic
    r = w.mc_price(
        CALL, S, SIG, R, Q, T, FIX, n_paths=500, antithetic=False, control_variate=False
    )
    assert r.n_paths == 500 and r.beta == 0.0


def test_fixing_set_validation():
    with pytest.raises(ValueError):
        w.FixingSet((-0.1,))
    with pytest.raises(ValueError):
        w.FixingSet((0.1,), (-5.0,))
    with pytest.raises(ValueError):
        w.FixingSet(())
    with pytest.raises(ValueError):
        w.Warrant(-1, 1)
    sh = w.FixingSet((0.001, 0.01)).shifted(0.005)
    assert sh.future_times == (0.0, 0.005)
    assert (
        w.FixingSet((0.1,), (1.0, 2.0)).n == 3
        and w.FixingSet((0.1,), (1.0, 2.0)).known_sum == 3.0
    )


def test_fixing_set_from_calendar():
    cal = TradingCalendar()
    expiry = date(2026, 12, 17)  # thu Nam; fixing 10,11,14,15,16/12
    known = {date(2026, 12, 10): 100.0, date(2026, 12, 11): 101.0}
    fx = w.fixing_set(date(2026, 12, 14), expiry, cal, known)
    assert fx.known_closes == (100.0, 101.0)
    assert fx.future_times[0] == 0.0
    assert fx.future_times[1] == pytest.approx(1 / 365) and fx.future_times[
        2
    ] == pytest.approx(2 / 365)
    assert fx.n == 5
    with pytest.raises(ValueError):
        w.fixing_set(
            date(2026, 12, 15), expiry, cal, {date(2026, 12, 10): 100.0}
        )  # thieu gia 11/12, 14/12
    full = w.fixing_set(date(2026, 12, 1), expiry, cal)
    assert len(full.future_times) == 5 and not full.known_closes


@settings(deadline=None, max_examples=30)
@given(st.floats(0.15, 0.7), st.floats(0.85, 1.15), st.booleans())
def test_mm_monotonic_and_bounded(sg, kr, call):
    war = w.Warrant(K * kr, 1.0, call)
    a = w.mm_price(war, S, sg, R, Q, T, FIX)
    b = w.mm_price(war, S, sg + 0.05, R, Q, T, FIX)
    assert 0 <= a <= b + 1e-12  # tang theo vol
    assert (
        a
        >= math.exp(-R * T)
        * max(
            (1 if call else -1)
            * (np.mean([S * math.exp((R - Q) * t) for t in TIMES]) - K * kr),
            0.0,
        )
        - 1e-9
    )


@pytest.mark.parametrize("is_call", [True, False])
def test_greeks_signs_and_mc_matches_mm(is_call):
    war = w.Warrant(K, 3.0, is_call)
    g = w.warrant_greeks(war, S, SIG, R, Q, T, FIX, method="mm")
    assert g.price == pytest.approx(w.mm_price(war, S, SIG, R, Q, T, FIX))
    assert (g.delta > 0) == is_call and abs(g.delta) < 1 / 3
    assert g.gamma > 0 and g.vega > 0 and g.theta < 0
    assert (g.rho > 0) == is_call
    gm = w.warrant_greeks(war, S, SIG, R, Q, T, FIX, method="mc", n_paths=60_000)
    assert gm.delta == pytest.approx(g.delta, rel=0.02, abs=2e-3)
    assert gm.vega == pytest.approx(g.vega, rel=0.03, abs=5e-3)
    assert gm.gamma == pytest.approx(g.gamma, rel=0.2, abs=2e-3)
    assert gm.theta == pytest.approx(g.theta, rel=0.1, abs=0.1)


def test_greeks_vs_vanilla_when_single_fixing():
    fx = w.FixingSet((T,))
    g = w.warrant_greeks(
        CALL, S, SIG, R, Q, T, fx, method="mm", spot_bump=1e-4, vol_bump=1e-4
    )
    from quantik_analysis.derivatives.vanilla import bsm_greeks

    ref = bsm_greeks(S, K, T, SIG, R, Q, True)
    assert g.delta == pytest.approx(ref.delta, rel=1e-4)
    assert g.gamma == pytest.approx(ref.gamma, rel=1e-3)
    assert g.vega == pytest.approx(ref.vega, rel=1e-4)
    assert g.vanna == pytest.approx(ref.vanna, rel=1e-3)
    assert g.vomma == pytest.approx(ref.vomma, rel=1e-3)
    assert g.rho == pytest.approx(ref.rho, rel=1e-4)
    assert g.theta == pytest.approx(ref.theta, rel=0.02)  # forward 1 ngay
    with pytest.raises(ValueError):
        w.warrant_greeks(CALL, S, SIG, R, Q, T, FIX, method="bad")


def test_greeks_at_expiry_have_zero_theta():
    fx = w.FixingSet((0.0,))
    g = w.warrant_greeks(CALL, S, SIG, R, Q, 0.0, fx)
    assert g.theta == 0.0


def test_implied_vol_roundtrip_and_bounds():
    war = w.Warrant(105.0, 2.0)
    price = w.mm_price(war, S, 0.37, R, Q, T, FIX)
    assert w.implied_vol_warrant(price, war, S, R, Q, T, FIX) == pytest.approx(
        0.37, abs=1e-8
    )
    with pytest.raises(PriceBoundsError):
        w.implied_vol_warrant(0.0, war, S, R, Q, T, FIX)
    with pytest.raises(PriceBoundsError):
        w.implied_vol_warrant(1e6, war, S, R, Q, T, FIX)
    with pytest.raises(PriceBoundsError):
        w.implied_vol_warrant(float("nan"), war, S, R, Q, T, FIX)


def test_breakeven_and_gearing():
    be = w.breakeven(w.Warrant(10_000, 5.0), 10_500, 200.0)
    assert be.price == 11_000 and be.move_pct == pytest.approx(11_000 / 10_500 - 1)
    assert be.gearing == pytest.approx(10_500 / 1000)
    be_put = w.breakeven(w.Warrant(10_000, 5.0, False), 10_500, 200.0)
    assert be_put.price == 9_000
    with pytest.raises(ValueError):
        w.breakeven(CALL, S, 0.0)


def test_richness():
    r = w.richness(0.45, 0.35, reference_std=0.05)
    assert (
        r.spread == pytest.approx(0.10)
        and r.label == "rich"
        and r.z_score == pytest.approx(2.0)
    )
    assert r.ratio == pytest.approx(0.45 / 0.35)
    assert w.richness(0.30, 0.35).label == "cheap"
    assert (
        w.richness(0.36, 0.35).label == "fair"
        and w.richness(0.36, 0.35).z_score is None
    )
    with pytest.raises(ValueError):
        w.richness(0.3, 0.0)


def test_dividend_adjustment_and_limits_reexport():
    adj = w.adjust_for_dividend(w.Warrant(10_000, 5.0), 9_800.0, 5.1)
    assert adj.strike == 9_800 and adj.ratio == 5.1 and adj.is_call
    assert w.cw_price_limits(1000, 10_000, 10_700, 9_300, 5) == (1140.0, 860.0)
    with pytest.raises(ValueError):
        w.adjust_for_dividend(CALL, -1.0, 1.0)
