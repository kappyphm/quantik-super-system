import hashlib
import hmac
import logging
import re
import json
import secrets
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode, urlparse
from zoneinfo import ZoneInfo

import httpx
import jwt as pyjwt
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import case, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import Settings
from app.observability import install as install_observability
from app.db import Database
from app.models import Account, Order, Plan, PortfolioPosition, QuotaBucket, RefreshSession, Subscription, UsageLedger
from app.security import issue_access_token, verify_access_token

settings = Settings()
settings.enforce_runtime_config()
db = Database(settings)

logger = logging.getLogger(__name__)

VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")
QUOTA_KINDS = ("screening", "analysis")


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init()
    yield


app = FastAPI(title="Quantik Identity", lifespan=lifespan)
install_observability(app, settings, "identity")


def get_session():
    with db.session() as session:
        yield session


def vn_today() -> str:
    return datetime.now(VN_TZ).date().isoformat()


def ensure_initialized() -> None:
    # TestClient without lifespan context still needs tables; init is idempotent.
    db.init()


def account_view(account: Account) -> dict:
    return {
        "id": account.id,
        "email": account.email,
        "display_name": account.display_name,
        "is_demo": account.is_demo,
    }


def plan_view(plan: Plan) -> dict:
    return {
        "id": plan.id,
        "code": plan.code,
        "name": plan.name,
        "price_vnd": plan.price_vnd,
        "currency": "VND",
        "duration_days": plan.duration_days,
        "analysis_quota": plan.analysis_quota,
        "daily_request_limit": plan.analysis_quota,
        "screening_quota": plan.screening_quota,
        "active_limit": plan.active_limit,
        "features": plan.features or {},
        "available": plan.available,
        "replaces_plan_id": plan.replaces_plan_id,
        "renewal": "PREPAID_NEXT_PERIOD",
        "quota_period": "DAY",
        "quota_timezone": "Asia/Ho_Chi_Minh",
    }


def order_view(order: Order) -> dict:
    return {
        "id": order.id,
        "account_id": order.account_id,
        "plan_code": order.plan_code,
        "amount_vnd": order.amount_vnd,
        "currency": "VND",
        "status": order.status,
        "reference_code": order.reference_code,
        "payos_order_code": order.payos_order_code,
        "created_at": order.created_at.isoformat() if order.created_at else None,
        "paid_at": order.paid_at.isoformat() if order.paid_at else None,
    }


def get_plan_by_code(session: Session, code: str) -> Plan | None:
    return session.scalar(select(Plan).where(Plan.code == code))


def active_subscription(session: Session, account_id: str) -> Subscription | None:
    """The term in force now. A paid plan wins over a free one, which lasts longer."""
    now = datetime.now(timezone.utc)
    stmt = (
        select(Subscription)
        .outerjoin(Plan, Plan.id == Subscription.plan_id)
        .where(
            Subscription.account_id == account_id,
            Subscription.status == "active",
            Subscription.valid_from <= now,
            Subscription.valid_until > now,
        )
        .order_by(case((Plan.price_vnd > 0, 0), else_=1), Subscription.valid_until.desc())
    )
    return session.scalar(stmt)


def as_utc(value: datetime) -> datetime:
    """SQLite returns naive datetimes; every stored value is UTC."""
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def paid_through(session: Session, account_id: str) -> datetime | None:
    """End of the last paid-plan term that has not ended, terms still to start included."""
    end = session.scalar(
        select(func.max(Subscription.valid_until))
        .join(Plan, Plan.id == Subscription.plan_id)
        .where(
            Subscription.account_id == account_id,
            Subscription.status == "active",
            Subscription.valid_until > datetime.now(timezone.utc),
            Plan.price_vnd > 0,
        )
    )
    return as_utc(end) if end is not None else None


def lock_account(session: Session, account_id: str) -> None:
    """Serialise grants per account, so two payments never start at the same moment."""
    session.execute(select(Account.id).where(Account.id == account_id).with_for_update())


def effective_plan(session: Session, account_id: str) -> Plan:
    sub = active_subscription(session, account_id)
    if sub is not None:
        plan = session.get(Plan, sub.plan_id)
        if plan is not None:
            return plan
    free = get_plan_by_code(session, "free")
    if free is None:
        raise HTTPException(status_code=500, detail={"code": "FREE_PLAN_MISSING"})
    return free


def quota_limit(plan: Plan, kind: str) -> int:
    return plan.analysis_quota if kind == "analysis" else plan.screening_quota


def feature_enabled(plan: Plan, kind: str) -> bool:
    """Plan feature gate (FR-ID-02): features {screening, analysis}.

    A kind is allowed unless the plan explicitly disables it, so plans
    seeded before a feature key existed keep working.
    """
    features = plan.features or {}
    return features.get(kind, True) is not False


def feature_denied(plan: Plan, kind: str, date: str) -> JSONResponse:
    return JSONResponse(
        status_code=403,
        content={
            "allowed": False,
            "code": "FEATURE_NOT_INCLUDED",
            "remaining": 0,
            "limit": 0,
            "used": 0,
            "date": date,
            "kind": kind,
            "active_limit": plan.active_limit,
        },
    )


def get_bucket(session: Session, account_id: str, kind: str, date: str) -> QuotaBucket:
    def find() -> QuotaBucket | None:
        return session.scalar(
            select(QuotaBucket).where(
                QuotaBucket.account_id == account_id,
                QuotaBucket.kind == kind,
                QuotaBucket.date == date,
            )
        )

    bucket = find()
    if bucket is None:
        # Two first requests of the day may both try to create the bucket;
        # the loser reads the row the winner created.
        try:
            with session.begin_nested():
                bucket = QuotaBucket(account_id=account_id, kind=kind, date=date, used=0)
                session.add(bucket)
        except IntegrityError:
            bucket = find()
            if bucket is None:
                raise
    return bucket


