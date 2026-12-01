"""FR-ID-02: plan concurrent limit (active_limit) enforcement in analysis."""
from sqlalchemy import select

from app.models import Job


def _active_jobs(ctx):
    with ctx["db"].session() as session:
        return list(
            session.scalars(
                select(Job).where(Job.status.in_(("PENDING", "RUNNING")))
            ).all()
        )


def test_concurrent_limit_blocks_and_refunds(make_client):
    ctx = make_client(active_limit=1)
    client, headers, cache = ctx["client"], ctx["headers"], ctx["cache"]

    # Hold the flight for FPT so the first request queues as PENDING.
    assert cache.acquire_lock("FPT") is not None
    queued = client.post("/api/v1/analyses", json={"symbol": "FPT"}, headers=headers)
    assert queued.status_code == 202, queued.text
    assert queued.json()["queued"] is True
    assert len(_active_jobs(ctx)) == 1

    # Second symbol would exceed active_limit=1: rejected, quota refunded,
    # and no job row is created for it.
    blocked = client.post("/api/v1/analyses", json={"symbol": "HPG"}, headers=headers)
    assert blocked.status_code == 429, blocked.text
    body = blocked.json()
    assert body["code"] == "CONCURRENT_LIMIT_EXCEEDED"
    assert body["active_limit"] == 1
    assert body["active"] == 1
    assert len(ctx["identity"].refund_calls) == 1
    assert ctx["identity"].used == 1  # only the queued job keeps its quota
    with ctx["db"].session() as session:
        assert session.scalars(select(Job).where(Job.symbol == "HPG")).all() == []


def test_concurrent_limit_allows_within_limit(make_client):
    ctx = make_client(active_limit=2)
    client, headers, cache = ctx["client"], ctx["headers"], ctx["cache"]

    assert cache.acquire_lock("FPT") is not None
    queued = client.post("/api/v1/analyses", json={"symbol": "FPT"}, headers=headers)
    assert queued.status_code == 202

    # One active job, limit 2: the next symbol runs normally.
    second = client.post("/api/v1/analyses", json={"symbol": "HPG"}, headers=headers)
    assert second.status_code == 202, second.text
    assert second.json()["status"] == "SUCCEEDED"
    assert ctx["identity"].refund_calls == []


def test_cache_hit_bypasses_concurrent_limit(make_client):
    ctx = make_client(active_limit=1)
    client, headers, cache = ctx["client"], ctx["headers"], ctx["cache"]

    first = client.post("/api/v1/analyses", json={"symbol": "FPT"}, headers=headers)
    assert first.status_code == 202
    assert first.json()["status"] == "SUCCEEDED"

    # Occupy the single active slot with a queued HPG job.
    assert cache.acquire_lock("HPG") is not None
    queued = client.post("/api/v1/analyses", json={"symbol": "HPG"}, headers=headers)
    assert queued.status_code == 202
    assert queued.json()["queued"] is True

    # A cache hit completes instantly and must not be blocked by the limit.
    hit = client.post("/api/v1/analyses", json={"symbol": "FPT"}, headers=headers)
    assert hit.status_code == 202, hit.text
    assert hit.json()["cached"] is True
    assert hit.json()["status"] == "SUCCEEDED"


def test_no_active_limit_from_identity_skips_enforcement(make_client):
    # Older identity responses without active_limit keep prior behaviour.
    ctx = make_client()
    client, headers, cache = ctx["client"], ctx["headers"], ctx["cache"]

    assert cache.acquire_lock("FPT") is not None
    assert client.post(
        "/api/v1/analyses", json={"symbol": "FPT"}, headers=headers
    ).status_code == 202
    second = client.post("/api/v1/analyses", json={"symbol": "HPG"}, headers=headers)
    assert second.status_code == 202
    assert second.json()["status"] == "SUCCEEDED"
