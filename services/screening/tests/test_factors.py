import numpy as np
import pandas as pd
import pytest
from synth import bars_from_close, bars_from_returns, calendar, market, stock_returns

from quantik_screening import factors as F
from quantik_screening.data import prepare


def make_panel(seed=3, n=420, k=4):
    rng = np.random.default_rng(seed)
    m, idx = market(rng, n)
    prep = {}
    for i in range(k):
        r = stock_returns(rng, m, 1.0, 0.01 + 0.01 * i)
        prep[f"A{i}"] = prepare(f"A{i}", bars_from_returns(rng, r), "HOSE")
    return prep, idx["close"]


def test_names_cover_spec():
    assert set(F.FACTOR_NAMES) >= {"ivol63", "amihud63", "max5", "high52", "ceil_freq63", "trend_q",
                                   "mom_12_1", "mom_6_1", "rev5", "cmf20", "beta252", "turn_chg"}


def test_no_lookahead_changing_future_leaves_factors_at_t_unchanged():
    prep, ix = make_panel()
    full = F.factor_panel(prep, ix)
    t = 330
    rng = np.random.default_rng(99)
    prep2 = {}
    for s, p in prep.items():
        df = p.bars.copy()
        scale = np.exp(rng.normal(0, 0.05, len(df) - t - 1))
        df.iloc[t + 1 :, :4] = df.iloc[t + 1 :, :4].to_numpy() * scale[:, None]
        df.iloc[t + 1 :, 4] = df.iloc[t + 1 :, 4].to_numpy() * rng.uniform(0.1, 5, len(df) - t - 1)
        prep2[s] = prepare(s, df, "HOSE")
    ix2 = ix.copy()
    ix2.iloc[t + 1 :] *= np.exp(rng.normal(0, 0.05, len(ix) - t - 1))
    changed = F.factor_panel(prep2, ix2)
    for name in F.FACTOR_NAMES:
        a, b = full[name].iloc[: t + 1], changed[name].iloc[: t + 1]
        pd.testing.assert_frame_equal(a, b, check_exact=False, atol=1e-12, rtol=1e-9)
    # and the factor at t equals the factor computed on data truncated at t
    trunc = {s: prepare(s, p.bars.iloc[: t + 1], "HOSE") for s, p in prep.items()}
    part = F.factor_panel(trunc, ix.iloc[: t + 1])
    for name in F.FACTOR_NAMES:
        pd.testing.assert_series_equal(full[name].iloc[t], part[name].iloc[-1], check_exact=False, atol=1e-9)


def test_ivol_and_beta_recover_market_model():
    rng = np.random.default_rng(0)
    n = 2000
    m = pd.Series(rng.normal(0, 0.01, n))
    noise = 0.02
    r = 1.5 * m + pd.Series(rng.normal(0, noise, n))
    iv = F.ivol(r, m, 63)
    assert iv.iloc[:62].isna().all()
    assert iv.iloc[200:].mean() == pytest.approx(noise, rel=0.08)
    b = F.beta(r, m, 252)
    assert b.iloc[500:].mean() == pytest.approx(0.6 * 1.5 + 0.4, abs=0.08)  # Vasicek shrink


def test_amihud_hand_value():
    ret = pd.Series([0.0, 0.02, -0.04, 0.01])
    value = pd.Series([1e9, 2e9, 4e9, 0.0])  # last day: zero value -> dropped
    a = F.amihud(ret, value, n=4, min_periods=3)
    assert a.iloc[-1] == pytest.approx(np.mean([0.0, 0.02 / 2, 0.04 / 4]))


def test_max5_hand_value():
    r = pd.Series(np.arange(21, dtype=float) / 100)
    m = F.max_k_mean(r, k=5, n=21)
    assert m.iloc[-1] == pytest.approx(np.mean([0.20, 0.19, 0.18, 0.17, 0.16]))
    assert m.iloc[:20].isna().all()
    r2 = r.copy()
    r2.iloc[:10] = np.nan
    assert np.isnan(F.max_k_mean(r2, k=5, n=21, min_valid=15).iloc[-1])


def test_trend_quality_signs():
    up = pd.Series(np.exp(0.01 * np.arange(200)))
    down = pd.Series(np.exp(-0.01 * np.arange(200)))
    assert F.trend_r2(up, 126).iloc[-1] == pytest.approx(1.0)
    assert F.trend_r2(down, 126).iloc[-1] == pytest.approx(-1.0)
    assert np.isnan(F.trend_r2(up.iloc[:50], 126).iloc[-1])


def test_high52_is_one_at_new_high_and_mom_values():
    prep, ix = make_panel(k=1)
    p = prep["A0"]
    f = F.compute_factors(p, ix.pct_change())
    assert f["high52"].dropna().le(1.0 + 1e-12).all()
    i = 300
    assert f["mom_12_1"].iloc[i] == pytest.approx(p.price.iloc[i - 21] / p.price.iloc[i - 252] - 1)
    assert f["mom_6_1"].iloc[i] == pytest.approx(p.price.iloc[i - 21] / p.price.iloc[i - 126] - 1)
    assert f["rev5"].iloc[i] == pytest.approx(p.price.iloc[i] / p.price.iloc[i - 5] - 1)
    assert f["turn_chg"].iloc[i] == pytest.approx(
        p.value.iloc[i - 19 : i + 1].mean() / p.value.iloc[i - 119 : i + 1].mean()
    )
    mono = prepare("M", bars_from_close(np.linspace(100, 300, 300)), "HOSE")
    fm = F.compute_factors(mono, pd.Series(np.linspace(1000, 1100, 300), index=calendar(300)).pct_change())
    assert fm["high52"].iloc[-1] == pytest.approx(1.0)


def test_ceil_freq_counts_locks():
    c = np.full(120, 100.0)
    df = bars_from_close(c)
    for j in (80, 90):
        c[j:] = c[j - 1] * 1.07
    df = bars_from_close(c)
    df.loc[df.index[[80, 90]], "high"] = df["close"].iloc[[80, 90]].to_numpy()
    p = prepare("L", df, "HOSE")
    f = F.compute_factors(p, pd.Series(0.0, index=df.index))
    assert f["ceil_freq63"].iloc[-1] == 2.0
    assert f["ceil_freq63"].iloc[85] == 1.0


def test_cmf_range_and_direction():
    up = bars_from_close(np.full(40, 100.0))
    up["close"] = up["high"]  # always close at the high -> CMF +1
    assert F.cmf(up).iloc[-1] == pytest.approx(1.0)
    dn = bars_from_close(np.full(40, 100.0))
    dn["close"] = dn["low"]
    assert F.cmf(dn).iloc[-1] == pytest.approx(-1.0)
    flat_bar = up.copy()
    flat_bar[["open", "high", "low", "close"]] = 100.0  # H == L is invalid -> zero contribution
    assert F.cmf(flat_bar).iloc[-1] == 0.0


def test_resid_mom_is_finite_and_market_neutral():
    rng = np.random.default_rng(5)
    n = 600
    m = pd.Series(rng.normal(0, 0.01, n))
    r = 1.2 * m + pd.Series(rng.normal(0, 0.01, n))
    rm = F.resid_mom(r, m)
    assert np.isfinite(rm.iloc[-1])
    assert abs(rm.iloc[300:].mean()) < 1.0