def add_usage(session: Session, bucket: QuotaBucket, delta: int, limit: int | None = None) -> bool:
    """Change bucket.used by delta in one UPDATE, so concurrent requests cannot
    overwrite each other's count. An increment only applies while used < limit;
    a decrement only while used > 0. Returns whether the row changed."""
    stmt = update(QuotaBucket).where(QuotaBucket.id == bucket.id)
    if delta > 0 and limit is not None:
        stmt = stmt.where(QuotaBucket.used + delta <= limit)
    if delta < 0:
        stmt = stmt.where(QuotaBucket.used + delta >= 0)
    result = session.execute(
        stmt.values(used=QuotaBucket.used + delta).execution_options(synchronize_session=False)
    )
    session.refresh(bucket)
    return result.rowcount == 1


def require_internal_token(x_internal_token: str | None = Header(default=None)) -> None:
    expected = settings.internal_token
    if not expected or not x_internal_token or not secrets.compare_digest(x_internal_token, expected):
        raise HTTPException(status_code=401, detail={"code": "INTERNAL_TOKEN_INVALID"})


def _hash_refresh_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def issue_refresh_token(session: Session, account_id: str, family_id: str | None = None) -> str:
    raw = secrets.token_urlsafe(48)
    row = RefreshSession(
        account_id=account_id,
        family_id=family_id or new_family_id(),
        token_hash=_hash_refresh_token(raw),
        expires_at=datetime.now(timezone.utc) + timedelta(seconds=settings.refresh_token_ttl_seconds),
    )
    session.add(row)
    session.flush()
    return raw


def new_family_id() -> str:
    import uuid

    return str(uuid.uuid4())


def revoke_refresh_family(session: Session, family_id: str) -> None:
    now = datetime.now(timezone.utc)
    rows = session.scalars(
        select(RefreshSession).where(
            RefreshSession.family_id == family_id, RefreshSession.revoked_at.is_(None)
        )
    )
    for row in rows:
        row.revoked_at = now


def token_response(session: Session, account: Account) -> dict:
    session.commit()
    access = issue_access_token(settings, account.id, account.email)
    refresh = issue_refresh_token(session, account.id)
    session.commit()
    return {
        "access_token": access,
        "refresh_token": refresh,
        "token_type": "bearer",
        "expires_in": settings.access_token_ttl_seconds,
        "refresh_expires_in": settings.refresh_token_ttl_seconds,
        "account": account_view(account),
    }


def require_account(
    authorization: str | None = Header(default=None),
    session: Session = Depends(get_session),
) -> Account:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail={"code": "AUTH_REQUIRED"})
    token = authorization.removeprefix("Bearer ").strip()
    try:
        claims = verify_access_token(settings, token)
    except pyjwt.PyJWTError:
        raise HTTPException(status_code=401, detail={"code": "TOKEN_INVALID"})
    account = session.get(Account, claims.get("sub", ""))
    if account is None:
        raise HTTPException(status_code=401, detail={"code": "ACCOUNT_NOT_FOUND"})
    return account


class DemoExchange(BaseModel):
    code: str


class ConsumeRequest(BaseModel):
    account_id: str
    kind: str
    reference: str | None = None


class RefundRequest(BaseModel):
    account_id: str
    kind: str
    date: str | None = None


class CreateOrder(BaseModel):
    plan_code: str


@app.get("/health")
def health():
    return {"status": "ok", "service": "identity"}

@app.get("/health/live")
def health_live():
    return {"status": "ok", "service": "identity"}


@app.get("/health/ready")
def health_ready():
    from sqlalchemy import text

    try:
        with db.session() as session:
            session.execute(text("SELECT 1"))
    except Exception:
        return JSONResponse(status_code=503, content={"status": "not_ready", "service": "identity", "checks": {"database": "fail"}})
    return {"status": "ready", "service": "identity", "checks": {"database": "ok", "payos": "configured" if settings.payos_configured() else "stub"}}



@app.post("/api/v1/auth/demo/exchange")
def demo_exchange(body: DemoExchange, session: Session = Depends(get_session)):
    ensure_initialized()
    if body.code != settings.demo_code:
        raise HTTPException(status_code=401, detail={"code": "DEMO_CODE_INVALID"})
    account = session.scalar(select(Account).where(Account.email == "demo@quantik.local"))
    if account is None:
        account = Account(email="demo@quantik.local", display_name="Demo", is_demo=True)
        session.add(account)
        session.commit()
        session.refresh(account)
    return token_response(session, account)


@app.get("/api/v1/auth/google/start")
def google_start():
    client_id = settings.google_client_id_value()
    if not client_id:
        return JSONResponse(
            status_code=501,
            content={"code": "GOOGLE_NOT_CONFIGURED", "authorization_url": None},
        )
    params = {
        "client_id": client_id,
        "redirect_uri": settings.google_redirect_uri_value(),
        "response_type": "code",
        "scope": "openid email profile",
        "access_type": "offline",
        "prompt": "consent",
    }
    return {"authorization_url": "https://accounts.google.com/o/oauth2/v2/auth?" + urlencode(params)}


def google_exchange_code(code: str) -> dict:
    """Exchange an authorization code for Google tokens (network call)."""
    response = httpx.post(
        "https://oauth2.googleapis.com/token",
        data={
            "code": code,
            "client_id": settings.google_client_id_value(),
            "client_secret": settings.google_client_secret_value(),
            "redirect_uri": settings.google_redirect_uri_value(),
            "grant_type": "authorization_code",
        },
        timeout=15,
    )
    response.raise_for_status()
    return response.json()


