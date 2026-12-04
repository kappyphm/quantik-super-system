import numpy as np
import pandas as pd
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from hypothesis.extra.numpy import arrays

from quantik_screening import composite as K

FACTORS = list(K.DEFAULT_SIGNS)


def test_default_signs_follow_research():
    assert K.DEFAULT_SIGNS == {"ivol63": -1, "amihud63": -1, "max5": -1, "ceil_freq63": -1, "high52": 1}
    cfg = K.CompositeConfig()
    assert cfg.weight_cap == 0.40 and cfg.corr_threshold == 0.7 and cfg.winsor_lo == 0.01


def test_winsorize_and_rank_gauss(rng):
    x = pd.Series(np.append(rng.normal(size=998), [1e6, -1e6]))
    w = K.winsorize(x)
    assert w.max() <= x.quantile(0.99) + 1e-9 and w.min() >= x.quantile(0.01) - 1e-9
    z = K.rank_gauss(w)
    assert z.mean() == pytest.approx(0.0, abs=1e-9)
    assert z.std() == pytest.approx(1.0, abs=0.05)
    assert K.rank_gauss(pd.Series([np.nan, np.nan])).isna().all()
    assert K.winsorize(pd.Series([np.nan])).isna().all()
    zi = K.rank_gauss(pd.Series([1.0, np.inf, 2.0]))
    assert np.isnan(zi.iloc[1])


def test_neutralize_sector():
    z = pd.DataFrame({"f": [1.0, 2.0, 3.0, 10.0, 12.0, 14.0, 5.0]}, index=list("abcdefg"))
    sec = pd.Series(["x", "x", "x", "y", "y", "y", "z"], index=z.index)
    n = K.neutralize_sector(z, sec, min_size=3)
    assert n.loc[["a", "b", "c"], "f"].sum() == pytest.approx(0.0)
    assert n.loc[["d", "e", "f"], "f"].sum() == pytest.approx(0.0)
    assert n.loc["g", "f"] == 5.0  # sector too small: unchanged
    n2 = K.neutralize_sector(z, pd.Series([None] * 7, index=z.index, dtype=object))
    pd.testing.assert_frame_equal(n2, z)


def test_cap_weights():
    w = K.cap_weights(pd.Series([0.7, 0.2, 0.1]), 0.4)
    assert w.sum() == pytest.approx(1.0) and w.max() <= 0.4 + 1e-12
    assert w.iloc[1] > w.iloc[2]
    inf = K.cap_weights(pd.Series([0.9, 0.1]), 0.4)  # cap*K < 1: infeasible -> equal
    assert inf.tolist() == [0.5, 0.5]
    assert K.cap_weights(pd.Series([0.0, 0.0, 0.0]), 0.5).tolist() == pytest.approx([1 / 3] * 3)


def test_ic_weights_shrinkage():
    rng = np.random.default_rng(1)
    hist = pd.DataFrame(rng.normal(0.0, 0.01, (36, 3)), columns=list("abc"))
    hist["a"] += 0.08
    w36 = K.ic_weights(hist, t0=36.0, cap=0.9)
    # lambda = 36/72 = 0.5 -> w = 0.5*w_ic + 0.5/3
    pos = hist.mean().clip(lower=0)
    expect = 0.5 * pos / pos.sum() + 0.5 / 3
    assert w36.tolist() == pytest.approx(expect.tolist())
    w0 = K.ic_weights(hist.iloc[:0], t0=36.0, cap=0.9)
    assert w0.tolist() == pytest.approx([1 / 3] * 3)  # T = 0 -> equal weights
    wbig = K.ic_weights(pd.concat([hist] * 100), t0=36.0, cap=0.9)
    assert wbig["a"] > 0.9 - 1e-9 or wbig["a"] > w36["a"]
    capped = K.ic_weights(hist, t0=1.0, cap=0.4)
    assert capped.max() <= 0.4 + 1e-12 and capped.sum() == pytest.approx(1.0)
    neg = pd.DataFrame({"a": [-0.1] * 5, "b": [-0.2] * 5})
    assert K.ic_weights(neg, 36.0, 0.9).tolist() == pytest.approx([0.5, 0.5])


def test_merge_correlated_groups(rng):
    a = pd.Series(rng.normal(size=300))
    z = pd.DataFrame({"a": a, "b": a * 0.9 + rng.normal(0, 0.1, 300), "c": rng.normal(size=300),
                      "d": -a + rng.normal(0, 0.05, 300)})
    merged, clusters = K.merge_correlated(z, 0.7)
    assert clusters == [["a", "b", "d"], ["c"]]
    assert list(merged.columns) == ["a+b+d", "c"]
    assert np.corrcoef(merged["a+b+d"], a)[0, 1] > 0.9
    assert merged["a+b+d"].std(ddof=0) == pytest.approx(1.0, abs=1e-6)


