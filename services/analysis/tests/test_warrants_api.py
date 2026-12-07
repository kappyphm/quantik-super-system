"""GET /api/v1/warrants and /api/v1/warrants/{symbol}: auth, Pro gate, quota, refund and the real
summary pipeline on fake data."""
import json
from datetime import date, timedelta
from pathlib import Path

import pytest

import app.main as main_module
import app.warrants.run as run_module
from app.warrants.data import DailyBar, WarrantDataError
from app.warrants.terms import WarrantTerms

TODAY = date.today()


def fake_terms(symbol, calendar):
    if symbol == "CVNM2601":
        raise WarrantDataError("UNKNOWN_WARRANT", symbol)
    return WarrantTerms(symbol=symbol, underlying="FPT", strike=110_000.0, ratio=8.0,
                        maturity_date=TODAY + timedelta(days=90), last_trading_date=TODAY + timedelta(days=86),
                        issuer=None, exchange="HOSE")


def _bars(start, end, first, step, volume):
    out, day, price = [], start, first
    while day <= end:
        if day.weekday() < 5:
            price *= step if len(out) % 2 else 1 / step * 1.002
            out.append(DailyBar(day, price, price * 1.01, price * 0.99, price, volume))
        day += timedelta(days=1)
    return out


def fake_underlying(symbol, start, end):
    return _bars(start, end, 100_000.0, 1.015, 1_000_000)


def fake_warrant_bars(symbol, start, end):
    bars = _bars(max(start, end - timedelta(days=60)), end, 1_500.0, 1.0, 50_000)
    return [DailyBar(b.session, 1_500, 1_520, 1_480, 1_500, b.volume) for b in bars]


def fake_list(calendar, underlying=None):
    rows = [fake_terms("CFPT2601", calendar),
            WarrantTerms("CHPG2601", "HPG", 28_000.0, 4.0, TODAY + timedelta(days=30), TODAY + timedelta(days=26)),
            WarrantTerms("CHPG2501", "HPG", 28_000.0, 4.0, TODAY - timedelta(days=3), TODAY - timedelta(days=7))]
    return [r for r in rows if underlying is None or r.underlying == underlying]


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
def plans(monkeypatch):
    fake = Plans()
    monkeypatch.setattr(main_module, "PlanReader", lambda settings: fake)
    return fake


@pytest.fixture()
def live(monkeypatch, make_client):
    seen = []

    def underlying(symbol, start, end):
        seen.append((symbol, start, end))
        return fake_underlying(symbol, start, end)

    monkeypatch.setattr(run_module, "fetch_terms", fake_terms)
    monkeypatch.setattr(run_module, "fetch_underlying_bars", underlying)
    monkeypatch.setattr(run_module, "fetch_warrant_bars", fake_warrant_bars)
    monkeypatch.setattr(run_module, "fetch_warrant_list", fake_list)
    ctx = make_client()
    ctx["seen"] = seen
    return ctx


def test_summary_prices_the_warrant(live):
    resp = live["client"].get("/api/v1/warrants/cfpt2601", headers=live["headers"])
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["symbol"] == "CFPT2601" and body["terms"]["underlying"] == "FPT"
    assert body["last_price"] == 1_500 and body["underlying_close"] > 0
    assert body["implied_vol"]["code"] is None and 0.01 < body["implied_vol"]["vol"] < 5
    assert body["greeks"]["vol_source"] == "implied" and 0 < body["greeks"]["delta"] < 1 / 8
    assert body["greeks"]["theta"] < 0 and body["greeks"]["vega"] > 0
    ref = body["reference"]
    assert ref["vol_source"] == "hv60" and ref["price"] < ref["bs_price"]
    assert abs(ref["monte_carlo_price"] - ref["price"]) < 4 * ref["monte_carlo_stderr"] + 0.01 * ref["price"]
    m = body["market"]
    assert m["break_even"] == pytest.approx(110_000 + 1_500 * 8)
    assert m["effective_gearing"] == pytest.approx(m["gearing"] * body["greeks"]["delta"] * 8)
    assert len(body["settlement"]["window"]) == 5 and body["settlement"]["settlement_price"] is None
    assert len(live["identity"].consume_calls) == 1
    assert live["identity"].consume_calls[0]["kind"] == "analysis"


def test_input_volatility_and_rate(live):
    body = live["client"].get("/api/v1/warrants/CFPT2601?vol=0.4&rate=0.05", headers=live["headers"]).json()
    assert body["reference"]["vol"] == 0.4 and body["reference"]["vol_source"] == "input" and body["rate"] == 0.05
    c, h = live["client"], live["headers"]
    assert c.get("/api/v1/warrants/CFPT2601?vol=9", headers=h).status_code == 422
    assert len(live["identity"].consume_calls) == 1


