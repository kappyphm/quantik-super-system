from conftest import make_bars
from app.market import MarketDataError


def test_market_requires_auth(make_client):
    ctx = make_client()
    assert ctx["client"].get("/api/v1/market/latest?symbols=FPT").status_code == 401
    assert ctx["client"].get("/api/v1/market/candles?symbol=FPT").status_code == 401


def test_market_latest_returns_quotes(make_client):
    ctx = make_client()
    response = ctx["client"].get(
        "/api/v1/market/latest?symbols=fpt,VNM", headers=ctx["headers"]
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert [q["symbol"] for q in body["quotes"]] == ["FPT", "VNM"]
    assert body["errors"] == []
    bars = make_bars(80)
    assert body["quotes"][0]["close"] == bars[-1]["close"]
    assert body["quotes"][0]["date"] == bars[-1]["date"]


def test_market_latest_rejects_bad_symbol_and_empty(make_client):
    ctx = make_client()
    bad = ctx["client"].get("/api/v1/market/latest?symbols=FPT!", headers=ctx["headers"])
    assert bad.status_code == 422
    empty = ctx["client"].get("/api/v1/market/latest", headers=ctx["headers"])
    assert empty.status_code == 422


def test_market_latest_partial_errors(make_client):
    def fetch(symbol: str):
        if symbol == "BAD":
            raise MarketDataError("NO_DATA", "no bars")
        return make_bars(5)

    ctx = make_client(fetch_bars_fn=fetch)
    response = ctx["client"].get(
        "/api/v1/market/latest?symbols=FPT,BAD", headers=ctx["headers"]
    )
    assert response.status_code == 200
    body = response.json()
    assert [q["symbol"] for q in body["quotes"]] == ["FPT"]
    assert body["errors"] == [{"symbol": "BAD", "code": "NO_DATA"}]


def test_market_candles_limit_and_errors(make_client):
    ctx = make_client()
    response = ctx["client"].get(
        "/api/v1/market/candles?symbol=FPT&limit=10", headers=ctx["headers"]
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["symbol"] == "FPT"
    assert len(body["candles"]) == 10
    assert body["candles"][-1]["close"] == make_bars(80)[-1]["close"]

    assert ctx["client"].get(
        "/api/v1/market/candles?symbol=FPT&limit=0", headers=ctx["headers"]
    ).status_code == 422
    assert ctx["client"].get(
        "/api/v1/market/candles?symbol=FPT&limit=999", headers=ctx["headers"]
    ).status_code == 422

    failing = make_client(fetch_bars_fn=lambda symbol: (_ for _ in ()).throw(MarketDataError("PROVIDER_ERROR", "down")))
    response = failing["client"].get(
        "/api/v1/market/candles?symbol=FPT", headers=failing["headers"]
    )
    assert response.status_code == 502
