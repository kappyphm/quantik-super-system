"""Idempotent consume per reference: re-viewing a paid report is free."""
from fastapi.testclient import TestClient

import app.main as main_module

client = TestClient(main_module.app)
INTERNAL = {"X-Internal-Token": "test-internal-token"}


def fresh_account_id(monkeypatch, sub: str) -> str:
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


def test_consume_same_reference_charges_once(monkeypatch):
    account_id = fresh_account_id(monkeypatch, "consume-ref-once")
    payload = {"account_id": account_id, "kind": "screening", "reference": "run-1"}

    first = client.post("/internal/entitlements/consume", json=payload, headers=INTERNAL)
    assert first.status_code == 200, first.text
    assert first.json()["allowed"] is True
    assert first.json()["already_consumed"] is False
    assert first.json()["used"] == 1

    second = client.post("/internal/entitlements/consume", json=payload, headers=INTERNAL)
    assert second.status_code == 200, second.text
    assert second.json()["allowed"] is True
    assert second.json()["already_consumed"] is True
    assert second.json()["used"] == 1

    check = client.post("/internal/quota/check", json=payload, headers=INTERNAL)
    assert check.status_code == 200, check.text
    assert check.json()["already_consumed"] is True
    assert check.json()["used"] == 1

    other = client.post(
        "/internal/entitlements/consume",
        json={"account_id": account_id, "kind": "screening", "reference": "run-2"},
        headers=INTERNAL,
    )
    assert other.status_code == 200, other.text
    assert other.json()["already_consumed"] is False
    assert other.json()["used"] == 2
