import math
from datetime import date

import numpy as np
import pytest

from quantik_analysis.derivatives import warrants as w
from quantik_analysis.derivatives.calendar import TradingCalendar
from quantik_analysis.derivatives.cw_screen import CwListing, ScreenContext, screen_cw
from quantik_analysis.derivatives.vanilla import bsm_price

S, K, SIG, R, T = 100.0, 100.0, 0.35, 0.05, 1.0
D = 1.0 / 365.0
FIX = w.FixingSet(tuple(T - D * (4 - i) for i in range(5)))
QUARTERLY = [(0.25, 0.5), (0.5, 0.5), (0.75, 0.5)]  # co tuc deu, truoc cua so fixing
CALL = w.Warrant(K, 2.0)


def test_single_fixing_equals_bsm_on_ex_dividend_spot():
    fx = w.FixingSet((T,))
    pv = sum(a * math.exp(-R * d) for d, a in QUARTERLY)
    expect = bsm_price(S - pv, K, T, SIG, R, 0.0, True) / 2.0
    assert w.mm_price(CALL, S, SIG, R, 0.0, T, fx, QUARTERLY) == pytest.approx(
        expect, rel=1e-12
    )
    mc = w.mc_price(CALL, S, SIG, R, 0.0, T, fx, dividends=QUARTERLY)
    assert mc.price == pytest.approx(expect, abs=1e-9 + 5 * mc.stderr)


def test_even_dividends_match_continuous_yield():
    pv = sum(a * math.exp(-R * d) for d, a in QUARTERLY)
    q = -math.log(1 - pv / S) / T  # S e^{-qT} = S - PV
    for call in (True, False):
        war = w.Warrant(K, 2.0, call)
        disc = w.mm_price(war, S, SIG, R, 0.0, T, FIX, QUARTERLY)
        cont = w.mm_price(war, S, SIG, R, q, T, FIX)
        assert disc == pytest.approx(cont, rel=2e-3)
        mc = w.mc_price(
            war, S, SIG, R, 0.0, T, FIX, n_paths=200_000, dividends=QUARTERLY
        )
        assert mc.price == pytest.approx(cont, rel=5e-3)
    # co tuc lam gia call giam, put tang
    nodiv_call = w.mm_price(CALL, S, SIG, R, 0.0, T, FIX)
    assert w.mm_price(CALL, S, SIG, R, 0.0, T, FIX, QUARTERLY) < nodiv_call


def test_dividend_inside_fixing_window_mm_vs_mc():
    divs = [(T - 2 * D, 3.0)]  # tra giua cua so fixing
    for call in (True, False):
        war = w.Warrant(K, 1.0, call)
        mm = w.mm_price(war, S, SIG, R, 0.01, T, FIX, divs)
        mc = w.mc_price(
            war, S, SIG, R, 0.01, T, FIX, n_paths=400_000, seed=5, dividends=divs
        )
        assert abs(mm - mc.price) <= 3 * mc.stderr + 1e-9
        no_div = w.mm_price(war, S, SIG, R, 0.01, T, FIX)
        assert (mm < no_div) == call  # co tuc lam call re di, put dat len


def test_dividend_edge_cases():
    base = w.mm_price(CALL, S, SIG, R, 0.0, T, FIX)
    outside = [(-0.1, 5.0), (0.0, 5.0), (T + 0.1, 5.0)]  # qua khu, hom nay, sau dao han
    assert w.mm_price(CALL, S, SIG, R, 0.0, T, FIX, outside) == pytest.approx(base)
    with pytest.raises(ValueError):
        w.mm_price(CALL, S, SIG, R, 0.0, T, FIX, [(0.5, 150.0)])
    with pytest.raises(ValueError):
        w.mc_price(CALL, -1.0, SIG, R, 0.0, T, FIX)


