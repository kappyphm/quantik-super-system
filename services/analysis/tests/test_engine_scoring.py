import numpy as np
import pandas as pd
import pytest
from engine_synth import make_ohlcv, sim_gjr
from hypothesis import given, settings
from hypothesis import strategies as st

from quantik_analysis import scoring as sc
from quantik_analysis.config import (
    DEFAULT_REGIME_MULTIPLIERS,
    DEFAULT_SCORE_WEIGHTS,
    AnalysisConfig,
)

NAMES = list(DEFAULT_SCORE_WEIGHTS)
wild = st.one_of(st.none(), st.floats(allow_nan=True, allow_infinity=True),
                 st.floats(-1e12, 1e12))


@given(
    factors=st.fixed_dictionaries({n: wild for n in NAMES}),
    weights=st.fixed_dictionaries({n: st.one_of(st.floats(-1, 5), st.just(float("nan"))) for n in NAMES}),
    regime=st.sampled_from(list(DEFAULT_REGIME_MULTIPLIERS) + ["???"]),
)
@settings(max_examples=300, deadline=None)
def test_score_always_in_0_100(factors, weights, regime):
    out = sc.composite_score(factors, weights, regime, DEFAULT_REGIME_MULTIPLIERS)
    if out["score"] is None:
        assert out["factors_used"] == {}
    else:
        assert 0.0 <= out["score"] <= 100.0
        assert all(0.0 <= u <= 1.0 for u in out["factors_used"].values())


def test_score_monotone_and_regime_multiplier():
    good = {n: 1.0 for n in ("liquidity", "data_quality", "hmm_regime", "vol_calm")}
    bad = {n: 0.0 for n in good}
    w = DEFAULT_SCORE_WEIGHTS
    hi = sc.composite_score(good, w, "NEUTRAL", DEFAULT_REGIME_MULTIPLIERS)["score"]
    lo = sc.composite_score(bad, w, "NEUTRAL", DEFAULT_REGIME_MULTIPLIERS)["score"]
    assert hi == 100 and lo == 0
    mid = {n: 0.5 for n in good}
    base = sc.composite_score(mid, w, "NEUTRAL", DEFAULT_REGIME_MULTIPLIERS)["score"]
    crisis = sc.composite_score(mid, w, "CRISIS", DEFAULT_REGIME_MULTIPLIERS)["score"]
    assert crisis == pytest.approx(base * 0.7) and base == pytest.approx(50)
    assert sc.composite_score({}, w, "BULL", DEFAULT_REGIME_MULTIPLIERS)["score"] is None


def test_to_unit_maps():
    assert sc.to_unit("trend_quality", -1) == 0 and sc.to_unit("trend_quality", 1) == 1
    assert sc.to_unit("cmf", 0) == 0.5 and sc.to_unit("cmf", 9) == 1.0
    assert sc.to_unit("momentum", 0) == 0.5 and sc.to_unit("momentum", -9) == 0.0
    assert sc.to_unit("relative_strength", 0.3) == 1.0
    assert sc.to_unit("liquidity", 2.0) == 1.0
    assert sc.to_unit("x", float("nan")) is None and sc.to_unit("x", None) is None


def test_percentile_rank_and_band():
    h = np.arange(100.0)
    assert sc.percentile_rank(h, 50) == pytest.approx(50.5, abs=0.6)
    assert sc.percentile_rank(h, 1000) == 100.0
    assert sc.percentile_rank(np.array([]), 1) is None
    assert sc.percentile_rank(h, float("nan")) is None
    assert [sc.band(x) for x in (10, 50, 90, None)] == ["low", "mid", "high", None]


