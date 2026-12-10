"""Analysis job pipeline: fresh bars -> absolute scoring -> stored report.

Raw bars live in memory for one run only and are discarded after scoring
(decision 0002: no price storage). Only the derived report JSON is stored.
On provider or data-quality failure the job is marked FAILED and the
consumed quota is refunded through the identity service.
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Callable

from sqlalchemy import select

from app.identity_client import IdentityClient, IdentityUnavailable
from app.market import MarketDataError
from app.models import Job, Report
from app.deep import build_deep_report
from app.scoring import score_symbol, validate_bars

logger = logging.getLogger(__name__)

QUOTA_KIND = "analysis"
INDEX_SYMBOL = "VNINDEX"

FetchBars = Callable[[str], list[dict]]


def _refund_quietly(identity: IdentityClient, job: Job) -> None:
    try:
        identity.refund(job.account_id, QUOTA_KIND, job.quota_date)
    except IdentityUnavailable:
        logger.warning("quota refund failed for job %s", job.id)


def _fail_job(session, identity: IdentityClient, job: Job, code: str, detail: str) -> None:
    job.status = "FAILED"
    job.error_code = code
    job.error_detail = detail
    session.commit()
    _refund_quietly(identity, job)


STALE_ERROR_CODE = "JOB_STALE"


def _aware(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)


def expire_stale_jobs(
    session,
    identity: IdentityClient,
    account_id: str,
    max_age_seconds: int,
    now: datetime | None = None,
) -> int:
    """Fail and refund the account's PENDING/RUNNING jobs that have not moved
    for longer than max_age_seconds.

    A job is left behind when the process running it stops (restart, deploy)
    or when the job it was queued behind dies without a result. Without this,
    such jobs never end, keep their quota and count against active_limit.
    """
    now = now or datetime.now(timezone.utc)
    cutoff = now - timedelta(seconds=max_age_seconds)
    candidates = session.scalars(
        select(Job).where(Job.account_id == account_id, Job.status.in_(("PENDING", "RUNNING")))
    ).all()
    stale = [job for job in candidates if (_aware(job.updated_at) or now) < cutoff]
    for job in stale:
        job.status = "FAILED"
        job.error_code = STALE_ERROR_CODE
        job.error_detail = f"no progress for more than {max_age_seconds} seconds"
    if stale:
        session.commit()
        for job in stale:
            _refund_quietly(identity, job)
    return len(stale)


def _queued_jobs(session, symbol: str) -> list[Job]:
    return list(
        session.scalars(
            select(Job).where(Job.symbol == symbol, Job.status == "PENDING")
        ).all()
    )


def _complete_queued(session, symbol: str, report_id: str) -> None:
    for queued in _queued_jobs(session, symbol):
        queued.status = "SUCCEEDED"
        queued.report_id = report_id
    session.commit()


def _fail_queued(session, identity: IdentityClient, symbol: str, code: str, detail: str) -> None:
    queued = _queued_jobs(session, symbol)
    for job in queued:
        job.status = "FAILED"
        job.error_code = code
        job.error_detail = detail
    session.commit()
    for job in queued:
        _refund_quietly(identity, job)


def run_analysis_job(
    *,
    session_factory,
    cache,
    identity: IdentityClient,
    job_id: str,
    lock_token: str | None,
    fetch_bars: FetchBars,
    cache_ttl_seconds: int = 1500,
) -> None:
    """Run one analysis job to completion. Owns its DB session.

    The caller acquired the single-flight lock for the job's symbol and
    passes the token here; the lock is always released on exit.
    """
    with session_factory() as session:
        job = session.get(Job, job_id)
        if job is None:
            logger.warning("analysis job %s vanished before run", job_id)
            return
        symbol = job.symbol
        try:
            job.status = "RUNNING"
            session.commit()

            try:
                bars = fetch_bars(symbol)
            except MarketDataError as exc:
                _fail_job(session, identity, job, exc.code, exc.detail)
                _fail_queued(session, identity, symbol, exc.code, exc.detail)
                return

            invalid = validate_bars(bars)
            if invalid is not None:
                _fail_job(session, identity, job, "DATA_QUALITY_FAIL", invalid)
                _fail_queued(session, identity, symbol, "DATA_QUALITY_FAIL", invalid)
                return

            # VNINDEX context only feeds relative-strength criteria; a
            # failure here degrades those criteria to UNAVAILABLE instead
            # of failing the whole analysis.
            try:
                index_bars = fetch_bars(INDEX_SYMBOL)
            except Exception as exc:  # provider/rate-limit errors included
                logger.info("index bars unavailable for %s: %s", symbol, exc)
                index_bars = None

            scored = score_symbol(symbol, bars, index_bars)
            deep = build_deep_report(symbol, bars, index_bars, scored)
            if deep["data_quality"]["hard_fail"]:
                codes = ",".join(d["code"] for d in deep["data_quality"]["deductions"])
                _fail_job(session, identity, job, "DATA_QUALITY_FAIL", codes)
                _fail_queued(session, identity, symbol, "DATA_QUALITY_FAIL", codes)
                return
            payload = {
                "symbol": symbol,
                "generated_at": datetime.now(timezone.utc).isoformat(),
                "bars_count": len(bars),
                "last_session": bars[-1]["date"],
                "index_available": index_bars is not None,
                "scoring": scored,
                "deep": deep,
                "final_score": deep["final_score"]["score"],
                "rank": deep["final_score"]["rank"],
                "action": deep["action"]["action"],
                "forecast_ret": deep["agreement"]["forecast_ret"],
                "net_forecast_ret": deep["agreement"]["net_forecast_ret"],
                "trade_plan": deep["trade_plan"],
                "radar": deep["radar"],
            }
            report = Report(job_id=job.id, symbol=symbol, payload=payload)
            session.add(report)
            session.flush()
            job.status = "SUCCEEDED"
            job.report_id = report.id
            session.commit()

            cache.set(symbol, report.id, ttl_seconds=cache_ttl_seconds)
            _complete_queued(session, symbol, report.id)
        except Exception as exc:  # unexpected: fail the job, refund, re-raise nothing
            logger.exception("analysis job %s crashed", job_id)
            session.rollback()
            job = session.get(Job, job_id)
            if job is not None and job.status not in ("SUCCEEDED", "FAILED"):
                _fail_job(session, identity, job, "ANALYSIS_ERROR", str(exc))
                _fail_queued(session, identity, symbol, "ANALYSIS_ERROR", str(exc))
        finally:
            cache.release_lock(symbol, lock_token)
