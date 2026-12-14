"""HTTP route for the VN30 / VN100 futures summary.

GET /api/v1/futures/{underlying}?start=YYYY-MM-DD&capital=VND

The request needs a valid access token from an account on the Pro plan
(checked with identity before any quota is used), then consumes one
``analysis`` quota unit through identity, like an analysis request; the unit
is refunded whenever the summary cannot be produced. Data is fetched for the request and kept in
memory only.

GET /api/v1/futures/{underlying}/expiries?as_of=ISO returns the expiry calendar of the
four listed series. Pro only, no quota (ADR 0026); it uses no price data.
"""

from __future__ import annotations

from collections.abc import Callable
import logging
from datetime import date, timedelta

from fastapi import APIRouter, Depends, Header, Query
from fastapi.responses import JSONResponse

from app.identity_client import IdentityClient, IdentityUnavailable, QuotaExceeded

from .access import ALLOWED_PLAN_CODES, NotAuthorized
from .contracts import CONTRACTS
from .data import FuturesDataError
from .run import ORB_UNDERLYINGS, vn_today

logger = logging.getLogger(__name__)

QUOTA_KIND = "analysis"
DEFAULT_HISTORY_DAYS = 3 * 365
MAX_HISTORY_DAYS = 10 * 365


def build_router(
    require_account_id: Callable[..., str],
    identity: IdentityClient,
    summarize: Callable[..., dict],
    plan_of: Callable[[str], str | None],
    intraday: Callable[[str], dict | None] | None = None,
    expiries: Callable[[str, str | None], dict] | None = None,
) -> APIRouter:
    router = APIRouter()

    def plan_error(authorization: str) -> JSONResponse | None:
        try:
            plan = plan_of(authorization)
        except NotAuthorized:
            return JSONResponse(status_code=401, content={"code": "TOKEN_INVALID"})
        except IdentityUnavailable:
            return JSONResponse(status_code=503, content={"code": "IDENTITY_UNAVAILABLE"})
        if plan not in ALLOWED_PLAN_CODES:
            return JSONResponse(status_code=403, content={"code": "PLAN_REQUIRED", "required_plan": "pro"})
        return None

    @router.get("/api/v1/futures/{underlying}/intraday")
    def futures_intraday(
        underlying: str,
        account_id: str = Depends(require_account_id),
        authorization: str = Header(default=""),
    ):
        """Refresh of the intraday strategy library. Pro only, no quota (ADR 0019)."""
        code = underlying.upper()
        if code not in CONTRACTS:
            return JSONResponse(status_code=404, content={"code": "UNKNOWN_UNDERLYING"})
        if code not in ORB_UNDERLYINGS or intraday is None:
            return JSONResponse(status_code=404, content={"code": "NO_INTRADAY_STRATEGIES"})
        denied = plan_error(authorization)
        if denied is not None:
            return denied
        try:
            return intraday(code)
        except Exception:
            logger.exception("futures intraday failed for %s", code)
            return JSONResponse(status_code=503, content={"code": "FUTURES_UNAVAILABLE"})

    @router.get("/api/v1/futures/{underlying}/expiries")
    def futures_expiries(
        underlying: str,
        as_of: str | None = Query(default=None, description="ISO date or date-time, Vietnam time when naive"),
        account_id: str = Depends(require_account_id),
        authorization: str = Header(default=""),
    ):
        """Expiry calendar of F1M, F2M, F1Q, F2Q. Pro only, no quota (ADR 0026)."""
        code = underlying.upper()
        if code not in CONTRACTS or expiries is None:
            return JSONResponse(status_code=404, content={"code": "UNKNOWN_UNDERLYING"})
        denied = plan_error(authorization)
        if denied is not None:
            return denied
        try:
            return expiries(code, as_of)
        except ValueError:
            return JSONResponse(status_code=422, content={"code": "INVALID_AS_OF"})

    @router.get("/api/v1/futures/{underlying}")
    def futures_summary(
        underlying: str,
        start: date | None = Query(default=None, description="first session, default three years back"),
        capital: float = Query(default=1_000_000_000.0, gt=0, le=1e13, description="capital in VND for sizing"),
        account_id: str = Depends(require_account_id),
        authorization: str = Header(default=""),
    ):
        code = underlying.upper()
        if code not in CONTRACTS:
            return JSONResponse(status_code=404, content={"code": "UNKNOWN_UNDERLYING"})
        end = vn_today()
        start = start or end - timedelta(days=DEFAULT_HISTORY_DAYS)
        if start >= end or (end - start).days > MAX_HISTORY_DAYS:
            return JSONResponse(status_code=422, content={"code": "INVALID_RANGE"})
        denied = plan_error(authorization)
        if denied is not None:
            return denied
        try:
            consumed = identity.consume(account_id, QUOTA_KIND)
        except QuotaExceeded as exc:
            payload = dict(exc.payload or {})
            payload.setdefault("code", "QUOTA_EXCEEDED")
            return JSONResponse(status_code=403, content=payload)
        except IdentityUnavailable:
            return JSONResponse(status_code=503, content={"code": "IDENTITY_UNAVAILABLE"})
        try:
            return summarize(code, start, end, capital_vnd=capital)
        except Exception as exc:  # any failure after the quota was taken gives it back
            try:
                identity.refund(account_id, QUOTA_KIND, consumed.get("date"))
            except IdentityUnavailable:
                pass
            if isinstance(exc, FuturesDataError):
                return JSONResponse(status_code=503, content={"code": exc.code})
            logger.exception("futures summary failed for %s", code)
            return JSONResponse(status_code=503, content={"code": "FUTURES_UNAVAILABLE"})

    return router
