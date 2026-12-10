"""Identity entitlement check for board reads.

Contract (task Day 2): POST {IDENTITY_URL}/internal/entitlements/consume
{account_id, kind: "screening"} with X-Internal-Token header.

Behaviour:
  - IDENTITY_URL unset (QUANTIK_IDENTITY_URL) -> skip check, allow (dev smoke).
  - identity unreachable or 5xx -> allow only when QUANTIK_ENVIRONMENT=development
    (logged); otherwise raise IdentityUnavailable (IDENTITY_UNAVAILABLE, 503, at
    the API layer) so an outage is not reported as an exhausted quota.
  - 2xx -> allowed; 402/403 -> denied (SCREENING_QUOTA_EXCEEDED at API layer).
"""
from __future__ import annotations

import logging

import httpx

from app.config import Settings

logger = logging.getLogger(__name__)


class IdentityUnavailable(Exception):
    """Identity could not answer the entitlement check."""


def consume_screening(
    account_id: str, settings: Settings | None = None, reference: str | None = None
) -> bool:
    settings = settings or Settings()
    if not settings.identity_url:
        logger.info("IDENTITY_URL unset; skipping entitlement check for %s", account_id)
        return True
    url = settings.identity_url.rstrip("/") + "/internal/entitlements/consume"
    payload: dict[str, str] = {"account_id": account_id, "kind": "screening"}
    if reference:
        # Charge at most once per account per published run.
        payload["reference"] = reference
    try:
        response = httpx.post(
            url,
            json=payload,
            headers={"X-Internal-Token": settings.internal_token},
            timeout=5.0,
        )
    except httpx.HTTPError as exc:
        if settings.environment == "development":
            logger.warning("identity unreachable (%s); allowing in development", exc)
            return True
        logger.warning("identity unreachable (%s); denying outside development", exc)
        raise IdentityUnavailable(str(exc)) from exc
    if response.status_code in (402, 403):
        return False
    if response.status_code >= 400:
        logger.warning("identity entitlement returned %s for %s", response.status_code, account_id)
        if settings.environment == "development":
            return True
        if response.status_code >= 500:
            raise IdentityUnavailable(f"identity returned {response.status_code}")
        return False
    try:
        body = response.json()
    except ValueError:
        return True
    return bool(body.get("allowed", True))


def screening_unlocked(
    account_id: str, settings: Settings | None = None, reference: str | None = None
) -> bool:
    """Non-consuming check: has this account already paid for this run?"""
    settings = settings or Settings()
    if not reference:
        return False
    if not settings.identity_url:
        return True
    url = settings.identity_url.rstrip("/") + "/internal/quota/check"
    try:
        response = httpx.post(
            url,
            json={"account_id": account_id, "kind": "screening", "reference": reference},
            headers={"X-Internal-Token": settings.internal_token},
            timeout=5.0,
        )
    except httpx.HTTPError as exc:
        logger.warning("identity quota check unreachable (%s)", exc)
        return settings.environment == "development"
    if response.status_code >= 400:
        logger.warning("identity quota check returned %s for %s", response.status_code, account_id)
        return settings.environment == "development"
    try:
        body = response.json()
    except ValueError:
        return False
    return bool(body.get("already_consumed", False))
