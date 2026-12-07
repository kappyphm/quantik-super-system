import logging

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    service_name: str = "quantik"
    database_url: str = ""
    internal_token: str = ""
    redis_url: str = "redis://localhost:6379/0"
    # Day 2 additions (all QUANTIK_-prefixed):
    environment: str = "development"
    identity_url: str = "http://identity:8000"
    jwt_public_key_path: str = ""
    jwt_public_key: str = ""
    jwt_issuer: str = "quantik-identity"
    jwt_audience: str = "quantik"
    vnstock_api_key: str = ""
    screening_symbols: str = ""  # comma-separated fallback universe for smoke runs
    top_n: int = 70
    max_stale_sessions: int = 5  # FR-SCR-06: older data than this is not published
    cors_origins: str = "http://localhost:8080,https://quantik.io.vn"
    rate_limit_per_minute: int = 300
    provider_max_retries: int = 2
    screening_scheduler_enabled: bool = False
    market_holidays: str = ""  # comma-separated ISO dates announced by the exchanges
    quant_shadow_enabled: bool = False  # run the quant board at 09:00, 12:00, 16:00 without publishing
    quant_roundtrip_cost: float = 0.004  # fees, tax and slippage as a return fraction
    quant_training_days: int = 120  # trading days of daily cutoffs used to fit each shadow model
    publication_lag_minutes: int = 30  # assumed EOD publication lag after 15:00 close; re-validate per source

    class Config:
        env_prefix = "QUANTIK_"


    def validate_runtime(self) -> list[str]:
        """Return configuration problems. Production must fail fast on these."""
        problems: list[str] = []
        if not self.database_url:
            problems.append("QUANTIK_DATABASE_URL is required")
        if not self.internal_token:
            problems.append("QUANTIK_INTERNAL_TOKEN is required")
        if not self.identity_url:
            problems.append("QUANTIK_IDENTITY_URL is required")
        if not (self.jwt_public_key or self.jwt_public_key_path):
            problems.append("QUANTIK_JWT_PUBLIC_KEY or QUANTIK_JWT_PUBLIC_KEY_PATH is required")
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


def get_settings() -> Settings:
    return Settings()
