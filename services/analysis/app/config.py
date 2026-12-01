from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    service_name: str = "quantik"
    database_url: str = ""
    internal_token: str = ""
    redis_url: str = "redis://localhost:6379/0"

    class Config:
        env_prefix = "QUANTIK_"
