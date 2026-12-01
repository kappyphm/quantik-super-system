from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    service_name: str = "quantik"
    database_url: str = ""
    internal_token: str = ""
    redis_url: str = "redis://localhost:6379/0"
    environment: str = "development"

    identity_url: str = "http://identity:8000"

    jwt_public_key_path: str = ""
    jwt_public_key: str = ""
    jwt_issuer: str = "quantik-identity"
    jwt_audience: str = "quantik"

    cache_ttl_seconds: int = 1500
    lock_ttl_seconds: int = 1800
    # Run the pipeline inline instead of a background thread (tests/local).
    sync_jobs: bool = False
    # Minimum seconds between provider calls (rate-limit awareness).
    provider_min_interval_seconds: float = 1.0

    class Config:
        env_prefix = "QUANTIK_"

    def resolved_database_url(self) -> str:
        if self.database_url:
            return self.database_url
        return "sqlite:///./analysis.db"