def test_dividends_flow_through_greeks_iv_and_known_fixings():
    known = w.FixingSet(FIX.future_times[2:], (98.0, 101.0))
    g = w.warrant_greeks(CALL, S, SIG, R, 0.0, T, known, dividends=QUARTERLY)
    gm = w.warrant_greeks(
        CALL, S, SIG, R, 0.0, T, known, method="mc", n_paths=40_000, dividends=QUARTERLY
    )
    assert g.price == pytest.approx(
        w.mm_price(CALL, S, SIG, R, 0.0, T, known, QUARTERLY)
    )
    assert gm.delta == pytest.approx(g.delta, rel=0.03, abs=3e-3)
    price = w.mm_price(CALL, S, 0.42, R, 0.0, T, known, QUARTERLY)
    iv = w.implied_vol_warrant(price, CALL, S, R, 0.0, T, known, dividends=QUARTERLY)
    assert iv == pytest.approx(0.42, abs=1e-8)


def _mc_itm(war, divs, n=400_000):
    rng = np.random.default_rng(1)
    times = np.asarray(FIX.future_times)
    pv = sum(a * math.exp(-R * d) for d, a in divs)
    x0 = S - pv
    dt = np.diff(times, prepend=0.0)
    z = rng.standard_normal((n, len(times)))
    x = x0 * np.exp(np.cumsum((R - 0.5 * SIG**2) * dt + SIG * np.sqrt(dt) * z, axis=1))
    esc = np.array(
        [sum(a * math.exp(-R * (d - t)) for d, a in divs if d > t) for t in times]
    )
    avg = (x + esc).mean(axis=1)
    return float(
        (avg > war.strike).mean() if war.is_call else (avg < war.strike).mean()
    )


@pytest.mark.parametrize("strike", [90.0, 100.0, 112.0])
@pytest.mark.parametrize("is_call", [True, False])
def test_itm_probability_matches_simulation(strike, is_call):
    divs = [(T - 2 * D, 2.0), (0.5, 1.0)]
    war = w.Warrant(strike, 1.0, is_call)
    p = w.itm_probability(war, S, SIG, R, 0.0, T, FIX, divs)
    assert p == pytest.approx(_mc_itm(war, divs), abs=0.01)


def test_itm_probability_edge_cases():
    done = w.FixingSet((), (100.0, 102.0, 104.0, 99.0, 105.0))
    assert w.itm_probability(CALL, S, SIG, R, 0.0, T, done) == 1.0
    assert w.itm_probability(w.Warrant(K, 1.0, False), S, SIG, R, 0.0, T, done) == 0.0
    sure = w.FixingSet((T,), (300.0,) * 4)
    assert w.itm_probability(CALL, S, SIG, R, 0.0, T, sure) == 1.0
    assert w.itm_probability(w.Warrant(K, 1.0, False), S, SIG, R, 0.0, T, sure) == 0.0
    flat = w.itm_probability(w.Warrant(80.0, 1.0), S, 0.0, 0.0, 0.0, T, FIX)
    assert flat == 1.0
    assert w.itm_probability(w.Warrant(120.0, 1.0), S, 0.0, 0.0, 0.0, T, FIX) == 0.0
    # call + put = 1
    pc = w.itm_probability(CALL, S, SIG, R, 0.0, T, FIX)
    pp = w.itm_probability(w.Warrant(K, 1.0, False), S, SIG, R, 0.0, T, FIX)
    assert pc + pp == pytest.approx(1.0)


# ------------------------------------------------------------ screen
ASOF, EXPIRY = date(2026, 12, 1), date(2027, 3, 18)
CAL = TradingCalendar()
HIST = list(np.linspace(0.20, 0.40, 41))


def _ctx(**kw):
    return ScreenContext(ASOF, 27_000.0, 0.05, 0.02, CAL, HIST, **kw)


def _listing(sym, strike, ratio, vol, is_call=True, expiry=EXPIRY):
    war = w.Warrant(strike, ratio, is_call)
    t = (expiry - ASOF).days / 365
    fix = w.fixing_set(ASOF, expiry, CAL)
    price = w.mm_price(war, 27_000.0, vol, 0.05, 0.02, t, fix)
    return CwListing(sym, war, expiry, price)


