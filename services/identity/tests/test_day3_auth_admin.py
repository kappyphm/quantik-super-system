"""Day 3 completion tests: Google OAuth exchange, PayOS signature,
manual reconciliation and order cancellation."""
from fastapi.testclient import TestClient

import app.main as main_module

client = TestClient(main_module.app)
INTERNAL = {"X-Internal-Token": "test-internal-token"}


def demo_auth() -> dict:
    response = client.post("/api/v1/auth/demo/exchange", json={"code": "demo"})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def configure_google(monkeypatch):
    monkeypatch.setattr(main_module.settings, "google_client_id", "test-client-id")
    monkeypatch.setattr(main_module.settings, "google_client_secret", "test-secret")



def fresh_auth(monkeypatch, sub: str, email: str) -> dict:
    """Create an isolated account via the Google callback (mocked)."""
    configure_google(monkeypatch)
    monkeypatch.setattr(
        main_module, "google_exchange_code", lambda code: {"access_token": "tok"}
    )
    monkeypatch.setattr(
        main_module,
        "google_fetch_userinfo",
        lambda token: {"sub": sub, "email": email, "email_verified": True},
    )
    response = client.get("/api/v1/auth/google/callback?code=x")
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}

def test_google_start_configured_returns_url(monkeypatch):
    configure_google(monkeypatch)
    response = client.get("/api/v1/auth/google/start")
    assert response.status_code == 200
    url = response.json()["authorization_url"]
    assert url.startswith("https://accounts.google.com/o/oauth2/v2/auth?")
    assert "client_id=test-client-id" in url


def test_google_callback_creates_account_and_token(monkeypatch):
    configure_google(monkeypatch)
    monkeypatch.setattr(
        main_module, "google_exchange_code", lambda code: {"access_token": "tok"}
    )
    monkeypatch.setattr(
        main_module,
        "google_fetch_userinfo",
        lambda token: {
            "sub": "google-sub-day3-1",
            "email": "day3.user@example.com",
            "email_verified": True,
            "name": "Day Three",
        },
    )
    response = client.get("/api/v1/auth/google/callback?code=auth-code")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["account"]["email"] == "day3.user@example.com"
    assert body["account"]["is_demo"] is False
    me = client.get(
        "/api/v1/me", headers={"Authorization": f"Bearer {body['access_token']}"}
    )
    assert me.status_code == 200
    assert me.json()["account"]["id"] == body["account"]["id"]
    # Second login reuses the same account.
    again = client.get("/api/v1/auth/google/callback?code=auth-code")
    assert again.json()["account"]["id"] == body["account"]["id"]


def test_google_callback_missing_code_and_exchange_failure(monkeypatch):
    configure_google(monkeypatch)
    assert client.get("/api/v1/auth/google/callback").status_code == 400

    def boom(code):
        raise RuntimeError("google down")

    monkeypatch.setattr(main_module, "google_exchange_code", boom)
    failed = client.get("/api/v1/auth/google/callback?code=x")
    assert failed.status_code == 502
    assert failed.json()["code"] == "GOOGLE_EXCHANGE_FAILED"


def test_google_callback_unverified_email_rejected(monkeypatch):
    configure_google(monkeypatch)
    monkeypatch.setattr(
        main_module, "google_exchange_code", lambda code: {"access_token": "tok"}
    )
    monkeypatch.setattr(
        main_module,
        "google_fetch_userinfo",
        lambda token: {
            "sub": "google-sub-day3-2",
            "email": "unverified@example.com",
            "email_verified": False,
        },
    )
    response = client.get("/api/v1/auth/google/callback?code=x")
    assert response.status_code == 401


def test_admin_reconcile_grants_and_is_idempotent(monkeypatch):
    auth = fresh_auth(monkeypatch, "google-sub-admin-1", "admin.flow@example.com")
    created = client.post("/api/v1/orders", json={"plan_code": "pro"}, headers=auth)
    assert created.status_code == 201, created.text
    order = created.json()
    # Internal token required.
    assert client.post(f"/internal/orders/{order['id']}/reconcile", json={}).status_code == 401
    assert client.get("/internal/orders").status_code == 401
    done = client.post(
        f"/internal/orders/{order['id']}/reconcile",
        json={"reason": "manual check"},
        headers=INTERNAL,
    )
    assert done.status_code == 200, done.text
    assert done.json()["success"] is True
    assert done.json()["order"]["status"] == "paid"
    again = client.post(
        f"/internal/orders/{order['id']}/reconcile", json={}, headers=INTERNAL
    )
    assert again.json()["already_paid"] is True
    listed = client.get("/internal/orders?status=paid", headers=INTERNAL)
    assert listed.status_code == 200
    assert any(o["id"] == order["id"] for o in listed.json()["orders"])


def test_cancel_order_flow():
    auth = demo_auth()
    created = client.post("/api/v1/orders", json={"plan_code": "pro"}, headers=auth)
    order = created.json()
    cancelled = client.post(f"/api/v1/orders/{order['id']}/cancel", headers=auth)
    assert cancelled.status_code == 200, cancelled.text
    assert cancelled.json()["status"] == "cancelled"
    assert client.post(f"/api/v1/orders/{order['id']}/cancel", headers=auth).status_code == 409
    assert client.post(f"/api/v1/orders/{order['id']}/payos-link", headers=auth).status_code == 409


def test_payos_webhook_signature_verified(monkeypatch):
    auth = fresh_auth(monkeypatch, "google-sub-payos-1", "payos.flow@example.com")
    created = client.post("/api/v1/orders", json={"plan_code": "pro"}, headers=auth)
    order = created.json()
    monkeypatch.setattr(main_module.settings, "payos_checksum_key", "test-checksum")
    data = {"description": order["reference_code"], "orderCode": 123456}
    bad = client.post(
        "/api/v1/payments/payos/webhook",
        json={"code": "00", "data": data, "signature": "bad"},
    )
    assert bad.status_code == 400
    good_sig = main_module.payos_signature(data, "test-checksum")
    good = client.post(
        "/api/v1/payments/payos/webhook",
        json={"code": "00", "data": data, "signature": good_sig},
    )
    assert good.status_code == 200, good.text
    assert good.json()["success"] is True


def test_payos_webhook_confirmation_payload_with_nulls_and_unknown_order(monkeypatch):
    """PayOS signs null fields as empty strings and confirms webhook URLs
    with a sample order code that does not exist in our database."""
    import hashlib
    import hmac

    monkeypatch.setattr(main_module.settings, "payos_checksum_key", "test-checksum")
    data = {
        "orderCode": 987654321,
        "amount": 2000,
        "description": "payos-confirm-webhook",
        "accountNumber": None,
        "reference": None,
        "transactionDateTime": "2026-12-09 03:14:37",
        "currency": "VND",
        "paymentLinkId": "test-payment-link",
        "code": "00",
        "desc": "success",
        "counterAccountBankId": None,
        "counterAccountBankName": None,
        "counterAccountName": None,
        "counterAccountNumber": None,
        "virtualAccountName": None,
        "virtualAccountNumber": None,
    }
    raw = "&".join(
        f"{key}={'' if value is None else value}"
        for key, value in sorted(data.items())
    )
    signature = hmac.new(
        b"test-checksum", raw.encode(), hashlib.sha256
    ).hexdigest()

    bad = client.post(
        "/api/v1/payments/payos/webhook",
        json={"code": "00", "data": data, "signature": "bad"},
    )
    assert bad.status_code == 400

    confirmed = client.post(
        "/api/v1/payments/payos/webhook",
        json={"code": "00", "data": data, "signature": signature},
    )
    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json() == {"success": True}
