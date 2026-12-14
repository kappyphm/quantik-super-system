"""Quantik Analysis service: on-demand deep analysis for any symbol.

Flow per docs/analysis/analysis-spec.md and decisions 0002/0003/0004/0006:
every request consumes analysis quota (cache hits and queued requests
included), results are cached in Redis for 20-30 minutes, concurrent
requests for one symbol share a single flight, raw price bars are fetched
fresh per run and never persisted, and scoring is absolute per symbol.
"""
from __future__ import annotations

import re
from contextlib import asynccontextmanager
from datetime import datetime, timezone

import jwt as pyjwt
from fastapi import (
    BackgroundTasks,
    Depends,
    FastAPI,
    Header,
    HTTPException,
    Query,
    Request,
)
from fastapi.responses import JSONResponse
from pydantic import BaseModel, field_validator
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.cache import AnalysisCache
from app.config import Settings
from app.db import Database
from app.identity_client import IdentityClient, IdentityUnavailable, QuotaExceeded
from app.market import MarketDataError, configure_rate_limiter, fetch_bars, fetch_listing
from app.observability import install as install_observability
from app.models import Job, Report
from app.pipeline import QUOTA_KIND, expire_stale_jobs, run_analysis_job
from app.security import verify_access_token
from app.futures.api import build_router as build_futures_router
from app.futures.access import PlanReader
from app.futures.contracts import ExpiryCalendar, load_holiday_book, parse_holidays
from app.futures.expiries import expiry_schedule, parse_as_of
from app.futures.run import CachedIntraday, CachedSummary, summarize as futures_summary

SYMBOL_RE = re.compile(r"^[A-Z0-9]{2,16}$")


def _normalize_symbol(value: str) -> str:
    symbol = (value or "").strip().upper()
    if not SYMBOL_RE.match(symbol):
        raise ValueError("symbol must match ^[A-Z0-9]{2,16}$")
    return symbol


class AnalysisRequest(BaseModel):
    symbol: str
    # Accepted for contract compatibility; analysis always uses fresh data.
    target_session: str | None = None
    sizing: dict | None = None

    @field_validator("symbol")
    @classmethod
    def _validate_symbol(cls, value: str) -> str:
        return _normalize_symbol(value)


def job_view(job: Job, report: Report | None = None) -> dict:
    view = {
        "job_id": job.id,
        "symbol": job.symbol,
        "status": job.status,
        "report_id": job.report_id,
        "error_code": job.error_code,
        "error_detail": job.error_detail,
        "created_at": job.created_at.isoformat() if job.created_at else None,
        "updated_at": job.updated_at.isoformat() if job.updated_at else None,
    }
    if report is not None:
        view["report"] = report.payload
    return view


def report_view(report: Report, job_id: str | None = None) -> dict:
    """job_id: the caller's job that resolved to this report (a cached
    report is shared, so it may differ from the job that computed it)."""
    return {
        "report_id": report.id,
        "job_id": job_id or report.job_id,
        "symbol": report.symbol,
        "created_at": report.created_at.isoformat() if report.created_at else None,
        "report": report.payload,
    }


