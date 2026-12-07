"""Covered warrant pricing: Black-Scholes, the five-session average, Greeks, implied vol and HOSE terms."""
from datetime import date
from math import exp

import pytest

from app.futures.contracts import ExpiryCalendar
from app.warrants import (
    CorporateAction, Fixing, WarrantModel, WarrantTerms, adjust_fixings, adjust_terms, adjusted_reference,
    bs_call, bs_greeks, cash_settlement, greeks, historical_vol, implied_vol, infer_last_trading_date,
    market_metrics, monte_carlo_price, parse_ratio, settlement_price, settlement_window,
)
from app.warrants.pricing import VOL_MIN

S, K, N, VOL, R = 25_000.0, 24_000.0, 2.0, 0.30, 0.045
T = 90 / 365
WINDOW = tuple(Fixing((84 + i) / 365) for i in range(5))  # five sessions before a 90-day maturity


def model(**kw):
    args = dict(spot=S, strike=K, ratio=N, years=T, rate=R, fixings=WINDOW)
    args.update(kw)
    return WarrantModel(**args)


def test_black_scholes_textbook_value():
    # Hull, Options, Futures and Other Derivatives: S=42, K=40, r=10%, vol=20%, 6 months -> 4.76
    assert bs_call(42, 40, 0.2, 0.5, 0.1) == pytest.approx(4.7594, abs=1e-4)
    assert bs_call(42, 40, 0.2, 0.5, 0.1, ratio=4) == pytest.approx(4.7594 / 4, abs=1e-4)


def test_put_call_parity_through_a_deep_in_the_money_call():
    # A call with a vanishing strike is the forward: C(K->0) = S e^{-qT}.
    assert bs_call(S, 1e-9, VOL, T, R, 0.02) == pytest.approx(S * exp(-0.02 * T), rel=1e-12)
    # Parity C - P = S - K e^{-rT}, with P from the put formula written out independently.
    from math import log, sqrt
    from app.warrants.pricing import norm_cdf
    d1 = (log(S / K) + (R + VOL ** 2 / 2) * T) / (VOL * sqrt(T))
    put = K * exp(-R * T) * norm_cdf(-(d1 - VOL * sqrt(T))) - S * norm_cdf(-d1)
    assert bs_call(S, K, VOL, T, R) - put == pytest.approx(S - K * exp(-R * T), abs=1e-8)


def test_matches_the_client_side_reference_model():
    # apps/web/private/derivatives/option-pricing.js: warrantPrice and price for the same inputs.
    m = model()
    assert m.price(VOL) == pytest.approx(1060.58758823872, abs=1e-8)
    assert m.plain_price(VOL) == pytest.approx(1083.0237937918093, abs=1e-8)
    inside = WarrantModel(26_200, K, N, 2 / 365, R, (
        Fixing(0, 26_100), Fixing(0, 26_300), Fixing(0, 25_900), Fixing(0, 26_500), Fixing(1 / 365)))
    assert inside.price(VOL) == pytest.approx(1100.051754529157, abs=1e-8)


def test_single_fixing_at_maturity_is_black_scholes():
    m = model(fixings=(Fixing(T),))
    assert m.price(VOL) == pytest.approx(m.plain_price(VOL), rel=1e-12)


def test_average_converges_to_black_scholes_as_the_window_shrinks():
    bs = bs_call(S, K, VOL, T, R, ratio=N)
    gaps = []
    for spacing in (5, 1, 0.1, 0.001, 0.00001):  # calendar days between fixings
        fix = tuple(Fixing(T - (4 - i) * spacing / 365) for i in range(5))
        gaps.append(abs(model(fixings=fix).price(VOL) - bs))
    assert gaps == sorted(gaps, reverse=True)
    assert gaps[-1] < 1e-3 and gaps[0] > 1


def test_average_is_cheaper_than_black_scholes_and_matches_monte_carlo():
    m = model()
    assert m.price(VOL) < m.plain_price(VOL)
    mean, stderr = monte_carlo_price(m, VOL, pairs=40_000)
    assert abs(mean - m.price(VOL)) < 3 * stderr + 0.005 * m.price(VOL)
    assert monte_carlo_price(m, VOL, pairs=500) == monte_carlo_price(m, VOL, pairs=500)  # fixed seed


