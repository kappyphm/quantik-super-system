"""Public quant board: controlled promotion and the v2 read API."""
import json
import random
import re
from contextlib import contextmanager
from datetime import datetime, time, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

import app.main as main_module
from app.db import session_scope
from app.models import QuantBoardPublication, QuantPublishedBoard, QuantShadowPick, QuantShadowRun
from app.research import data as d
from app.research.model import VN_TZ
from tests.test_quant_shadow import DAYS, TODAY, Adapter, run as run_shadow_fixture

CONTRACT = json.loads(
    (Path(__file__).resolve().parents[3] / "packages/contracts/screening.openapi.json").read_text()
)
TOKEN = "test-internal-token"


def validate(instance, schema, path="$"):
    """Small JSON Schema subset used by the screening contract."""
    if "$ref" in schema:
        name = schema["$ref"].rsplit("/", 1)[-1]
        return validate(instance, CONTRACT["components"]["schemas"][name], path)
    if "anyOf" in schema:
        errors = []
        for option in schema["anyOf"]:
            try:
                validate(instance, option, path)
                return
            except AssertionError as exc:
                errors.append(str(exc))
        raise AssertionError(f"{path}: no anyOf branch matched: {errors}")
    types = schema.get("type")
    if types is not None:
        types = types if isinstance(types, list) else [types]
        checks = {
            "object": lambda v: isinstance(v, dict),
            "array": lambda v: isinstance(v, list),
            "string": lambda v: isinstance(v, str),
            "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
            "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
            "boolean": lambda v: isinstance(v, bool),
            "null": lambda v: v is None,
        }
        assert any(checks[t](instance) for t in types), f"{path}: {instance!r} is not {types}"
    if "enum" in schema:
        assert instance in schema["enum"], f"{path}: {instance!r} not in {schema['enum']}"
    if instance is None:
        return
    if isinstance(instance, (int, float)) and not isinstance(instance, bool):
        if "minimum" in schema:
            assert instance >= schema["minimum"], f"{path}: below minimum"
        if "maximum" in schema:
            assert instance <= schema["maximum"], f"{path}: above maximum"
    if isinstance(instance, str):
        if "pattern" in schema:
            assert re.search(schema["pattern"], instance), f"{path}: pattern mismatch"
        if schema.get("format") == "date-time":
            assert datetime.fromisoformat(instance).utcoffset() is not None, f"{path}: naive date-time"
        if schema.get("format") == "date":
            datetime.strptime(instance, "%Y-%m-%d")
    if isinstance(instance, dict):
        for key in schema.get("required", []):
            assert key in instance, f"{path}: missing {key}"
        for key, sub in schema.get("properties", {}).items():
            if key in instance:
                validate(instance[key], sub, f"{path}.{key}")
    if isinstance(instance, list):
        if "maxItems" in schema:
            assert len(instance) <= schema["maxItems"], f"{path}: too many items"
        for i, item in enumerate(instance):
            validate(item, schema.get("items", {}), f"{path}[{i}]")


class TrendingAdapter(Adapter):
    """Five persistent drift buckets, so the shadow board has Good picks with forecasts."""

    listing_coverage = d.POINT_IN_TIME

    def __init__(self, n=25):
        super().__init__(n)
        for k in range(n):
            rng, close, rows = random.Random(k), 20_000.0, []
            for day in DAYS:
                close *= 1 + (k % 5 - 2) * 0.001 + rng.gauss(0, 0.003)
                rows.append({"date": day.isoformat(), "open": close, "high": close * 1.005,
                             "low": close * 0.995, "close": close, "volume": 200_000})
            self.rows[f"S{k:02d}"] = rows


@pytest.fixture
def public(monkeypatch):
    monkeypatch.setattr(main_module.settings, "quant_public_enabled", True)


@pytest.fixture
def client():
    return TestClient(main_module.app)


DROP = object()