def test_build_composite_direction_and_missing(rng):
    n = 60
    raw = pd.DataFrame(rng.normal(size=(n, 5)), columns=FACTORS, index=[f"s{i}" for i in range(n)])
    z = K.cross_section_z(raw)
    _score, w = K.build_composite(z, K.CompositeConfig(corr_threshold=None))
    assert w.sum() == pytest.approx(1.0)
    # lower ivol (sign -1) -> higher composite, holding others equal
    z2 = z.copy()
    z2.iloc[0] = 0.0
    z3 = z2.copy()
    z3.loc["s0", "ivol63"] = -2.0
    s2, _ = K.build_composite(z2, K.CompositeConfig(corr_threshold=None))
    s3, _ = K.build_composite(z3, K.CompositeConfig(corr_threshold=None))
    assert s3["s0"] > s2["s0"]
    # more than 2 missing factors -> NaN; 2 missing -> 0 fill
    zm = z.copy()
    zm.iloc[0, :3] = np.nan
    zm.iloc[1, :2] = np.nan
    sm, _ = K.build_composite(zm, K.CompositeConfig(corr_threshold=None))
    assert np.isnan(sm.iloc[0]) and np.isfinite(sm.iloc[1])


def test_build_composite_options(rng):
    n = 40
    raw = pd.DataFrame(rng.normal(size=(n, 5)), columns=FACTORS, index=[f"s{i}" for i in range(n)])
    raw["max5"] = raw["ivol63"] * 0.95 + rng.normal(0, 0.05, n)
    z = K.cross_section_z(raw)
    sec = pd.Series(np.where(np.arange(n) % 2 == 0, "A", "B"), index=z.index)
    cfg = K.CompositeConfig(neutralize_sector=True)
    s, w = K.build_composite(z, cfg, sectors=sec)
    assert any("+" in c for c in w.index)  # ivol63/max5 merged
    assert s.groupby(sec).mean().abs().max() == pytest.approx(0.0, abs=1e-9)
    hist = pd.DataFrame(0.02, index=range(12), columns=FACTORS)
    _s_ic, w_ic = K.build_composite(z, K.CompositeConfig(weighting="ic", corr_threshold=None), ic_history=hist)
    assert w_ic.sum() == pytest.approx(1.0)
    s_fallback, _ = K.build_composite(z, K.CompositeConfig(weighting="ic", corr_threshold=None))
    assert np.isfinite(s_fallback).all()
    with pytest.raises(ValueError, match="unknown weighting"):
        K.build_composite(z, K.CompositeConfig(weighting="x"))
    with pytest.raises(ValueError, match="no configured factor"):
        K.build_composite(z[["ivol63"]].rename(columns={"ivol63": "zzz"}))


finite = st.floats(min_value=-1e6, max_value=1e6, allow_nan=False, allow_infinity=False)


@settings(max_examples=60, deadline=None)
@given(arrays(np.float64, st.tuples(st.integers(8, 40), st.just(5)), elements=finite))
def test_property_composite_no_nan_and_finite(arr):
    raw = pd.DataFrame(arr, columns=FACTORS)
    z = K.cross_section_z(raw)
    for cfg in (K.CompositeConfig(), K.CompositeConfig(corr_threshold=None)):
        s, w = K.build_composite(z, cfg)
        assert np.isfinite(s).all() and np.isfinite(w).all()
        assert w.sum() == pytest.approx(1.0) and w.max() <= cfg.weight_cap + 1e-9


@settings(max_examples=60, deadline=None)
@given(
    arrays(np.float64, st.tuples(st.integers(6, 30), st.just(5)), elements=st.floats(-5, 5)),
    st.integers(0, 4),
    st.floats(0.0, 3.0),
)
def test_property_monotone_in_each_factor(arr, k, delta):
    """Moving one stock's z in the favourable direction never lowers its composite."""
    z = pd.DataFrame(arr, columns=FACTORS)
    cfg = K.CompositeConfig(corr_threshold=None)
    name = FACTORS[k]
    before, _ = K.build_composite(z, cfg)
    z2 = z.copy()
    z2.loc[0, name] = z2.loc[0, name] + cfg.signs[name] * delta
    after, _ = K.build_composite(z2, cfg)
    assert after[0] >= before[0] - 1e-12
    assert np.allclose(after.iloc[1:], before.iloc[1:])


@settings(max_examples=60, deadline=None)
@given(st.lists(finite, min_size=3, max_size=50))
def test_property_rank_gauss_monotone(xs):
    s = pd.Series(xs)
    z = K.rank_gauss(s)
    assert np.isfinite(z).all()
    order = s.argsort(kind="stable").to_numpy()
    zz = z.to_numpy()[order]
    assert (np.diff(zz) >= -1e-12).all()
