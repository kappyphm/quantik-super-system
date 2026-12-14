"""GET /api/v1/futures/{underlying}: auth, quota, refund and the real summary pipeline on fake data."""
from datetime import date, timedelta

import httpx
import pytest

import app.futures.run as run_module
import app.main as main_module
from app.futures.access import NotAuthorized, PlanReader
from app.futures import ExpiryCalendar, FuturesBar
from app.futures.contracts import load_holiday_book
from app.futures.data import FuturesDataError, contract_label
from app.futures.intraday import ICT, IntradayBar


def fake_intraday(underlying, start, end, calendar):
    """Twenty sessions that break out upward after the opening range and keep rising."""
    from datetime import datetime
    bars, day = [], end - timedelta(days=30)
    labels = [(h, m) for h in (9, 10, 11) for m in range(0, 60, 5) if (h, m) <= (11, 25)]
    labels += [(h, m) for h in (13, 14) for m in range(0, 60, 5) if (h, m) <= (14, 25)]
    while day < end:
        if calendar.is_trading_day(day):
            price = 1_300.0
            for i, (h, m) in enumerate(labels):
                price += -0.5 if i < 3 and i % 2 else 1.0
                start_at = datetime(day.year, day.month, day.day, h, m, tzinfo=ICT)
                bars.append(IntradayBar(start_at, contract_label(underlying, day, calendar),
                                        price - 0.5, price + 0.5, price - 1.0, price))
        day += timedelta(days=1)
    return bars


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
    cal = ExpiryCalendar(load_holiday_book().days)  # same trading days as the app
    return {b.session: b.close - 2 for b in fake_bars(underlying, start, end, cal)}


class Plans:
    """Stands in for identity's /api/v1/me plan lookup."""

    def __init__(self):
        self.code, self.calls = "pro", []

    def __call__(self, authorization):
        self.calls.append(authorization)
        if self.code == "unavailable":
            from app.identity_client import IdentityUnavailable
            raise IdentityUnavailable("down")
        return self.code


@pytest.fixture(autouse=True)
def intraday(monkeypatch):
    monkeypatch.setattr(run_module, "fetch_front_month_intraday", fake_intraday)


@pytest.fixture(autouse=True)
def plans(monkeypatch):
    fake = Plans()
    monkeypatch.setattr(main_module, "PlanReader", lambda settings: fake)
    return fake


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


def test_intraday_strategy_library_for_vn30_only(live):
    c, h = live["client"], live["headers"]
    intraday = c.get("/api/v1/futures/VN30", headers=h).json()["intraday"]
    assert intraday["error"] is None
    by_id = {s["id"]: s for s in intraday["strategies"]}
    assert set(by_id) == {"orb15", "orb15_atr_trail", "orb15_atr_trail_sized", "orb15_afternoon_addon"}
    assert by_id["orb15"]["status"] == "reference"
    assert all(s["status"] == "experimental" for k, s in by_id.items() if k != "orb15")
    orb = by_id["orb15"]
    assert orb["health"]["status"] == "insufficient_data"
    assert orb["backtest"]["trades"] > 0 and all(t["side"] == 1 for t in orb["trades"])
    assert orb["today"]["leg"] == "morning"
    assert c.get("/api/v1/futures/VN100", headers=h).json()["intraday"] is None


def test_intraday_failure_keeps_the_daily_summary(live, monkeypatch):
    def down(*args):
        raise FuturesDataError("PROVIDER_ERROR", "down")

    monkeypatch.setattr(run_module, "fetch_front_month_intraday", down)
    resp = live["client"].get("/api/v1/futures/VN30", headers=live["headers"])
    assert resp.status_code == 200
    assert resp.json()["intraday"] == {"error": "PROVIDER_ERROR", "strategies": []}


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
    assert body["bars"]
    for bar in body["bars"]:
        check(bar, "FuturesBar")


def test_recent_bars_carry_the_index_close(live):
    body = live["client"].get("/api/v1/futures/VN30", headers=live["headers"]).json()
    bars = body["bars"]
    assert 0 < len(bars) <= 250 and bars[-1]["session"] == body["last_session"]
    assert bars[-1]["spot"] == pytest.approx(bars[-1]["close"] - 2)
    assert [b["session"] for b in bars] == sorted(b["session"] for b in bars)


@pytest.mark.parametrize("code", ["free", None])
def test_only_pro_accounts_may_use_it(live, plans, code):
    plans.code = code
    resp = live["client"].get("/api/v1/futures/VN30", headers=live["headers"])
    assert resp.status_code == 403 and resp.json() == {"code": "PLAN_REQUIRED", "required_plan": "pro"}
    assert live["identity"].consume_calls == [] and live["seen"] == []
    assert plans.calls == [live["headers"]["Authorization"]]


