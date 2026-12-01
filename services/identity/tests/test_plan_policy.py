"""FR-ID-02: plan feature gate and active_limit exposure in identity."""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

import app.main as main_module
from app.models import Plan

client = TestClient(main_module.app)
INTERNAL = {"X-Internal-Token": "test-internal-token"}


def fresh_account_id(monkeypatch, sub: str) -> str:
    """Isolated account with no subscription, so the free plan is effective.

    The shared demo account may hold a granted Pro subscription from other
    tests, which would change the effective plan under test.
    """
    monkeypatch.setattr(main_module.settings, "google_client_id", "test-client-id")
    monkeypatch.setattr(main_module.settings, "google_client_secret", "test-secret")
    monkeypatch.setattr(
        main_module, "google_exchange_code", lambda code: {"access_token": "tok"}
    )
    monkeypatch.setattr(
        main_module,
        "google_fetch_userinfo",
        lambda token: {
            "sub": sub,
            "email": f"{sub}@example.com",
            "email_verified": True,
        },
    )
    response = client.get("/api/v1/auth/google/callback?code=x")
    assert response.status_code == 200, response.text
    return response.json()["account"]["id"]


@pytest.fixture()
def free_plan_features():
    """Set free-plan features for one test, always restoring the seed value."""
    with main_module.db.session() as session:
        plan = session.scalar(select(Plan).where(Plan.code == "free"))
        original = dict(plan.features or {})
    yield original
    with main_module.db.session() as session:
        plan = session.scalar(select(Plan).where(Plan.code == "free"))
        plan.features = original
        session.commit()


def set_free_features(features: dict) -> None:
    with main_module.db.session() as session:
        plan = session.scalar(select(Plan).where(Plan.code == "free"))
        plan.features = features
        session.commit()


def test_quota_check_exposes_active_limit(monkeypatch):
    account_id = fresh_account_id(monkeypatch, "plan-policy-limit")
    response = client.post(
        "/internal/quota/check",
        json={"account_id": account_id, "kind": "analysis"},
        headers=INTERNAL,
    )
    assert response.status_code == 200, response.text
    assert response.json()["active_limit"] == 1  # free plan seed


def test_feature_disabled_blocks_consume_and_check(monkeypatch, free_plan_features):
    account_id = fresh_account_id(monkeypatch, "plan-policy-gate")
    set_free_features({"screening": True, "analysis": False})

    consumed = client.post(
        "/internal/entitlements/consume",
        json={"account_id": account_id, "kind": "analysis"},
        headers=INTERNAL,
    )
    assert consumed.status_code == 403
    assert consumed.json()["code"] == "FEATURE_NOT_INCLUDED"
    assert consumed.json()["active_limit"] == 1

    checked = client.post(
        "/internal/quota/check",
        json={"account_id": account_id, "kind": "analysis"},
        headers=INTERNAL,
    )
    assert checked.status_code == 403
    assert checked.json()["code"] == "FEATURE_NOT_INCLUDED"

    # The other feature stays available (check is non-consuming).
    screening = client.post(
        "/internal/quota/check",
        json={"account_id": account_id, "kind": "screening"},
        headers=INTERNAL,
    )
    assert screening.status_code == 200, screening.text


def test_missing_feature_key_defaults_enabled(monkeypatch, free_plan_features):
    account_id = fresh_account_id(monkeypatch, "plan-policy-default")
    set_free_features({})
    checked = client.post(
        "/internal/quota/check",
        json={"account_id": account_id, "kind": "analysis"},
        headers=INTERNAL,
    )
    # Gate passes: quota state may still deny, but never with 403 gate code.
    assert checked.status_code == 200, checked.text
