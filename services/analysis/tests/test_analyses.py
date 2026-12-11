from sqlalchemy import select

from app.models import Job, Report
from app.pipeline import run_analysis_job
from tests.conftest import failing_fetch, make_bars


def test_requires_auth(make_client):
    ctx = make_client()
    client = ctx["client"]
    assert client.post("/api/v1/analyses", json={"symbol": "FPT"}).status_code == 401
    assert client.get("/api/v1/analyses/some-id").status_code == 401
    assert client.get("/api/v1/reports/some-id").status_code == 401
    bad = {"Authorization": "Bearer not-a-token"}
    assert client.post("/api/v1/analyses", json={"symbol": "FPT"}, headers=bad).status_code == 401


def test_invalid_symbol_rejected(make_client):
    ctx = make_client()
    response = ctx["client"].post(
        "/api/v1/analyses", json={"symbol": "fpt!"}, headers=ctx["headers"]
    )
    assert response.status_code == 422
    assert ctx["identity"].consume_calls == []


def test_success_persists_report(make_client):
    ctx = make_client()
    client, headers = ctx["client"], ctx["headers"]

    created = client.post("/api/v1/analyses", json={"symbol": "fpt"}, headers=headers)
    assert created.status_code == 202
    body = created.json()
    assert body["symbol"] == "FPT"
    assert body["status"] == "SUCCEEDED"  # sync_jobs runs the pipeline inline
    assert body["report_id"]
    assert body["cached"] is False

    fetched = client.get(f"/api/v1/analyses/{body['job_id']}", headers=headers)
    assert fetched.status_code == 200
    view = fetched.json()
    assert view["status"] == "SUCCEEDED"
    report = view["report"]
    assert report["symbol"] == "FPT"
    assert report["bars_count"] == 80
    assert report["index_available"] is True
    assert "overall_score" in report["scoring"]
    assert "assessment" in report["scoring"]
    # Derived JSON only: raw bars are never persisted (decision 0002).
    assert "bars" not in report

    with ctx["db"].session() as session:
        stored = session.scalar(select(Report).where(Report.id == body["report_id"]))
        assert stored is not None
        assert stored.payload["scoring"]["symbol"] == "FPT"
        assert "bars" not in stored.payload

    # Report endpoint returns the same payload.
    by_id = client.get(f"/api/v1/reports/{body['report_id']}", headers=headers)
    assert by_id.status_code == 200
    assert by_id.json()["report"]["symbol"] == "FPT"

    # Latest-by-symbol lookup.
    by_symbol = client.get("/api/v1/analyses/by-symbol/FPT", headers=headers)
    assert by_symbol.status_code == 200
    assert by_symbol.json()["report_id"] == body["report_id"]

    # Lock released and cache populated after success.
    assert ctx["cache"].is_locked("FPT") is False
    assert ctx["cache"].get("FPT") == body["report_id"]


def test_cache_hit_still_consumes_quota(make_client):
    ctx = make_client()
    client, headers = ctx["client"], ctx["headers"]

    first = client.post("/api/v1/analyses", json={"symbol": "FPT"}, headers=headers)
    assert first.status_code == 202
    first_body = first.json()
    fetches_after_first = list(ctx["fetch_calls"])

    second = client.post("/api/v1/analyses", json={"symbol": "FPT"}, headers=headers)
    assert second.status_code == 202
    second_body = second.json()
    assert second_body["cached"] is True
    assert second_body["status"] == "SUCCEEDED"
    assert second_body["report_id"] == first_body["report_id"]
    assert second_body["job_id"] != first_body["job_id"]

    # Decision 0003: the cache hit consumed quota too, but did not refetch.
    assert len(ctx["identity"].consume_calls) == 2
    assert ctx["fetch_calls"] == fetches_after_first
    assert ctx["identity"].refund_calls == []


def test_cached_report_is_readable_by_the_account_that_received_it(make_client):
    ctx = make_client()
    client = ctx["client"]

    first = client.post("/api/v1/analyses", json={"symbol": "FPT"}, headers=ctx["headers"])
    report_id = first.json()["report_id"]

    # Another account asks for the same symbol and is served the cached report.
    second = client.post("/api/v1/analyses", json={"symbol": "FPT"}, headers=ctx["other_headers"])
    assert second.json()["cached"] is True
    assert second.json()["report_id"] == report_id

    by_symbol = client.get("/api/v1/analyses/by-symbol/FPT", headers=ctx["other_headers"])
    assert by_symbol.status_code == 200
    assert by_symbol.json()["report_id"] == report_id
    assert by_symbol.json()["job_id"] == second.json()["job_id"]

    by_id = client.get(f"/api/v1/reports/{report_id}", headers=ctx["other_headers"])
    assert by_id.status_code == 200
    assert by_id.json()["job_id"] == second.json()["job_id"]


