"""FR-ANA-06/07 deep report tests (stdlib engines in app/deep.py)."""
import math
import random
from datetime import date, timedelta

from app.deep import build_deep_report, data_quality
from app.scoring import score_symbol
from tests.conftest import make_bars


def make_noisy_bars(count=252, start_price=100.0, drift=0.001, vol=0.015, seed=7, end=date(2026, 11, 30)):
    """Deterministic weekday bars ending at `end` with realistic noise."""
    rng = random.Random(seed)
    days = []
    cursor = end
    while len(days) < count:
        if cursor.weekday() < 5:
            days.append(cursor)
        cursor -= timedelta(days=1)
    days.reverse()
    bars = []
    price = start_price
    for day in days:
        shock = rng.gauss(drift, vol)
        close = price * math.exp(shock)
        high = max(price, close) * (1 + abs(rng.gauss(0, 0.004)))
        low = min(price, close) * (1 - abs(rng.gauss(0, 0.004)))
        bars.append(
            {
                "date": day.isoformat(),
                "open": round(price, 4),
                "high": round(high, 4),
                "low": round(low, 4),
                "close": round(close, 4),
                "volume": float(rng.randint(150_000, 600_000)),
            }
        )
        price = close
    return bars


def test_deep_report_full_shape_uptrend():
    bars = make_noisy_bars(252, drift=0.0012, seed=11)
    index = make_noisy_bars(252, start_price=1200.0, drift=0.0006, seed=12)
    scored = score_symbol("FPT", bars, index)
    deep = build_deep_report("FPT", bars, index, scored)

    assert deep["policy"] == "absolute-deep-1"
    assert deep["data_quality"]["status"] == "PASS"
    assert deep["data_quality"]["hard_fail"] is False
    assert deep["liquidity"]["adv20_vnd"] > 0
    assert deep["liquidity"]["tier"] in ("A", "B", "C", "D")

    for name in ("dist", "stats", "vol", "ac", "arima", "garch", "hmm", "alpha", "sr", "trend", "flow", "momentum_alpha", "hurst"):
        assert name in deep["modules"], name
    assert deep["modules"]["hmm"]["method"] == "fallback-ma20-ma50-ret20"
    assert deep["modules"]["hmm"]["state"] in ("BULL", "BEAR", "SIDEWAY")

    sim = deep["simulation_risk"]
    assert sim["sims"] == 1000 and sim["horizon_sessions"] == 10
    assert 0.0 <= sim["prob_up"] <= 1.0
    assert sim["return_p05"] <= sim["return_p50"] <= sim["return_p95"]

    agreement = deep["agreement"]
    models = {v["model"] for v in agreement["voters"]}
    assert "momentum" in models
    lgbm = [v for v in agreement["voters"] if v["model"] == "lightgbm_cross_sectional"][0]
    assert lgbm["available"] is False
    assert lgbm["reason"] == "DROPPED_CROSS_SECTIONAL_DECISION_0004"
    assert agreement["timing"] in ("READY", "WATCH", "BLOCKED")

    assert deep["cost"]["roundtrip_bps"] > 0
    plan = deep["trade_plan"]
    # Synthetic closes are < 1000, i.e. thousand-VND units scaled to VND.
    assert plan["entry"] == round(bars[-1]["close"] * 1000, 2)
    assert deep["price_unit"] == "VND"
    assert deep["price_scale_applied"] == 1000.0
    if plan["quantity_shares"]:
        assert plan["quantity_shares"] % 100 == 0
        assert plan["stop_loss"] < plan["entry"] < plan["take_profit"]

    final = deep["final_score"]
    assert 0.0 <= final["score"] <= 100.0
    assert final["rank"] in ("SWING BUY", "BUY & HOLD", "THEO DÕI", "YẾU", "TRÁNH")
    assert set(final["factors"]) == {
        "sharpe", "forecast_ret", "forecast_conf", "cmf", "trend_quality",
        "alpha_composite", "hmm_regime", "lock_safety", "vol_regime",
        "distribution_quality", "liquidity", "data_quality",
    }
    assert abs(sum(final["weights"].values()) - 1.0) < 1e-9

    assert deep["action"]["action"] in ("BUY_NOW", "WATCH", "AVOID")
    for axis in ("distribution", "arima", "garch", "context", "directional_alpha", "simulation_risk", "trade_plan"):
        assert 0.0 <= deep["radar"][axis] <= 100.0
    # Raw bars never leak into the derived report (decision 0002).
    assert "bars" not in deep


def test_deep_report_deterministic():
    bars = make_noisy_bars(200, seed=21)
    index = make_noisy_bars(200, start_price=1200.0, seed=22)
    scored = score_symbol("HPG", bars, index)
    first = build_deep_report("HPG", bars, index, scored)
    second = build_deep_report("HPG", bars, index, scored)
    assert first["simulation_risk"] == second["simulation_risk"]
    assert first["final_score"] == second["final_score"]
    assert first["trade_plan"] == second["trade_plan"]


def test_deep_report_downtrend_scores_lower():
    up = make_noisy_bars(252, drift=0.0015, seed=31)
    down = make_noisy_bars(252, drift=-0.0015, seed=31)
    index = make_noisy_bars(252, start_price=1200.0, drift=0.0, seed=32)
    up_deep = build_deep_report("FPT", up, index, score_symbol("FPT", up, index))
    down_deep = build_deep_report("FPT", down, index, score_symbol("FPT", down, index))
    assert up_deep["final_score"]["score"] > down_deep["final_score"]["score"]
    assert down_deep["action"]["action"] in ("WATCH", "AVOID")


def test_deep_report_without_index_records_errors():
    bars = make_noisy_bars(160, seed=41)
    scored = score_symbol("FPT", bars, None)
    deep = build_deep_report("FPT", bars, None, scored)
    assert deep["index_regime"]["regime"] == "UNKNOWN"
    assert deep["modules"]["alpha"]["available"] is False
    assert "alpha" in deep["component_errors"]
    assert 0.0 <= deep["final_score"]["score"] <= 100.0


def test_data_quality_short_history_deducts_but_not_hard_fail():
    bars = make_noisy_bars(80, seed=51)
    dq = data_quality(bars, today=date(2026, 12, 1))
    codes = {d["code"] for d in dq["deductions"]}
    assert "SHORT_HISTORY" in codes
    assert dq["hard_fail"] is False


def test_data_quality_future_bars_hard_fail():
    bars = make_bars(30)
    bars[-1] = {**bars[-1], "date": "2027-06-01"}
    dq = data_quality(bars, today=date(2026, 12, 1))
    assert dq["hard_fail"] is True
    assert dq["status"] == "FAIL"


def test_pipeline_report_contains_deep(make_client):
    ctx = make_client()
    created = ctx["client"].post("/api/v1/analyses", json={"symbol": "FPT"}, headers=ctx["headers"])
    assert created.status_code == 202
    body = created.json()
    assert body["status"] == "SUCCEEDED"
    fetched = ctx["client"].get(f"/api/v1/analyses/{body['job_id']}", headers=ctx["headers"])
    report = fetched.json()["report"]
    assert "deep" in report
    assert report["final_score"] == report["deep"]["final_score"]["score"]
    assert report["rank"] == report["deep"]["final_score"]["rank"]
    assert report["action"] == report["deep"]["action"]["action"]
    assert report["trade_plan"]["entry"] is not None
    assert set(report["radar"]) >= {"distribution", "arima", "garch", "context", "directional_alpha", "simulation_risk", "trade_plan"}
    assert "bars" not in report
    assert "bars" not in report["deep"]
