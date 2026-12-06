"""Pipeline + API tests with a fake provider. No network, no vnstock."""
import pytest
from fastapi.testclient import TestClient

import app.main as main_module
import app.pipeline as pipeline_module
from app.db import session_scope
from app.pipeline import get_published_run, run_screening
from app.provider import InvalidSymbolError, RetryableProviderError, VnstockProvider
from tests.test_scoring import flat_index, make_bars, uptrend_bars


class FakeProvider:
    def __init__(self):
        self.bars = {
            "AAA": uptrend_bars(60),
            "BBB": make_bars([100.0] * 60),
            "VNINDEX": flat_index(60),
        }

    def fetch_universe(self):
        return ["AAA", "BBB"]

    def fetch_bars(self, symbol, lookback=252, end=None):
        return list(self.bars[symbol])

    def fetch_index_bars(self, lookback=252, end=None):
        return list(self.bars["VNINDEX"])


def test_pipeline_publishes_atomically():
    with session_scope() as session:
        summary = run_screening(slot="PM", provider=FakeProvider(), session=session)
        assert summary["status"] == "PUBLISHED"
        assert summary["symbol_count"] == 2
        assert summary["overall_top"][0] == "AAA"
        run = get_published_run(session, "PM")
        assert run is not None and run.id == summary["run_id"]
        # ALL pointer moves with the slot publish
        assert get_published_run(session, "ALL").id == summary["run_id"]


def test_pipeline_symbol_failure_is_recorded_not_fatal():
    class FlakyProvider(FakeProvider):
        def fetch_bars(self, symbol, lookback=252, end=None):
            if symbol == "BBB":
                raise RetryableProviderError("VNSTOCK_PROVIDER_ERROR", "boom", 60)
            return super().fetch_bars(symbol, lookback)

    summary = run_screening(slot="AM", provider=FlakyProvider())
    assert summary["failures"] == {"BBB": "VNSTOCK_PROVIDER_ERROR"}
    assert summary["symbol_count"] == 1
    # 1 of 2 symbols failed: the run is recorded but too incomplete to publish.
    assert summary["status"] == "WAITING_DATA"
    assert "FETCH_FAILURE_RATE_EXCEEDED" in summary["publish_blocked_reasons"]


def test_pipeline_publishes_when_failures_within_limit():
    class WideProvider(FakeProvider):
        def __init__(self):
            super().__init__()
            for i in range(20):
                self.bars[f"S{i:02d}"] = uptrend_bars(60)

        def fetch_universe(self):
            return [f"S{i:02d}" for i in range(20)]

        def fetch_bars(self, symbol, lookback=252, end=None):
            if symbol == "S00":
                raise RetryableProviderError("VNSTOCK_PROVIDER_ERROR", "boom", 60)
            return super().fetch_bars(symbol, lookback)

    summary = run_screening(slot="AM", provider=WideProvider())
    assert summary["status"] == "PUBLISHED"
    assert summary["failures"] == {"S00": "VNSTOCK_PROVIDER_ERROR"}


def test_api_endpoints(monkeypatch):
    monkeypatch.setattr(pipeline_module, "VnstockProvider", lambda settings=None: FakeProvider())
    client = TestClient(main_module.app)

    # internal run requires the token
    assert client.post("/internal/screening/run", json={"slot": "ALL"}).status_code == 401

    resp = client.post(
        "/internal/screening/run",
        json={"slot": "PM", "symbols": ["AAA", "BBB"], "expected_session": "2026-03-01"},
        headers={"X-Internal-Token": "test-internal-token"},
    )
    assert resp.status_code == 200, resp.text
    run_id = resp.json()["run_id"]

    latest = client.get("/api/v1/screenings/latest", params={"slot": "PM"})
    assert latest.status_code == 200
    assert latest.json()["run"]["run_id"] == run_id

    board = client.get(f"/api/v1/screenings/{run_id}/board")
    assert board.status_code == 200, board.text
    body = board.json()
    assert body["header"]["run_id"] == run_id
    assert body["rows"][0]["symbol"] == "AAA"
    row = body["rows"][0]
    assert set(row["groups"]) == {"strong", "accumulation", "distribution"}
    assert "price_summary" in row and "volume_context" in row and "units" in row

    results = client.get(f"/api/v1/screenings/{run_id}/results", params={"group": "distribution"})
    assert results.status_code == 200
    assert results.json()["group"] == "distribution"

    assert client.get("/api/v1/screenings/nope/board").status_code == 404


