"""Trial: Google accounts (new or existing) that sign in or refresh inside the
configured Vietnam date window get the trial plan once, for N weekdays."""
from datetime import datetime, timezone

from fastapi.testclient import TestClient

import app.main as main_module
from app.main import VN_TZ, trial_valid_until

client = TestClient(main_module.app)


def vn(y, m, d, h=10):
    return datetime(y, m, d, h, tzinfo=VN_TZ)


def login(monkeypatch, sub: str, email: str) -> dict:
    monkeypatch.setattr(main_module.settings, "google_client_id", "test-client-id")
    monkeypatch.setattr(main_module.settings, "google_client_secret", "test-secret")
    monkeypatch.setattr(main_module, "google_exchange_code", lambda code: {"access_token": "tok"})
    monkeypatch.setattr(
        main_module, "google_fetch_userinfo", lambda token: {"sub": sub, "email": email, "email_verified": True}
    )
    response = client.get("/api/v1/auth/google/callback?code=x")
    assert response.status_code == 200, response.text
    return response.json()


def me(token: str) -> dict:
    response = client.get("/api/v1/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200, response.text
    return response.json()


def open_window(monkeypatch, today: str):
    monkeypatch.setattr(main_module.settings, "signup_trial_from", today)
    monkeypatch.setattr(main_module.settings, "signup_trial_until", today)


def today_vn() -> str:
    return datetime.now(timezone.utc).astimezone(VN_TZ).date().isoformat()


def test_trial_counts_seven_weekdays_skipping_weekends():
    # Friday 11 Dec 2026: Fri, Mon..Fri is 6, Mon 21 is the 7th weekday.
    assert trial_valid_until(vn(2026, 12, 11), 7) == datetime(2026, 12, 22, tzinfo=VN_TZ)
    # Saturday start counts from Monday 14: Mon..Fri, Mon 21, Tue 22.
    assert trial_valid_until(vn(2026, 12, 12), 7) == datetime(2026, 12, 23, tzinfo=VN_TZ)
    # Late evening in Vietnam is still the same Vietnam day.
    assert trial_valid_until(vn(2026, 12, 11, 23), 1) == datetime(2026, 12, 12, tzinfo=VN_TZ)


def test_new_google_account_in_window_gets_pro_once(monkeypatch):
    open_window(monkeypatch, today_vn())
    body = login(monkeypatch, "trial-sub-1", "trial1@example.com")
    profile = me(body["access_token"])
    assert profile["plan"]["code"] == "pro"
    again = login(monkeypatch, "trial-sub-1", "trial1@example.com")
    assert me(again["access_token"])["plan"]["code"] == "pro"
    with main_module.db.session() as session:
        account = session.scalar(main_module.select(main_module.Account).where(main_module.Account.google_sub == "trial-sub-1"))
        subs = session.scalars(
            main_module.select(main_module.Subscription).where(main_module.Subscription.account_id == account.id)
        ).all()
    assert len(subs) == 1


def test_account_outside_window_stays_free(monkeypatch):
    monkeypatch.setattr(main_module.settings, "signup_trial_from", "2020-01-01")
    monkeypatch.setattr(main_module.settings, "signup_trial_until", "2020-01-02")
    body = login(monkeypatch, "trial-sub-2", "trial2@example.com")
    assert me(body["access_token"])["plan"]["code"] == "free"


def test_trial_off_when_dates_empty(monkeypatch):
    monkeypatch.setattr(main_module.settings, "signup_trial_from", "")
    monkeypatch.setattr(main_module.settings, "signup_trial_until", "")
    body = login(monkeypatch, "trial-sub-3", "trial3@example.com")
    assert me(body["access_token"])["plan"]["code"] == "free"


def test_existing_account_gets_trial_on_refresh_in_window(monkeypatch):
    monkeypatch.setattr(main_module.settings, "signup_trial_from", "")
    monkeypatch.setattr(main_module.settings, "signup_trial_until", "")
    body = login(monkeypatch, "trial-sub-4", "trial4@example.com")
    assert me(body["access_token"])["plan"]["code"] == "free"
    open_window(monkeypatch, today_vn())
    refreshed = client.post("/api/v1/auth/refresh", json={"refresh_token": body["refresh_token"]})
    assert refreshed.status_code == 200, refreshed.text
    assert me(refreshed.json()["access_token"])["plan"]["code"] == "pro"


def test_demo_account_never_gets_trial(monkeypatch):
    open_window(monkeypatch, today_vn())
    response = client.post("/api/v1/auth/demo/exchange", json={"code": "demo"})
    assert response.status_code == 200
    with main_module.db.session() as session:
        demo = session.scalar(main_module.select(main_module.Account).where(main_module.Account.email == "demo@quantik.local"))
        trial = session.scalar(
            main_module.select(main_module.UsageLedger).where(
                main_module.UsageLedger.account_id == demo.id, main_module.UsageLedger.ref_type == "signup_trial"
            )
        )
    assert trial is None
