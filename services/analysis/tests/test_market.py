import pytest

from app import market
from app.market import MarketDataError
from conftest import make_bars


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


class _Provider:
    """vnstock stand-in: `answers` maps a symbol to bars or to the exception to raise."""

    def __init__(self, answers):
        self.answers = answers
        self.calls: list[str] = []
        self.sources = self

    def use(self, name):
        return None

    def Market(self):
        return self

    def equity(self, symbol):
        self.calls.append(symbol)
        self.symbol = symbol
        return self

    index = equity

    def ohlcv(self, **kwargs):
        answer = self.answers[self.symbol]
        if isinstance(answer, Exception):
            raise answer
        return answer


class _HttpError(Exception):
    def __init__(self, status):
        super().__init__(f"HTTP {status}")
        self.status_code = status


def _use_provider(monkeypatch, answers):
    provider = _Provider(answers)
    monkeypatch.setattr(market, "_import_vnstock", lambda: provider)
    monkeypatch.setattr(market, "_normalize_rows", lambda rows: rows)
    monkeypatch.setattr(market.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(market, "_limiter", market._RateLimiter(0))
    return provider


@pytest.mark.parametrize("error", [_HttpError(400), _HttpError(404), RuntimeError("Invalid symbol XYZ"), RuntimeError("request failed: HTTP 400"), RuntimeError("status code: 404")])
def test_a_rejected_symbol_does_not_pause_other_readers(monkeypatch, error):
    provider = _use_provider(monkeypatch, {"XYZ": error, "FPT": make_bars(5)})
    with pytest.raises(MarketDataError) as caught:
        market.fetch_bars("XYZ")
    assert caught.value.code == "NO_DATA"
    assert provider.calls == ["XYZ"]  # no retry
    assert market._limiter._next_allowed <= market.time.monotonic()
    assert len(market.fetch_bars("FPT")) == 5


@pytest.mark.parametrize("error,seconds", [(_HttpError(500), 60), (_HttpError(401), 60), (RuntimeError("auth failed"), 300)])
def test_a_provider_failure_still_cools_down(monkeypatch, error, seconds):
    _use_provider(monkeypatch, {"FPT": error})
    with pytest.raises(MarketDataError) as caught:
        market.fetch_bars("FPT")
    assert caught.value.code in ("PROVIDER_ERROR", "VNSTOCK_AUTH_FAILED")
    assert market._limiter._next_allowed - market.time.monotonic() > seconds - 5