def fake_run(day_offset=0, slot="Q16", status="COMPLETED", meta=None, good=1, avoid=0):
    at = {"Q09": time(9), "Q12": time(12), "Q16": time(16)}[slot]
    cutoff = datetime.combine(TODAY + timedelta(days=day_offset), at, tzinfo=VN_TZ)
    run_meta = {
        "params": {"factor_version": "pit-v1", "risk_version": "r1", "horizon": 10, "roundtrip_cost": 0.004},
        "params_hash": "abc", "code_version": "test", "listing_coverage": d.POINT_IN_TIME,
        "fold_status": "READY", "data_watermark": cutoff.date().isoformat(),
        "pick_details": {"AAA": {"exchange": "HOSE", "drivers": [{"factor": "rs_20", "contribution": 0.01}]}},
    }
    for key, value in (meta or {}).items():
        if value is DROP:
            run_meta.pop(key)
        else:
            run_meta[key] = value
    with session_scope() as s:
        run = QuantShadowRun(slot=slot, cutoff_at=cutoff, status=status, meta=run_meta)
        s.add(run)
        s.flush()
        for board, count in (("GOOD", good), ("AVOID", avoid)):
            for rank in range(1, count + 1):
                symbol = "AAA" if (board, rank) == ("GOOD", 1) else f"{board[0]}{rank:02d}"
                s.add(QuantShadowPick(run_id=run.id, board=board, rank=rank, instrument_id=symbol,
                                      expected_net_return=0.02, lower_net_return=-0.01, upper_net_return=0.05,
                                      holder_risk=0.1))
        return run.id


def promote(client, run_id, token=TOKEN):
    return client.post("/internal/screening/quant/promote", json={"run_id": run_id},
                       headers={"x-internal-token": token})


def pointers():
    with session_scope() as s:
        return {p.slot: p.board_id for p in s.scalars(select(QuantPublishedBoard)).all()}


def test_promote_is_disabled_by_default(client):
    assert main_module.settings.quant_public_enabled is False
    resp = promote(client, fake_run())
    assert resp.status_code == 403
    assert resp.json()["detail"] == "QUANT_PUBLIC_DISABLED"
    assert pointers() == {}


def test_promote_rejects_wrong_token(client, public):
    resp = promote(client, fake_run(), token="wrong")
    assert resp.status_code == 401
    assert pointers() == {}


@pytest.mark.parametrize("status", ["RUNNING", "WAITING_DATA", "FAILED"])
def test_promote_requires_completed_run(client, public, status):
    resp = promote(client, fake_run(status=status))
    assert resp.status_code == 409
    assert resp.json()["detail"] == "SHADOW_RUN_NOT_COMPLETED"
    assert pointers() == {}
    assert promote(client, "missing").status_code == 404


@pytest.mark.parametrize("meta", [
    {"data_watermark": DROP},
    {"data_watermark": None},
    {"pick_details": DROP},
    {"listing_coverage": DROP},
    {"fold_status": DROP},
    {"fold_status": "NO_FORECAST"},
    {"fold_status": "INSUFFICIENT_HISTORY"},
])
def test_promote_rejects_incomplete_shadow_run(client, public, meta):
    run_id = fake_run(meta=meta)
    resp = promote(client, run_id)
    assert resp.status_code == 409
    assert resp.json()["detail"] == "SHADOW_RUN_INCOMPLETE"
    assert pointers() == {}
    with session_scope() as s:
        assert s.get(QuantBoardPublication, run_id) is None


def test_promote_rejects_current_only_universe(client, public):
    run_id = fake_run(meta={"listing_coverage": d.CURRENT_ONLY})
    resp = promote(client, run_id)
    assert resp.status_code == 409
    assert resp.json()["detail"] == "UNIVERSE_NOT_POINT_IN_TIME"
    assert pointers() == {}
    with session_scope() as s:
        assert s.get(QuantBoardPublication, run_id) is None


def test_real_current_only_shadow_run_cannot_be_promoted(client, public):
    summary = run_shadow_fixture()
    assert summary["status"] == "COMPLETED"
    resp = promote(client, summary["run_id"])
    assert resp.status_code == 409 and resp.json()["detail"] == "UNIVERSE_NOT_POINT_IN_TIME"
    assert pointers() == {}


