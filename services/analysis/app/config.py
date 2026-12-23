import logging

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
    provider_max_retries: int = 2
    cors_origins: str = "http://localhost:8080,https://quantik.io.vn"
    rate_limit_per_minute: int = 300
    # Exchange holidays beyond 1/1, 30/4, 1/5, 2/9 (Tết, Giỗ Tổ, substitute days),
    # comma-separated ISO dates, updated every year from HOSE/HNX announcements.
    market_holidays: str = ""
    futures_cache_ttl_seconds: int = 1200
    futures_intraday_cache_ttl_seconds: int = 60
    # Exchanges on which the engine has been validated (decision 0028).
    weekly_exchanges: str = "HOSE,HNX"
    # Symbols compared with the reported one to find its group; one provider
    # call each per weekly report. Empty turns the peers block off.
    weekly_peer_symbols: str = (
        "ACB,ACV,BCM,BID,CMG,CTG,CTR,DCM,DGC,DIG,DPM,DXG,FPT,FRT,GAS,GMD,GVR,HCM,HDB,HPG,HSG,HVN,KBC,KDH,LPB,"
        "MBB,MSN,MWG,NKG,NLG,PC1,PHR,PLX,PNJ,POW,PVD,PVS,REE,SAB,SCS,SHB,SHS,SSI,STB,TCB,TPB,VCB,VCI,VGI,VHM,"
        "VIB,VIC,VJC,VND,VNM,VPB,VRE,VTP"
    )

    class Config:
        env_prefix = "QUANTIK_"


    def validate_runtime(self) -> list[str]:
        """Return configuration problems. Production must fail fast on these."""
        problems: list[str] = []
        if not self.database_url:
            problems.append("QUANTIK_DATABASE_URL is required")
        if not self.internal_token:
            problems.append("QUANTIK_INTERNAL_TOKEN is required")
        if not self.redis_url:
            problems.append("QUANTIK_REDIS_URL is required")
        if not self.identity_url:
            problems.append("QUANTIK_IDENTITY_URL is required")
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
        return "sqlite:///./analysis.db"
