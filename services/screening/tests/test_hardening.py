"""Day 3 hardening tests: provider retries, env validation, readiness."""
import pytest
from fastapi.testclient import TestClient

import app.main as main_module
from app.config import Settings
from app.provider import RetryableProviderError, VnstockProvider


def test_provider_retries_non_auth_then_succeeds():
    sleeps: list[float] = []
    provider = VnstockProvider(
        min_interval_seconds=0, sleeper=lambda s: sleeps.append(s)
    )
    attempts = {"n": 0}

    def flaky():
        attempts["n"] += 1
        if attempts["n"] < 3:
            raise RuntimeError("connection reset")
        return "ok"

    assert provider._call(flaky) == "ok"
    assert attempts["n"] == 3
    assert sleeps == [1.0, 2.0]


def test_provider_auth_error_never_retries():
    provider = VnstockProvider(min_interval_seconds=0, sleeper=lambda s: None)
    attempts = {"n": 0}

    def auth_fail():
        attempts["n"] += 1
        raise RuntimeError("403 forbidden: bad api key")

    with pytest.raises(RetryableProviderError) as excinfo:
        provider._call(auth_fail)
    assert excinfo.value.code == "VNSTOCK_AUTH_ERROR"
    assert attempts["n"] == 1


def test_production_env_validation_fails_fast():
    settings = Settings(environment="production", database_url="", internal_token="", identity_url="")
    with pytest.raises(RuntimeError):
        settings.enforce_runtime_config()


def test_health_ready():
    client = TestClient(main_module.app)
    assert client.get("/health/live").json()["status"] == "ok"
    ready = client.get("/health/ready")
    assert ready.status_code == 200
    assert ready.json()["checks"]["database"] == "ok"