def google_fetch_userinfo(access_token: str) -> dict:
    """Fetch the Google userinfo profile for an access token (network call)."""
    response = httpx.get(
        "https://openidconnect.googleapis.com/v1/userinfo",
        headers={"Authorization": f"Bearer {access_token}"},
        timeout=15,
    )
    response.raise_for_status()
    return response.json()


def _web_origin() -> str:
    parsed = urlparse(settings.google_redirect_uri_value())
    if parsed.scheme and parsed.netloc:
        return f"{parsed.scheme}://{parsed.netloc}"
    return "http://localhost:8080"


def _wants_html(request: Request) -> bool:
    if request.query_params.get("format") == "json":
        return False
    return "text/html" in request.headers.get("accept", "")


def _google_error(request: Request, status: int, code: str):
    if _wants_html(request):
        return RedirectResponse(
            f"{_web_origin()}/login?error={code}", status_code=302
        )
    if status in (400, 401):
        raise HTTPException(status_code=status, detail={"code": code})
    return JSONResponse(status_code=status, content={"code": code})


@app.get("/api/v1/auth/google/callback")
def google_callback(request: Request, code: str = "", session: Session = Depends(get_session)):
    ensure_initialized()
    if not settings.google_configured():
        return _google_error(request, 501, "GOOGLE_NOT_CONFIGURED")
    if not code:
        return _google_error(request, 400, "GOOGLE_CODE_MISSING")
    try:
        tokens = google_exchange_code(code)
        profile = google_fetch_userinfo(tokens.get("access_token", ""))
    except Exception:
        return _google_error(request, 502, "GOOGLE_EXCHANGE_FAILED")
    google_sub = profile.get("sub")
    email = profile.get("email")
    if not google_sub or not email:
        return _google_error(request, 502, "GOOGLE_PROFILE_INVALID")
    if profile.get("email_verified") is False:
        return _google_error(request, 401, "GOOGLE_EMAIL_UNVERIFIED")
    account = session.scalar(select(Account).where(Account.google_sub == google_sub))
    if account is None:
        account = session.scalar(select(Account).where(Account.email == email))
    if account is None:
        account = Account(
            email=email,
            google_sub=google_sub,
            display_name=profile.get("name"),
            is_demo=False,
        )
        session.add(account)
    else:
        account.google_sub = google_sub
        if not account.email:
            account.email = email
        if profile.get("name") and not account.display_name:
            account.display_name = profile.get("name")
    session.commit()
    session.refresh(account)
    maybe_grant_signup_trial(session, account)
    payload = token_response(session, account)
    if _wants_html(request):
        fragment = urlencode(
            {
                "access_token": payload["access_token"],
                "refresh_token": payload["refresh_token"],
                "expires_in": payload["expires_in"],
                "refresh_expires_in": payload["refresh_expires_in"],
                "account_id": payload["account"]["id"],
            }
        )
        return RedirectResponse(
            f"{_web_origin()}/login/callback#{fragment}", status_code=302
        )
    return payload


class RefreshRequest(BaseModel):
    refresh_token: str


@app.post("/api/v1/auth/refresh")
def refresh(body: RefreshRequest, session: Session = Depends(get_session)):
    row = session.scalar(
        select(RefreshSession).where(RefreshSession.token_hash == _hash_refresh_token(body.refresh_token))
    )
    if row is None:
        raise HTTPException(status_code=401, detail={"code": "REFRESH_TOKEN_INVALID"})
    if row.revoked_at is not None:
        # An already-rotated token presented again: treat as theft, kill the family.
        revoke_refresh_family(session, row.family_id)
        session.commit()
        raise HTTPException(status_code=401, detail={"code": "REFRESH_TOKEN_REUSED"})
    expires_at = row.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at <= datetime.now(timezone.utc):
        row.revoked_at = datetime.now(timezone.utc)
        session.commit()
        raise HTTPException(status_code=401, detail={"code": "REFRESH_TOKEN_EXPIRED"})
    account = session.get(Account, row.account_id)
    if account is None:
        raise HTTPException(status_code=401, detail={"code": "ACCOUNT_NOT_FOUND"})
    maybe_grant_signup_trial(session, account)
    row.revoked_at = datetime.now(timezone.utc)
    new_raw = issue_refresh_token(session, account.id, family_id=row.family_id)
    new_row = session.scalar(
        select(RefreshSession).where(RefreshSession.token_hash == _hash_refresh_token(new_raw))
    )
    row.replaced_by_id = new_row.id if new_row else None
    session.commit()
    return {
        "access_token": issue_access_token(settings, account.id, account.email),
        "refresh_token": new_raw,
        "token_type": "bearer",
        "expires_in": settings.access_token_ttl_seconds,
        "refresh_expires_in": settings.refresh_token_ttl_seconds,
        "account": account_view(account),
    }


@app.post("/api/v1/auth/logout")
def logout(body: RefreshRequest, session: Session = Depends(get_session)):
    row = session.scalar(
        select(RefreshSession).where(RefreshSession.token_hash == _hash_refresh_token(body.refresh_token))
    )
    if row is not None:
        revoke_refresh_family(session, row.family_id)
        session.commit()
    return {"status": "ok"}


