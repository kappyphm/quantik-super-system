"""Buying again while a paid term is running queues the new term behind it (ADR 0031)."""
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

import app.main as main_module
from app.main import as_utc
from app.models import Account, Order, Plan, Subscription, UsageLedger

client = TestClient(main_module.app)
INTERNAL = {"X-Internal-Token": "test-internal-token"}
DAY = timedelta(days=1)


@pytest.fixture()
def buyer():
    main_module.ensure_initialized()
    with main_module.db.session() as session:
        account = Account(email=f"{uuid4()}@example.com", display_name="Buyer")
        session.add(account)
        session.commit()
        token = main_module.token_response(session, account)["access_token"]
        return {"id": account.id, "headers": {"Authorization": f"Bearer {token}"}}


def order(buyer, plan="pro") -> dict:
    response = client.post("/api/v1/orders", json={"plan_code": plan}, headers=buyer["headers"])
    assert response.status_code == 201, response.text
    return response.json()


def reconcile(order_id: str) -> dict:
    response = client.post(f"/internal/orders/{order_id}/reconcile", json={}, headers=INTERNAL)
    assert response.status_code == 200, response.text
    return response.json()


def buy(buyer, plan="pro") -> dict:
    return reconcile(order(buyer, plan)["id"])


def me(buyer) -> dict:
    return client.get("/api/v1/me", headers=buyer["headers"]).json()


def access_days(buyer) -> float:
    until = datetime.fromisoformat(me(buyer)["subscription"]["valid_until"])
    return (until - datetime.now(timezone.utc)) / DAY


def terms(buyer) -> list[tuple[datetime, datetime]]:
    with main_module.db.session() as session:
        rows = session.scalars(
            select(Subscription).where(Subscription.account_id == buyer["id"]).order_by(Subscription.valid_from)
        ).all()
        return [(as_utc(r.valid_from), as_utc(r.valid_until)) for r in rows]


def add_term(buyer, start: datetime, end: datetime, plan="pro") -> None:
    with main_module.db.session() as session:
        row = session.scalar(select(Plan).where(Plan.code == plan))
        session.add(
            Subscription(account_id=buyer["id"], plan_id=row.id, plan_code=plan, status="active", valid_from=start, valid_until=end)
        )
        session.commit()


def test_first_purchase_lasts_one_term(buyer):
    buy(buyer)
    assert access_days(buyer) == pytest.approx(30, abs=0.01)


def test_second_purchase_starts_when_the_first_ends(buyer):
    buy(buyer)
    buy(buyer)
    first, second = terms(buyer)
    assert second[0] == first[1]
    assert access_days(buyer) == pytest.approx(60, abs=0.01)
    assert me(buyer)["usage"]["analysis"]["limit"] == 100


def test_purchase_during_a_trial_keeps_the_trial_days(buyer):
    now = datetime.now(timezone.utc)
    add_term(buyer, now - 2 * DAY, now + 5 * DAY)
    buy(buyer)
    assert access_days(buyer) == pytest.approx(35, abs=0.01)


def test_purchase_after_expiry_starts_now(buyer):
    now = datetime.now(timezone.utc)
    add_term(buyer, now - 40 * DAY, now - 10 * DAY)
    buy(buyer)
    assert access_days(buyer) == pytest.approx(30, abs=0.01)


def test_free_term_neither_delays_nor_hides_the_paid_plan(buyer):
    buy(buyer, "free")
    assert me(buyer)["plan"]["code"] == "free"
    buy(buyer)
    profile = me(buyer)
    assert profile["plan"]["code"] == "pro"
    assert access_days(buyer) == pytest.approx(30, abs=0.01)


def test_a_term_that_has_not_started_gives_no_access(buyer):
    now = datetime.now(timezone.utc)
    add_term(buyer, now + 3 * DAY, now + 33 * DAY)
    profile = me(buyer)
    assert profile["plan"]["code"] == "free"
    assert profile["subscription"] is None


def test_settling_an_order_twice_grants_once(buyer):
    item = order(buyer)
    assert reconcile(item["id"])["already_paid"] is False
    assert reconcile(item["id"])["already_paid"] is True
    assert len(terms(buyer)) == 1


def test_an_order_settled_while_waiting_for_the_lock_is_not_granted_again(buyer, monkeypatch):
    item = order(buyer)
    real_lock = main_module.lock_account

    def other_request_wins(session, account_id):
        monkeypatch.setattr(main_module, "lock_account", real_lock)
        with main_module.db.session() as other:
            assert main_module.settle_order(other, other.get(Order, item["id"])) is not None
            other.commit()
        real_lock(session, account_id)

    monkeypatch.setattr(main_module, "lock_account", other_request_wins)
    assert reconcile(item["id"])["already_paid"] is True
    assert len(terms(buyer)) == 1
    with main_module.db.session() as session:
        grants = session.scalars(select(UsageLedger).where(UsageLedger.ref_id == item["id"])).all()
    assert len(grants) == 1
