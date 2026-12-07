"""Quantik Screening API.

Endpoints:
  GET  /health
  GET  /api/v1/screenings/latest?slot=AM|PM|ALL
  GET  /api/v1/screenings/{run_id}/board          (entitlement-checked)
  GET  /api/v1/screenings/{run_id}/results?group=overall|distribution|strong|accumulation|all
  POST /internal/screening/run                     (X-Internal-Token, sync smoke trigger)
"""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from datetime import datetime
from zoneinfo import ZoneInfo

import jwt
from fastapi import Depends, FastAPI, Header, HTTPException, Query
from pydantic import BaseModel

from app.config import Settings
from app.observability import install as install_observability
from app.db import init_db, session_scope
from app.identity_client import consume_screening, screening_unlocked
from app.models import ScreeningResult, ScreeningRun
from app.pipeline import get_published_run, get_run_results, run_screening
from app.provider import RetryableProviderError
from app.security import account_from_authorization

logger = logging.getLogger(__name__)
settings = Settings()
settings.enforce_runtime_config()


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        init_db(settings)
    except Exception:
        logger.exception("init_db failed at startup; /health still served")
    if settings.screening_scheduler_enabled:
        from app.scheduler import start_scheduler, stop_scheduler

        start_scheduler()
        logger.info("screening scheduler enabled (AM 11:30, PM 15:00 Asia/Ho_Chi_Minh)")
        try:
            yield
        finally:
            stop_scheduler()
    else:
        yield


app = FastAPI(title="Quantik Screening", lifespan=lifespan)
install_observability(app, settings, "screening")


def current_account(authorization: str = Header(default="")) -> str:
    """Account from the verified bearer token; anonymous without one."""
    try:
        return account_from_authorization(settings, authorization)
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail={"code": "TOKEN_INVALID"})


def _run_header(run: ScreeningRun) -> dict:
    meta = run.meta or {}
    return {
        "run_id": run.id,
        "target_session": run.target_session,
        "slot": run.slot,
        "status": run.status,
        "data_session": run.data_session,
        "stale_sessions": meta.get("stale_sessions", 0),
        "stale_reasons": meta.get("stale_reasons", []),
        "expected_session": meta.get("expected_session", run.target_session),
        "latest_attempt": run.published_at.isoformat() if run.published_at else None,
        "symbol_count": run.symbol_count,
        "eligible_count": run.eligible_count,
    }


def _board_row(result: ScreeningResult) -> dict:
    payload = result.payload or {}
    return {
        "symbol": result.symbol,
        "groups": payload.get("groups", {}),
        "assessment": result.assessment,
        "price_summary": payload.get("price_summary", {}),
        "overall_score": result.overall_score,
        "rejection_reasons": payload.get("rejection_reasons", []),
        "volume_context": payload.get("volume_context", {}),
        "units": {"price": "VND", "volume": "shares"},
        "rank_overall": result.rank_overall,
        "rank_distribution": result.rank_distribution,
        "hard_pass": result.hard_pass,
        "ranking_eligible": result.ranking_eligible,
    }


@app.get("/health")
def health():
    return {"status": "ok", "service": "screening"}


@app.get("/health/live")
def health_live():
    return {"status": "ok", "service": "screening"}


@app.get("/health/ready")
def health_ready():
    from fastapi.responses import JSONResponse
    from sqlalchemy import text

    from app.db import get_engine

    try:
        with get_engine(settings).connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception:
        return JSONResponse(status_code=503, content={"status": "not_ready", "service": "screening", "checks": {"database": "fail"}})
    return {"status": "ready", "service": "screening", "checks": {"database": "ok"}}


@app.get("/api/v1/screenings/latest")
def latest(slot: str = "ALL", account_id: str = Depends(current_account)):
    with session_scope(settings) as session:
        run = get_published_run(session, slot)
        if run is None:
            return {"slot": slot.upper(), "run": None, "unlocked": False}
        header = _run_header(run)
    # Non-consuming: FE loads the board directly when already unlocked.
    unlocked = screening_unlocked(account_id, settings, reference=header["run_id"])
    header["unlocked"] = unlocked
    return {"slot": slot.upper(), "run": header, "unlocked": unlocked}


@app.get("/api/v1/screenings/{run_id}/board")
def board(run_id: str, account_id: str = Depends(current_account)):
    with session_scope(settings) as session:
        run = session.get(ScreeningRun, run_id)
        # No published report -> 404 before any quota charge.
        if run is None or run.status != "PUBLISHED":
            raise HTTPException(status_code=404, detail="RUN_NOT_FOUND")
        if not consume_screening(account_id, settings, reference=run_id):
            raise HTTPException(status_code=402, detail="SCREENING_QUOTA_EXCEEDED")
        rows = get_run_results(session, run_id, group="overall")
        return {"header": _run_header(run), "rows": [_board_row(r) for r in rows]}


@app.get("/api/v1/screenings/{run_id}/results")
def results(run_id: str, group: str = Query(default="all"), account_id: str = Depends(current_account)):
    with session_scope(settings) as session:
        run = session.get(ScreeningRun, run_id)
        # No published report -> 404 before any quota charge.
        if run is None or run.status != "PUBLISHED":
            raise HTTPException(status_code=404, detail="RUN_NOT_FOUND")
        if not consume_screening(account_id, settings, reference=run_id):
            raise HTTPException(status_code=402, detail="SCREENING_QUOTA_EXCEEDED")
        rows = get_run_results(session, run_id, group=group)
        return {
            "header": _run_header(run),
            "group": group,
            "rows": [_board_row(r) for r in rows],
        }


class RunRequest(BaseModel):
    slot: str = "ALL"
    symbols: list[str] | None = None
    expected_session: str | None = None  # explicit target session (backfill); default: from clock


@app.post("/internal/screening/run")
def internal_run(body: RunRequest, x_internal_token: str = Header(default="")):
    if not settings.internal_token or x_internal_token != settings.internal_token:
        raise HTTPException(status_code=401, detail="INVALID_INTERNAL_TOKEN")
    try:
        summary = run_screening(slot=body.slot, symbols=body.symbols, settings=settings, now=datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")), expected_session=body.expected_session)
    except RetryableProviderError as exc:
        raise HTTPException(
            status_code=503,
            detail={"code": exc.code, "retryable": True, "retry_after_seconds": exc.retry_after_seconds},
        ) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return summary