@app.get("/api/v1/me")
def me(account: Account = Depends(require_account), session: Session = Depends(get_session)):
    plan = effective_plan(session, account.id)
    today = vn_today()
    usage = {}
    for kind in QUOTA_KINDS:
        bucket = session.scalar(
            select(QuotaBucket).where(
                QuotaBucket.account_id == account.id,
                QuotaBucket.kind == kind,
                QuotaBucket.date == today,
            )
        )
        limit = quota_limit(plan, kind)
        used = bucket.used if bucket else 0
        usage[kind] = {"used": used, "limit": limit, "remaining": max(limit - used, 0), "date": today}
    sub = active_subscription(session, account.id)
    # The end of access, not of the current term: renewals queue behind it.
    until = None
    if sub is not None:
        until = as_utc(sub.valid_until)
        if plan.price_vnd > 0:
            until = max(until, paid_through(session, account.id) or until)
    return {
        "account": account_view(account),
        "plan": plan_view(plan),
        "subscription": (
            {
                "id": sub.id,
                "plan_code": sub.plan_code,
                "valid_from": as_utc(sub.valid_from).isoformat(),
                "valid_until": until.isoformat(),
            }
            if sub
            else None
        ),
        "usage": usage,
    }



class PortfolioPositionIn(BaseModel):
    symbol: str
    quantity: int = Field(gt=0)
    avg_cost_vnd: int = Field(default=0, ge=0)
    note: str | None = None

    @field_validator("symbol")
    @classmethod
    def _symbol(cls, value: str) -> str:
        symbol = value.strip().upper()
        if not symbol or len(symbol) > 16 or not symbol.isalnum():
            raise ValueError("symbol must be 1-16 alphanumeric characters")
        return symbol


class PortfolioPut(BaseModel):
    positions: list[PortfolioPositionIn]


def position_view(position: PortfolioPosition) -> dict:
    return {
        "id": position.id,
        "symbol": position.symbol,
        "quantity": position.quantity,
        "avg_cost_vnd": position.avg_cost_vnd,
        "cost_basis_vnd": position.quantity * position.avg_cost_vnd,
        "note": position.note,
        "updated_at": position.updated_at.isoformat() if position.updated_at else None,
    }


@app.get("/api/v1/portfolio")
def get_portfolio(account: Account = Depends(require_account), session: Session = Depends(get_session)):
    positions = session.scalars(
        select(PortfolioPosition)
        .where(PortfolioPosition.account_id == account.id)
        .order_by(PortfolioPosition.symbol)
    ).all()
    return {
        "positions": [position_view(p) for p in positions],
        "total_cost_basis_vnd": sum(p.quantity * p.avg_cost_vnd for p in positions),
    }


@app.put("/api/v1/portfolio")
def put_portfolio(body: PortfolioPut, account: Account = Depends(require_account), session: Session = Depends(get_session)):
    symbols = [p.symbol for p in body.positions]
    if len(symbols) != len(set(symbols)):
        raise HTTPException(status_code=422, detail={"code": "PORTFOLIO_DUPLICATE_SYMBOL"})
    existing = {
        p.symbol: p
        for p in session.scalars(
            select(PortfolioPosition).where(PortfolioPosition.account_id == account.id)
        ).all()
    }
    for symbol, position in existing.items():
        if symbol not in symbols:
            session.delete(position)
    for item in body.positions:
        position = existing.get(item.symbol)
        if position is None:
            session.add(PortfolioPosition(account_id=account.id, symbol=item.symbol, quantity=item.quantity, avg_cost_vnd=item.avg_cost_vnd, note=item.note))
        else:
            position.quantity = item.quantity
            position.avg_cost_vnd = item.avg_cost_vnd
            position.note = item.note
    session.commit()
    return get_portfolio(account=account, session=session)


@app.delete("/api/v1/portfolio/{symbol}")
def delete_portfolio_position(symbol: str, account: Account = Depends(require_account), session: Session = Depends(get_session)):
    position = session.scalar(
        select(PortfolioPosition).where(
            PortfolioPosition.account_id == account.id,
            PortfolioPosition.symbol == symbol.strip().upper(),
        )
    )
    if position is None:
        raise HTTPException(status_code=404, detail={"code": "PORTFOLIO_POSITION_NOT_FOUND"})
    session.delete(position)
    session.commit()
    return get_portfolio(account=account, session=session)


@app.get("/api/v1/plans")
def list_plans(session: Session = Depends(get_session)):
    ensure_initialized()
    plans = session.scalars(select(Plan).where(Plan.available.is_(True)).order_by(Plan.price_vnd)).all()
    return {"plans": [plan_view(p) for p in plans]}


def _already_consumed(session: Session, account_id: str, kind: str, reference: str | None) -> bool:
    if not reference:
        return False
    entry = session.scalar(
        select(UsageLedger.id).where(
            UsageLedger.account_id == account_id,
            UsageLedger.entry_type == "consume",
            UsageLedger.quota_kind == kind,
            UsageLedger.ref_id == reference,
        )
    )
    return entry is not None