def test_latest_by_symbol_returns_the_callers_newest_job(make_client):
    ctx = make_client()
    client, headers = ctx["client"], ctx["headers"]
    client.post("/api/v1/analyses", json={"symbol": "FPT"}, headers=headers)
    newer = client.post("/api/v1/analyses", json={"symbol": "FPT"}, headers=headers).json()
    assert newer["cached"] is True

    latest = client.get("/api/v1/analyses/by-symbol/FPT", headers=headers).json()
    assert latest["report_id"] == newer["report_id"]
    assert latest["job_id"] == newer["job_id"]


def test_single_flight_queued(make_client):
    ctx = make_client()
    client, headers, cache = ctx["client"], ctx["headers"], ctx["cache"]

    # Another job already holds the flight for FPT.
    holder_token = cache.acquire_lock("FPT")
    assert holder_token is not None

    queued = client.post("/api/v1/analyses", json={"symbol": "FPT"}, headers=headers)
    assert queued.status_code == 202
    body = queued.json()
    assert body["status"] == "PENDING"
    assert body["queued"] is True
    assert body["report_id"] is None
    # Queued requests still consume quota (decision 0003) and never fetch.
    assert len(ctx["identity"].consume_calls) == 1
    assert ctx["fetch_calls"] == []

    # The holder finishes: a report exists and is cached.
    with ctx["db"].session() as session:
        holder_job = Job(
            account_id="holder-account", symbol="FPT", status="SUCCEEDED"
        )
        session.add(holder_job)
        session.flush()
        report = Report(
            job_id=holder_job.id,
            symbol="FPT",
            payload={"symbol": "FPT", "scoring": {"overall_score": 42.0}},
        )
        session.add(report)
        session.commit()
        report_id = report.id
    cache.set("FPT", report_id)
    cache.release_lock("FPT", holder_token)

    fetched = client.get(f"/api/v1/analyses/{body['job_id']}", headers=headers)
    assert fetched.status_code == 200
    view = fetched.json()
    assert view["status"] == "SUCCEEDED"
    assert view["report_id"] == report_id
    assert view["report"]["scoring"]["overall_score"] == 42.0


def test_pipeline_completes_queued_jobs(make_client):
    ctx = make_client()
    cache, db = ctx["cache"], ctx["db"]

    token = cache.acquire_lock("HPG")
    with db.session() as session:
        holder = Job(account_id="a1", symbol="HPG", status="PENDING", quota_date="2026-12-01")
        waiter = Job(account_id="a2", symbol="HPG", status="PENDING", quota_date="2026-12-01")
        session.add_all([holder, waiter])
        session.commit()
        holder_id, waiter_id = holder.id, waiter.id

    run_analysis_job(
        session_factory=db.session,
        cache=cache,
        identity=ctx["identity_client"],
        job_id=holder_id,
        lock_token=token,
        fetch_bars=lambda symbol: make_bars(60, start_price=50.0),
    )

    with db.session() as session:
        holder = session.get(Job, holder_id)
        waiter = session.get(Job, waiter_id)
        assert holder.status == "SUCCEEDED"
        assert waiter.status == "SUCCEEDED"
        assert waiter.report_id == holder.report_id
    assert cache.is_locked("HPG") is False
    assert cache.get("HPG") == holder.report_id


def test_provider_failure_refunds(make_client):
    ctx = make_client(fetch_bars_fn=failing_fetch)
    client, headers = ctx["client"], ctx["headers"]

    created = client.post("/api/v1/analyses", json={"symbol": "FPT"}, headers=headers)
    assert created.status_code == 202
    body = created.json()
    assert body["status"] == "FAILED"
    assert body["error_code"] == "PROVIDER_ERROR"
    assert body["report_id"] is None

    assert len(ctx["identity"].consume_calls) == 1
    refunds = ctx["identity"].refund_calls
    assert len(refunds) == 1
    assert refunds[0]["kind"] == "analysis"
    assert refunds[0]["date"] == "2026-12-01"
    assert ctx["identity"].used == 0

    # No report persisted, lock released, nothing cached.
    with ctx["db"].session() as session:
        assert session.scalar(select(Report)) is None
    assert ctx["cache"].is_locked("FPT") is False
    assert ctx["cache"].get("FPT") is None

    fetched = client.get(f"/api/v1/analyses/{body['job_id']}", headers=headers)
    assert fetched.json()["status"] == "FAILED"


