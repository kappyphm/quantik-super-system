"""The account charged for screening reads comes only from a verified access token."""
from datetime import datetime, timedelta, timezone

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

import app.main as main_module
import app.pipeline as pipeline_module
import app.security as security_module
from tests.test_pipeline_api import FakeProvider

VICTIM = "victim-account"
CALLER = "caller-account"


def _keypair():
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    private_pem = key.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
    ).decode()
    public_pem = key.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    ).decode()
    return private_pem, public_pem


def _token(private_pem, sub=CALLER, **overrides):
    now = datetime.now(timezone.utc)
    claims = {"sub": sub, "iss": "quantik-identity", "aud": "quantik", "iat": now, "exp": now + timedelta(hours=1)}
    claims.update(overrides)
    return jwt.encode(claims, private_pem, algorithm="RS256")


@pytest.fixture()
def env(monkeypatch):
    private_pem, public_pem = _keypair()
    security_module._public_key.cache_clear()
    monkeypatch.setattr(main_module.settings, "jwt_public_key", public_pem)
    monkeypatch.setattr(pipeline_module, "VnstockProvider", lambda settings=None: FakeProvider())
    charged: list[str] = []
    checked: list[str] = []

    def fake_consume(account_id, settings=None, reference=None):
        charged.append(account_id)
        return True

    def fake_unlocked(account_id, settings=None, reference=None):
        checked.append(account_id)
        return False

    monkeypatch.setattr(main_module, "consume_screening", fake_consume)
    monkeypatch.setattr(main_module, "screening_unlocked", fake_unlocked)
    client = TestClient(main_module.app)
    resp = client.post(
        "/internal/screening/run",
        json={"slot": "PM", "symbols": ["AAA", "BBB"], "expected_session": "2026-03-01"},
        headers={"X-Internal-Token": "test-internal-token"},
    )
    assert resp.status_code == 200, resp.text
    yield client, resp.json()["run_id"], private_pem, charged, checked
    security_module._public_key.cache_clear()


@pytest.mark.parametrize("path", ["board", "results"])
def test_spoofed_account_header_is_ignored(env, path):
    client, run_id, private_pem, charged, _ = env
    resp = client.get(
        f"/api/v1/screenings/{run_id}/{path}",
        headers={"Authorization": f"Bearer {_token(private_pem)}", "X-Account-Id": VICTIM},
    )
    assert resp.status_code == 200, resp.text
    assert charged == [CALLER]


def test_spoofed_header_without_token_is_anonymous(env):
    client, run_id, _, charged, checked = env
    client.get("/api/v1/screenings/latest", params={"slot": "PM"}, headers={"X-Account-Id": VICTIM})
    client.get(f"/api/v1/screenings/{run_id}/board", headers={"X-Account-Id": VICTIM})
    assert checked == ["anonymous"]
    assert charged == ["anonymous"]


@pytest.mark.parametrize(
    "authorization",
    [
        "Bearer not-a-jwt",
        "Basic dXNlcjpwYXNz",
        "expired",
        "wrong-audience",
        "no-subject",
        "foreign-key",
    ],
)
def test_invalid_token_is_rejected_and_not_charged(env, authorization):
    client, run_id, private_pem, charged, _ = env
    if authorization == "expired":
        past = datetime.now(timezone.utc) - timedelta(hours=2)
        authorization = f"Bearer {_token(private_pem, iat=past, exp=past + timedelta(minutes=5))}"
    elif authorization == "wrong-audience":
        authorization = f"Bearer {_token(private_pem, aud='someone-else')}"
    elif authorization == "no-subject":
        authorization = f"Bearer {_token(private_pem, sub='')}"
    elif authorization == "foreign-key":
        authorization = f"Bearer {_token(_keypair()[0])}"
    resp = client.get(f"/api/v1/screenings/{run_id}/board", headers={"Authorization": authorization})
    assert resp.status_code == 401
    assert resp.json()["detail"]["code"] == "TOKEN_INVALID"
    assert charged == []