def test_counts_match_capped_lists(client, public, monkeypatch):
    board_id = fake_run(good=7, avoid=6)
    assert promote(client, board_id).status_code == 200
    header = client.get("/api/v2/screenings/latest").json()["board"]
    assert header["good_count"] == 5 and header["avoid_count"] == 5
    monkeypatch.setattr(main_module, "consume_screening", lambda *a, **k: True)
    body = client.get(f"/api/v2/screenings/{board_id}").json()
    validate(body, {"$ref": "#/components/schemas/QuantBoard"})
    assert body["header"]["good_count"] == len(body["good"]) == 5
    assert body["header"]["avoid_count"] == len(body["avoid"]) == 5
    assert [p["rank"] for p in body["good"]] == [1, 2, 3, 4, 5]


def test_board_charges_after_session_closed(client, public, monkeypatch):
    board_id = fake_run()
    promote(client, board_id)
    open_sessions = []
    real_scope = main_module.session_scope

    @contextmanager
    def tracked(*a, **k):
        open_sessions.append(1)
        try:
            with real_scope(*a, **k) as session:
                yield session
        finally:
            open_sessions.pop()

    seen = []
    monkeypatch.setattr(main_module, "session_scope", tracked)
    monkeypatch.setattr(main_module, "consume_screening", lambda *a, **k: seen.append(len(open_sessions)) or True)
    assert client.get(f"/api/v2/screenings/{board_id}").status_code == 200
    assert seen == [0]


def test_pointer_only_moves_forward(client, public):
    today = fake_run(0)
    resp = promote(client, today)
    assert resp.status_code == 200 and sorted(resp.json()["pointers"]) == ["16", "LATEST"]
    assert pointers() == {"16": today, "LATEST": today}

    older = fake_run(-1)
    resp = promote(client, older)
    assert resp.status_code == 409 and resp.json()["detail"] == "POINTER_WOULD_REGRESS"
    assert pointers() == {"16": today, "LATEST": today}
    with session_scope() as s:
        assert s.get(QuantBoardPublication, older) is None

    # An earlier slot of the same day moves its own pointer but not LATEST.
    morning = fake_run(0, slot="Q09")
    resp = promote(client, morning)
    assert resp.status_code == 200 and resp.json()["pointers"] == ["09"]
    assert pointers() == {"09": morning, "16": today, "LATEST": today}

    later = fake_run(1)
    assert promote(client, later).status_code == 200
    assert pointers() == {"09": morning, "16": later, "LATEST": later}

    again = promote(client, later)
    assert again.status_code == 200 and again.json()["duplicate"] is True


def test_latest_and_board_match_contract(client, public, monkeypatch):
    board_id = fake_run()
    promote(client, board_id)
    monkeypatch.setattr(main_module, "screening_unlocked", lambda *a, **k: False)
    latest = client.get("/api/v2/screenings/latest")
    assert latest.status_code == 200
    validate(latest.json(), {"$ref": "#/components/schemas/QuantLatest"})
    header = latest.json()["board"]
    assert header["board_id"] == board_id and header["slot"] == "16"
    assert header["cutoff_at"].startswith(TODAY.isoformat() + "T16:00:00+07:00")
    assert header["good_count"] == 1 and header["avoid_count"] == 0

    assert client.get("/api/v2/screenings/latest?slot=16").json()["board"]["board_id"] == board_id
    assert client.get("/api/v2/screenings/latest?slot=09").json() == {"slot": "09", "board": None, "unlocked": False}
    assert client.get("/api/v2/screenings/latest?slot=AM").status_code == 422

    board = client.get(f"/api/v2/screenings/{board_id}")
    assert board.status_code == 200
    validate(board.json(), {"$ref": "#/components/schemas/QuantBoard"})
    assert board.json()["good"][0]["symbol"] == "AAA"
    assert board.json()["good"][0]["exchange"] == "HOSE"


def test_latest_does_not_consume_quota(client, public, monkeypatch):
    promote(client, fake_run())
    calls = []
    monkeypatch.setattr(main_module, "consume_screening", lambda *a, **k: calls.append(a) or True)
    monkeypatch.setattr(main_module, "screening_unlocked", lambda *a, **k: True)
    body = client.get("/api/v2/screenings/latest", headers={"x-account-id": "acc-1"}).json()
    assert body["unlocked"] is True
    assert calls == []


