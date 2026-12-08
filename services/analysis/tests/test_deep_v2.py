"""Deep report policy absolute-deep-2 (decision 0020)."""
import math

from app import deep
from app.scoring import score_symbol
from tests.test_deep import make_noisy_bars


def _returns_with_shock(n=200, shock_at=150, shock=0.12, vol=0.01):
    import random

    rng = random.Random(3)
    out = [rng.gauss(0.0, vol) for _ in range(n)]
    out[shock_at] = shock
    return out


def test_garch_residuals_use_variance_known_before_the_shock():
    returns = _returns_with_shock()
    garch = deep._garch(returns)
    z = deep._standardized_residuals(returns, garch)
    assert len(z) == len(returns)
    # The shock is ~12 sigma of the calm regime. If sigma2_t already contained
    # the shock itself, |z| would be capped near 1/sqrt(alpha) (< 6).
    assert z[150] > 6.0
    assert abs(sum(v * v for v in z) / len(z) - 1.0) < 0.5


def test_simulation_clips_each_session_to_the_price_limit():
    bars = make_noisy_bars(252, vol=0.06, seed=5)
    closes = [b["close"] for b in bars]
    returns = deep._returns(closes)
    garch = deep._garch(returns)
    for limit in (0.07, 0.10):
        summary, paths = deep._simulate("XYZ", closes, garch, limit)
        bound = math.log1p(limit) + 1e-12
        floor = math.log1p(-limit) - 1e-12
        for path in paths:
            for a, b in zip(path, path[1:]):
                assert floor <= b - a <= bound
        assert summary["price_limit_pct"] == limit
        assert summary["prob_up_calibrated"] is False
        assert summary["return_p05"] <= summary["return_p50"] <= summary["return_p95"]
        assert summary["band_scale"] == deep.BAND_CONFORMAL_SCALE


def test_trade_plan_expectancy_is_net_of_round_trip_cost():
    bars = make_noisy_bars(252, drift=0.002, seed=11)
    index = make_noisy_bars(252, start_price=1200.0, drift=0.0006, seed=12)
    report = deep.build_deep_report("FPT", bars, index, score_symbol("FPT", bars, index))
    plan = report["trade_plan"]
    assert plan["method"] == "atr-grid-net-expectancy-2"
    assert abs(plan["expectancy_atr"] - plan["cost_atr"] - plan["expectancy_net_atr"]) < 1e-3
    assert plan["cost_atr"] > 0
    if plan["valid"]:
        assert plan["expectancy_net_atr"] > 0
    else:
        assert plan["reason"] in ("NON_POSITIVE_NET_EXPECTANCY", "SIZE_BELOW_BOARD_LOT")


def test_buy_now_needs_top_band_regime_and_plan():
    plan_ok = {"valid": True}
    watch = {"timing": "WATCH"}
    assert deep._action({"score": 85.0}, watch, plan_ok, "NEUTRAL")["action"] == "BUY_NOW"
    below = deep._action({"score": 79.9}, watch, plan_ok, "BULL")
    assert below["action"] == "WATCH" and "SCORE_BELOW_80" in below["reason_codes"]
    bear = deep._action({"score": 90.0}, watch, plan_ok, "BEAR")
    assert bear["action"] == "WATCH" and "REGIME_BEAR" in bear["reason_codes"]
    no_plan = deep._action({"score": 90.0}, watch, {"valid": False, "reason": "NON_POSITIVE_NET_EXPECTANCY"}, "BULL")
    assert no_plan["action"] == "WATCH"
    assert deep._action({"score": 30.0}, watch, plan_ok, "BULL")["action"] == "AVOID"
    assert deep._action({"score": 45.0}, {"timing": "BLOCKED"}, plan_ok, "BULL")["action"] == "AVOID"


def test_exchange_rules():
    assert deep._exchange(None) == "HOSE"
    assert deep._exchange("hnx") == "HNX"
    assert deep._tick_size(30_000, "HOSE") == 50.0
    assert deep._tick_size(30_000, "HNX") == 100.0
    bars = make_noisy_bars(252, seed=21)
    index = make_noisy_bars(252, start_price=1200.0, seed=22)
    scored = score_symbol("SHS", bars, index)
    hnx = deep.build_deep_report("SHS", bars, index, scored, exchange="HNX")
    assert hnx["exchange_assumption"] == "HNX"
    assert hnx["simulation_risk"]["price_limit_pct"] == 0.10
    assert hnx["trade_plan"]["tick_assumption"] == "HNX"
    default = deep.build_deep_report("SHS", bars, index, scored)
    assert default["exchange_assumption"] == "HOSE"


def test_ar_order_selection_keeps_payload_clean():
    import random

    rng = random.Random(9)
    returns = [0.0]
    for _ in range(300):
        returns.append(0.4 * returns[-1] + rng.gauss(0.0, 0.01))
    out = deep._arima(returns)
    assert out["order"][0] in (1, 2, 3, 4)
    assert "_aic_raw" not in out
    assert out["coefficients"][1] > 0.2


def test_weights_sum_to_one_and_risk_factor_leads():
    w = deep.FACTOR_WEIGHTS
    assert abs(sum(w.values()) - 1.0) < 1e-9
    assert max(w, key=w.get) == "lock_safety"
