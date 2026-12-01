"""Google callback browser redirect: HTML clients get a 302 to the web
callback page with tokens in the URL fragment; API clients keep JSON."""
from urllib.parse import parse_qs, urlparse

from fastapi.testclient import TestClient

import app.main as main_module

client = TestClient(main_module.app, follow_redirects=False)
HTML = {"Accept": "text/html,application/xhtml+xml"}


def configure_google(monkeypatch, sub="google-sub-redirect-1", email="redirect.user@example.com"):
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
            "email": email,
            "email_verified": True,
            "name": "Redirect User",
        },
    )


def test_callback_html_redirects_to_web_callback_with_fragment_tokens(monkeypatch):
    configure_google(monkeypatch)
    response = client.get("/api/v1/auth/google/callback?code=auth-code", headers=HTML)
    assert response.status_code == 302, response.text
    location = response.headers["location"]
    parsed = urlparse(location)
    assert f"{parsed.scheme}://{parsed.netloc}{parsed.path}" == (
        "http://localhost:8080/login/callback"
    )
    fragment = parse_qs(parsed.fragment)
    assert fragment["access_token"][0]
    assert fragment["refresh_token"][0]
    assert fragment["expires_in"][0]
    assert fragment["account_id"][0]
    me = client.get(
        "/api/v1/me",
        headers={"Authorization": f"Bearer {fragment['access_token'][0]}"},
    )
    assert me.status_code == 200
    assert me.json()["account"]["id"] == fragment["account_id"][0]
    assert me.json()["account"]["email"] == "redirect.user@example.com"


def test_callback_json_when_format_json_or_no_html_accept(monkeypatch):
    configure_google(monkeypatch)
    by_format = client.get(
        "/api/v1/auth/google/callback?code=auth-code&format=json", headers=HTML
    )
    assert by_format.status_code == 200, by_format.text
    assert by_format.json()["access_token"]
    by_accept = client.get("/api/v1/auth/google/callback?code=auth-code")
    assert by_accept.status_code == 200, by_accept.text
    assert by_accept.json()["access_token"]


def test_callback_html_errors_redirect_to_login_with_error_code(monkeypatch):
    configure_google(monkeypatch)
    missing = client.get("/api/v1/auth/google/callback", headers=HTML)
    assert missing.status_code == 302
    assert missing.headers["location"] == (
        "http://localhost:8080/login?error=GOOGLE_CODE_MISSING"
    )

    def boom(code):
        raise RuntimeError("google down")

    monkeypatch.setattr(main_module, "google_exchange_code", boom)
    failed = client.get("/api/v1/auth/google/callback?code=x", headers=HTML)
    assert failed.status_code == 302
    assert failed.headers["location"] == (
        "http://localhost:8080/login?error=GOOGLE_EXCHANGE_FAILED"
    )
    failed_json = client.get("/api/v1/auth/google/callback?code=x")
    assert failed_json.status_code == 502
    assert failed_json.json()["code"] == "GOOGLE_EXCHANGE_FAILED"


def test_callback_html_not_configured_redirects_to_login(monkeypatch):
    monkeypatch.setattr(main_module.settings, "google_client_id", "")
    monkeypatch.setattr(main_module.settings, "google_client_secret", "")
    response = client.get("/api/v1/auth/google/callback?code=x", headers=HTML)
    assert response.status_code == 302
    assert response.headers["location"] == (
        "http://localhost:8080/login?error=GOOGLE_NOT_CONFIGURED"
    )
    json_response = client.get("/api/v1/auth/google/callback?code=x")
    assert json_response.status_code == 501
    assert json_response.json()["code"] == "GOOGLE_NOT_CONFIGURED"
