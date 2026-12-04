import pytest

from quantik_screening.market_rules import DEFAULT_RULES, Exchange, MarketRules


def test_limits_and_max():
    r = DEFAULT_RULES
    assert (r.limit("HOSE"), r.limit(Exchange.HNX), r.limit("UPCOM")) == (0.07, 0.10, 0.15)
    assert r.max_limit == 0.15
    assert r.error_threshold == pytest.approx(0.1575)


@pytest.mark.parametrize(
    ("ex", "price", "tick"),
    [("HOSE", 9_990, 10), ("HOSE", 10_000, 50), ("HOSE", 49_950, 50), ("HOSE", 50_000, 100),
     ("HNX", 5_000, 100), ("UPCOM", 80_000, 100)],
)
def test_tick(ex, price, tick):
    assert DEFAULT_RULES.tick(ex, price) == tick


def test_slippage_tiers_and_cost():
    r = DEFAULT_RULES
    assert r.slippage(60e9) == 0.001
    assert r.slippage(20e9) == 0.003
    assert r.slippage(5e9) == 0.006
    assert r.slippage(1e9) == 0.010
    assert r.slippage(float("nan")) == 0.010
    assert r.slippage(0.0) == 0.010
    assert r.round_trip_cost(60e9) == pytest.approx(2 * 0.0015 + 0.001 + 2 * 0.001)


def test_frozen():
    with pytest.raises(AttributeError):
        DEFAULT_RULES.lot_size = 1  # type: ignore[misc]
    assert MarketRules().lot_size == 100
    assert DEFAULT_RULES.settlement_sessions == 2