@app.post("/internal/entitlements/consume")
def consume(
    body: ConsumeRequest,
    session: Session = Depends(get_session),
    _: None = Depends(require_internal_token),
):
    ensure_initialized()
    if body.kind not in QUOTA_KINDS:
        raise HTTPException(status_code=422, detail={"code": "KIND_INVALID"})
    account = session.get(Account, body.account_id)
    if account is None:
        raise HTTPException(status_code=404, detail={"code": "ACCOUNT_NOT_FOUND"})
    plan = effective_plan(session, account.id)
    today = vn_today()
    # Idempotent per reference: re-viewing an already-paid report is free.
    if _already_consumed(session, account.id, body.kind, body.reference):
        limit = quota_limit(plan, body.kind)
        bucket = session.scalar(
            select(QuotaBucket).where(
                QuotaBucket.account_id == account.id,
                QuotaBucket.kind == body.kind,
                QuotaBucket.date == today,
            )
        )
        used = bucket.used if bucket else 0
        return {
            "allowed": True,
            "already_consumed": True,
            "remaining": max(limit - used, 0),
            "limit": limit,
            "used": used,
            "date": today,
            "kind": body.kind,
            "active_limit": plan.active_limit,
        }
    if not feature_enabled(plan, body.kind):
        return feature_denied(plan, body.kind, today)
    limit = quota_limit(plan, body.kind)
    bucket = get_bucket(session, account.id, body.kind, today)
    if not add_usage(session, bucket, 1, limit):
        session.commit()
        return JSONResponse(
            status_code=403,
            content={
                "allowed": False,
                "code": "QUOTA_EXCEEDED",
                "remaining": 0,
                "limit": limit,
                "used": bucket.used,
                "date": today,
                "kind": body.kind,
                "active_limit": plan.active_limit,
            },
        )
    session.add(
        UsageLedger(
            account_id=account.id,
            entry_type="consume",
            quota_kind=body.kind,
            date=today,
            amount=1,
            ref_type="screening_run" if body.kind == "screening" else body.kind,
            ref_id=body.reference,
        )
    )
    try:
        session.commit()
    except IntegrityError:
        # A concurrent consume with the same reference won the race.
        session.rollback()
        if _already_consumed(session, account.id, body.kind, body.reference):
            bucket = get_bucket(session, account.id, body.kind, today)
            return {
                "allowed": True,
                "already_consumed": True,
                "remaining": max(limit - bucket.used, 0),
                "limit": limit,
                "used": bucket.used,
                "date": today,
                "kind": body.kind,
                "active_limit": plan.active_limit,
            }
        raise
    return {
        "allowed": True,
        "already_consumed": False,
        "remaining": limit - bucket.used,
        "limit": limit,
        "used": bucket.used,
        "date": today,
        "kind": body.kind,
        "active_limit": plan.active_limit,
    }


@app.post("/internal/entitlements/refund")
def refund(
    body: RefundRequest,
    session: Session = Depends(get_session),
    _: None = Depends(require_internal_token),
):
    ensure_initialized()
    if body.kind not in QUOTA_KINDS:
        raise HTTPException(status_code=422, detail={"code": "KIND_INVALID"})
    account = session.get(Account, body.account_id)
    if account is None:
        raise HTTPException(status_code=404, detail={"code": "ACCOUNT_NOT_FOUND"})
    date = body.date or vn_today()
    bucket = get_bucket(session, account.id, body.kind, date)
    refunded = 0
    if add_usage(session, bucket, -1):
        refunded = 1
        session.add(
            UsageLedger(
                account_id=account.id,
                entry_type="refund",
                quota_kind=body.kind,
                date=date,
                amount=1,
            )
        )
    session.commit()
    plan = effective_plan(session, account.id)
    limit = quota_limit(plan, body.kind)
    return {
        "refunded": refunded == 1,
        "remaining": max(limit - bucket.used, 0),
        "limit": limit,
        "used": bucket.used,
        "date": date,
        "kind": body.kind,
    }


@app.post("/internal/quota/check")
def quota_check(
    body: ConsumeRequest,
    session: Session = Depends(get_session),
    _: None = Depends(require_internal_token),
):
    # Non-consuming check kept for screening compatibility.
    ensure_initialized()
    if body.kind not in QUOTA_KINDS:
        raise HTTPException(status_code=422, detail={"code": "KIND_INVALID"})
    account = session.get(Account, body.account_id)
    if account is None:
        raise HTTPException(status_code=404, detail={"code": "ACCOUNT_NOT_FOUND"})
    plan = effective_plan(session, account.id)
    today = vn_today()
    if not feature_enabled(plan, body.kind):
        return feature_denied(plan, body.kind, today)
    limit = quota_limit(plan, body.kind)
    bucket = session.scalar(
        select(QuotaBucket).where(
            QuotaBucket.account_id == account.id,
            QuotaBucket.kind == body.kind,
            QuotaBucket.date == today,
        )
    )
    used = bucket.used if bucket else 0
    return {
        "allowed": used < limit,
        "already_consumed": _already_consumed(session, account.id, body.kind, body.reference),
        "account_id": body.account_id,
        "kind": body.kind,
        "remaining": max(limit - used, 0),
        "limit": limit,
        "used": used,
        "date": today,
        "active_limit": plan.active_limit,
    }


@app.post("/api/v1/orders", status_code=201)
def create_order(
    body: CreateOrder,
    account: Account = Depends(require_account),
    session: Session = Depends(get_session),
):
    ensure_initialized()
    plan = get_plan_by_code(session, body.plan_code)
    if plan is None or not plan.available:
        raise HTTPException(status_code=404, detail={"code": "PLAN_NOT_FOUND"})
    order = Order(
        account_id=account.id,
        plan_id=plan.id,
        plan_code=plan.code,
        amount_vnd=plan.price_vnd,
        status="pending",
        reference_code="QK" + secrets.token_hex(6).upper(),
    )
    session.add(order)
    session.commit()
    session.refresh(order)
    return order_view(order)


@app.get("/api/v1/orders")
def list_orders(account: Account = Depends(require_account), session: Session = Depends(get_session)):
    orders = session.scalars(
        select(Order).where(Order.account_id == account.id).order_by(Order.created_at.desc())
    ).all()
    return {"orders": [order_view(o) for o in orders]}


@app.get("/api/v1/orders/{order_id}")
def get_order(
    order_id: str,
    account: Account = Depends(require_account),
    session: Session = Depends(get_session),
):
    order = session.get(Order, order_id)
    if order is None or order.account_id != account.id:
        raise HTTPException(status_code=404, detail={"code": "ORDER_NOT_FOUND"})
    return order_view(order)


