"""HTTP routes for covered warrant pricing.

GET /api/v1/warrants/{symbol}?rate=&vol=
GET /api/v1/warrants?underlying=

Both need a valid access token from an account on the Pro plan, read from
identity before anything else (``app.futures.access``). The pricing route then
consumes one ``analysis`` quota unit through identity and refunds it when the
market data cannot be loaded. The list route returns terms only and uses no
quota. Data is fetched for the request and kept in memory only.
"""

from __future__ import annotations

import re
from collections.abc import Callable

from fastapi import APIRouter, Depends, Header, Query
from fastapi.responses import JSONResponse

from app.futures.access import ALLOWED_PLAN_CODES, NotAuthorized
from app.identity_client import IdentityClient, IdentityUnavailable, QuotaExceeded

from .data import WarrantDataError

QUOTA_KIND = "analysis"
WARRANT_RE = re.compile(r"^C[A-Z0-9]{7}$")
UNDERLYING_RE = re.compile(r"^[A-Z0-9]{3}$")
NOT_FOUND_CODES = frozenset({"UNKNOWN_WARRANT"})


def build_router(
    require_account_id: Callable[..., str],
    identity: IdentityClient,
    summarize: Callable[..., dict],
    list_warrants: Callable[..., dict],
    plan_of: Callable[[str], str | None],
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

    @router.get("/api/v1/warrants")
    def warrant_list(
        underlying: str | None = Query(default=None, description="underlying share, e.g. FPT"),
        account_id: str = Depends(require_account_id),
        authorization: str = Header(default=""),
    ):
        code = underlying.strip().upper() if underlying else None
        if code is not None and not UNDERLYING_RE.match(code):
            return JSONResponse(status_code=422, content={"code": "INVALID_UNDERLYING"})
        denied = plan_error(authorization)
        if denied is not None:
            return denied
        try:
            return list_warrants(code)
        except WarrantDataError as exc:
            return JSONResponse(status_code=503, content={"code": exc.code})

    @router.get("/api/v1/warrants/{symbol}")
    def warrant_summary(
        symbol: str,
        rate: float = Query(default=0.04, ge=-0.05, le=0.5, description="continuously compounded risk-free rate"),
        vol: float | None = Query(default=None, ge=0.01, le=5.0, description="volatility for the reference price"),
        account_id: str = Depends(require_account_id),
        authorization: str = Header(default=""),
    ):
        code = symbol.strip().upper()
        if not WARRANT_RE.match(code):
            return JSONResponse(status_code=404, content={"code": "UNKNOWN_WARRANT"})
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
            return summarize(code, rate=rate, vol=vol)
        except WarrantDataError as exc:
            try:
                identity.refund(account_id, QUOTA_KIND, consumed.get("date"))
            except IdentityUnavailable:
                pass
            status = 404 if exc.code in NOT_FOUND_CODES else 503
            return JSONResponse(status_code=status, content={"code": exc.code})

    return router
