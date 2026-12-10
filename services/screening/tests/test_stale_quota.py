"""FR-SCR-06 stale-session flagging + FR-SCR-05 quota on results reads."""
from datetime import datetime
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient

import app.main as main_module
import app.pipeline as pipeline_module
from app.db import session_scope
from app.pipeline import count_stale_sessions, expected_session_for, get_published_run, run_screening
from tests.test_pipeline_api import FakeProvider

TZ = ZoneInfo("Asia/Ho_Chi_Minh")
# FakeProvider bars: 60 sessions from 2026-01-01, last bar 2026-03-01.


def test_expected_session_rules():
    wed_after_close = datetime(2026, 3, 4, 16, 0, tzinfo=TZ)  # Wed
    assert expected_session_for(wed_after_close, "PM") == "2026-03-04"
    assert expected_session_for(wed_after_close, "AM") == "2026-03-03"
    wed_morning = datetime(2026, 3, 4, 10, 0, tzinfo=TZ)
    assert expected_session_for(wed_morning, "PM") == "2026-03-03"
    monday = datetime(2026, 3, 2, 16, 0, tzinfo=TZ)  # Mon
    assert expected_session_for(monday, "AM") == "2026-02-27"  # Fri
    sunday = datetime(2026, 3, 1, 16, 0, tzinfo=TZ)
    assert expected_session_for(sunday, "PM") == "2026-02-27"


def test_count_stale_sessions_weekdays_only():
    assert count_stale_sessions("2026-03-01", "2026-03-04") == 3  # Mon, Tue, Wed
    assert count_stale_sessions("2026-03-04", "2026-03-04") == 0
    assert count_stale_sessions("2026-03-05", "2026-03-04") == 0
    assert count_stale_sessions(None, "2026-03-04") == 0


def test_run_within_stale_limit_publishes_with_flag():
    with session_scope() as session:
        summary = run_screening(
            slot="PM",
            provider=FakeProvider(),
            session=session,
            now=datetime(2026, 3, 4, 16, 0, tzinfo=TZ),
        )
        assert summary["status"] == "PUBLISHED"
        assert summary["data_session"] == "2026-03-01"
        assert summary["expected_session"] == "2026-03-04"
        assert summary["stale_sessions"] == 3
        assert summary["stale_reasons"] == ["DATA_SESSION_BEHIND_EXPECTED"]
        run = get_published_run(session, "PM")
        assert run is not None and run.id == summary["run_id"]
        assert run.target_session == "2026-03-04"
        assert run.meta["stale_sessions"] == 3


def test_run_beyond_stale_limit_waits_and_does_not_publish():
    with session_scope() as session:
        before_pm = get_published_run(session, "PM")
        before_all = get_published_run(session, "ALL")
        summary = run_screening(
            slot="PM",
            provider=FakeProvider(),
            session=session,
            now=datetime(2026, 3, 20, 16, 0, tzinfo=TZ),
        )
        assert summary["status"] == "WAITING_DATA"
        assert summary["stale_sessions"] > 5
        after_pm = get_published_run(session, "PM")
        after_all = get_published_run(session, "ALL")
        assert (after_pm.id if after_pm else None) == (before_pm.id if before_pm else None)
        assert (after_all.id if after_all else None) == (before_all.id if before_all else None)
        assert summary["run_id"] not in {
            r.id for r in (after_pm, after_all) if r is not None
        }


def test_results_endpoint_consumes_screening_quota(monkeypatch):
    monkeypatch.setattr(pipeline_module, "VnstockProvider", lambda settings=None: FakeProvider())
    client = TestClient(main_module.app)
    resp = client.post(
        "/internal/screening/run",
        json={"slot": "PM", "symbols": ["AAA", "BBB"], "expected_session": "2026-03-01"},
        headers={"X-Internal-Token": "test-internal-token"},
    )
    assert resp.status_code == 200, resp.text
    run_id = resp.json()["run_id"]

    monkeypatch.setattr(main_module, "consume_screening", lambda account_id, settings=None, reference=None: False)
    denied = client.get(f"/api/v1/screenings/{run_id}/results", params={"group": "all"})
    assert denied.status_code == 402
    assert denied.json()["detail"] == "SCREENING_QUOTA_EXCEEDED"
    denied_board = client.get(f"/api/v1/screenings/{run_id}/board")
    assert denied_board.status_code == 402