def payos_signature(payload: dict, checksum_key: str) -> str:
    # PayOS signs every field in alphabetical order; null values are
    # rendered as empty strings rather than omitted from the raw string.
    raw = "&".join(
        f"{key}={'' if value is None else value}"
        for key, value in sorted(payload.items())
    )
    return hmac.new(checksum_key.encode(), raw.encode(), hashlib.sha256).hexdigest()


@app.post("/api/v1/orders/{order_id}/payos-link")
def payos_link(
    order_id: str,
    account: Account = Depends(require_account),
    session: Session = Depends(get_session),
):
    order = session.get(Order, order_id)
    if order is None or order.account_id != account.id:
        raise HTTPException(status_code=404, detail={"code": "ORDER_NOT_FOUND"})
    if order.status != "pending":
        raise HTTPException(status_code=409, detail={"code": "ORDER_NOT_PENDING"})
    if not settings.payos_configured():
        return {"checkout_url": None, "status": "payos_not_configured"}
    order_code = int(datetime.now(timezone.utc).timestamp()) % 1_000_000_000
    payload = {
        "orderCode": order_code,
        "amount": order.amount_vnd,
        "description": order.reference_code,
        "cancelUrl": "https://quantik.io.vn/account/orders",
        "returnUrl": "https://quantik.io.vn/account/orders",
    }
    payload["signature"] = payos_signature(payload, settings.payos_checksum_key_value())
    try:
        response = httpx.post(
            f"{settings.payos_base_url}/v2/payment-requests",
            json=payload,
            headers={
                "x-client-id": settings.payos_client_id_value(),
                "x-api-key": settings.payos_api_key_value(),
            },
            timeout=15,
        )
        data = response.json()
    except Exception:
        return JSONResponse(status_code=502, content={"code": "PAYOS_UNAVAILABLE"})
    checkout_url = (data.get("data") or {}).get("checkoutUrl")
    if not checkout_url:
        return JSONResponse(status_code=502, content={"code": "PAYOS_LINK_FAILED", "payos": data})
    order.payos_order_code = order_code
    session.commit()
    return {"checkout_url": checkout_url, "status": "created", "order_code": order_code}


def trial_valid_until(start: datetime, weekdays: int) -> datetime:
    """End (exclusive, UTC) of `weekdays` Monday–Friday days counted from the
    Vietnam date of `start`; a weekend start begins counting on Monday."""
    day = start.astimezone(VN_TZ).date()
    counted = 0
    while True:
        if day.weekday() < 5:
            counted += 1
            if counted == weekdays:
                break
        day += timedelta(days=1)
    end = datetime.combine(day + timedelta(days=1), datetime.min.time(), tzinfo=VN_TZ)
    return end.astimezone(timezone.utc)


def maybe_grant_signup_trial(session: Session, account: Account) -> Subscription | None:
    """Grant the trial once to a Google account that signs in or refreshes its
    session inside the trial window, new or existing."""
    if account.is_demo or not account.google_sub:
        return None
    if not settings.signup_trial_from or not settings.signup_trial_until:
        return None
    if not settings.signup_trial_from <= vn_today() <= settings.signup_trial_until:
        return None
    granted = session.scalar(
        select(UsageLedger).where(
            UsageLedger.account_id == account.id,
            UsageLedger.ref_type == "signup_trial",
        )
    )
    if granted is not None or active_subscription(session, account.id) is not None or paid_through(session, account.id):
        return None
    plan = get_plan_by_code(session, settings.signup_trial_plan)
    if plan is None:
        logger.warning("signup trial plan missing code=%s", settings.signup_trial_plan)
        return None
    now = datetime.now(timezone.utc)
    sub = Subscription(
        account_id=account.id,
        plan_id=plan.id,
        plan_code=plan.code,
        status="active",
        valid_from=now,
        valid_until=trial_valid_until(now, max(1, settings.signup_trial_weekdays)),
    )
    session.add(sub)
    session.add(
        UsageLedger(account_id=account.id, entry_type="grant", amount=0, ref_type="signup_trial", ref_id=plan.code)
    )
    session.commit()
    logger.info("signup trial granted account=%s plan=%s until=%s", account.id, plan.code, sub.valid_until.isoformat())
    return sub


def settle_order(session: Session, order: Order) -> Subscription | None:
    """Mark an order paid and grant its term. None when it was already settled."""
    lock_account(session, order.account_id)
    # Another request may have settled the order while this one waited for the lock.
    session.refresh(order)
    if order.status == "paid":
        return None
    order.status = "paid"
    order.paid_at = datetime.now(timezone.utc)
    return grant_subscription(session, order)


def grant_subscription(session: Session, order: Order) -> Subscription:
    """A paid term starts when the paid terms already owned end (ADR 0031)."""
    plan = session.get(Plan, order.plan_id)
    now = datetime.now(timezone.utc)
    start = now
    if plan is not None and plan.price_vnd > 0:
        start = max(now, paid_through(session, order.account_id) or now)
    sub = Subscription(
        account_id=order.account_id,
        plan_id=order.plan_id,
        plan_code=order.plan_code,
        status="active",
        valid_from=start,
        valid_until=start + timedelta(days=plan.duration_days if plan else 30),
    )
    session.add(sub)
    session.add(
        UsageLedger(
            account_id=order.account_id,
            entry_type="grant",
            amount=order.amount_vnd,
            ref_type="order",
            ref_id=order.id,
        )
    )
    return sub