def create_app(
    settings: Settings | None = None,
    db: Database | None = None,
    cache: AnalysisCache | None = None,
    identity: IdentityClient | None = None,
    fetch_bars_fn=None,
    fetch_listing_fn=None,
    futures_summary_fn=None,
    futures_plan_fn=None,
    futures_intraday_fn=None,
) -> FastAPI:
    settings = settings or Settings()
    settings.enforce_runtime_config()
    db = db or Database(settings)
    cache = cache or AnalysisCache(
        settings.redis_url, lock_ttl_seconds=settings.lock_ttl_seconds
    )
    identity = identity or IdentityClient(settings)
    configure_rate_limiter(settings.provider_min_interval_seconds)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        db.init()
        yield

    app = FastAPI(title="Quantik Analysis", lifespan=lifespan)
    install_observability(app, settings, "analysis")
    app.state.settings = settings
    app.state.db = db
    app.state.cache = cache
    app.state.identity = identity
    app.state.fetch_bars = fetch_bars_fn or fetch_bars
    app.state.fetch_listing = fetch_listing_fn or fetch_listing

    def ensure_initialized() -> None:
        # TestClient without lifespan context still needs tables; init is idempotent.
        db.init()

    def get_session(request: Request):
        with request.app.state.db.session() as session:
            yield session

    def require_account_id(
        request: Request, authorization: str = Header(default="")
    ) -> str:
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(status_code=401, detail={"code": "AUTH_REQUIRED"})
        token = authorization.removeprefix("Bearer ").strip()
        try:
            claims = verify_access_token(request.app.state.settings, token)
        except pyjwt.PyJWTError:
            raise HTTPException(status_code=401, detail={"code": "TOKEN_INVALID"})
        account_id = claims.get("sub")
        if not account_id:
            raise HTTPException(status_code=401, detail={"code": "TOKEN_INVALID"})
        return str(account_id)

    def get_owned_job(session: Session, job_id: str, account_id: str) -> Job:
        job = session.get(Job, job_id)
        if job is None or job.account_id != account_id:
            raise HTTPException(status_code=404, detail={"code": "JOB_NOT_FOUND"})
        return job

    # A job may hold the symbol lock for lock_ttl_seconds; past that (plus a
    # grace minute) a PENDING/RUNNING job can no longer finish.
    stale_after_seconds = settings.lock_ttl_seconds + 60

    def expire_stale(session: Session, account_id: str) -> None:
        expire_stale_jobs(session, identity, account_id, stale_after_seconds)

    def resolve_queued(session: Session, job: Job) -> None:
        """Attach a queued job to the shared result once it is cached."""
        if job.status != "PENDING":
            return
        cached_report_id = cache.get(job.symbol)
        if cached_report_id and session.get(Report, cached_report_id) is not None:
            job.status = "SUCCEEDED"
            job.report_id = cached_report_id
            session.commit()

    @app.get("/health")
    def health():
        return {"status": "ok", "service": "analysis"}

    @app.get("/health/live")
    def health_live():
        return {"status": "ok", "service": "analysis"}

    @app.get("/health/ready")
    def health_ready(request: Request):
        from sqlalchemy import text

        checks = {}
        try:
            with request.app.state.db.session() as session:
                session.execute(text("SELECT 1"))
            checks["database"] = "ok"
        except Exception:
            checks["database"] = "fail"
        try:
            cache_obj = request.app.state.cache
            ping = getattr(cache_obj, "ping", None)
            checks["redis"] = "ok" if (ping is None or ping()) else "fail"
        except Exception:
            checks["redis"] = "fail"
        if "fail" in checks.values():
            return JSONResponse(
                status_code=503,
                content={"status": "not_ready", "service": "analysis", "checks": checks},
            )
        return {"status": "ready", "service": "analysis", "checks": checks}


    def _market_error(exc: MarketDataError) -> HTTPException:
        status = 503 if exc.code in {"VNSTOCK_NOT_INSTALLED", "PROVIDER_COOLDOWN"} else 502
        if exc.code == "NO_DATA":
            status = 404
        return HTTPException(status_code=status, detail={"code": exc.code, "detail": exc.detail})

    @app.get("/api/v1/market/latest")
    def market_latest(
        symbols: str = Query(default=""),
        account_id: str = Depends(require_account_id),
    ):
        """Latest close per symbol, fetched fresh and never persisted (FR-POR-01)."""
        codes = []
        for raw in symbols.split(","):
            raw = raw.strip()
            if not raw:
                continue
            try:
                codes.append(_normalize_symbol(raw))
            except ValueError:
                raise HTTPException(status_code=422, detail={"code": "SYMBOL_INVALID", "symbol": raw})
        codes = list(dict.fromkeys(codes))[:50]
        if not codes:
            raise HTTPException(status_code=422, detail={"code": "SYMBOLS_REQUIRED"})
        quotes = []
        errors = []
        for code in codes:
            try:
                bars = app.state.fetch_bars(code)
            except MarketDataError as exc:
                errors.append({"symbol": code, "code": exc.code})
                continue
            last = bars[-1]
            prev = bars[-2] if len(bars) > 1 else last
            change = (last["close"] / prev["close"] - 1.0) if prev["close"] else 0.0
            quotes.append({
                "symbol": code,
                "date": last["date"],
                "close": last["close"],
                "prev_close": prev["close"],
                "change_pct": round(change * 100, 4),
                "volume": last["volume"],
            })
        return {"quotes": quotes, "errors": errors}

    @app.get("/api/v1/market/candles")
    def market_candles(
        symbol: str = Query(default=""),
        limit: int = Query(default=252, ge=1, le=252),
        account_id: str = Depends(require_account_id),
    ):
        """Daily candles for one symbol, fetched fresh and never persisted."""
        try:
            code = _normalize_symbol(symbol)
        except ValueError:
            raise HTTPException(status_code=422, detail={"code": "SYMBOL_INVALID", "symbol": symbol})
        try:
            bars = app.state.fetch_bars(code)
        except MarketDataError as exc:
            raise _market_error(exc)
        return {"symbol": code, "candles": bars[-limit:]}

    @app.post("/api/v1/analyses", status_code=202)
    def create_analysis(
        body: AnalysisRequest,
        background_tasks: BackgroundTasks,
        account_id: str = Depends(require_account_id),
        session: Session = Depends(get_session),
    ):
        ensure_initialized()
        symbol = body.symbol
        expire_stale(session, account_id)

        # Decision 0003: every request consumes quota, cache hits and
        # queued requests included.
        try:
            consumed = identity.consume(account_id, QUOTA_KIND)
        except QuotaExceeded as exc:
            payload = dict(exc.payload or {})
            payload.setdefault("code", "QUOTA_EXCEEDED")
            return JSONResponse(status_code=403, content=payload)
        except IdentityUnavailable:
            return JSONResponse(
                status_code=503, content={"code": "IDENTITY_UNAVAILABLE"}
            )
        quota_date = consumed.get("date")

        cached_report_id = cache.get(symbol)
        if cached_report_id and session.get(Report, cached_report_id) is not None:
            job = Job(
                account_id=account_id,
                symbol=symbol,
                status="SUCCEEDED",
                report_id=cached_report_id,
                quota_date=quota_date,
            )
            session.add(job)
            session.commit()
            session.refresh(job)
            return {**job_view(job), "cached": True, "queued": False}

        # FR-ID-02: plan concurrent limit (active_limit). Cache hits above
        # complete instantly and do not occupy a slot; a new or queued job
        # does. Reject before creating the job and refund the quota that
        # decision 0003 already consumed for this request.
        active_limit = consumed.get("active_limit")
        if isinstance(active_limit, int) and not isinstance(active_limit, bool):
            active_jobs = session.scalar(
                select(func.count())
                .select_from(Job)
                .where(
                    Job.account_id == account_id,
                    Job.status.in_(("PENDING", "RUNNING")),
                )
            ) or 0
            if active_jobs >= active_limit:
                try:
                    identity.refund(account_id, QUOTA_KIND, quota_date)
                except IdentityUnavailable:
                    pass
                return JSONResponse(
                    status_code=429,
                    content={
                        "code": "CONCURRENT_LIMIT_EXCEEDED",
                        "active_limit": active_limit,
                        "active": active_jobs,
                    },
                )

        lock_token = cache.acquire_lock(symbol)
        if lock_token is None:
            # Single-flight: another job is already computing this symbol;
            # this request waits for the shared result.
            job = Job(
                account_id=account_id,
                symbol=symbol,
                status="PENDING",
                quota_date=quota_date,
            )
            session.add(job)
            session.commit()
            session.refresh(job)
            return {**job_view(job), "cached": False, "queued": True}

        job = Job(
            account_id=account_id,
            symbol=symbol,
            status="PENDING",
            quota_date=quota_date,
        )
        session.add(job)
        session.commit()
        session.refresh(job)

        run_kwargs = dict(
            session_factory=db.session,
            cache=cache,
            identity=identity,
            job_id=job.id,
            lock_token=lock_token,
            fetch_bars=app.state.fetch_bars,
            cache_ttl_seconds=settings.cache_ttl_seconds,
        )
        if settings.sync_jobs:
            run_analysis_job(**run_kwargs)
            session.refresh(job)
        else:
            background_tasks.add_task(run_analysis_job, **run_kwargs)
        return {**job_view(job), "cached": False, "queued": False}

    @app.get("/api/v1/analyses/options")
    def analysis_options(account_id: str = Depends(require_account_id)):
        return {"symbols": app.state.fetch_listing()}

    @app.get("/api/v1/analyses/previous-session")
    def previous_session(
        symbol: str = Query(...),
        before: str | None = Query(default=None),
        account_id: str = Depends(require_account_id),
    ):
        try:
            normalized = _normalize_symbol(symbol)
        except ValueError:
            raise HTTPException(status_code=422, detail={"code": "SYMBOL_INVALID"})
        try:
            bars = app.state.fetch_bars(normalized)
        except MarketDataError as exc:
            return JSONResponse(
                status_code=502, content={"code": exc.code, "detail": exc.detail}
            )
        dates = sorted(bar["date"] for bar in bars)
        if before:
            earlier = [d for d in dates if d < before]
            session_date = earlier[-1] if earlier else None
        else:
            session_date = dates[-1] if dates else None
        return {"symbol": normalized, "previous_session": session_date}

    @app.get("/api/v1/analyses/by-symbol/{symbol}")
    def latest_report_by_symbol(
        symbol: str,
        account_id: str = Depends(require_account_id),
        session: Session = Depends(get_session),
    ):
        ensure_initialized()
        try:
            normalized = _normalize_symbol(symbol)
        except ValueError:
            raise HTTPException(status_code=422, detail={"code": "SYMBOL_INVALID"})
        # Ownership follows the caller's jobs, not the job that computed the
        # report: a cache hit or a queued job shares an existing report.
        row = session.execute(
            select(Report, Job.id)
            .join(Job, Job.report_id == Report.id)
            .where(
                Job.account_id == account_id,
                Job.symbol == normalized,
                Job.status == "SUCCEEDED",
            )
            .order_by(Report.created_at.desc(), Job.created_at.desc())
            .limit(1)
        ).first()
        if row is None:
            raise HTTPException(status_code=404, detail={"code": "REPORT_NOT_FOUND"})
        report, job_id = row
        return report_view(report, job_id)

    @app.get("/api/v1/analyses")
    def list_analyses(
        account_id: str = Depends(require_account_id),
        session: Session = Depends(get_session),
        limit: int = Query(default=20, ge=1, le=100),
        cursor: str | None = Query(default=None),
    ):
        ensure_initialized()
        expire_stale(session, account_id)
        stmt = (
            select(Job)
            .where(Job.account_id == account_id)
            .order_by(Job.created_at.desc(), Job.id.desc())
        )
        if cursor:
            cursor_job = session.get(Job, cursor)
            if cursor_job is not None and cursor_job.account_id == account_id:
                stmt = stmt.where(
                    (Job.created_at < cursor_job.created_at)
                    | (
                        (Job.created_at == cursor_job.created_at)
                        & (Job.id < cursor_job.id)
                    )
                )
        jobs = list(session.scalars(stmt.limit(limit)).all())
        for job in jobs:
            resolve_queued(session, job)
        next_cursor = jobs[-1].id if len(jobs) == limit else None
        return {"jobs": [job_view(job) for job in jobs], "next_cursor": next_cursor}

    @app.get("/api/v1/analyses/{job_id}")
    def get_analysis(
        job_id: str,
        account_id: str = Depends(require_account_id),
        session: Session = Depends(get_session),
    ):
        ensure_initialized()
        job = get_owned_job(session, job_id, account_id)
        resolve_queued(session, job)
        if job.status in ("PENDING", "RUNNING"):
            expire_stale(session, account_id)
            session.refresh(job)
        report = None
        if job.status == "SUCCEEDED" and job.report_id:
            report = session.get(Report, job.report_id)
        return job_view(job, report)

    @app.get("/api/v1/reports/{report_id}")
    def get_report(
        report_id: str,
        account_id: str = Depends(require_account_id),
        session: Session = Depends(get_session),
    ):
        ensure_initialized()
        report = session.get(Report, report_id)
        if report is None:
            raise HTTPException(status_code=404, detail={"code": "REPORT_NOT_FOUND"})
        owned_job_id = session.scalar(
            select(Job.id)
            .where(Job.report_id == report.id, Job.account_id == account_id)
            .order_by(Job.created_at.desc())
            .limit(1)
        )
        if owned_job_id is None:
            raise HTTPException(status_code=404, detail={"code": "REPORT_NOT_FOUND"})
        return report_view(report, owned_job_id)

    holiday_book = load_holiday_book(extra=parse_holidays(settings.market_holidays))
    expiry_calendar = ExpiryCalendar(holiday_book.days)

    def futures_expiries(underlying: str, as_of: str | None) -> dict:
        moment = parse_as_of(as_of, datetime.now(timezone.utc))
        return expiry_schedule(underlying, moment, expiry_calendar, holiday_book.confirmed_years)

    app.include_router(build_futures_router(
        require_account_id, identity,
        futures_summary_fn or CachedSummary(futures_summary, holidays=holiday_book.days,
                                            ttl_seconds=settings.futures_cache_ttl_seconds),
        futures_plan_fn or PlanReader(settings),
        futures_intraday_fn or CachedIntraday(holidays=holiday_book.days,
                                              ttl_seconds=settings.futures_intraday_cache_ttl_seconds),
        futures_expiries))

    return app


app = create_app()
