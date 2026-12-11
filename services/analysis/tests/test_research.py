import json
import math

from app import deep
from app.deep import build_deep_report
from app.scoring import score_symbol
from tests.test_deep import make_noisy_bars


def _report(drift=0.0012, seed=11):
    bars = make_noisy_bars(252, drift=drift, seed=seed)
    index = make_noisy_bars(252, start_price=1200.0, drift=0.0006, seed=12)
    return bars, build_deep_report("FPT", bars, index, score_symbol("FPT", bars, index))


def test_stats_drawdown_and_sortino():
    _, d = _report()
    stats = d["modules"]["stats"]
    assert stats["max_drawdown"] <= 0
    assert isinstance(stats["sortino"], float)
    assert math.isclose(stats["max_drawdown"], min(p["value"] for p in d["research"]["drawdown"]), abs_tol=1e-4)


def test_drawdown_series_is_from_running_peak():
    dd = deep._drawdowns([0.10, -0.50, 1.00])
    assert dd[0] == 0.0
    assert math.isclose(dd[1], -0.5)
    assert math.isclose(dd[2], 0.0)


def test_arima_bic_adf_and_forecast_path():
    _, d = _report()
    arima = d["modules"]["arima"]
    assert arima["bic"] >= arima["aic"]
    assert 0.0 <= arima["adf_p"] <= 1.0
    assert len(arima["forecast_path"]) == deep.FORECAST_HORIZON


def test_adf_pvalue_matches_mackinnon_critical_values():
    assert math.isclose(deep._adf_pvalue(-3.43), 0.01, abs_tol=0.002)
    assert math.isclose(deep._adf_pvalue(-2.86), 0.05, abs_tol=0.002)
    assert math.isclose(deep._adf_pvalue(-2.57), 0.10, abs_tol=0.002)


def test_garch_half_life_and_vol_path_converge_to_long_run():
    _, d = _report()
    garch = d["modules"]["garch"]
    assert garch["half_life"] > 0
    path = garch["vol_forecast_path"]
    assert len(path) == deep.FORECAST_HORIZON
    assert math.isclose(path[0], garch["forecast_vol_daily"], rel_tol=1e-4)


def test_trend_r_squared_in_unit_interval():
    _, d = _report()
    assert 0.0 <= d["modules"]["trend"]["r_squared"] <= 1.0


def test_trade_plan_ladder_and_kelly():
    _, d = _report()
    plan = d["trade_plan"]
    assert plan["valid"] is True
    assert 0 < plan["stop_loss"] < plan["entry"] < plan["tp1"] < plan["tp2"]
    assert plan["tp2"] == plan["take_profit"]
    assert 0.0 <= plan["kelly_fraction"] <= deep.KELLY_CAP


def test_invalid_plan_has_no_ladder_or_kelly():
    _, d = _report(drift=-0.003, seed=5)
    plan = d["trade_plan"]
    if not plan["valid"]:
        assert plan.get("tp1") is None and plan.get("tp2") is None and plan.get("kelly_fraction") is None


def test_research_block_shape_and_invariants():
    bars, d = _report()
    r = d["research"]
    assert r["schema_version"] == 1
    assert r["observations"] == len(bars)
    assert r["start"] == str(bars[0]["date"])[:10] and r["end"] == str(bars[-1]["date"])[:10]
    assert len(r["cone"]) == deep.FORECAST_HORIZON
    for p in r["cone"]:
        assert p["p05"] <= p["p25"] <= p["p50"] <= p["p75"] <= p["p95"]
    for hist in (r["terminal_distribution"], r["return_distribution"]):
        assert math.isclose(sum(b["probability"] for b in hist), 1.0, abs_tol=1e-4)
        assert all(b["lower"] <= b["upper"] for b in hist)
    assert all(p["value"] <= 0 for p in r["drawdown"])
    assert len(r["drawdown"]) == len(bars) - 1
    assert {p["state"] for p in r["regime"]} <= {"BULL", "BEAR", "SIDEWAY"}
    assert r["regime"][-1]["state"] == d["modules"]["hmm"]["state"]
    assert {f["id"] for f in r["factors"]} == set(d["final_score"]["factors"])
    assert r["risk_metrics"]["var_95"] <= 0 and r["risk_metrics"]["cvar_95"] <= r["risk_metrics"]["var_95"]


def test_research_holds_no_prices():
    bars, d = _report()
    text = json.dumps(d["research"])
    for key in ("open", "high", "low", "close", "volume", "price"):
        assert f'"{key}"' not in text
    closes = {round(float(b["close"]) * d["price_scale_applied"], 2) for b in bars}
    numbers = set()

    def walk(v):
        if isinstance(v, dict):
            for x in v.values():
                walk(x)
        elif isinstance(v, list):
            for x in v:
                walk(x)
        elif isinstance(v, float):
            numbers.add(round(v, 2))

    walk(d["research"])
    assert not (numbers & closes)


def test_research_is_deterministic():
    _, a = _report()
    _, b = _report()
    assert a["research"] == b["research"]


def test_research_failure_is_recorded_not_raised(monkeypatch):
    def boom(*args, **kwargs):
        raise ValueError("BROKEN")

    monkeypatch.setattr(deep, "_research", boom)
    _, d = _report()
    assert d["research"] == {"schema_version": 1}
    assert d["component_errors"]["research"] == "BROKEN"
