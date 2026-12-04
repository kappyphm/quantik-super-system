import numpy as np
import pytest
from engine_synth import make_ohlcv, sim_gjr
from hypothesis import given, settings
from hypothesis import strategies as st

from quantik_analysis import market_rules as mr
from quantik_analysis import risk_plan as rp
from quantik_analysis.config import AnalysisConfig

EXCHANGES = ["HOSE", "HNX", "UPCOM"]


@given(st.floats(2_000, 250_000), st.floats(1, 20_000), st.sampled_from(EXCHANGES))
@settings(max_examples=200, deadline=None)
def test_stop_target_on_tick_grid_and_within_limits(entry, atr_value, exchange):
    entry = mr.round_to_tick(entry, exchange)
    out = rp.stop_target(entry, atr_value, exchange)
    floor, ceiling = mr.limit_prices(entry, exchange)
    assert floor <= out["stop"] < entry < out["target"] <= ceiling
    for key in ("stop", "target"):
        assert out[key] % mr.tick_size(out[key], exchange) == 0


@pytest.mark.parametrize("exchange", EXCHANGES)
def test_stop_never_exceeds_daily_limit_even_with_huge_atr(exchange):
    entry = 30_000.0
    out = rp.stop_target(entry, 10_000.0, exchange)
    floor, ceiling = mr.limit_prices(entry, exchange)
    assert out["stop"] == floor and "STOP_CLAMPED_TO_FLOOR" in out["flags"]
    assert out["target"] == ceiling and "TARGET_CLAMPED_TO_CEILING" in out["flags"]


def test_stop_target_tick_bands():
    for entry, tick in [(8_000, 10), (30_000, 50), (80_000, 100)]:
        out = rp.stop_target(float(entry), entry * 0.02, "HOSE")
        assert out["stop"] % tick == 0 and out["target"] % tick == 0
        assert out["stop"] <= entry - 2 * entry * 0.02 + tick  # làm tròn xuống


def test_min_one_tick_when_atr_tiny():
    out = rp.stop_target(20_000.0, 0.1, "HOSE")
    assert out["stop"] == 19_950 and out["target"] == 20_050
    assert set(out["flags"]) == {"TARGET_MIN_ONE_TICK"}  # stop đã thấp hơn giá vào sau khi làm tròn xuống


@given(
    entry=st.floats(5_000, 200_000),
    risk_ticks=st.integers(1, 80),
    adv_vol=st.floats(1_000, 5e7),
    account=st.floats(5e7, 5e9),
    tier=st.sampled_from("ABCD"),
)
@settings(max_examples=200, deadline=None)
def test_sizing_respects_lot_and_caps(entry, risk_ticks, adv_vol, account, tier):
    entry = mr.round_to_tick(entry, "HOSE")
    stop = max(entry - risk_ticks * mr.tick_size(entry, "HOSE"), 1.0)
    s = rp.position_size(entry, stop, tier, adv_vol, account)
    assert s["shares"] % mr.BOARD_LOT == 0 and s["shares"] >= 0
    assert s["shares"] * entry <= account * 0.15 + 1e-6
    assert s["shares"] <= 0.05 * adv_vol + 1e-9
    assert s["risk_amount_vnd"] <= account * 0.02 + 1e-6
    assert s["shares_without_adv_cap"] >= s["shares"]


def test_sizing_binding_caps():
    risk_bound = rp.position_size(100_000, 80_000, "A", 1e9, 5e8)
    assert risk_bound["binding_cap"] == "risk"
    pos_bound = rp.position_size(100_000, 99_900, "A", 1e9, 5e8)
    assert pos_bound["binding_cap"] == "position" and pos_bound["shares"] == 700
    adv_bound = rp.position_size(100_000, 99_900, "A", 5_000, 5e8)
    assert adv_bound["binding_cap"] == "adv" and adv_bound["shares"] == 200
    zero = rp.position_size(100_000, 99_900, "A", 100, 5e8)
    assert zero["shares"] == 0


def test_exit_days():
    assert rp.exit_days(0, 1e5, 0.05) == 0
    assert rp.exit_days(1000, 1e5, 0.05) == 1
    assert rp.exit_days(25_000, 1e5, 0.05) == 5
    assert rp.exit_days(100, 0, 0.05) is None


def test_atr_matches_wilder_on_constant_range():
    df = make_ohlcv(sim_gjr(100, seed=1))
    df["high"] = df["close"] + 100
    df["low"] = df["close"] - 100
    df["open"] = df["close"]
    assert rp.atr(df, 14) == pytest.approx(200, rel=0.05)


def test_build_risk_plan_full():
    df = make_ohlcv(np.clip(sim_gjr(300, seed=2), -0.06, 0.06))
    plan = rp.build_risk_plan(df, "HOSE", "A", AnalysisConfig())
    assert plan["stop"] < plan["entry"] < plan["target"]
    assert plan["sizing"]["shares"] % 100 == 0
    assert plan["exit_days"] >= 0 and plan["settlement"] == "T+2"
    assert plan["reward_risk"] == pytest.approx(
        (plan["target"] - plan["entry"]) / (plan["entry"] - plan["stop"]))
    assert np.isfinite(plan["atr"]) and plan["board_lot"] == 100


def test_zero_atr_still_gives_one_tick_stop_and_target():
    out = rp.stop_target(20_000.0, 0.0, "HOSE")
    assert out["stop"] == 19_950 and out["target"] == 20_050
    assert set(out["flags"]) == {"STOP_MIN_ONE_TICK", "TARGET_MIN_ONE_TICK"}