@app.post("/api/v1/payments/payos/webhook")
async def payos_webhook(request: Request, session: Session = Depends(get_session)):
    ensure_initialized()
    try:
        body = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail={"code": "WEBHOOK_BODY_INVALID"})
    if not isinstance(body, dict) or not isinstance(body.get("data"), dict):
        raise HTTPException(status_code=400, detail={"code": "WEBHOOK_BODY_INVALID"})
    data = body["data"]
    signature = body.get("signature") or ""
    checksum_key = settings.payos_checksum_key_value()
    if checksum_key:
        expected = payos_signature(data, checksum_key)
        if not signature or not hmac.compare_digest(signature, expected):
            raise HTTPException(status_code=400, detail={"code": "WEBHOOK_SIGNATURE_INVALID"})
    elif settings.environment != "development":
        raise HTTPException(status_code=400, detail={"code": "WEBHOOK_NOT_CONFIGURED"})
    # Development without a checksum key accepts the payload (documented stub).
    code = str(body.get("code", "00"))
    order_code = data.get("orderCode")
    reference = data.get("description") or data.get("reference_code")
    order = None
    if order_code is not None:
        try:
            parsed_order_code = int(order_code)
        except (TypeError, ValueError):
            raise HTTPException(
                status_code=400, detail={"code": "WEBHOOK_BODY_INVALID"}
            ) from None
        order = session.scalar(
            select(Order).where(Order.payos_order_code == parsed_order_code)
        )
    if order is None and reference:
        order = session.scalar(select(Order).where(Order.reference_code == str(reference)))
    if order is None:
        # PayOS sends a signed sample payload when confirming the webhook URL.
        # Acknowledge unknown orders so that confirmation can succeed; the
        # signature has already been verified above.
        logger.info("payos webhook ignored for unknown order_code=%s", order_code)
        return {"success": True}
    if code not in ("00", "0"):
        return {"success": False, "code": code}
    sub = settle_order(session, order)
    session.commit()
    if sub is None:
        return {"success": True, "already_paid": True}
    session.refresh(sub)
    return {"success": True, "subscription_id": sub.id, "plan_code": sub.plan_code}


class ReconcileRequest(BaseModel):
    reason: str = ""


@app.post("/api/v1/orders/{order_id}/cancel")
def cancel_order(
    order_id: str,
    account: Account = Depends(require_account),
    session: Session = Depends(get_session),
):
    order = session.get(Order, order_id)
    if order is None or order.account_id != account.id:
        raise HTTPException(status_code=404, detail={"code": "ORDER_NOT_FOUND"})
    if order.status != "pending":
        raise HTTPException(status_code=409, detail={"code": "ORDER_NOT_PENDING"})
    order.status = "cancelled"
    session.commit()
    session.refresh(order)
    return order_view(order)


@app.get("/internal/orders")
def admin_list_orders(
    status: str | None = None,
    session: Session = Depends(get_session),
    _: None = Depends(require_internal_token),
):
    ensure_initialized()
    stmt = select(Order).order_by(Order.created_at.desc()).limit(100)
    if status:
        stmt = stmt.where(Order.status == status)
    orders = session.scalars(stmt).all()
    return {"orders": [order_view(o) for o in orders]}


@app.post("/internal/orders/{order_id}/reconcile")
def admin_reconcile_order(
    order_id: str,
    body: ReconcileRequest,
    session: Session = Depends(get_session),
    _: None = Depends(require_internal_token),
):
    """Manual reconciliation: mark a pending order paid and grant its plan."""
    ensure_initialized()
    order = session.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail={"code": "ORDER_NOT_FOUND"})
    if order.status == "paid":
        return {"success": True, "already_paid": True, "order": order_view(order)}
    if order.status != "pending":
        raise HTTPException(status_code=409, detail={"code": "ORDER_NOT_PENDING"})
    sub = settle_order(session, order)
    session.commit()
    if sub is None:
        return {"success": True, "already_paid": True, "order": order_view(order)}
    session.refresh(sub)
    session.refresh(order)
    return {
        "success": True,
        "already_paid": False,
        "subscription_id": sub.id,
        "plan_code": sub.plan_code,
        "order": order_view(order),
    }

# --- Admin plan management (FR-ID-04) ---
# Admin surface follows the existing internal pattern: /internal/* guarded
# by require_internal_token. Plans are never hard-deleted (orders and
# subscriptions reference them); deactivation flips `available` off, which
# removes the plan from the public list and blocks new orders while
# existing subscriptions keep their plan.

PLAN_CODE_PATTERN = re.compile(r"^[a-z0-9][a-z0-9_-]*$")
PLAN_FEATURE_KEYS = ("screening", "analysis")


def _validate_features(value):
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise ValueError("features must be an object")
    unknown = set(value) - set(PLAN_FEATURE_KEYS)
    if unknown:
        raise ValueError(f"unknown feature keys: {sorted(unknown)}")
    for key, flag in value.items():
        if not isinstance(flag, bool):
            raise ValueError(f"features.{key} must be a boolean")
    return value


class PlanInput(BaseModel):
    code: str
    name: str
    price_vnd: int = Field(default=0, ge=0)
    duration_days: int = Field(default=30, ge=1)
    analysis_quota: int = Field(default=5, ge=1, le=100000)
    screening_quota: int = Field(default=5, ge=0, le=100000)
    active_limit: int = Field(default=1, ge=1)
    features: dict = Field(default_factory=dict)
    available: bool = True
    replaces_plan_id: str | None = None

    @field_validator("code")
    @classmethod
    def _code(cls, value: str) -> str:
        code = value.strip().lower()
        if not code or len(code) > 64 or not PLAN_CODE_PATTERN.match(code):
            raise ValueError("code must be a lowercase slug (a-z, 0-9, -, _), max 64 chars")
        return code

    @field_validator("name")
    @classmethod
    def _name(cls, value: str) -> str:
        name = value.strip()
        if not name or len(name) > 255:
            raise ValueError("name must be 1-255 characters")
        return name

    @field_validator("features")
    @classmethod
    def _features(cls, value):
        return _validate_features(value)


