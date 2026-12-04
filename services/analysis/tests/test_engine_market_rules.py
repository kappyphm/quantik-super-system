import pytest
from engine_synth import make_ohlcv, sim_gjr
from hypothesis import given
from hypothesis import strategies as st

from quantik_analysis import costs, liquidity
from quantik_analysis import market_rules as mr


@pytest.mark.parametrize(
    ("price", "exchange", "tick"),
    [(5_000, "HOSE", 10), (9_990, "HOSE", 10), (10_000, "HOSE", 50), (49_950, "HOSE", 50),
     (50_000, "HOSE", 100), (150_000, "HOSE", 100), (5_000, "HNX", 100), (80_000, "UPCOM", 100)],
)
def test_tick_size_all_bands(price, exchange, tick):
    assert mr.tick_size(price, exchange) == tick


@given(st.floats(1_000, 300_000), st.sampled_from(["HOSE", "HNX", "UPCOM"]),
       st.sampled_from(["nearest", "down", "up"]))
def test_rounding_lands_on_tick_grid(price, exchange, mode):
    out = mr.round_to_tick(price, exchange, mode)
    tick = mr.tick_size(out, exchange)
    # Biên dải: kết quả có thể ở dải giá khác; phải là bội số bước của dải của chính nó
    assert out % tick == 0 or out % mr.tick_size(price, exchange) == 0
    if mode == "down":
        assert out <= price + 1e-6
    if mode == "up":
        assert out >= price - 1e-6


def test_rounding_examples_and_errors():
    assert mr.round_to_tick(9_996, "HOSE", "nearest") == 10_000
    assert mr.round_to_tick(25_020, "HOSE", "down") == 25_000
    assert mr.round_to_tick(25_020, "HOSE", "up") == 25_050
    assert mr.round_to_tick(25_020, "HOSE") == 25_000
    with pytest.raises(ValueError):
        mr.round_to_tick(10, "HOSE", "bad")
    with pytest.raises(ValueError):
        mr.tick_size(10, "NYSE")


@pytest.mark.parametrize(("exchange", "lim"), [("HOSE", 0.07), ("HNX", 0.10), ("UPCOM", 0.15)])
def test_limit_prices(exchange, lim):
    floor, ceiling = mr.limit_prices(20_000, exchange)
    assert ceiling <= 20_000 * (1 + lim) + 1e-6
    assert floor >= 20_000 * (1 - lim) - 1e-6
    assert ceiling - 20_000 * (1 + lim) > -mr.tick_size(ceiling, exchange)
    assert mr.price_limit_pct(exchange) == lim


def test_constants_and_tiers():
    assert mr.BOARD_LOT == 100 and mr.SETTLEMENT_DAYS == 2
    assert mr.liquidity_tier(60e9) == "A"
    assert mr.liquidity_tier(20e9) == "B"
    assert mr.liquidity_tier(5e9) == "C"
    assert mr.liquidity_tier(1e9) == "D"
    assert mr.liquidity_tier(-1) == "D"
    assert [mr.slippage_bps(t) for t in "ABCD"] == sorted(mr.slippage_bps(t) for t in "ABCD")


def test_costs_roundtrip_formula():
    assert costs.roundtrip_bps("A") == 2 * 15 + 10 + 2 * 10
    assert costs.net_return(0.02, "A") == pytest.approx(0.02 - 0.006)
    rep = costs.cost_report("C")
    assert rep["roundtrip_bps"] == 30 + 10 + 120 and rep["verified"] is False


def test_liquidity_report():
    df = make_ohlcv(sim_gjr(100), vol=2e7)
    rep = liquidity.analyze_liquidity(df)
    assert rep.tier == "A" and rep.tradable and rep.traded_days_20 == 20
    thin = df.copy()
    thin["volume"] = 100.0
    thin.iloc[-10:, thin.columns.get_loc("volume")] = 0.0
    rep2 = liquidity.analyze_liquidity(thin)
    assert not rep2.tradable
    assert set(rep2.reasons) == {"ADV20_BELOW_MIN", "FEWER_THAN_15_TRADED_DAYS"}
    assert len(liquidity.adv20_series(df)) == len(df)
