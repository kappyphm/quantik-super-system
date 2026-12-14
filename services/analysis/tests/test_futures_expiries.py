"""Expiry calendar (ADR 0026): holiday file, schedule rules and GET /api/v1/futures/{underlying}/expiries."""
import json
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

import app.main as main_module
from app.futures.contracts import (FIXED_HOLIDAYS, HOLIDAY_FILE, ExpiryCalendar, HolidayBook, load_holiday_book)
from app.futures.data import contract_label
from app.futures.expiries import VN_TZ, expiry_schedule, parse_as_of

BOOK = load_holiday_book()
CAL = ExpiryCalendar(BOOK.days)
NOW = datetime(2026, 12, 14, 10, 0, tzinfo=VN_TZ)


def at(text: str) -> dict:
    return expiry_schedule("VN30", parse_as_of(text, NOW), CAL, BOOK.confirmed_years)


def rows(schedule: dict) -> dict:
    return {r["series"]: r for r in schedule["series"]}


class Plans:
    def __init__(self):
        self.code = "pro"

    def __call__(self, authorization):
        if self.code == "unavailable":
            from app.identity_client import IdentityUnavailable
            raise IdentityUnavailable("down")
        return self.code


@pytest.fixture()
def plans(monkeypatch):
    fake = Plans()
    monkeypatch.setattr(main_module, "PlanReader", lambda settings: fake)
    return fake


# --- holiday file ---------------------------------------------------------

def test_holiday_file_entries_are_weekdays_with_a_source():
    raw = json.loads(HOLIDAY_FILE.read_text(encoding="utf-8"))
    for year, entry in raw.items():
        assert entry["source"].strip(), year
        assert isinstance(entry["confirmed"], bool)
        for item in entry["days"]:
            day = date.fromisoformat(item)
            assert day.year == int(year)
            assert day.weekday() < 5, item
            assert (day.month, day.day) not in FIXED_HOLIDAYS, item


def test_confirmed_year_needs_a_source(tmp_path: Path):
    bad = tmp_path / "h.json"
    bad.write_text(json.dumps({"2030": {"confirmed": True, "source": "", "days": []}}))
    with pytest.raises(ValueError):
        load_holiday_book(bad)


def test_day_filed_under_the_wrong_year_is_rejected(tmp_path: Path):
    bad = tmp_path / "h.json"
    bad.write_text(json.dumps({"2030": {"confirmed": False, "source": "x", "days": ["2031-01-02"]}}))
    with pytest.raises(ValueError):
        load_holiday_book(bad)


def test_env_days_are_added_but_never_confirm_a_year(tmp_path: Path):
    path = tmp_path / "h.json"
    path.write_text(json.dumps({"2030": {"confirmed": True, "source": "TB 1/TB-SGDHN", "days": []}}))
    book = load_holiday_book(path, extra=frozenset({date(2031, 1, 2)}))
    assert book.days == frozenset({date(2031, 1, 2)})
    assert book.confirmed_years == frozenset({2030})


# --- schedule rules -------------------------------------------------------

def test_tet_2026_moves_february_expiry_back():
    r = rows(at("2026-02-01"))
    assert r["F1M"]["last_trading_day"] == "2026-02-13"
    assert r["F1M"]["settlement_date"] == "2026-02-23"
    assert [r[k]["last_trading_day"] for k in ("F2M", "F1Q", "F2Q")] == ["2026-03-19", "2026-06-18", "2026-09-17"]
    assert rows(at("2026-02-14"))["F1M"]["last_trading_day"] == "2026-03-19"


def test_last_trading_day_states_around_the_close():
    before = rows(at("2026-12-17T14:44:00+07:00"))
    assert before["F1M"]["last_trading_day"] == "2026-12-17"
    assert before["F1M"]["state"] == "LAST_TRADING_DAY"
    assert before["F1M"]["sessions_to_last_trading_day"] == 1

    after = rows(at("2026-12-17T14:45:00+07:00"))
    assert after["F1M"]["last_trading_day"] == "2026-12-17"
    assert after["F1M"]["state"] == "CLOSED_PENDING_SETTLEMENT"
    assert after["F1M"]["settlement_date"] == "2026-12-18"
    assert after["F1M"]["sessions_to_last_trading_day"] == 0
    assert after["F2M"]["last_trading_day"] == "2027-01-21" and after["F2M"]["state"] == "TRADING"

    next_day = rows(at("2026-12-18"))
    assert next_day["F1M"]["last_trading_day"] == "2027-01-21"
    assert next_day["F2M"]["last_trading_day"] == "2027-02-18"