class PlanPatch(BaseModel):
    name: str | None = None
    price_vnd: int | None = Field(default=None, ge=0)
    duration_days: int | None = Field(default=None, ge=1)
    analysis_quota: int | None = Field(default=None, ge=1, le=100000)
    screening_quota: int | None = Field(default=None, ge=0, le=100000)
    active_limit: int | None = Field(default=None, ge=1)
    features: dict | None = None
    available: bool | None = None
    replaces_plan_id: str | None = None

    @field_validator("name")
    @classmethod
    def _name(cls, value):
        if value is None:
            return value
        name = value.strip()
        if not name or len(name) > 255:
            raise ValueError("name must be 1-255 characters")
        return name

    @field_validator("features")
    @classmethod
    def _features(cls, value):
        return _validate_features(value) if value is not None else value


def _check_replaces_plan(session: Session, replaces_plan_id: str | None, own_id: str | None = None) -> None:
    if replaces_plan_id is None:
        return
    if own_id is not None and replaces_plan_id == own_id:
        raise HTTPException(status_code=422, detail={"code": "PLAN_REPLACES_SELF"})
    if session.get(Plan, replaces_plan_id) is None:
        raise HTTPException(status_code=422, detail={"code": "PLAN_REPLACES_NOT_FOUND"})


def _get_plan_or_404(session: Session, plan_id: str) -> Plan:
    plan = session.get(Plan, plan_id)
    if plan is None:
        raise HTTPException(status_code=404, detail={"code": "PLAN_NOT_FOUND"})
    return plan


@app.get("/internal/plans")
def admin_list_plans(
    available: bool | None = None,
    session: Session = Depends(get_session),
    _: None = Depends(require_internal_token),
):
    ensure_initialized()
    stmt = select(Plan).order_by(Plan.price_vnd, Plan.code)
    if available is not None:
        stmt = stmt.where(Plan.available.is_(available))
    plans = session.scalars(stmt).all()
    return {"plans": [plan_view(p) for p in plans]}


@app.get("/internal/plans/{plan_id}")
def admin_get_plan(
    plan_id: str,
    session: Session = Depends(get_session),
    _: None = Depends(require_internal_token),
):
    ensure_initialized()
    return plan_view(_get_plan_or_404(session, plan_id))


@app.post("/internal/plans", status_code=201)
def admin_create_plan(
    body: PlanInput,
    session: Session = Depends(get_session),
    _: None = Depends(require_internal_token),
):
    ensure_initialized()
    if get_plan_by_code(session, body.code) is not None:
        raise HTTPException(status_code=409, detail={"code": "PLAN_CODE_EXISTS"})
    _check_replaces_plan(session, body.replaces_plan_id)
    plan = Plan(**body.model_dump())
    session.add(plan)
    session.commit()
    session.refresh(plan)
    logger.info("admin plan created code=%s id=%s", plan.code, plan.id)
    return plan_view(plan)


@app.put("/internal/plans/{plan_id}")
def admin_update_plan(
    plan_id: str,
    body: PlanInput,
    session: Session = Depends(get_session),
    _: None = Depends(require_internal_token),
):
    ensure_initialized()
    plan = _get_plan_or_404(session, plan_id)
    if body.code != plan.code:
        raise HTTPException(status_code=422, detail={"code": "PLAN_CODE_IMMUTABLE"})
    _check_replaces_plan(session, body.replaces_plan_id, own_id=plan.id)
    if plan.code == "free" and not body.available:
        raise HTTPException(status_code=409, detail={"code": "FREE_PLAN_PROTECTED"})
    for field, value in body.model_dump().items():
        setattr(plan, field, value)
    session.commit()
    session.refresh(plan)
    logger.info("admin plan updated code=%s id=%s", plan.code, plan.id)
    return plan_view(plan)


@app.patch("/internal/plans/{plan_id}")
def admin_patch_plan(
    plan_id: str,
    body: PlanPatch,
    session: Session = Depends(get_session),
    _: None = Depends(require_internal_token),
):
    ensure_initialized()
    plan = _get_plan_or_404(session, plan_id)
    updates = body.model_dump(exclude_unset=True)
    if "replaces_plan_id" in updates:
        _check_replaces_plan(session, updates["replaces_plan_id"], own_id=plan.id)
    if plan.code == "free" and updates.get("available") is False:
        raise HTTPException(status_code=409, detail={"code": "FREE_PLAN_PROTECTED"})
    for field, value in updates.items():
        setattr(plan, field, value)
    session.commit()
    session.refresh(plan)
    logger.info("admin plan patched code=%s id=%s fields=%s", plan.code, plan.id, sorted(updates))
    return plan_view(plan)


@app.post("/internal/plans/{plan_id}/deactivate")
def admin_deactivate_plan(
    plan_id: str,
    session: Session = Depends(get_session),
    _: None = Depends(require_internal_token),
):
    ensure_initialized()
    plan = _get_plan_or_404(session, plan_id)
    if plan.code == "free":
        raise HTTPException(status_code=409, detail={"code": "FREE_PLAN_PROTECTED"})
    plan.available = False
    session.commit()
    session.refresh(plan)
    logger.info("admin plan deactivated code=%s id=%s", plan.code, plan.id)
    return plan_view(plan)


@app.post("/internal/plans/{plan_id}/activate")
def admin_activate_plan(
    plan_id: str,
    session: Session = Depends(get_session),
    _: None = Depends(require_internal_token),
):
    ensure_initialized()
    plan = _get_plan_or_404(session, plan_id)
    plan.available = True
    session.commit()
    session.refresh(plan)
    logger.info("admin plan activated code=%s id=%s", plan.code, plan.id)
    return plan_view(plan)
