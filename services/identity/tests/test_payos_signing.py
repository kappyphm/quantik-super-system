import hashlib
import hmac

from app.config import Settings, clean_secret
from app.main import payos_signature


def test_link_signature_matches_documented_raw_string():
    key = "a" * 64
    payload = {
        "orderCode": 123,
        "amount": 149000,
        "description": "QTK123",
        "cancelUrl": "https://quantik.io.vn/account/orders",
        "returnUrl": "https://quantik.io.vn/account/orders",
    }
    raw = (
        "amount=149000&cancelUrl=https://quantik.io.vn/account/orders"
        "&description=QTK123&orderCode=123&returnUrl=https://quantik.io.vn/account/orders"
    )
    expected = hmac.new(key.encode(), raw.encode(), hashlib.sha256).hexdigest()
    assert payos_signature(payload, key) == expected


def test_clean_secret_strips_whitespace_and_quotes():
    assert clean_secret("  abc123\r\n") == "abc123"
    assert clean_secret('"abc123"') == "abc123"
    assert clean_secret("'abc123 '") == "abc123"
    assert clean_secret("") == ""


def test_checksum_key_from_env_is_cleaned(monkeypatch):
    monkeypatch.setenv("PAYOS_CHECKSUM_KEY", "deadbeef\r")
    assert Settings(payos_checksum_key="").payos_checksum_key_value() == "deadbeef"
