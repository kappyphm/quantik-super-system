"""Day 3 hardening tests: cache TTL, concurrent single-flight, retries,
env validation, health/readiness, rate limiting."""
import sys
import threading
import time
import types

import fakeredis
import pytest

from app.cache import AnalysisCache
from app.config import Settings
from app.market import MarketDataError, fetch_bars
from tests.conftest import make_bars


def make_cache() -> AnalysisCache:
    return AnalysisCache(
        "redis://unused", client=fakeredis.FakeRedis(decode_responses=True)
    )


def test_cache_ttl_within_20_30_minutes():
    cache = make_cache()
    cache.set("FPT", "report-1", ttl_seconds=1500)
    ttl = cache._redis.ttl("analysis:FPT")
    assert 1200 <= ttl <= 1800


def test_cache_entry_expires():
    cache = make_cache()
    cache.set("FPT", "report-1", ttl_seconds=1)
    assert cache.get("FPT") == "report-1"
    time.sleep(1.2)
    assert cache.get("FPT") is None


def test_cache_ping():
    assert make_cache().ping() is True


def test_concurrent_single_flight_one_fetch(make_client):
    calls: list[str] = []
    lock = threading.Lock()

    def slow_fetch(symbol: str):
        with lock:
            calls.append(symbol)
        time.sleep(0.3)
        if symbol == "VNINDEX":
            return make_bars(80, start_price=1200.0, drift=0.001)
        return make_bars(80)

    ctx = make_client(fetch_bars_fn=slow_fetch, sync_jobs=False)
    client, headers = ctx["client"], ctx["headers"]
    results: list = []

    def post():
        results.append(
            client.post("/api/v1/analyses", json={"symbol": "FPT"}, headers=headers)
        )

    threads = [threading.Thread(target=post) for _ in range(3)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert all(r.status_code == 202 for r in results)
    statuses = sorted(r.json()["status"] for r in results)
    # Exactly one flight runs; the others queue behind it.
    assert statuses.count("PENDING") >= 2 or "RUNNING" in statuses
    time.sleep(1.5)
    fpt_fetches = [c for c in calls if c == "FPT"]
    assert len(fpt_fetches) == 1, f"expected single flight, got {calls}"


def _fake_vnstock(fail_times: int, auth: bool = False):
    state = {"calls": 0}

    class Equity:
        def ohlcv(self, **kwargs):
            state["calls"] += 1
            if state["calls"] <= fail_times:
                raise RuntimeError("401 unauthorized" if auth else "connection reset")
            return make_bars(5)

    class Market:
        def equity(self, symbol):
            return Equity()

        def index(self, symbol):
            return Equity()

    module = types.SimpleNamespace(
        sources=types.SimpleNamespace(use=lambda name: None),
        Market=Market,
    )
    return module, state


def test_fetch_bars_retries_then_succeeds(monkeypatch):
    module, state = _fake_vnstock(fail_times=2)
    monkeypatch.setitem(sys.modules, "vnstock", module)
    bars = fetch_bars("FPT")
    assert len(bars) == 5
    assert state["calls"] == 3


def test_fetch_bars_auth_error_no_retry(monkeypatch):
    module, state = _fake_vnstock(fail_times=99, auth=True)
    monkeypatch.setitem(sys.modules, "vnstock", module)
    with pytest.raises(MarketDataError) as excinfo:
        fetch_bars("FPT")
    assert excinfo.value.code == "VNSTOCK_AUTH_FAILED"
    assert state["calls"] == 1


def test_production_env_validation_fails_fast():
    settings = Settings(environment="production", database_url="", internal_token="")
    with pytest.raises(RuntimeError):
        settings.enforce_runtime_config()


def test_health_ready_endpoints(make_client):
    ctx = make_client()
    client = ctx["client"]
    assert client.get("/health/live").json()["status"] == "ok"
    ready = client.get("/health/ready")
    assert ready.status_code == 200
    assert ready.json()["checks"]["database"] == "ok"


def test_rate_limit_returns_429(make_client, keypair):
    from fastapi.testclient import TestClient

    from app.main import create_app

    ctx = make_client()
    settings = ctx["settings"]
    settings.rate_limit_per_minute = 2
    app = create_app(
        settings=settings,
        db=ctx["db"],
        cache=ctx["cache"],
        identity=ctx["identity_client"],
        fetch_bars_fn=lambda symbol: make_bars(80),
        fetch_listing_fn=lambda: ["FPT"],
    )
    client = TestClient(app)
    codes = [client.get("/api/v1/analyses").status_code for _ in range(3)]
    assert codes[0] != 429 and codes[1] != 429
    assert codes[2] == 429
    # Health endpoints are exempt.
    assert client.get("/health/live").status_code == 200
