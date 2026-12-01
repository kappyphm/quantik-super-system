from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    service_name: str = "quantik"
    database_url: str = ""
    internal_token: str = ""
    redis_url: str = "redis://localhost:6379/0"
    # Day 2 additions (all QUANTIK_-prefixed):
    environment: str = "development"
    identity_url: str = ""
    vnstock_api_key: str = ""
    screening_symbols: str = ""  # comma-separated fallback universe for smoke runs
    top_n: int = 70

    class Config:
        env_prefix = "QUANTIK_"


def get_settings() -> Settings:
    return Settings()