def test_quota_exceeded(make_client):
    ctx = make_client(quota_limit=0)
    response = ctx["client"].post(
        "/api/v1/analyses", json={"symbol": "FPT"}, headers=ctx["headers"]
    )
    assert response.status_code == 403
    assert response.json()["code"] == "QUOTA_EXCEEDED"
    assert ctx["fetch_calls"] == []
    with ctx["db"].session() as session:
        assert session.scalar(select(Job)) is None


def test_job_not_visible_to_other_account(make_client):
    ctx = make_client()
    client = ctx["client"]
    created = client.post("/api/v1/analyses", json={"symbol": "FPT"}, headers=ctx["headers"])
    job_id = created.json()["job_id"]
    report_id = created.json()["report_id"]

    assert client.get(f"/api/v1/analyses/{job_id}", headers=ctx["other_headers"]).status_code == 404
    assert client.get(f"/api/v1/reports/{report_id}", headers=ctx["other_headers"]).status_code == 404
    assert client.get("/api/v1/analyses/by-symbol/FPT", headers=ctx["other_headers"]).status_code == 404
    assert client.get("/api/v1/analyses/nope", headers=ctx["headers"]).status_code == 404


def test_list_analyses(make_client):
    ctx = make_client()
    client, headers = ctx["client"], ctx["headers"]
    client.post("/api/v1/analyses", json={"symbol": "FPT"}, headers=headers)
    client.post("/api/v1/analyses", json={"symbol": "HPG"}, headers=headers)

    listed = client.get("/api/v1/analyses", headers=headers)
    assert listed.status_code == 200
    jobs = listed.json()["jobs"]
    assert {job["symbol"] for job in jobs} == {"FPT", "HPG"}
    assert all(job["status"] == "SUCCEEDED" for job in jobs)

    other = client.get("/api/v1/analyses", headers=ctx["other_headers"])
    assert other.json()["jobs"] == []


def _age_job(db, job_id, seconds):
    from datetime import datetime, timedelta, timezone

    with db.session() as session:
        job = session.get(Job, job_id)
        job.updated_at = datetime.now(timezone.utc) - timedelta(seconds=seconds)
        session.commit()


def test_orphaned_queued_job_expires_refunds_and_frees_the_slot(make_client):
    ctx = make_client(active_limit=1)
    client, headers, cache = ctx["client"], ctx["headers"], ctx["cache"]

    # The job holding the FPT flight dies: its lock expires, nothing is cached.
    token = cache.acquire_lock("FPT")
    queued = client.post("/api/v1/analyses", json={"symbol": "FPT"}, headers=headers).json()
    assert queued["queued"] is True
    cache.release_lock("FPT", token)

    # Still within the lock lifetime: left alone, and it holds the only slot.
    blocked = client.post("/api/v1/analyses", json={"symbol": "HPG"}, headers=headers)
    assert blocked.status_code == 429
    refunds_before = len(ctx["identity"].refund_calls)

    _age_job(ctx["db"], queued["job_id"], 1800 + 120)

    view = client.get(f"/api/v1/analyses/{queued['job_id']}", headers=headers).json()
    assert view["status"] == "FAILED"
    assert view["error_code"] == "JOB_STALE"
    assert len(ctx["identity"].refund_calls) == refunds_before + 1

    retry = client.post("/api/v1/analyses", json={"symbol": "HPG"}, headers=headers)
    assert retry.status_code == 202


def test_running_job_left_by_a_restart_is_expired_on_list(make_client):
    ctx = make_client()
    client, headers = ctx["client"], ctx["headers"]
    created = client.post("/api/v1/analyses", json={"symbol": "FPT"}, headers=headers).json()
    with ctx["db"].session() as session:
        job = session.get(Job, created["job_id"])
        job.status = "RUNNING"
        session.commit()
    _age_job(ctx["db"], created["job_id"], 1800 + 120)

    jobs = client.get("/api/v1/analyses", headers=headers).json()["jobs"]
    assert jobs[0]["job_id"] == created["job_id"]
    assert jobs[0]["status"] == "FAILED"
    assert jobs[0]["error_code"] == "JOB_STALE"


def test_recent_pending_job_is_not_expired(make_client):
    ctx = make_client()
    client, headers, cache = ctx["client"], ctx["headers"], ctx["cache"]
    token = cache.acquire_lock("FPT")
    queued = client.post("/api/v1/analyses", json={"symbol": "FPT"}, headers=headers).json()
    _age_job(ctx["db"], queued["job_id"], 600)
    view = client.get(f"/api/v1/analyses/{queued['job_id']}", headers=headers).json()
    assert view["status"] == "PENDING"
    cache.release_lock("FPT", token)
