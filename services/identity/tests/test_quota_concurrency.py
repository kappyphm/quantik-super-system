"""Quota counters change in one UPDATE, so interleaved requests keep every unit."""
from sqlalchemy import select

import app.main as main_module
from app.models import QuotaBucket


def _bucket(session, account_id: str, kind: str, date: str) -> QuotaBucket:
    return session.scalar(
        select(QuotaBucket).where(
            QuotaBucket.account_id == account_id, QuotaBucket.kind == kind, QuotaBucket.date == date
        )
    )


def test_interleaved_increments_are_not_lost():
    main_module.ensure_initialized()
    db = main_module.db
    with db.session() as setup:
        main_module.get_bucket(setup, "race-acc", "analysis", "2026-12-10")
        setup.commit()

    with db.session() as first, db.session() as second:
        a = _bucket(first, "race-acc", "analysis", "2026-12-10")
        b = _bucket(second, "race-acc", "analysis", "2026-12-10")
        assert a.used == b.used == 0  # both requests read the same starting count
        assert main_module.add_usage(first, a, 1, limit=10)
        first.commit()
        assert main_module.add_usage(second, b, 1, limit=10)
        second.commit()
        assert b.used == 2

    with db.session() as check:
        assert _bucket(check, "race-acc", "analysis", "2026-12-10").used == 2


def test_increment_stops_at_the_limit_even_with_a_stale_read():
    main_module.ensure_initialized()
    db = main_module.db
    with db.session() as setup:
        bucket = main_module.get_bucket(setup, "limit-acc", "analysis", "2026-12-10")
        bucket.used = 4
        setup.commit()

    with db.session() as first, db.session() as second:
        a = _bucket(first, "limit-acc", "analysis", "2026-12-10")
        b = _bucket(second, "limit-acc", "analysis", "2026-12-10")
        assert main_module.add_usage(first, a, 1, limit=5)
        first.commit()
        # The second request still holds used=4 but the limit is already reached.
        assert not main_module.add_usage(second, b, 1, limit=5)
        assert b.used == 5


def test_decrement_never_goes_below_zero():
    main_module.ensure_initialized()
    with main_module.db.session() as session:
        bucket = main_module.get_bucket(session, "refund-acc", "analysis", "2026-12-10")
        assert not main_module.add_usage(session, bucket, -1)
        assert bucket.used == 0


def test_get_bucket_reuses_a_bucket_created_concurrently():
    main_module.ensure_initialized()
    db = main_module.db
    with db.session() as first, db.session() as second:
        # second looked before first created the row, then tries to create it too.
        created = main_module.get_bucket(first, "create-acc", "screening", "2026-12-10")
        first.commit()
        original_scalar = second.scalar
        calls = {"n": 0}

        def stale_first_lookup(stmt, *args, **kwargs):
            calls["n"] += 1
            return None if calls["n"] == 1 else original_scalar(stmt, *args, **kwargs)

        second.scalar = stale_first_lookup
        bucket = main_module.get_bucket(second, "create-acc", "screening", "2026-12-10")
        assert bucket.id == created.id
