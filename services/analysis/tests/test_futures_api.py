"""GET /api/v1/futures/{underlying}: auth, quota, refund and the real summary pipeline on fake data."""
from datetime import date, timedelta

import pytest

import app.futures.run as run_module
from app.futures import ExpiryCalendar, FuturesBar
from app.futures.data import FuturesDataError, contract_label


def fake_bars(underlying, start, end, calendar):
    bars, day, price = [], max(start, end - timedelta(days=400)), 1_300.0
    while day <= end:
        if calendar.is_trading_day(day):
            price *= 1.002
            bars.append(FuturesBar(day, contract_label(underlying, day, calendar), price - 1, price + 3, price - 3,
                                   price, 1_000))
        day += timedelta(days=1)
    return bars


def fake_index(underlying, start, end):
    cal = ExpiryCalendar()
    return {b.session: b.close - 2 for b in fake_bars(underlying, start, end, cal)}


@pytest.fixture()
def live(monkeypatch, make_client):
    seen = []

    def bars(underlying, start, end, calendar):
        seen.append((underlying, start, end))
        return fake_bars(underlying, start, end, calendar)

    monkeypatch.setattr(run_module, "fetch_front_month", bars)
    monkeypatch.setattr(run_module, "fetch_index_closes", fake_index)
    ctx = make_client()
    ctx["seen"] = seen
    return ctx


@pytest.mark.parametrize("underlying", ["VN30", "vn100"])
def test_summary_for_each_contract(live, underlying):
    resp = live["client"].get(f"/api/v1/futures/{underlying}", headers=live["headers"])
    assert resp.status_code == 200, resp.text
    body = resp.json()
    prefix = "41I1" if underlying.upper() == "VN30" else "41I2"
    assert body["underlying"] == underlying.upper() and body["front_contract"].startswith(prefix)
    assert body["signal"]["direction"] == 1  # steady uptrend
    assert body["basis"]["basis_points"] == pytest.approx(2.0)
    assert body["sizing"]["contracts"] >= 0 and "net_pnl_vnd" in body["backtest"]
    assert "equity_curve" not in body["backtest"]
    assert len(live["identity"].consume_calls) == 1
    assert live["identity"].consume_calls[0]["kind"] == "analysis"


def test_requires_a_token(live):
    assert live["client"].get("/api/v1/futures/VN30").status_code == 401
    assert live["identity"].consume_calls == []


def test_unknown_underlying_and_bad_range_do_not_consume_quota(live):
    c, h = live["client"], live["headers"]
    assert c.get("/api/v1/futures/VN50", headers=h).json()["code"] == "UNKNOWN_UNDERLYING"
    future = (date.today() + timedelta(days=1)).isoformat()
    assert c.get(f"/api/v1/futures/VN30?start={future}", headers=h).status_code == 422
    assert c.get("/api/v1/futures/VN30?start=2000-01-01", headers=h).status_code == 422
    assert live["identity"].consume_calls == []


def test_default_start_is_three_years_back(live):
    live["client"].get("/api/v1/futures/VN30", headers=live["headers"])
    underlying, start, end = live["seen"][0]
    assert (end - start).days == 3 * 365


def test_quota_exceeded(monkeypatch, make_client):
    monkeypatch.setattr(run_module, "fetch_front_month", fake_bars)
    monkeypatch.setattr(run_module, "fetch_index_closes", fake_index)
    ctx = make_client(quota_limit=0)
    resp = ctx["client"].get("/api/v1/futures/VN30", headers=ctx["headers"])
    assert resp.status_code == 403 and resp.json()["code"] == "QUOTA_EXCEEDED"


def test_provider_failure_refunds_quota(monkeypatch, make_client):
    def down(*args, **kwargs):
        raise FuturesDataError("PROVIDER_ERROR", "timeout")

    monkeypatch.setattr(run_module, "fetch_front_month", down)
    ctx = make_client()
    resp = ctx["client"].get("/api/v1/futures/VN100", headers=ctx["headers"])
    assert resp.status_code == 503 and resp.json()["code"] == "PROVIDER_ERROR"
    assert len(ctx["identity"].refund_calls) == 1 and ctx["identity"].used == 0


def test_response_matches_the_contract(live):
    import json
    from pathlib import Path

    spec = json.loads((Path(__file__).resolve().parents[3] / "packages/contracts/analysis.openapi.json").read_text())
    schemas = spec["components"]["schemas"]
    body = live["client"].get("/api/v1/futures/VN30", headers=live["headers"]).json()

    def check(value, name):
        schema = schemas[name]
        assert set(schema.get("required", [])) <= set(value), name
        assert set(value) <= set(schema["properties"]), (name, set(value) - set(schema["properties"]))

    check(body, "FuturesSummary")
    check(body["signal"], "FuturesSignal")
    check(body["sizing"], "FuturesSizing")
    check(body["basis"], "FuturesBasis")
    check(body["backtest"], "FuturesBacktest")
    for trade in body["trades"]:
        check(trade, "FuturesTrade")