def test_board_consumes_quota_once_per_board(client, public, monkeypatch):
    board_id = fake_run()
    promote(client, board_id)
    charged: dict[tuple[str, str], int] = {}

    def consume(account_id, settings=None, reference=None):
        key = (account_id, reference)
        charged[key] = charged.get(key, 0) + 1
        return True

    monkeypatch.setattr(main_module, "consume_screening", consume)
    for _ in range(3):
        assert client.get(f"/api/v2/screenings/{board_id}", headers={"x-account-id": "acc-1"}).status_code == 200
    # Each read passes the board id as reference, so identity charges at most once per board.
    assert charged == {("acc-1", board_id): 3}

    monkeypatch.setattr(main_module, "consume_screening", lambda *a, **k: False)
    denied = client.get(f"/api/v2/screenings/{board_id}", headers={"x-account-id": "acc-2"})
    assert denied.status_code == 402 and denied.json()["detail"] == "SCREENING_QUOTA_EXCEEDED"


def test_board_404_when_not_published(client, public, monkeypatch):
    calls = []
    monkeypatch.setattr(main_module, "consume_screening", lambda *a, **k: calls.append(a) or True)
    shadow_only = fake_run()
    assert client.get(f"/api/v2/screenings/{shadow_only}").status_code == 404
    assert client.get("/api/v2/screenings/unknown-board").status_code == 404
    assert calls == []
    assert client.get("/api/v2/screenings/latest").json() == {"slot": "LATEST", "board": None, "unlocked": False}


def test_real_shadow_board_has_at_most_three_drivers(client, public, monkeypatch):
    summary = run_shadow_fixture(adapter=TrendingAdapter())
    assert summary["status"] == "COMPLETED" and summary["good"]
    assert pointers() == {}
    with session_scope() as s:
        assert s.scalars(select(QuantBoardPublication)).first() is None
        meta = s.get(QuantShadowRun, summary["run_id"]).meta
    assert meta["data_watermark"] == TODAY.isoformat()
    assert promote(client, summary["run_id"]).status_code == 200

    monkeypatch.setattr(main_module, "consume_screening", lambda *a, **k: True)
    body = client.get(f"/api/v2/screenings/{summary['run_id']}").json()
    validate(body, {"$ref": "#/components/schemas/QuantBoard"})
    assert [p["symbol"] for p in body["good"]] == summary["good"]
    for pick in body["good"] + body["avoid"]:
        assert len(pick["drivers"]) <= 3
        contributions = [abs(d["contribution"]) for d in pick["drivers"]]
        assert contributions == sorted(contributions, reverse=True)
        if pick["expected_net_return"] is None:
            assert pick["drivers"] == []
    assert body["good"] and all(len(p["drivers"]) == 3 for p in body["good"])
    assert all(p["exchange"] == "HOSE" for p in body["good"])


def test_shadow_never_touches_public_pointer(client, public):
    first = fake_run(-1)
    promote(client, first)
    before = pointers()
    summary = run_shadow_fixture()
    assert summary["status"] == "COMPLETED"
    assert pointers() == before == {"16": first, "LATEST": first}
    with session_scope() as s:
        assert s.get(QuantBoardPublication, summary["run_id"]) is None


def test_top_drivers_picks_largest_absolute_contributions():
    from app.research.factors import FACTOR_NAMES
    from app.research.shadow import top_drivers

    values = (0.001, -0.05, 0.02, 0.0, -0.03, 0.004, 0.0005)
    assert len(values) == len(FACTOR_NAMES)
    drivers = top_drivers(values)
    assert [d["factor"] for d in drivers] == ["return_5", "amihud_20", "volatility_20"]
    assert drivers[0]["contribution"] == -0.05
    assert top_drivers(()) == []


def test_contributions_are_coefficient_times_standardised_value():
    from app.research.model import FeatureObservation, RidgeModel

    cutoff = datetime.combine(TODAY, time(16), tzinfo=VN_TZ)
    model = RidgeModel(cutoff, (1.0, 0.0), (2.0, 0.5), 0.01, (0.03, -0.02), -0.02, 0.02, 30, 20)
    obs = FeatureObservation("AAA", cutoff, cutoff, (3.0, 0.25))
    assert model.contributions(obs) == pytest.approx((0.03, -0.01))
    forecast = model.predict(obs, as_of=cutoff, roundtrip_cost=0.004)
    assert forecast.expected_net_return == pytest.approx(0.01 + sum(model.contributions(obs)) - 0.004)
