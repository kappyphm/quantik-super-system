import numpy as np
import pandas as pd
import pytest
from synth import bars_from_returns

from quantik_screening.data import Prepared, prepare
from quantik_screening.universe import (
    UniverseConfig,
    apply_universe,
    pump_dump_inputs,
    pump_dump_score,
    tradable_gate,
)

N = 300


def base(rng, exchange="HOSE", n=N, price0=30_000.0, base_volume=800_000.0, vol=0.012):
    ret = np.clip(rng.normal(0, vol, n), -0.04, 0.04)
    return bars_from_returns(rng, ret, price0=price0, base_volume=base_volume)


def prep(df, ex="HOSE"):
    return prepare("X", df, ex)


def reasons(p, cfg=None):
    return set(tradable_gate(p, cfg).reasons)


def test_pass_baseline(rng):
    g = tradable_gate(prep(base(rng)))
    assert g.passed and g.reasons == ()


def test_insufficient_history(rng):
    assert reasons(prep(base(rng, n=200))) == {"INSUFFICIENT_HISTORY"}


def test_low_price_and_liquidity(rng):
    assert "LOW_PRICE" in reasons(prep(base(rng, price0=3_000.0, base_volume=3_000_000.0)))
    assert "LOW_LIQUIDITY" in reasons(prep(base(rng, base_volume=20_000.0)))


def test_upcom_double_threshold(rng):
    df = base(rng, base_volume=200_000.0)  # ~ 6bn VND/day: ok for HOSE (3bn), not for UPCOM (5bn)? 6 > 5
    df["volume"] = 150_000.0  # ~4.5bn
    assert "LOW_LIQUIDITY" not in reasons(prep(df, "HOSE"))
    assert "LOW_LIQUIDITY" in reasons(prep(df, "UPCOM"))


def test_zero_volume_days(rng):
    df = base(rng)
    df.iloc[-5:, df.columns.get_loc("volume")] = 0.0
    assert "STALE_OR_ZERO_VOLUME" in reasons(prep(df))
    df2 = base(rng)
    df2.iloc[-30:-20, df2.columns.get_loc("volume")] = 0.0  # <90% traded in last 60
    df2.iloc[-60:-30, df2.columns.get_loc("volume")] = 0.0
    assert "STALE_OR_ZERO_VOLUME" in reasons(prep(df2))


def lock_last(df, k, up=True, ex_limit=0.07):
    df = df.copy()
    for j in range(k):
        i = len(df) - k + j
        prev = df["close"].iloc[i - 1]
        c = prev * (1 + ex_limit if up else 1 - ex_limit)
        df.iloc[i, df.columns.get_loc("close")] = c
        df.iloc[i, df.columns.get_loc("open")] = prev
        df.iloc[i, df.columns.get_loc("high")] = c if up else prev
        df.iloc[i, df.columns.get_loc("low")] = prev if up else c
    return df


def test_lock_streaks_and_limit_up_cluster(rng):
    df = base(rng)
    r = reasons(prep(lock_last(df, 3)))
    assert {"CEILING_LOCK_STREAK", "LIMIT_UP_CLUSTER"} <= r
    assert "FLOOR_LOCK_STREAK" in reasons(prep(lock_last(df, 3, up=False)))
    assert "LIMIT_UP_CLUSTER" not in reasons(prep(lock_last(df, 2)))


def test_spike_without_trend_and_volume_explosion(rng):
    df = base(rng)
    growth = np.cumprod(np.full(20, 1.027))
    for col in ("open", "high", "low", "close"):
        df.iloc[-20:, df.columns.get_loc(col)] = df[col].iloc[-21] * growth * (1.0 if col != "high" else 1.003)
    df["low"] = np.minimum(df["low"], np.minimum(df["open"], df["close"]))
    df["high"] = np.maximum(df["high"], np.maximum(df["open"], df["close"]))
    assert "SPIKE_WITHOUT_TREND" in reasons(prep(df))
    df2 = base(rng)
    df2.iloc[-20:, df2.columns.get_loc("volume")] *= 8
    assert "VOLUME_EXPLOSION" in reasons(prep(df2))


def test_pump_dump_score_and_exclusion(rng):
    prepared = {}
    for i in range(20):
        prepared[f"N{i:02d}"] = prepare(f"N{i:02d}", base(rng), "HOSE")
    pump = base(rng)
    pump.iloc[-12:, pump.columns.get_loc("volume")] *= 3.5  # AV 3.5x
    prepared["PUMP"] = prepare("PUMP", pump, "HOSE")
    gates, scores = apply_universe(prepared, UniverseConfig(max_volume_explosion=50.0))
    assert scores.idxmax() == "PUMP"
    assert gates["PUMP"].reasons == ("PUMP_DUMP_TOP_DECILE",)
    excluded = [s for s, g in gates.items() if g.reasons == ("PUMP_DUMP_TOP_DECILE",)]
    assert len(excluded) == int(np.ceil(21 * 0.10))


def test_apply_universe_small_and_empty(rng):
    gates, scores = apply_universe({})
    assert gates == {} and scores.empty
    few = {f"F{i}": prepare(f"F{i}", base(rng), "HOSE") for i in range(5)}
    gates, _ = apply_universe(few)
    assert all(g.passed for g in gates.values())  # decile rule needs >= 10 survivors
    short = {"S": prepare("S", base(rng, n=100), "HOSE")}
    gates, scores = apply_universe(short)
    assert not gates["S"].passed and scores.empty


def test_pd_components_and_zero_variance(rng):
    p: Prepared = prep(base(rng))
    c = pump_dump_inputs(p)
    assert set(c) == {"max5", "av", "limit_up", "neg_r2"} and c["neg_r2"] <= 0
    comp = pd.DataFrame({"max5": [0.1, 0.1], "av": [1.0, 2.0], "limit_up": [0.0, 0.0], "neg_r2": [-0.5, -0.5]})
    s = pump_dump_score(comp)
    assert s.iloc[1] > s.iloc[0]
    assert s.sum() == pytest.approx(0.0)


def test_price_floor_uses_raw_close_when_supplied(rng):
    df = base(rng, price0=3_000.0, base_volume=3_000_000.0)  # adjusted close below 5,000
    assert "LOW_PRICE" in reasons(prep(df))  # recent bars: adjusted ~ nominal, floor applies
    df["raw_close"] = 20_000.0  # nominal price is fine
    assert "LOW_PRICE" not in reasons(prep(df))
    df["raw_close"] = 4_000.0
    assert "LOW_PRICE" in reasons(prep(df))


def test_price_floor_skipped_before_cutoff(rng):
    import datetime as dt

    df = base(rng, price0=3_000.0, base_volume=3_000_000.0)
    late = UniverseConfig(price_floor_cutoff=dt.date(2030, 1, 1))
    assert "LOW_PRICE" not in reasons(prep(df), late)
    assert "LOW_PRICE" in reasons(prep(df), UniverseConfig(price_floor_cutoff=dt.date(2020, 1, 1)))


def test_invalid_raw_close_rejected(rng):
    from quantik_screening.data import validate_ohlcv

    df = base(rng)
    df["raw_close"] = -1.0
    assert "INVALID_RAW_CLOSE" in validate_ohlcv(df).reasons
