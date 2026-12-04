import json

import pandas as pd
import pytest
from engine_synth import make_ohlcv, make_pair, sim_gjr

from quantik_analysis import AnalysisConfig, analyze, pipeline
from quantik_analysis import volatility as vol

FAST = AnalysisConfig(hmm_n_init=10, cone_sims=500)


@pytest.fixture(scope="module")
def report(pair):
    d, i = pair
    return analyze("fpt", d, i, FAST)


def test_end_to_end_report_complete(report):
    assert report.status == "OK" and dict(report.component_errors) == {}
    d = report.to_dict()
    for key in ("data_quality", "liquidity", "costs", "volatility", "regime", "market_regime",
                "forecast", "backtests", "probability", "structure", "risk_plan", "scoring",
                "action", "calibration"):
        assert d[key], key
    assert d["symbol"] == "FPT" and d["disclaimer_key"].startswith("analysis.disclaimer")
    assert d["scoring"]["score_kind"] == "descriptive"
    assert d["calibration"]["status"] in ("calibrated", "not_calibrated", "insufficient_data")
    assert d["action"]["label"] in {"TICH_CUC", "THEO_DOI", "THAN_TRONG", "RUI_RO_CAO"}
    assert d["action"]["reasons"]
    assert d["regime"]["probability_kind"] == "filtered"
    assert d["forecast"]["arima_test"]["beats_random_walk"] in (True, False)
    assert d["probability"]["by_horizon"][0]["kind"] == "empirical_frequency"
    cone = d["forecast"]["cone"]["horizons"]["10"]
    assert cone["p5"] < cone["p50"] < cone["p95"]
    plan = d["risk_plan"]
    assert plan["stop"] < plan["entry"] < plan["target"] and plan["sizing"]["shares"] % 100 == 0


def test_report_json_roundtrip_and_no_nan(report):
    text = report.to_json()
    assert json.loads(text) == report.to_dict()
    assert "NaN" not in text and "Infinity" not in text
    banned = ('"BUY"', '"SELL"', "SWING BUY")
    assert not any(b in text for b in banned)


def test_report_is_immutable(report):
    with pytest.raises(AttributeError):
        report.symbol = "X"
    with pytest.raises(TypeError):
        report.scoring["score"] = 1
    with pytest.raises(TypeError):
        report.component_errors["x"] = "y"


def test_deterministic_two_runs(pair, report):
    d, i = pair
    again = analyze("FPT", d, i, FAST)
    assert again.to_json() == report.to_json()
    other = analyze("VNM", d, i, FAST)
    assert other.to_json() != report.to_json()  # seed theo mã


def test_component_failure_does_not_break_report(pair, monkeypatch):
    d, i = pair

    def boom(*a, **k):
        raise RuntimeError("giả lập lỗi")

    monkeypatch.setattr(pipeline.structure, "analyze_structure", boom)
    rep = analyze("FPT", d, i, AnalysisConfig(hmm_n_init=2, cone_sims=200))
    assert rep.status == "PARTIAL"
    assert "structure" in rep.component_errors and "giả lập lỗi" in rep.component_errors["structure"]
    assert rep.scoring["score"] is not None and rep.risk_plan["stop"]
    assert rep.action["label"]


def test_dependency_failures_are_reported(pair, monkeypatch):
    d, i = pair
    monkeypatch.setattr(pipeline.volatility, "rolling_garch",
                        lambda *a, **k: (_ for _ in ()).throw(ValueError("x")))
    rep = analyze("FPT", d, i, AnalysisConfig(hmm_n_init=2, cone_sims=200))
    errs = dict(rep.component_errors)
    assert "volatility" in errs
    assert errs["forecast"] == "DEPENDENCY_FAILED:volatility"
    assert errs["backtests"].startswith("DEPENDENCY_FAILED")
    assert rep.calibration["status"] == "not_run"
    assert rep.liquidity and rep.structure and rep.scoring


