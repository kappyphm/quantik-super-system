import logging
import os

from pydantic_settings import BaseSettings


def clean_secret(value: str) -> str:
    """Drop whitespace and wrapping quotes picked up when a key is pasted into .env."""
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        value = value[1:-1].strip()
    return value


class Settings(BaseSettings):
    service_name: str = "quantik"
    # QUANTIK_DATABASE_URL. Empty -> local sqlite fallback (dev/tests only).
    database_url: str = ""
    internal_token: str = ""
    redis_url: str = "redis://localhost:6379/0"
    environment: str = "development"

    # JWT RS256. Paths via QUANTIK_JWT_PRIVATE_KEY_PATH / QUANTIK_JWT_PUBLIC_KEY_PATH.
    # Empty -> resolve from /run/secrets (compose mount) or repo infra/secrets.
    jwt_private_key_path: str = ""
    jwt_public_key_path: str = ""
    # Inline PEM content override (tests / secret managers).
    jwt_private_key: str = ""
    jwt_public_key: str = ""
    jwt_issuer: str = "quantik-identity"
    jwt_audience: str = "quantik"
    access_token_ttl_seconds: int = 3600
    refresh_token_ttl_seconds: int = 2592000  # 30 days

    demo_code: str = "demo"

    # Trial: a Google account (new or existing) that signs in or refreshes its
    # session on these Vietnam dates (inclusive, YYYY-MM-DD) gets
    # `signup_trial_plan` once, for `signup_trial_weekdays` weekdays.
    # Empty dates turn the trial off; env vars override these defaults.
    signup_trial_from: str = "2026-12-11"
    signup_trial_until: str = "2026-12-12"
    signup_trial_plan: str = "pro"
    signup_trial_weekdays: int = 7
    cors_origins: str = "http://localhost:8080,https://quantik.io.vn"
    rate_limit_per_minute: int = 300

    # Google OAuth. Plain GOOGLE_* env is read as fallback in code because
    # pydantic-settings only maps the QUANTIK_ prefix.
    google_client_id: str = ""
    google_client_secret: str = ""
    google_redirect_uri: str = "http://localhost:8080/api/v1/auth/google/callback"

    # PayOS. Plain PAYOS_* env is read as fallback in code.
    payos_client_id: str = ""
    payos_api_key: str = ""
    payos_checksum_key: str = ""
    payos_base_url: str = "https://api-merchant.payos.vn"

    class Config:
        env_prefix = "QUANTIK_"

    def google_client_id_value(self) -> str:
        return self.google_client_id or os.environ.get("GOOGLE_CLIENT_ID", "")

    def google_client_secret_value(self) -> str:
        return self.google_client_secret or os.environ.get("GOOGLE_CLIENT_SECRET", "")

    def google_redirect_uri_value(self) -> str:
        return os.environ.get("GOOGLE_REDIRECT_URI", "") or self.google_redirect_uri

    def google_configured(self) -> bool:
        return bool(self.google_client_id_value() and self.google_client_secret_value())

    def payos_client_id_value(self) -> str:
        return clean_secret(self.payos_client_id or os.environ.get("PAYOS_CLIENT_ID", ""))

    def payos_api_key_value(self) -> str:
        return clean_secret(self.payos_api_key or os.environ.get("PAYOS_API_KEY", ""))

    def payos_checksum_key_value(self) -> str:
        return clean_secret(self.payos_checksum_key or os.environ.get("PAYOS_CHECKSUM_KEY", ""))

    def payos_configured(self) -> bool:
        return bool(
            self.payos_client_id_value()
            and self.payos_api_key_value()
            and self.payos_checksum_key_value()
        )


    def validate_runtime(self) -> list[str]:
        """Return configuration problems. Production must fail fast on these."""
        problems: list[str] = []
        if not self.database_url:
            problems.append("QUANTIK_DATABASE_URL is required")
        if not self.internal_token:
            problems.append("QUANTIK_INTERNAL_TOKEN is required")
        if not (self.jwt_private_key or self.jwt_private_key_path):
            problems.append("JWT private key is required")
        if not (self.jwt_public_key or self.jwt_public_key_path):
            problems.append("JWT public key is required")
        return problems

    def enforce_runtime_config(self) -> None:
        problems = self.validate_runtime()
        if problems and self.environment == "production":
            raise RuntimeError("invalid configuration: " + "; ".join(problems))
        if problems:
            logging.getLogger(__name__).warning(
                "configuration incomplete (allowed outside production): %s",
                "; ".join(problems),
            )

    def resolved_database_url(self) -> str:
        if self.database_url:
            return self.database_url
        return "sqlite:///./identity.db"