def test_sessions_and_days_left_count_from_the_moment_asked():
    sunday = rows(at("2026-12-13T20:00:00+07:00"))["F1M"]
    assert sunday["days_to_last_trading_day"] == 4 and sunday["sessions_to_last_trading_day"] == 4
    monday_open = rows(at("2026-12-14T09:00:00+07:00"))["F1M"]
    monday_closed = rows(at("2026-12-14T15:00:00+07:00"))["F1M"]
    assert monday_open["sessions_to_last_trading_day"] == 4
    assert monday_closed["sessions_to_last_trading_day"] == 3


def test_utc_input_is_read_in_vietnam_time():
    # 08:00 UTC is 15:00 in Vietnam, after the close of the last trading day.
    assert rows(at("2026-12-17T08:00:00Z"))["F1M"]["state"] == "CLOSED_PENDING_SETTLEMENT"


def test_giỗ_tổ_2027_moves_the_april_settlement_only():
    april = rows(at("2027-04-01"))["F1M"]
    assert april["last_trading_day"] == "2027-04-15"
    assert april["settlement_date"] == "2027-04-19"


def test_unconfirmed_years_are_reported():
    schedule = at("2026-12-14")
    assert schedule["calendar_status"] == "UNCONFIRMED"
    assert not any(r["holidays_confirmed"] for r in schedule["series"])
    confirmed = expiry_schedule("VN30", parse_as_of("2026-12-14", NOW), CAL, frozenset({2026, 2027}))
    assert confirmed["calendar_status"] == "CONFIRMED"


def test_front_series_matches_price_series_labels_every_trading_day():
    day = date(2025, 1, 1)
    while day <= date(2027, 12, 31):
        if CAL.is_trading_day(day):
            front = rows(expiry_schedule("VN30", datetime(day.year, day.month, day.day, 10, tzinfo=VN_TZ),
                                         CAL, BOOK.confirmed_years))["F1M"]
            assert contract_label("VN30", day, CAL).endswith(front["contract_month"]), day
        day += timedelta(days=1)


@pytest.mark.parametrize("raw", ["not-a-date", "2016-06-01", "2028-01-03", "2026-13-01"])
def test_as_of_outside_range_or_unreadable(raw):
    with pytest.raises(ValueError):
        parse_as_of(raw, NOW)


def test_schedule_without_holiday_file_still_works():
    plain = expiry_schedule("VN100", NOW, ExpiryCalendar(), HolidayBook(frozenset(), frozenset()).confirmed_years)
    assert plain["underlying"] == "VN100" and len(plain["series"]) == 4


# --- HTTP ---------------------------------------------------------------

def test_endpoint_returns_schedule_without_quota(plans, make_client):
    ctx = make_client()
    c, h = ctx["client"], ctx["headers"]
    resp = c.get("/api/v1/futures/vn100/expiries?as_of=2026-12-17T14:45:00%2B07:00", headers=h)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["underlying"] == "VN100" and body["session_close"] == "14:45"
    assert [r["series"] for r in body["series"]] == ["F1M", "F2M", "F1Q", "F2Q"]
    assert body["series"][0]["state"] == "CLOSED_PENDING_SETTLEMENT"
    assert ctx["identity"].consume_calls == []


def test_endpoint_matches_the_contract(plans, make_client):
    spec = json.loads((Path(__file__).resolve().parents[3] / "packages/contracts/analysis.openapi.json").read_text())
    assert "/api/v1/futures/{underlying}/expiries" in spec["paths"]
    schemas = spec["components"]["schemas"]
    ctx = make_client()
    body = ctx["client"].get("/api/v1/futures/VN30/expiries", headers=ctx["headers"]).json()

    def check(value, name):
        schema = schemas[name]
        assert set(schema["required"]) <= set(value) <= set(schema["properties"]), name

    check(body, "FuturesExpiries")
    for row in body["series"]:
        check(row, "FuturesExpiry")
        assert row["state"] in schemas["FuturesExpiry"]["properties"]["state"]["enum"]


def test_endpoint_errors(plans, make_client):
    ctx = make_client()
    c, h = ctx["client"], ctx["headers"]
    assert c.get("/api/v1/futures/VN30/expiries").status_code == 401
    assert c.get("/api/v1/futures/VN50/expiries", headers=h).json()["code"] == "UNKNOWN_UNDERLYING"
    bad = c.get("/api/v1/futures/VN30/expiries?as_of=yesterday", headers=h)
    assert bad.status_code == 422 and bad.json()["code"] == "INVALID_AS_OF"
    plans.code = "free"
    denied = c.get("/api/v1/futures/VN30/expiries", headers=h)
    assert denied.status_code == 403 and denied.json()["code"] == "PLAN_REQUIRED"
    plans.code = "unavailable"
    assert c.get("/api/v1/futures/VN30/expiries", headers=h).status_code == 503
    assert ctx["identity"].consume_calls == []