def test_known_closes_inside_the_window():
    closes = (26_100, 26_300, 25_900, 26_500, 26_200)
    done = model(spot=26_200, years=0.0, fixings=tuple(Fixing(0, c) for c in closes))
    assert done.price(VOL) == pytest.approx((26_200 - K) / N)
    assert not done.has_time_value
    four = model(spot=26_200, years=2 / 365, fixings=tuple(Fixing(0, c) for c in closes[:4]) + (Fixing(1 / 365),))
    assert four.effective_strike() == pytest.approx(K - sum(closes[:4]) / 5)
    # K_eff below zero: the last close only shifts the average, so delta is 1/(5N).
    assert greeks(four, VOL).delta == pytest.approx(1 / 5 / N, rel=1e-3)


def test_greeks_match_black_scholes_in_the_single_fixing_limit():
    m = model(fixings=(Fixing(T),))
    g, a = greeks(m, VOL), bs_greeks(S, K, VOL, T, R, ratio=N)
    assert g.delta == pytest.approx(a.delta, rel=1e-5)
    assert g.gamma == pytest.approx(a.gamma, rel=1e-4)
    assert g.vega == pytest.approx(a.vega, rel=1e-5)
    assert g.rho == pytest.approx(a.rho, rel=1e-5)
    assert g.theta == pytest.approx(a.theta, rel=2e-2)  # one-day difference vs instantaneous rate


def test_analytic_greeks_are_derivatives_of_the_price():
    a, h = bs_greeks(S, K, VOL, T, R, ratio=N), 1.0
    price = lambda s=S, v=VOL, t=T, r=R: bs_call(s, K, v, t, r, ratio=N)
    assert a.delta == pytest.approx((price(S + h) - price(S - h)) / 2 / h, rel=1e-6)
    assert a.gamma == pytest.approx((price(S + h) - 2 * price() + price(S - h)) / h / h, rel=1e-3)
    assert a.vega == pytest.approx((price(v=VOL + 1e-4) - price(v=VOL - 1e-4)) / 2e-4 / 100, rel=1e-6)
    assert a.rho == pytest.approx((price(r=R + 1e-5) - price(r=R - 1e-5)) / 2e-5 / 100, rel=1e-5)
    assert a.theta == pytest.approx((price(t=T - 1e-5) - price(t=T + 1e-5)) / 2e-5 / 365, rel=1e-5)


@pytest.mark.parametrize("vol", [0.05, 0.3, 1.2])
def test_implied_vol_round_trip(vol):
    m = model()
    iv = implied_vol(m, m.price(vol))
    assert iv.code is None and iv.vol == pytest.approx(vol, abs=1e-6)
    plain = implied_vol(m, m.plain_price(vol), price_fn=m.plain_price)
    assert plain.vol == pytest.approx(vol, abs=1e-6)


def test_implied_vol_of_a_deep_out_of_the_money_warrant_falls_back_to_bisection():
    m = model(strike=60_000.0)
    iv = implied_vol(m, 10.0)  # one tick
    assert iv.code is None and iv.method == "bisection"
    assert m.price(iv.vol) == pytest.approx(10.0, rel=1e-6)


def test_implied_vol_failure_codes():
    m = model()
    assert implied_vol(m, (S - K) / N - 5).code == "IV_BELOW_INTRINSIC"
    assert implied_vol(m, m.price(VOL_MIN) - 1).code == "IV_BELOW_INTRINSIC"
    assert implied_vol(m, S / N).code == "IV_ABOVE_UPPER"
    assert implied_vol(m, None).code == "IV_NO_PRICE"
    done = model(years=0.0, fixings=tuple(Fixing(0, S) for _ in range(5)))
    assert implied_vol(done, 600.0).code == "IV_NO_TIME_VALUE"


def test_market_metrics():
    mm = market_metrics(S, K, N, 1_050.0, 0.331981)
    assert mm.intrinsic == 500 and mm.time_value == 550
    assert mm.break_even == 26_100 and mm.premium == pytest.approx(0.044)
    assert mm.gearing == pytest.approx(25_000 / 2_100)
    assert mm.effective_gearing == pytest.approx(25_000 / 2_100 * 0.663962, rel=1e-6)
    assert mm.moneyness == pytest.approx(25_000 / 24_000)


