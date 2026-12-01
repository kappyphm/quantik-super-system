import json
import sys
from datetime import date, timedelta
from pathlib import Path

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.cache import AnalysisCache
from app.config import Settings
from app.db import Database
from app.identity_client import IdentityClient
from app.main import create_app
from app.market import MarketDataError

ACCOUNT_ID = "11111111-1111-1111-1111-111111111111"
OTHER_ACCOUNT_ID = "22222222-2222-2222-2222-222222222222"
QUOTA_DATE = "2026-12-01"


def make_bars(count: int = 80, start_price: float = 100.0, drift: float = 0.002):
    """Deterministic synthetic daily bars, strictly increasing dates."""
    bars = []
    price = start_price
    for i in range(count):
        day = date(2026, 8, 1) + timedelta(days=i)
        close = price * (1 + drift)
        bars.append(
            {
                "date": day.isoformat(),
                "open": round(price, 4),
                "high": round(close * 1.005, 4),
                "low": round(price * 0.995, 4),
                "close": round(close, 4),
                "volume": 250_000.0,
            }
        )
        price = close
    return bars


class FakeCache:
    """In-memory stand-in with the same semantics as AnalysisCache."""

    def __init__(self):
        self.store: dict[str, str] = {}
        self.locks: dict[str, str] = {}
        self._counter = 0

    def get(self, symbol: str):
        return self.store.get(symbol)

    def set(self, symbol: str, report_id: str, ttl_seconds: int = 1500) -> None:
        self.store[symbol] = report_id

    def acquire_lock(self, symbol: str):
        if symbol in self.locks:
            return None
        self._counter += 1
        token = f"token-{self._counter}"
        self.locks[symbol] = token
        return token

    def release_lock(self, symbol: str, token) -> None:
        if token and self.locks.get(symbol) == token:
            del self.locks[symbol]

    def is_locked(self, symbol: str) -> bool:
        return symbol in self.locks


class FakeIdentity:
    """httpx MockTransport handler emulating the identity entitlement API."""

    def __init__(self, limit: int = 5, active_limit: int | None = None):
        self.limit = limit
        self.active_limit = active_limit
        self.used = 0
        self.calls: list[tuple[str, dict]] = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content or b"{}")
        self.calls.append((request.url.path, body))
        if request.url.path.endswith("/internal/entitlements/consume"):
            if self.used >= self.limit:
                return httpx.Response(
                    403,
                    json={
                        "allowed": False,
                        "code": "QUOTA_EXCEEDED",
                        "remaining": 0,
                        "limit": self.limit,
                        "used": self.used,
                        "date": QUOTA_DATE,
                        "kind": body.get("kind"),
                    },
                )
            self.used += 1
            payload = {
                "allowed": True,
                "remaining": self.limit - self.used,
                "limit": self.limit,
                "used": self.used,
                "date": QUOTA_DATE,
                "kind": body.get("kind"),
            }
            if self.active_limit is not None:
                payload["active_limit"] = self.active_limit
            return httpx.Response(200, json=payload)
        if request.url.path.endswith("/internal/entitlements/refund"):
            refunded = self.used > 0
            if refunded:
                self.used -= 1
            return httpx.Response(
                200,
                json={
                    "refunded": refunded,
                    "remaining": self.limit - self.used,
                    "limit": self.limit,
                    "used": self.used,
                    "date": body.get("date") or QUOTA_DATE,
                    "kind": body.get("kind"),
                },
            )
        return httpx.Response(404, json={"code": "NOT_FOUND"})

    @property
    def consume_calls(self) -> list[dict]:
        return [b for p, b in self.calls if p.endswith("/consume")]

    @property
    def refund_calls(self) -> list[dict]:
        return [b for p, b in self.calls if p.endswith("/refund")]


@pytest.fixture(scope="session")
def keypair():
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    private_pem = private_key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode()
    public_pem = (
        private_key.public_key()
        .public_bytes(
            serialization.Encoding.PEM,
            serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        .decode()
    )
    return private_pem, public_pem


def make_token(private_pem: str, account_id: str = ACCOUNT_ID) -> str:
    from datetime import datetime, timedelta, timezone

    now = datetime.now(timezone.utc)
    return jwt.encode(
        {
            "sub": account_id,
            "email": "user@quantik.local",
            "iss": "quantik-identity",
            "aud": "quantik",
            "iat": now,
            "exp": now + timedelta(hours=1),
        },
        private_pem,
        algorithm="RS256",
    )


@pytest.fixture()
def make_client(keypair):
    """Factory building an app wired to fakes; returns a context dict."""
    private_pem, public_pem = keypair

    def _make(
        *,
        quota_limit: int = 5,
        active_limit: int | None = None,
        fetch_bars_fn=None,
        cache=None,
        sync_jobs: bool = True,
    ):
        settings = Settings(
            database_url="sqlite://",
            internal_token="test-internal-token",
            identity_url="http://identity.test",
            jwt_public_key=public_pem,
            sync_jobs=sync_jobs,
            provider_min_interval_seconds=0,
        )
        db = Database(settings)
        db.init()
        fake_cache = cache if cache is not None else FakeCache()
        fake_identity = FakeIdentity(limit=quota_limit, active_limit=active_limit)
        identity = IdentityClient(
            settings, transport=httpx.MockTransport(fake_identity.handler)
        )
        fetch_calls: list[str] = []

        def default_fetch(symbol: str):
            fetch_calls.append(symbol)
            if symbol == "VNINDEX":
                return make_bars(80, start_price=1200.0, drift=0.001)
            return make_bars(80)

        app = create_app(
            settings=settings,
            db=db,
            cache=fake_cache,
            identity=identity,
            fetch_bars_fn=fetch_bars_fn or default_fetch,
            fetch_listing_fn=lambda: ["FPT", "VNINDEX", "HPG"],
        )
        client = TestClient(app)
        token = make_token(private_pem)
        other_token = make_token(private_pem, OTHER_ACCOUNT_ID)
        return {
            "client": client,
            "app": app,
            "db": db,
            "cache": fake_cache,
            "identity": fake_identity,
            "fetch_calls": fetch_calls,
            "headers": {"Authorization": f"Bearer {token}"},
            "other_headers": {"Authorization": f"Bearer {other_token}"},
            "settings": settings,
            "identity_client": identity,
        }

    return _make


def failing_fetch(symbol: str):
    raise MarketDataError("PROVIDER_ERROR", "provider down")