def test_header_exposes_stale_fields(monkeypatch):
    monkeypatch.setattr(pipeline_module, "VnstockProvider", lambda settings=None: FakeProvider())
    client = TestClient(main_module.app)
    resp = client.post(
        "/internal/screening/run",
        json={"slot": "PM", "symbols": ["AAA", "BBB"], "expected_session": "2026-03-04"},
        headers={"X-Internal-Token": "test-internal-token"},
    )
    assert resp.status_code == 200, resp.text
    run_id = resp.json()["run_id"]
    board = client.get(f"/api/v1/screenings/{run_id}/board")
    assert board.status_code == 200, board.text
    header = board.json()["header"]
    assert header["data_session"] == "2026-03-01"
    assert header["expected_session"] == "2026-03-04"
    assert header["stale_sessions"] == 3
    assert header["stale_reasons"] == ["DATA_SESSION_BEHIND_EXPECTED"]


def test_board_missing_run_never_charges(monkeypatch):
    calls = []

    def fake_consume(account_id, settings=None, reference=None):
        calls.append((account_id, reference))
        return True

    monkeypatch.setattr(main_module, "consume_screening", fake_consume)
    client = TestClient(main_module.app)
    resp = client.get("/api/v1/screenings/no-such-run/board")
    assert resp.status_code == 404
    resp = client.get("/api/v1/screenings/no-such-run/results", params={"group": "all"})
    assert resp.status_code == 404
    assert calls == []


def test_board_charges_with_run_reference(monkeypatch):
    monkeypatch.setattr(pipeline_module, "VnstockProvider", lambda settings=None: FakeProvider())
    client = TestClient(main_module.app)
    resp = client.post(
        "/internal/screening/run",
        json={"slot": "PM", "symbols": ["AAA", "BBB"], "expected_session": "2026-03-01"},
        headers={"X-Internal-Token": "test-internal-token"},
    )
    assert resp.status_code == 200, resp.text
    run_id = resp.json()["run_id"]

    calls = []

    def fake_consume(account_id, settings=None, reference=None):
        calls.append(reference)
        return True

    monkeypatch.setattr(main_module, "consume_screening", fake_consume)
    board = client.get(f"/api/v1/screenings/{run_id}/board")
    assert board.status_code == 200, board.text
    assert calls == [run_id]


def test_identity_outage_is_503_not_quota_exceeded(monkeypatch):
    from app.identity_client import IdentityUnavailable

    monkeypatch.setattr(pipeline_module, "VnstockProvider", lambda settings=None: FakeProvider())
    client = TestClient(main_module.app)
    resp = client.post(
        "/internal/screening/run",
        json={"slot": "PM", "symbols": ["AAA", "BBB"], "expected_session": "2026-03-01"},
        headers={"X-Internal-Token": "test-internal-token"},
    )
    run_id = resp.json()["run_id"]

    def down(account_id, settings=None, reference=None):
        raise IdentityUnavailable("connection refused")

    monkeypatch.setattr(main_module, "consume_screening", down)
    for path in (f"/api/v1/screenings/{run_id}/board", f"/api/v1/screenings/{run_id}/results"):
        response = client.get(path)
        assert response.status_code == 503
        assert response.json()["detail"] == "IDENTITY_UNAVAILABLE"


def test_consume_screening_distinguishes_outage_from_denial(monkeypatch):
    import httpx
    import pytest

    from app import identity_client
    from app.config import Settings

    settings = Settings(identity_url="http://identity.test", environment="production")

    def refuse(*args, **kwargs):
        raise httpx.ConnectError("refused")

    monkeypatch.setattr(identity_client.httpx, "post", refuse)
    with pytest.raises(identity_client.IdentityUnavailable):
        identity_client.consume_screening("acc", settings, reference="run")

    monkeypatch.setattr(identity_client.httpx, "post", lambda *a, **k: httpx.Response(502))
    with pytest.raises(identity_client.IdentityUnavailable):
        identity_client.consume_screening("acc", settings, reference="run")

    monkeypatch.setattr(identity_client.httpx, "post", lambda *a, **k: httpx.Response(403, json={"allowed": False}))
    assert identity_client.consume_screening("acc", settings, reference="run") is False

    monkeypatch.setattr(identity_client.httpx, "post", lambda *a, **k: httpx.Response(200, json={"allowed": True}))
    assert identity_client.consume_screening("acc", settings, reference="run") is True