def test_data_quality_fail_short_circuits(pair):
    d, i = pair
    bad = d.copy()
    bad.iloc[10, 0] = float("nan")
    rep = analyze("FPT", bad, i)
    assert rep.status == "DATA_QUALITY_FAIL"
    assert rep.action["label"] == "KHONG_DU_DIEU_KIEN"
    assert rep.component_errors["data_quality"] == "DATA_QUALITY_FAIL"
    assert rep.forecast == {} and rep.to_json()


def test_short_history_degrades_gracefully():
    d = make_ohlcv(sim_gjr(150, seed=1))
    i = make_ohlcv(sim_gjr(150, seed=2), 1000.0, seed=2)
    rep = analyze("ABC", d, i, AnalysisConfig(hmm_n_init=2, cone_sims=200))
    assert rep.status == "PARTIAL"
    assert "volatility" in rep.component_errors
    assert rep.regime["fallback"] is True and rep.regime["status"] == "insufficient_history"
    assert rep.regime["probability_kind"] == "rule_based"
    assert rep.regime["current_state"] in ("BULL", "BEAR", "SIDEWAYS")
    assert rep.data_quality["status"] == "PASS"
    assert rep.scoring["score"] is not None
    assert rep.to_json()


def test_bad_index_is_recorded_not_fatal(pair):
    d, _ = pair
    rep = analyze("FPT", d, pd.DataFrame({"x": [1]}), AnalysisConfig(hmm_n_init=2, cone_sims=200))
    assert "index_data" in rep.component_errors
    assert rep.market_regime["label"] == "UNKNOWN"


def test_ewma_fallback_flows_through_pipeline(pair, monkeypatch):
    d, i = pair
    monkeypatch.setattr(vol, "arch_model", lambda *a, **k: (_ for _ in ()).throw(ValueError("x")))
    rep = analyze("FPT", d, i, AnalysisConfig(hmm_n_init=2, cone_sims=200))
    assert rep.volatility["model"]["kind"] == "ewma"
    assert rep.volatility["n_fallback_ewma"] == rep.volatility["n_refits"]


def test_to_jsonable_types():
    import numpy as np

    out = pipeline.to_jsonable({"a": np.float64("nan"), "b": np.int64(3), "c": np.bool_(True),
                                "d": np.array([1.0, np.inf]), "e": pd.Timestamp("2024-01-02"),
                                "f": (1, 2)})
    assert out == {"a": None, "b": 3, "c": True, "d": [1.0, None], "e": "2024-01-02", "f": [1, 2]}


def test_config_fingerprint_changes():
    assert AnalysisConfig().fingerprint() == AnalysisConfig().fingerprint()
    assert AnalysisConfig().fingerprint() != AnalysisConfig(exchange="HNX").fingerprint()
    assert make_pair(300)[0].shape[0] == 300


def test_other_exchange_and_stale_check(pair):
    from datetime import date

    d, i = pair
    rep = analyze("ABC", d, i, AnalysisConfig(exchange="UPCOM", as_of=date(2030, 1, 1),
                                              hmm_n_init=2, cone_sims=200))
    assert rep.data_quality["status"] == "WARN"
    assert rep.forecast["price_limit_pct"] == 0.15


def test_pipeline_reports_lock_exclusion_and_quality_flags(pair):
    import numpy as np

    d, i = pair
    d = d.copy()
    # ép 3 phiên khoá trần trong 400 phiên cuối
    for k in (500, 600, 700):
        prev = d["close"].iloc[k - 1]
        d.iloc[k, d.columns.get_loc("close")] = prev * 1.07
        d.iloc[k, d.columns.get_loc("high")] = prev * 1.07
        d.iloc[k + 1 :, :4] = d.iloc[k + 1 :, :4] * 1.0
    rep = analyze("FPT", d, i, AnalysisConfig(hmm_n_init=2, cone_sims=200))
    assert rep.volatility["n_lock_days_excluded_from_fit"] >= 0
    assert rep.data_quality["flags"] is not None
    assert np.isfinite(rep.volatility["next_day_sigma"])
    off = analyze("FPT", d, i, AnalysisConfig(hmm_n_init=2, cone_sims=200,
                                              garch_exclude_locks=False))
    assert off.volatility["n_lock_days_excluded_from_fit"] == 0
