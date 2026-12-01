from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)
INTERNAL = {"X-Internal-Token": "test-internal-token"}


def demo_token() -> tuple[str, str]:
    response = client.post("/api/v1/auth/demo/exchange", json={"code": "demo"})
    assert response.status_code == 200, response.text
    body = response.json()
    return body["access_token"], body["account"]["id"]


def test_demo_exchange_and_me():
    token, account_id = demo_token()
    response = client.get("/api/v1/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    body = response.json()
    assert body["account"]["id"] == account_id
    assert body["plan"]["code"] == "free"
    assert body["usage"]["analysis"]["limit"] == 5


def test_demo_code_invalid():
    response = client.post("/api/v1/auth/demo/exchange", json={"code": "wrong"})
    assert response.status_code == 401


def test_me_requires_valid_token():
    assert client.get("/api/v1/me").status_code == 401
    bad = client.get("/api/v1/me", headers={"Authorization": "Bearer not-a-jwt"})
    assert bad.status_code == 401


def test_plans_seeded():
    response = client.get("/api/v1/plans")
    assert response.status_code == 200
    codes = {p["code"]: p for p in response.json()["plans"]}
    assert codes["free"]["analysis_quota"] == 5
    assert codes["free"]["screening_quota"] == 5
    assert codes["free"]["price_vnd"] == 0
    assert "pro" in codes


def test_quota_consume_refund_and_exceeded():
    _, account_id = demo_token()
    # Free analysis quota is 5/day.
    for expected_remaining in (4, 3, 2, 1, 0):
        response = client.post(
            "/internal/entitlements/consume",
            json={"account_id": account_id, "kind": "analysis"},
            headers=INTERNAL,
        )
        assert response.status_code == 200, response.text
        assert response.json()["remaining"] == expected_remaining
    exceeded = client.post(
        "/internal/entitlements/consume",
        json={"account_id": account_id, "kind": "analysis"},
        headers=INTERNAL,
    )
    assert exceeded.status_code == 403
    assert exceeded.json()["code"] == "QUOTA_EXCEEDED"
    # Refund frees one slot.
    refund = client.post(
        "/internal/entitlements/refund",
        json={"account_id": account_id, "kind": "analysis"},
        headers=INTERNAL,
    )
    assert refund.status_code == 200
    assert refund.json()["refunded"] is True
    assert refund.json()["remaining"] == 1
    again = client.post(
        "/internal/entitlements/consume",
        json={"account_id": account_id, "kind": "analysis"},
        headers=INTERNAL,
    )
    assert again.status_code == 200
    assert again.json()["remaining"] == 0


def test_internal_token_required():
    _, account_id = demo_token()
    response = client.post(
        "/internal/entitlements/consume",
        json={"account_id": account_id, "kind": "analysis"},
    )
    assert response.status_code == 401


def test_order_and_webhook_grant_flow():
    token, _ = demo_token()
    auth = {"Authorization": f"Bearer {token}"}
    created = client.post("/api/v1/orders", json={"plan_code": "pro"}, headers=auth)
    assert created.status_code == 201, created.text
    order = created.json()
    assert order["status"] == "pending"
    assert order["amount_vnd"] > 0
    # PayOS not configured -> graceful response.
    link = client.post(f"/api/v1/orders/{order['id']}/payos-link", headers=auth)
    assert link.status_code == 200
    assert link.json() == {"checkout_url": None, "status": "payos_not_configured"}
    # Webhook (development, no checksum key) grants the subscription.
    webhook = client.post(
        "/api/v1/payments/payos/webhook",
        json={"code": "00", "data": {"description": order["reference_code"]}},
    )
    assert webhook.status_code == 200, webhook.text
    assert webhook.json()["success"] is True
    me = client.get("/api/v1/me", headers=auth).json()
    assert me["plan"]["code"] == "pro"
    assert me["usage"]["analysis"]["limit"] == 100
    fetched = client.get(f"/api/v1/orders/{order['id']}", headers=auth).json()
    assert fetched["status"] == "paid"


def test_google_start_not_configured():
    response = client.get("/api/v1/auth/google/start")
    assert response.status_code == 501
    assert response.json()["code"] == "GOOGLE_NOT_CONFIGURED"