def test_screen_rows_and_valuation():
    items = [
        _listing("RICH", 28_000, 4.0, 0.55),
        _listing("CHEAP", 28_000, 4.0, 0.15),
        _listing("FAIR", 27_000, 5.0, 0.30),
        _listing("PUT", 26_000, 5.0, 0.30, False),
    ]
    rows = {r.symbol: r for r in screen_cw(items, _ctx())}
    assert rows["RICH"].valuation == "rich" and rows["RICH"].iv_percentile == 100.0
    assert rows["CHEAP"].valuation == "cheap" and rows["CHEAP"].iv_percentile <= 20
    assert rows["FAIR"].valuation == "fair"
    for sym, vol in (("RICH", 0.55), ("CHEAP", 0.15), ("FAIR", 0.30), ("PUT", 0.30)):
        assert rows[sym].implied_vol == pytest.approx(vol, abs=1e-7)
        assert rows[sym].status == "ok"
    r = rows["FAIR"]
    price = r.market_price
    assert r.breakeven_price == pytest.approx(27_000 + 5 * price)
    assert r.premium == pytest.approx((27_000 + 5 * price) / 27_000 - 1)
    assert r.leverage == pytest.approx(27_000 / (5 * price))
    assert r.effective_leverage == pytest.approx(r.delta * 27_000 / (price * 5))
    assert 0 < r.delta < 1 and r.effective_leverage == pytest.approx(
        r.delta * r.leverage
    )
    assert 0 < r.prob_itm < 1
    assert r.calendar_days == (EXPIRY - ASOF).days
    assert r.trading_days == CAL.trading_days_between(ASOF, EXPIRY)
    assert r.reference_vol == pytest.approx(
        np.median(HIST)
    ) and r.vol_spread == pytest.approx(0.0, abs=1e-7)
    put = rows["PUT"]
    assert put.delta < 0 and put.premium == pytest.approx(
        1 - put.breakeven_price / 27_000
    )


def test_screen_sorting_and_special_rows():
    items = [
        _listing("A", 28_000, 4.0, 0.55),
        _listing("B", 28_000, 4.0, 0.15),
        CwListing("EXP", w.Warrant(28_000, 4.0), date(2026, 12, 1), 10.0),
        CwListing("MISS", w.Warrant(28_000, 4.0), date(2026, 12, 3), 10.0),
        CwListing("BAD", w.Warrant(28_000, 4.0), EXPIRY, 0.0),
        CwListing("NOIV", w.Warrant(20_000, 4.0), EXPIRY, 1.0),
        CwListing("HUGE", w.Warrant(28_000, 4.0), EXPIRY, 1e9),
    ]
    rows = screen_cw(items, _ctx(reference_vol=0.33))
    assert [r.symbol for r in rows[:2]] == ["B", "A"]
    assert {r.symbol: r.status for r in rows} == {
        "A": "ok",
        "B": "ok",
        "EXP": "expired",
        "MISS": "missing_fixings",
        "BAD": "invalid_price",
        "NOIV": "no_iv",
        "HUGE": "no_iv",
    }
    assert rows[0].reference_vol == 0.33
    assert all(r.status != "ok" for r in rows[2:])
    desc = screen_cw(items, _ctx(), sort_by="implied_vol", descending=True)
    assert desc[0].symbol == "A"
    assert [r.symbol for r in screen_cw(items, _ctx(), sort_by="premium")][:2] != []
    with pytest.raises(ValueError):
        screen_cw(items, _ctx(), sort_by="nope")
    assert screen_cw([], _ctx()) == []


def test_screen_validation_and_dividends():
    with pytest.raises(ValueError):
        screen_cw([], ScreenContext(ASOF, 100.0, 0.05, 0.0, CAL, []))
    with pytest.raises(ValueError):
        screen_cw([], ScreenContext(ASOF, -1.0, 0.05, 0.0, CAL, HIST))
    war = w.Warrant(27_000, 5.0)
    t = (EXPIRY - ASOF).days / 365
    fix = w.fixing_set(ASOF, EXPIRY, CAL)
    divs = [(0.1, 1_500.0)]
    price = w.mm_price(war, 27_000.0, 0.3, 0.05, 0.0, t, fix, divs)
    row = screen_cw(
        [CwListing("D", war, EXPIRY, price)],
        ScreenContext(ASOF, 27_000.0, 0.05, 0.0, CAL, HIST, dividends=divs),
    )[0]
    assert row.implied_vol == pytest.approx(0.3, abs=1e-7)