def test_recent_bars_of_warrant_and_underlying_are_returned(live):
    body = live["client"].get("/api/v1/warrants/CFPT2601", headers=live["headers"]).json()
    bars, under = body["bars"], body["underlying_bars"]
    assert 0 < len(bars) <= 120 and 0 < len(under) <= 120
    assert under[-1]["session"] == body["asof"] and under[-1]["close"] == body["underlying_close"]
    assert bars[-1]["underlying_close"] == body["underlying_close"]
    assert [b["session"] for b in bars] == sorted(b["session"] for b in bars)


def test_requires_a_token(live):
    assert live["client"].get("/api/v1/warrants/CFPT2601").status_code == 401
    assert live["client"].get("/api/v1/warrants").status_code == 401
    assert live["identity"].consume_calls == []


def test_malformed_symbol_does_not_consume_quota(live):
    resp = live["client"].get("/api/v1/warrants/FPT", headers=live["headers"])
    assert resp.status_code == 404 and resp.json()["code"] == "UNKNOWN_WARRANT"
    assert live["identity"].consume_calls == [] and live["seen"] == []


def test_unknown_warrant_refunds_quota(live):
    resp = live["client"].get("/api/v1/warrants/CVNM2601", headers=live["headers"])
    assert resp.status_code == 404 and resp.json()["code"] == "UNKNOWN_WARRANT"
    assert len(live["identity"].refund_calls) == 1 and live["identity"].used == 0


def test_quota_exceeded(monkeypatch, make_client):
    monkeypatch.setattr(run_module, "fetch_terms", fake_terms)
    ctx = make_client(quota_limit=0)
    resp = ctx["client"].get("/api/v1/warrants/CFPT2601", headers=ctx["headers"])
    assert resp.status_code == 403 and resp.json()["code"] == "QUOTA_EXCEEDED"


def test_provider_failure_refunds_quota(monkeypatch, make_client):
    def down(*args, **kwargs):
        raise WarrantDataError("SSI_CREDENTIAL_MISSING", "set SSI_API_KEY")

    monkeypatch.setattr(run_module, "fetch_terms", down)
    ctx = make_client()
    resp = ctx["client"].get("/api/v1/warrants/CFPT2601", headers=ctx["headers"])
    assert resp.status_code == 503 and resp.json()["code"] == "SSI_CREDENTIAL_MISSING"
    assert len(ctx["identity"].refund_calls) == 1 and ctx["identity"].used == 0


@pytest.mark.parametrize("code", ["free", None])
def test_only_pro_accounts_may_use_it(live, plans, code):
    plans.code = code
    for path in ("/api/v1/warrants/CFPT2601", "/api/v1/warrants?underlying=FPT"):
        resp = live["client"].get(path, headers=live["headers"])
        assert resp.status_code == 403 and resp.json() == {"code": "PLAN_REQUIRED", "required_plan": "pro"}
    assert live["identity"].consume_calls == [] and live["seen"] == []


def test_plan_lookup_down_is_503_without_quota(live, plans):
    plans.code = "unavailable"
    resp = live["client"].get("/api/v1/warrants/CFPT2601", headers=live["headers"])
    assert resp.status_code == 503 and resp.json()["code"] == "IDENTITY_UNAVAILABLE"
    assert live["identity"].consume_calls == []


def test_list_active_warrants_without_quota(live):
    c, h = live["client"], live["headers"]
    body = c.get("/api/v1/warrants?underlying=hpg", headers=h).json()
    assert body["underlying"] == "HPG" and [w["symbol"] for w in body["warrants"]] == ["CHPG2601"]
    every = c.get("/api/v1/warrants", headers=h).json()
    assert [w["symbol"] for w in every["warrants"]] == ["CHPG2601", "CFPT2601"]  # by maturity
    assert c.get("/api/v1/warrants?underlying=HPG1", headers=h).json()["code"] == "INVALID_UNDERLYING"
    assert live["identity"].consume_calls == []


def test_response_matches_the_contract(live):
    spec = json.loads((Path(__file__).resolve().parents[3] / "packages/contracts/analysis.openapi.json").read_text())
    schemas = spec["components"]["schemas"]
    c, h = live["client"], live["headers"]
    body = c.get("/api/v1/warrants/CFPT2601", headers=h).json()

    def check(value, name):
        schema = schemas[name]
        assert set(schema.get("required", [])) <= set(value), name
        assert set(value) <= set(schema["properties"]), (name, set(value) - set(schema["properties"]))

    check(body, "WarrantSummary")
    check(body["terms"], "WarrantTerms")
    check(body["settlement"], "WarrantSettlement")
    check(body["reference"], "WarrantReference")
    check(body["implied_vol"], "WarrantImpliedVol")
    check(body["greeks"], "WarrantGreeks")
    check(body["market"], "WarrantMarket")
    assert body["bars"] and body["underlying_bars"]
    for bar in body["bars"]:
        check(bar, "WarrantBar")
    for bar in body["underlying_bars"]:
        check(bar, "WarrantBar")
    listing = c.get("/api/v1/warrants", headers=h).json()
    check(listing, "WarrantList")
    for item in listing["warrants"]:
        check(item, "WarrantTerms")
    assert "/api/v1/warrants" in spec["paths"] and "/api/v1/warrants/{symbol}" in spec["paths"]