def test_provider_missing_library_is_typed_retryable():
    provider = VnstockProvider(min_interval_seconds=0)
    with pytest.raises(RetryableProviderError) as excinfo:
        provider.fetch_bars("AAA")
    assert excinfo.value.code in ("VNSTOCK_UNAVAILABLE", "VNSTOCK_PROVIDER_ERROR", "VNSTOCK_AUTH_ERROR")
    assert excinfo.value.retryable is True


def test_provider_cooldown_auth_300s_else_60s():
    now = [1000.0]
    provider = VnstockProvider(min_interval_seconds=0, clock=lambda: now[0], sleeper=lambda s: None)

    def auth_fail():
        raise RuntimeError("401 unauthorized: invalid api key")

    with pytest.raises(RetryableProviderError) as excinfo:
        provider._call(auth_fail)
    assert excinfo.value.code == "VNSTOCK_AUTH_ERROR"
    assert excinfo.value.retry_after_seconds == 300

    # during cooldown the wrapped fn must not run
    called = []
    with pytest.raises(RetryableProviderError):
        provider._call(lambda: called.append(1))
    assert called == []

    now[0] += 301  # cooldown expired

    def generic_fail():
        raise RuntimeError("connection reset")

    with pytest.raises(RetryableProviderError) as excinfo:
        provider._call(generic_fail)
    assert excinfo.value.code == "VNSTOCK_PROVIDER_ERROR"
    assert excinfo.value.retry_after_seconds == 60


def test_provider_invalid_symbol_no_retry_no_cooldown():
    provider = VnstockProvider(min_interval_seconds=0, sleeper=lambda s: None)
    calls = []

    def bad_symbol():
        calls.append(1)
        raise RuntimeError("HTTP 400: invalid symbol 41I1GC000")

    with pytest.raises(InvalidSymbolError) as excinfo:
        provider._call(bad_symbol)
    assert excinfo.value.code == "VNSTOCK_INVALID_SYMBOL"
    assert excinfo.value.retryable is False
    assert calls == [1]  # no retries

    # no cooldown: the next call runs immediately
    assert provider._call(lambda: "ok") == "ok"


def test_pipeline_invalid_symbol_skipped_run_continues():
    class WarrantFirstProvider(FakeProvider):
        def fetch_universe(self):
            return ["41I1GC000", "AAA", "BBB"]

        def fetch_bars(self, symbol, lookback=252, end=None):
            if symbol == "41I1GC000":
                raise InvalidSymbolError("HTTP 400: invalid symbol")
            return super().fetch_bars(symbol, lookback)

    summary = run_screening(slot="AM", provider=WarrantFirstProvider())
    assert summary["status"] == "PUBLISHED"
    assert summary["failures"] == {"41I1GC000": "VNSTOCK_INVALID_SYMBOL"}
    assert summary["symbol_count"] == 2
    assert summary["eligible_count"] >= 1


def test_pipeline_empty_run_does_not_move_pointer():
    with session_scope() as session:
        good = run_screening(slot="PM", provider=FakeProvider(), session=session)
        assert good["status"] == "PUBLISHED"

        class DeadProvider(FakeProvider):
            def fetch_bars(self, symbol, lookback=252, end=None):
                raise RetryableProviderError("VNSTOCK_PROVIDER_ERROR", "down", 60)

        empty = run_screening(slot="PM", provider=DeadProvider(), session=session)
        assert empty["status"] == "WAITING_DATA"
        assert empty["eligible_count"] == 0
        assert "NO_ELIGIBLE_SYMBOLS" in empty["publish_blocked_reasons"]
        # pointer still on the good run
        assert get_published_run(session, "PM").id == good["run_id"]
        assert get_published_run(session, "ALL").id == good["run_id"]


def test_scoring_short_history_29_bars_does_not_crash():
    from app.scoring import score_symbol

    result = score_symbol("GMA", uptrend_bars(29))
    assert result["symbol"] == "GMA"
    assert result["ranking_eligible"] is False


def test_pipeline_scoring_crash_is_recorded_not_fatal(monkeypatch):
    real_score = pipeline_module.score_symbol

    def exploding(symbol, bars, index_bars=None, exchange=None):
        if symbol == "BBB":
            raise ValueError("max() iterable argument is empty")
        return real_score(symbol, bars, index_bars, exchange)

    monkeypatch.setattr(pipeline_module, "score_symbol", exploding)
    summary = run_screening(slot="AM", provider=FakeProvider())
    assert summary["status"] == "PUBLISHED"
    assert summary["failures"] == {"BBB": "SCORE_ERROR:ValueError"}
    assert summary["symbol_count"] == 1