def test_plan_lookup_down_is_503_without_quota(live, plans):
    plans.code = "unavailable"
    resp = live["client"].get("/api/v1/futures/VN30", headers=live["headers"])
    assert resp.status_code == 503 and resp.json()["code"] == "IDENTITY_UNAVAILABLE"
    assert live["identity"].consume_calls == []


def _reader(status, body=None):
    seen = []

    def handler(request):
        seen.append((request.method, request.url.path, request.headers.get("authorization")))
        return httpx.Response(status, json=body or {})

    from app.config import Settings
    settings = Settings(identity_url="http://identity.test/", database_url="sqlite://")
    return PlanReader(settings, transport=httpx.MockTransport(handler)), seen


def test_plan_reader_reads_the_effective_plan_from_identity():
    reader, seen = _reader(200, {"plan": {"code": "pro", "name": "Pro"}, "subscription": None})
    assert reader("Bearer abc") == "pro"
    assert seen == [("GET", "/api/v1/me", "Bearer abc")]


def test_plan_reader_errors():
    reader, _ = _reader(401)
    with pytest.raises(NotAuthorized):
        reader("Bearer x")
    from app.identity_client import IdentityUnavailable
    reader, _ = _reader(500)
    with pytest.raises(IdentityUnavailable):
        reader("Bearer x")


def test_compute_failure_refunds_quota(monkeypatch, make_client):
    def broken(*args, **kwargs):
        raise ValueError("bad spot")

    monkeypatch.setattr(run_module, "fetch_front_month", broken)
    ctx = make_client()
    resp = ctx["client"].get("/api/v1/futures/VN30", headers=ctx["headers"])
    assert resp.status_code == 503 and resp.json()["code"] == "FUTURES_UNAVAILABLE"
    assert len(ctx["identity"].refund_calls) == 1 and ctx["identity"].used == 0


def test_repeat_request_is_served_from_cache_but_still_consumes_quota(live):
    for _ in range(2):
        assert live["client"].get("/api/v1/futures/VN30", headers=live["headers"]).status_code == 200
    assert len(live["seen"]) == 1
    assert len(live["identity"].consume_calls) == 2


def test_intraday_refresh_needs_pro_and_uses_no_quota(live, plans):
    c, h = live["client"], live["headers"]
    resp = c.get("/api/v1/futures/VN30/intraday", headers=h)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["error"] is None and {s["id"] for s in body["strategies"]} >= {"orb15"}
    assert live["identity"].consume_calls == []
    plans.code = "free"
    assert c.get("/api/v1/futures/VN30/intraday", headers=h).json()["code"] == "PLAN_REQUIRED"
    assert c.get("/api/v1/futures/VN30/intraday").status_code == 401
    assert live["identity"].consume_calls == []


def test_intraday_refresh_unknown_or_unresearched_underlying(live):
    c, h = live["client"], live["headers"]
    assert c.get("/api/v1/futures/VN50/intraday", headers=h).json()["code"] == "UNKNOWN_UNDERLYING"
    assert c.get("/api/v1/futures/VN100/intraday", headers=h).json()["code"] == "NO_INTRADAY_STRATEGIES"


def test_intraday_refresh_matches_the_contract(live):
    import json
    from pathlib import Path

    spec = json.loads((Path(__file__).resolve().parents[3] / "packages/contracts/analysis.openapi.json").read_text())
    assert "/api/v1/futures/{underlying}/intraday" in spec["paths"]
    body = live["client"].get("/api/v1/futures/VN30/intraday", headers=live["headers"]).json()
    schema = spec["components"]["schemas"]["FuturesIntraday"]
    assert set(schema["required"]) <= set(body) and set(body) <= set(schema["properties"])


def test_intraday_cache_shares_one_fetch_per_ttl():
    from app.futures.run import CachedIntraday

    calls, now = [], [0.0]

    def compute(underlying, end, calendar):
        calls.append((underlying, end))
        return {"error": None, "strategies": [], "n": len(calls)}

    cache = CachedIntraday(compute, holidays=frozenset(), ttl_seconds=60, clock=lambda: now[0],
                           today=lambda: date(2026, 12, 8))
    assert cache("VN30")["n"] == 1 and cache("VN30")["n"] == 1
    now[0] = 61
    assert cache("VN30")["n"] == 2
    assert calls == [("VN30", date(2026, 12, 8))] * 2
