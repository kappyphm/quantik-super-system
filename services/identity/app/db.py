from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import Settings
from app.models import Base, Plan

# Plan policy values: Free is fixed by spec (analysis 5/day, screening 5, price 0).
# Pro numbers are placeholders with the spec fields; production policy values
# replace them before release.
SEED_PLANS = [
    {
        "code": "free",
        "name": "Free",
        "price_vnd": 0,
        "duration_days": 365,
        "analysis_quota": 5,
        "screening_quota": 5,
        "active_limit": 1,
        "features": {"screening": True, "analysis": True},
        "available": True,
    },
    {
        "code": "pro",
        "name": "Pro",
        "price_vnd": 199000,
        "duration_days": 30,
        "analysis_quota": 100,
        "screening_quota": 100,
        "active_limit": 3,
        "features": {"screening": True, "analysis": True},
        "available": True,
    },
]


def make_engine(settings: Settings):
    url = settings.resolved_database_url()
    kwargs: dict = {"future": True}
    if url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
        if url in ("sqlite://", "sqlite:///:memory:"):
            kwargs["poolclass"] = StaticPool
    return create_engine(url, **kwargs)


class Database:
    def __init__(self, settings: Settings):
        self.engine = make_engine(settings)
        self.session_factory = sessionmaker(bind=self.engine, expire_on_commit=False)

    def init(self) -> None:
        Base.metadata.create_all(self.engine)
        with self.session_factory() as session:
            for spec in SEED_PLANS:
                existing = session.scalar(select(Plan).where(Plan.code == spec["code"]))
                if existing is None:
                    session.add(Plan(**spec))
            session.commit()

    def session(self) -> Session:
        return self.session_factory()