def terms(**kw):
    args = dict(symbol="CFPT2601", underlying="FPT", strike=K, ratio=N, maturity_date=date(2026, 6, 30),
                last_trading_date=date(2026, 6, 26))
    args.update(kw)
    return WarrantTerms(**args)


def test_cash_dividend_adjusts_strike_and_ratio_and_keeps_intrinsic_value():
    action = CorporateAction(date(2026, 3, 2), cash_dividend=1_000)
    assert adjusted_reference(25_000, action) == 24_000
    new = adjust_terms(terms(), 25_000, action)
    assert (new.strike, new.ratio) == (23_040, 1.92)
    assert cash_settlement(24_000, new) == pytest.approx(cash_settlement(25_000, terms()))


def test_exchange_example_and_share_events():
    # HOSE example: cash dividend 2,000 on 148,300 -> reference 146,300; K 133,000, ratio 2:1.
    new = adjust_terms(terms(strike=133_000.0), 148_300, CorporateAction(date(2026, 3, 2), cash_dividend=2_000))
    assert new.strike == 131_206 and new.ratio == 1.973
    bonus = CorporateAction(date(2026, 3, 2), stock_ratio=0.2)
    assert adjusted_reference(30_000, bonus) == pytest.approx(25_000)
    rights = CorporateAction(date(2026, 3, 2), rights_ratio=0.5, rights_price=10_000)
    assert adjusted_reference(31_000, rights) == pytest.approx(24_000)


def test_closes_before_an_ex_date_inside_the_window_are_adjusted():
    window = {date(2026, 6, d): 25_000.0 for d in (23, 24, 25, 26, 29)}
    action = CorporateAction(date(2026, 6, 25), cash_dividend=1_000)
    adjusted = adjust_fixings(window, 25_000, action)
    assert adjusted[date(2026, 6, 23)] == adjusted[date(2026, 6, 24)] == pytest.approx(24_000)
    assert adjusted[date(2026, 6, 25)] == 25_000


def test_last_trading_day_and_settlement_window_match_hose_notices():
    cal = ExpiryCalendar()
    # CSTB2315: last trading 22/03/2024, maturity 26/03/2024. CHPG2342: 19/11/2024 -> 21/11/2024.
    assert infer_last_trading_date(date(2024, 3, 26), cal) == date(2024, 3, 22)
    assert infer_last_trading_date(date(2024, 11, 21), cal) == date(2024, 11, 19)
    window = settlement_window(date(2024, 3, 26), cal)
    assert window == [date(2024, 3, d) for d in (19, 20, 21, 22, 25)]
    # A holiday in the past that the calendar does not know is skipped by the observed sessions.
    observed = [date(2024, 3, d) for d in (18, 19, 20, 22, 25)]
    assert settlement_window(date(2024, 3, 26), cal, asof=date(2024, 3, 25), observed=observed) == [
        date(2024, 3, d) for d in (18, 19, 20, 22, 25)]
    closes = dict(zip(window, (26_100, 26_300, 25_900, 26_500, 26_200)))
    assert settlement_price(closes, window) == 26_200
    assert settlement_price({}, window) is None


def test_parse_ratio():
    assert parse_ratio(5) == 5 and parse_ratio("5:1") == 5 and parse_ratio("2,5204:1") == pytest.approx(2.5204)
    with pytest.raises(ValueError):
        parse_ratio("")


def test_historical_vol_drops_unadjusted_gaps():
    level, prices = 100.0, []
    for i in range(70):
        level *= 1.01 if i % 2 else 1 / 1.01
        prices.append(level)
    vol, dropped = historical_vol(prices)
    assert vol == pytest.approx(0.01 * 252 ** 0.5, rel=0.05) and dropped == 0
    prices[40] = prices[39] * 0.5  # a split that was not adjusted
    _, dropped = historical_vol(prices)
    assert dropped >= 1
    assert historical_vol([100.0] * 5) == (None, 0)
