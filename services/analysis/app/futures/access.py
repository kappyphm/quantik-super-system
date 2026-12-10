"""Plan check for the futures route: only accounts on the Pro plan may use it.

The plan is read from identity's public ``GET /api/v1/me`` with the caller's
own access token, so the answer is whatever identity resolves as the
account's effective plan (an expired subscription falls back to Free).
"""

from __future__ import annotations

import httpx

from app.config import Settings
from app.identity_client import IdentityUnavailable

ALLOWED_PLAN_CODES = frozenset({"pro"})


class NotAuthorized(Exception):
    pass


class PlanReader:
    def __init__(self, settings: Settings, transport: httpx.BaseTransport | None = None):
        self._base = settings.identity_url.rstrip("/")
        self._transport = transport

    def __call__(self, authorization: str) -> str | None:
        """Effective plan code of the token's account."""
        try:
            with httpx.Client(transport=self._transport, timeout=10) as client:
                response = client.get(f"{self._base}/api/v1/me", headers={"Authorization": authorization})
        except httpx.HTTPError as exc:
            raise IdentityUnavailable(str(exc)) from exc
        if response.status_code == 401:
            raise NotAuthorized()
        if response.status_code != 200:
            raise IdentityUnavailable(f"identity me returned {response.status_code}")
        plan = (response.json() or {}).get("plan") or {}
        return plan.get("code")