def test_build_scoring_descriptive_and_percentile():
    df = make_ohlcv(sim_gjr(900, seed=4))
    idx = make_ohlcv(sim_gjr(900, seed=5), 1000.0, seed=2)["close"]
    cfg = AnalysisConfig()
    extras = {"hmm_regime": 0.6, "liquidity": 1.0, "data_quality": 1.0}
    out = sc.build_scoring(df, idx, extras, "NEUTRAL", cfg)
    assert out["score_kind"] == "descriptive"
    assert 0 <= out["score"] <= 100 and 0 <= out["percentile_vs_own_history"] <= 100
    assert out["percentile_window_days"] <= cfg.score_history_days
    assert out["metric_percentiles"]["cmf"]["band"] in ("low", "mid", "high")
    assert out["validation"]["horizon"] == cfg.validation_horizon
    # Không có chỉ số: relative_strength bị bỏ, vẫn chấm được
    noidx = sc.build_scoring(df, None, extras, "UNKNOWN", cfg)
    assert noidx["score"] is not None and "relative_strength" not in noidx["factors_unit"]
    short = sc.build_scoring(df.iloc[:80], None, extras, "UNKNOWN", cfg)
    assert short["percentile_vs_own_history"] is None
    assert short["metric_percentiles"]["trend_quality"]["percentile"] is None


def test_technical_core_has_no_future_leak():
    df = make_ohlcv(sim_gjr(500, seed=6))
    cfg = AnalysisConfig()
    full = sc.technical_core_series(sc.factor_frame(df, None), cfg.score_weights)
    cut = sc.technical_core_series(sc.factor_frame(df.iloc[:400], None), cfg.score_weights)
    pd.testing.assert_series_equal(full.iloc[:400].dropna(), cut.dropna(), check_names=False)


def test_decide_action_labels():
    base = {"tier": "A", "tradable": True, "index_regime": "NEUTRAL", "last_day_lock": 0,
            "quality_status": "PASS", "stock_regime": "BULL", "stock_regime_prob": 0.9}
    assert sc.decide_action(80, **base)["label"] == "TICH_CUC"
    assert sc.decide_action(55, **base)["label"] == "THEO_DOI"
    assert sc.decide_action(30, **base)["label"] == "THAN_TRONG"
    assert sc.decide_action(None, **base)["label"] == "THAN_TRONG"
    weak = {**base, "index_regime": "WEAK"}
    assert sc.decide_action(80, **weak)["label"] == "THEO_DOI"
    for override in ({"tradable": False}, {"tier": "D"}, {"index_regime": "CRISIS"},
                     {"last_day_lock": 1}):
        out = sc.decide_action(90, **{**base, **override})
        assert out["label"] == "RUI_RO_CAO" and out["reasons"]
    bear = sc.decide_action(80, **{**base, "stock_regime": "BEAR", "stock_regime_prob": 0.8,
                                   "quality_status": "WARN"})
    codes = {r["code"] for r in bear["reasons"]}
    assert {"STOCK_BEAR_REGIME", "DATA_QUALITY_WARN"} <= codes and bear["label"] == "THEO_DOI"
    banned = {"BUY", "SELL", "SWING BUY"}
    for s in (80, 55, 30, None):
        assert sc.decide_action(s, **base)["label"] not in banned


def test_score_kind_validated_only_when_validation_passes(monkeypatch):
    from quantik_analysis import score_validation as sv

    df = make_ohlcv(sim_gjr(900, seed=4))
    extras = {"hmm_regime": 0.6, "liquidity": 1.0, "data_quality": 1.0}
    cfg = AnalysisConfig()
    base = sc.build_scoring(df, None, extras, "NEUTRAL", cfg)
    assert base["validation"]["passed"] is False and base["score_kind"] == "descriptive"
    fake = sv.ScoreValidation(True, 500, 10, 0.1, 3.0, 5, (0.1,) * 5, 1.0)
    monkeypatch.setattr(sc.score_validation, "validate_score", lambda *a, **k: fake)
    ok = sc.build_scoring(df, None, extras, "NEUTRAL", cfg)
    assert ok["score_kind"] == "validated" and ok["validation"]["passed"] is True
    assert ok["validation_basis"] == "technical_core_score"
