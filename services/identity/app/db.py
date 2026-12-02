from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import Settings
from app.models import Base, Plan

# Plan policy values: Free is fixed by spec (analysis 5/day, screening 5, price 0).
# Pro price is 149000 VND per current pricing policy.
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
        "price_vnd": 149000,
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
        # Race guard for idempotent consume: one consume entry per
        # (account, kind, reference). create_all does not add this to
        # pre-existing tables, so create it explicitly when missing.
        try:
            with self.engine.begin() as conn:
                conn.exec_driver_sql(
                    "CREATE UNIQUE INDEX IF NOT EXISTS uq_usage_ledger_consume_ref "
                    "ON usage_ledger (account_id, quota_kind, ref_id) "
                    "WHERE entry_type = 'consume' AND ref_id IS NOT NULL"
                )
        except Exception:
            pass
        with self.session_factory() as session:
            for spec in SEED_PLANS:
                existing = session.scalar(select(Plan).where(Plan.code == spec["code"]))
                if existing is None:
                    session.add(Plan(**spec))
                elif existing.price_vnd == 199000 and spec["price_vnd"] == 149000:
                    # Rows seeded with the old placeholder price move to the
                    # current policy price; other admin-set prices stay.
                    existing.price_vnd = 149000
            session.commit()

    def session(self) -> Session:
        return self.session_factory()
