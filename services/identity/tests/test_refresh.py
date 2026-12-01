from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def _login() -> dict:
    response = client.post("/api/v1/auth/demo/exchange", json={"code": "demo"})
    assert response.status_code == 200, response.text
    return response.json()


def test_login_returns_refresh_token():
    body = _login()
    assert body["refresh_token"]
    assert body["refresh_expires_in"] > body["expires_in"]


def test_refresh_rotates_and_old_token_reuse_revokes_family():
    body = _login()
    old_refresh = body["refresh_token"]

    rotated = client.post("/api/v1/auth/refresh", json={"refresh_token": old_refresh})
    assert rotated.status_code == 200, rotated.text
    new_refresh = rotated.json()["refresh_token"]
    assert new_refresh != old_refresh
    assert rotated.json()["access_token"]

    # Reusing the rotated-out token is rejected and kills the family.
    reuse = client.post("/api/v1/auth/refresh", json={"refresh_token": old_refresh})
    assert reuse.status_code == 401
    assert reuse.json()["detail"]["code"] == "REFRESH_TOKEN_REUSED"

    family_dead = client.post("/api/v1/auth/refresh", json={"refresh_token": new_refresh})
    assert family_dead.status_code == 401


def test_logout_revokes_refresh_token():
    body = _login()
    refresh_token = body["refresh_token"]
    out = client.post("/api/v1/auth/logout", json={"refresh_token": refresh_token})
    assert out.status_code == 200
    after = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_token})
    assert after.status_code == 401


def test_refresh_rejects_unknown_token():
    response = client.post("/api/v1/auth/refresh", json={"refresh_token": "not-a-real-token"})
    assert response.status_code == 401
    assert response.json()["detail"]["code"] == "REFRESH_TOKEN_INVALID"
