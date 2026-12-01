"""Seed plan pricing: Pro is 149000 VND; rows seeded at the old 199000
placeholder move to 149000 on init, other admin-set prices stay."""
from sqlalchemy import select

import app.main as main_module
from app.models import Plan


def _plan(code: str) -> Plan:
    with main_module.db.session() as session:
        return session.scalar(select(Plan).where(Plan.code == code))


def test_seed_pro_price_is_149000():
    main_module.db.init()
    assert _plan("pro").price_vnd == 149000
    assert _plan("free").price_vnd == 0


def test_init_moves_placeholder_price_but_keeps_admin_price():
    main_module.db.init()
    with main_module.db.session() as session:
        plan = session.scalar(select(Plan).where(Plan.code == "pro"))
        plan.price_vnd = 199000
        session.commit()
    main_module.db.init()
    assert _plan("pro").price_vnd == 149000

    with main_module.db.session() as session:
        plan = session.scalar(select(Plan).where(Plan.code == "pro"))
        plan.price_vnd = 179000
        session.commit()
    main_module.db.init()
    assert _plan("pro").price_vnd == 179000

    with main_module.db.session() as session:
        plan = session.scalar(select(Plan).where(Plan.code == "pro"))
        plan.price_vnd = 149000
        session.commit()
