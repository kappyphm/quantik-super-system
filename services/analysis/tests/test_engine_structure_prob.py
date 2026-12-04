import numpy as np
import pandas as pd
import pytest
from engine_synth import make_ohlcv, sim_gjr

from quantik_analysis import probability as pb
from quantik_analysis import structure as st


def test_trend_quality_sign_and_range():
    idx = pd.bdate_range("2022-01-03", periods=200)
    up = pd.Series(100 * np.exp(0.002 * np.arange(200)), index=idx)
    dn = pd.Series(100 * np.exp(-0.002 * np.arange(200)), index=idx)
    assert st.trend_quality_series(up).iloc[-1] == pytest.approx(1.0)
    assert st.trend_quality_series(dn).iloc[-1] == pytest.approx(-1.0)
    noise = make_ohlcv(sim_gjr(300, seed=1))["close"]
    tq = st.trend_quality_series(noise).dropna()
    assert tq.between(-1, 1).all()


def test_efficiency_ratio():
    idx = pd.bdate_range("2022-01-03", periods=60)
    straight = pd.Series(np.arange(60, dtype=float) + 10, index=idx)
    assert st.efficiency_ratio_series(straight).iloc[-1] == pytest.approx(1.0)
    zigzag = pd.Series(100 + (np.arange(60) % 2), index=idx, dtype=float)
    assert st.efficiency_ratio_series(zigzag).iloc[-1] < 0.1


def test_cmf_bounds_and_direction():
    d = make_ohlcv(sim_gjr(100, seed=2))
    d["close"] = d["high"]  # đóng cửa tại đỉnh -> dòng tiền vào
    assert st.cmf_series(d).iloc[-1] == pytest.approx(1.0)
    d["close"] = d["low"]
    assert st.cmf_series(d).iloc[-1] == pytest.approx(-1.0)
    flat = d.copy()
    flat["high"] = flat["low"] = flat["close"]
    assert st.cmf_series(flat).iloc[-1] == pytest.approx(0.0)


def test_hurst_regimes():
    rng = np.random.default_rng(0)
    idx = pd.bdate_range("2020-01-01", periods=2000)
    rw = pd.Series(np.exp(np.cumsum(rng.normal(0, 0.01, 2000))), index=idx)
    assert st.hurst_exponent(rw) == pytest.approx(0.5, abs=0.08)
    ou = np.zeros(2000)
    for t in range(1, 2000):
        ou[t] = 0.8 * ou[t - 1] + rng.normal(0, 0.01)
    mr = pd.Series(np.exp(ou), index=idx)
    assert st.hurst_label(st.hurst_exponent(mr)) == "MEAN_REVERTING"
    ar = np.zeros(2000)
    for t in range(1, 2000):
        ar[t] = 0.5 * ar[t - 1] + rng.normal(0, 0.01)
    trend = pd.Series(np.exp(np.cumsum(ar)), index=idx)
    assert st.hurst_label(st.hurst_exponent(trend)) == "PERSISTENT"
    assert np.isnan(st.hurst_exponent(rw.iloc[:20]))
    assert st.hurst_label(float("nan")) == "UNKNOWN"
    assert st.hurst_label(0.5) == "RANDOM_WALK"
    assert np.isnan(st.hurst_exponent(pd.Series(np.full(200, 5.0))))


def test_support_resistance_levels():
    n = 200
    x = np.arange(n)
    price = 100 + 5 * np.sin(x / 6.0)
    idx = pd.bdate_range("2022-01-03", periods=n)
    df = pd.DataFrame({"open": price, "high": price + 0.5, "low": price - 0.5, "close": price,
                       "volume": 1e6}, index=idx)
    sr = st.support_resistance(df)
    close = df["close"].iloc[-1]
    assert sr["support"]["price"] < close < sr["resistance"]["price"]
    levels = [lv["price"] for lv in sr["levels"]]
    assert any(abs(p - 105.5) < 1.0 for p in levels)
    assert any(abs(p - 94.5) < 1.0 for p in levels)
    assert sr["support"]["touches"] >= 1
    mono = df.copy()
    mono["open"] = mono["close"] = np.linspace(10, 100, n)
    mono["high"] = mono["close"] + 0.1
    mono["low"] = mono["close"] - 0.1
    assert st.support_resistance(mono)["resistance"] is None


def test_analyze_structure_json_clean():
    out = st.analyze_structure(make_ohlcv(sim_gjr(400, seed=3)))
    assert set(out) >= {"trend_quality", "efficiency_ratio", "cmf20", "hurst", "hurst_regime",
                        "support_resistance"}
    short = st.analyze_structure(make_ohlcv(sim_gjr(70, seed=3)))
    assert short["hurst"] is None


def test_setup_keys_and_frequency():
    close = make_ohlcv(sim_gjr(900, seed=7))["close"]
    keys = pb.setup_keys(close)
    assert (keys[:50] == -1).all() and keys[-1] >= 0
    assert set(np.unique(keys[keys >= 0])) <= set(range(12))


def test_empirical_probability_structure_and_thinning():
    close = make_ohlcv(sim_gjr(1500, seed=8))["close"]
    out = pb.empirical_up_probability(close, 10, min_samples=10)
    sim = out["similar"]
    assert out["kind"] == "empirical_frequency" and "không phải dự báo" in out["note"]
    assert sim["status"] == "ok" and sim["n"] <= sim["n_raw"]
    assert sim["n"] <= 1500 / 10
    lo, hi = sim["ci95"]
    assert lo <= sim["p"] <= hi and sim["k"] == round(sim["p"] * sim["n"])
    idx = pb._thin(np.arange(100), 10)
    assert np.all(np.diff(idx) >= 10) and len(idx) == 10
    few = pb.empirical_up_probability(close.iloc[:200], 10, min_samples=500)
    assert few["similar"]["status"] == "insufficient_samples" and few["similar"]["p"] is None
    nothing = pb.empirical_up_probability(close.iloc[:30], 10)
    assert nothing["similar"]["status"] == "no_setup"


def test_probability_does_not_use_unrealized_outcomes():
    close = make_ohlcv(sim_gjr(900, seed=9))["close"]
    a = pb.empirical_up_probability(close, 10)
    # Sửa 10 giá cuối (kết quả chưa thực hiện của setup hiện tại) không đổi mẫu quá khứ chắc chắn
    # đã biết: n_raw của setup hiện tại chỉ đếm ngày t <= n-1-N.
    assert a["similar"]["n_raw"] <= len(close) - 10


def test_probability_calibration_walk_forward():
    close = make_ohlcv(sim_gjr(1500, seed=10))["close"]
    cal = pb.probability_calibration(close, 10)
    assert cal["status"] == "ok" and cal["n"] > 200
    assert 0 <= cal["brier"] <= 1 and 0 <= cal["ece"] <= 1
    assert isinstance(cal["passes_gate"], bool)
    assert pb.probability_calibration(close.iloc[:250], 10)["status"] == "insufficient_data"
