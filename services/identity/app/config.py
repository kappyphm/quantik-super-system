import os

from pydantic_settings import BaseSettings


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

    demo_code: str = "demo"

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

    def payos_client_id_value(self) -> str:
        return self.payos_client_id or os.environ.get("PAYOS_CLIENT_ID", "")

    def payos_api_key_value(self) -> str:
        return self.payos_api_key or os.environ.get("PAYOS_API_KEY", "")

    def payos_checksum_key_value(self) -> str:
        return self.payos_checksum_key or os.environ.get("PAYOS_CHECKSUM_KEY", "")

    def payos_configured(self) -> bool:
        return bool(
            self.payos_client_id_value()
            and self.payos_api_key_value()
            and self.payos_checksum_key_value()
        )

    def resolved_database_url(self) -> str:
        if self.database_url:
            return self.database_url
        return "sqlite:///./identity.db"
