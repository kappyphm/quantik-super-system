"""Day 3 hardening tests: env validation, PayOS stub, readiness."""
import pytest
from fastapi.testclient import TestClient

import app.main as main_module
from app.config import Settings


def test_production_env_validation_fails_fast():
    settings = Settings(environment="production", database_url="", internal_token="")
    with pytest.raises(RuntimeError):
        settings.enforce_runtime_config()


def test_payos_not_configured_is_graceful_stub():
    settings = Settings()
    assert settings.payos_configured() is False


def test_health_ready_reports_payos_stub():
    client = TestClient(main_module.app)
    assert client.get("/health/live").json()["status"] == "ok"
    ready = client.get("/health/ready")
    assert ready.status_code == 200
    body = ready.json()
    assert body["checks"]["database"] == "ok"
    assert body["checks"]["payos"] in ("stub", "configured")
