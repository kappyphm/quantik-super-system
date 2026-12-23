import json
import math
import random
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

from app import market
from app.config import Settings
from app.market import MarketDataError
from app.weekly import context, measure
from app.weekly.measure import WeeklyError
from app.weekly.run import Sources, build_weekly, compute, last_closed_friday, load

CONTRACT = json.loads((Path(__file__).resolve().parents[3] / "packages/contracts/analysis.openapi.json").read_text())
NOW = datetime(2026, 12, 21, 3, 0, tzinfo=timezone.utc)
END = date(2026, 12, 21)
PEERS = [f"P{i:02d}" for i in range(24)]


def sessions(count: int, end: date = END) -> list[str]:
    out, day = [], end
    while len(out) < count:
        if day.weekday() < 5:
            out.append(day.isoformat())
        day -= timedelta(days=1)
    return out[::-1]


def bars_from(days: list[str], returns: list[float], start: float, seed: int) -> list[dict]:
    rng, price, out = random.Random(seed), start, []
    for day, r in zip(days, returns):
        opened, price = price, price * (1 + r)
        out.append({"date": day, "open": round(opened, 4), "high": round(max(opened, price) * 1.004, 4),
                    "low": round(min(opened, price) * 0.996, 4), "close": round(price, 4),
                    "volume": float(rng.randint(800_000, 1_600_000))})
    return out


def world(count: int = 1500) -> dict[str, list[dict]]:
    """VNINDEX, one symbol whose own part is shared with five peers, and
    unrelated symbols. Prices are in thousand VND as DNSE sends them."""
    rng, days = random.Random(7), sessions(count)
    index = [rng.gauss(0.0003, 0.008) for _ in days]
    shared = [rng.gauss(0, 0.010) for _ in days]
    data = {"VNINDEX": bars_from(days, index, 1200.0, 1)}

    def member(weight: float) -> list[float]:
        return [max(-0.065, min(0.065, m + weight * g + rng.gauss(0, 0.007))) for m, g in zip(index, shared)]

    data["FPT"] = bars_from(days, member(1.0), 60.0, 2)
    for i, symbol in enumerate(PEERS):
        data[symbol] = bars_from(days[-300:], member(1.0 if i < 5 else 0.0)[-300:], 20.0, 10 + i)
    return data


DATA = world()


def sources(data=None, exchange="HOSE", fail=(), calls=None) -> Sources:
    data = DATA if data is None else data

    def fetch(symbol: str, start: date) -> list[dict]:
        if calls is not None:
            calls.append(symbol)
        if symbol in fail:
            raise MarketDataError("PROVIDER_ERROR", symbol)
        return [b for b in data[symbol] if b["date"] >= start.isoformat()]

    return Sources(fetch, fetch, lambda: {"FPT": exchange, **{s: "HOSE" for s in PEERS}})


def settings(**kwargs) -> Settings:
    return Settings(weekly_peer_symbols=",".join(PEERS), **kwargs)


@pytest.fixture(scope="module")
def report() -> dict:
    return build_weekly("FPT", NOW, settings(), sources())


def problems(value, schema: dict, path: str) -> list[str]:
    """Mismatches between a value and its contract schema, undeclared keys included."""
    if "$ref" in schema:
        return problems(value, CONTRACT["components"]["schemas"][schema["$ref"].rsplit("/", 1)[1]], path)
    if "oneOf" in schema:
        return [] if value is None else problems(value, schema["oneOf"][0], path)
    kinds = schema.get("type", [])
    kinds = [kinds] if isinstance(kinds, str) else kinds
    actual = ("null" if value is None else "boolean" if isinstance(value, bool) else "integer" if isinstance(value, int)
              else "number" if isinstance(value, float) else "string" if isinstance(value, str)
              else "array" if isinstance(value, list) else "object")
    if kinds and actual not in kinds and not (actual == "integer" and "number" in kinds):
        return [f"{path}: {actual} is not {kinds}"]
    out = []
    if "enum" in schema and value not in schema["enum"] or "const" in schema and value != schema["const"]:
        out.append(f"{path}: unexpected {value!r}")
    if actual == "array":
        if not schema.get("minItems", 0) <= len(value) <= schema.get("maxItems", math.inf):
            out.append(f"{path}: {len(value)} items")
        out += [e for i, v in enumerate(value) for e in problems(v, schema.get("items", {}), f"{path}[{i}]")]
    if actual == "object" and "properties" in schema:
        declared = schema["properties"]
        out += [f"{path}.{k}: missing" for k in schema.get("required", []) if k not in value]
        out += [f"{path}.{k}: undeclared" for k in value if k not in declared]
        out += [e for k, v in value.items() if k in declared for e in problems(v, declared[k], f"{path}.{k}")]
    return out


def test_report_matches_contract(report):
    assert problems(report["weekly"], {"$ref": "#/components/schemas/WeeklyReport"}, "weekly") == []
    assert set(report) <= set(CONTRACT["components"]["schemas"]["AnalysisReport"]["properties"])
    json.dumps(report, allow_nan=False)


def test_week_closes_on_friday_after_the_session():
    vn = timezone(timedelta(hours=7))
    assert last_closed_friday(datetime(2026, 12, 18, 15, 29, tzinfo=vn)) == date(2026, 12, 11)
    assert last_closed_friday(datetime(2026, 12, 18, 15, 30, tzinfo=vn)) == date(2026, 12, 18)
    assert last_closed_friday(datetime(2026, 12, 20, 9, 0, tzinfo=vn)) == date(2026, 12, 18)
    # Thursday evening UTC is already Friday morning in Vietnam: still open.
    assert last_closed_friday(datetime(2026, 12, 17, 23, 0, tzinfo=timezone.utc)) == date(2026, 12, 11)


def test_cutoff_ignores_sessions_after_the_week(report):
    assert DATA["FPT"][-1]["date"] == "2026-12-21"
    assert report["last_session"] == "2026-12-18"
    assert report["weekly"]["week"] == "2026-W51"
    assert report["weekly"]["history"][-1]["last_session"] == "2026-12-18"
    assert report["weekly"]["previous"]["last_session"] == "2026-12-11"


def test_blocks_agree_with_the_engine_output(report):
    deep, weekly = report["deep"], report["weekly"]
    change, sim, grid = weekly["change"], deep["simulation_risk"], weekly["plan_grid"]
    assert change["score_delta"] == pytest.approx(deep["final_score"]["score"] - weekly["previous"]["score"], abs=1e-6)
    assert sum(change["factor_points"].values()) + change["market_points"] == pytest.approx(change["score_delta"], abs=0.05)
    assert weekly["history"][-1]["score"] == report["final_score"]
    assert weekly["cone"][-1]["p05"] == pytest.approx(sim["return_p05"], abs=2e-4)
    assert weekly["cone"][-1]["p95"] == pytest.approx(sim["return_p95"], abs=2e-4)
    best = grid["net_expectancy_atr"][grid["best"]["stop_index"]][grid["best"]["target_index"]]
    assert best == pytest.approx(deep["trade_plan"]["expectancy_net_atr"], abs=2e-3)
    assert best == max(v for row in grid["net_expectancy_atr"] for v in row)
    assert sum(x["share"] for x in weekly["scenarios"]["rank_shares"]) == pytest.approx(1, abs=1e-4)
    # Money is VND although the bars came in thousand VND.
    assert deep["trade_plan"]["entry"] == pytest.approx(DATA["FPT"][-2]["close"] * 1000)
    assert 0.5 < weekly["relative"]["weeks"][-1]["traded_value_ratio"] < 2


def test_history_uses_only_what_was_known_then(report):
    cut = [b for b in DATA["FPT"] if b["date"] <= "2026-11-20"]
    data = {**DATA, "FPT": cut, "VNINDEX": [b for b in DATA["VNINDEX"] if b["date"] <= "2026-11-20"]}
    earlier = build_weekly("FPT", datetime(2026, 11, 21, tzinfo=timezone.utc), settings(), sources(data))
    point = next(p for p in report["weekly"]["history"] if p["last_session"] == "2026-11-20")
    assert earlier["final_score"] == point["score"]
    assert earlier["deep"]["simulation_risk"]["return_p05"] == point["band_p05"]
    assert earlier["deep"]["data_quality"]["deductions"] == []
    closes = {b["date"]: b["close"] for b in DATA["FPT"]}
    assert point["realized_return"] == pytest.approx(closes["2026-12-04"] / closes["2026-11-20"] - 1, abs=1e-6)
    assert [p["realized_return"] for p in report["weekly"]["history"][-2:]] == [None, None]


def test_peers_finds_the_related_group(report):
    peers = report["weekly"]["peers"]
    assert {m["symbol"] for m in peers["members"] if m["in_group"]} == set(PEERS[:5])
    assert peers["held"] is True
    assert peers["universe_count"] == len(PEERS)
    assert peers["market_share"] + peers["group_share"] + peers["own_share"] == pytest.approx(1, abs=1e-5)


def test_no_prices_or_volumes_in_the_weekly_block(report):
    raw = {round(b[f], 4) for b in DATA["FPT"][-300:] for f in ("open", "high", "low", "close")}
    raw |= {b["volume"] for b in DATA["FPT"][-300:]} | {round(v * 1000, 1) for v in raw}
    found = []

    def walk(x):
        if isinstance(x, dict):
            assert not {"open", "high", "low", "close", "volume", "bars"} & set(x)
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
        elif isinstance(x, float) and x in raw:
            found.append(x)

    walk({k: v for k, v in report["weekly"].items() if k != "narrative"})
    assert found == []


def test_same_input_gives_the_same_report(report):
    again = build_weekly("FPT", NOW, settings(), sources())
    assert again["weekly"] == report["weekly"]
    assert again["deep"] == report["deep"]


def test_short_history_drops_patterns_and_its_text():
    data = {**DATA, "FPT": DATA["FPT"][-300:]}
    weekly = build_weekly("FPT", NOW, settings(), sources(data))["weekly"]
    assert weekly["patterns"] is None
    assert "patterns" not in [n["section"] for n in weekly["narrative"]]
    assert problems(weekly, {"$ref": "#/components/schemas/WeeklyReport"}, "weekly") == []


def test_newly_eligible_symbol_has_no_graded_week():
    data = {**DATA, "FPT": DATA["FPT"][-258:]}
    weekly = build_weekly("FPT", NOW, settings(), sources(data))["weekly"]
    assert len(weekly["history"]) == 2
    assert weekly["band_check"] == {"graded": 0, "covered": 0, "score_return_rank_corr": None}
    assert problems(weekly, {"$ref": "#/components/schemas/WeeklyReport"}, "weekly") == []


def test_failing_peers_stop_early_and_leave_the_report(monkeypatch):
    calls: list[str] = []
    data = {**DATA, "FPT": DATA["FPT"][-258:]}
    inputs = load("FPT", NOW, settings(), sources(data, fail=PEERS, calls=calls))
    monkeypatch.setattr(measure, "_replay", lambda *_: [{"own": 0.0, "index": 0.0, "score": 50.0, "regime_multiplier": 1.0}])
    weekly = compute(inputs)["weekly"]
    assert weekly["peers"] is None
    assert "peers" not in [n["section"] for n in weekly["narrative"]]
    assert calls == ["FPT", "VNINDEX", *PEERS[:3]]


def test_one_failing_peer_is_skipped():
    assert set(load("FPT", NOW, settings(), sources(fail=PEERS[:1])).others) == set(PEERS[1:])


@pytest.mark.parametrize("case, code", [
    (sources(exchange="UPCOM"), "EXCHANGE_NOT_VALIDATED"),
    (Sources(sources().history, sources().history, dict), "EXCHANGE_UNKNOWN"),
    (sources({**DATA, "FPT": DATA["FPT"][-200:]}), "INSUFFICIENT_HISTORY"),
    (sources({**DATA, "FPT": DATA["FPT"][:-6]}), "NO_SESSION_IN_WEEK"),
    (sources({**DATA, "FPT": []}), "DATA_QUALITY_FAIL"),
])
def test_reports_that_cannot_be_built(case, code):
    with pytest.raises(WeeklyError) as raised:
        build_weekly("FPT", NOW, settings(), case)
    assert raised.value.code == code


def test_index_failure_is_a_provider_error():
    with pytest.raises(MarketDataError):
        load("FPT", NOW, settings(), sources(fail=("VNINDEX",)))


def test_impossible_moves_are_not_returns():
    bars = [{"date": f"2026-01-0{i + 1}", "close": c} for i, c in enumerate((10.0, 10.5, 7.0, 7.2))]
    assert list(context.daily_returns(bars, "HOSE")) == ["2026-01-02", "2026-01-04"]


class FakeProvider:
    """Speaks the part of vnstock the market module uses."""

    def __init__(self, listing=(), error=None):
        self.listing, self.error, self.limits = list(listing), error, []
        self.sources = self

    def use(self, name):
        assert name == "DNSE"

    def Market(self):
        return self

    def Reference(self):
        return self

    def equity(self, symbol):
        return self

    index = equity

    def ohlcv(self, start, end, interval, limit):
        self.limits.append(limit)
        if self.error:
            raise RuntimeError(self.error)
        return [{**b, "time": b["date"]} for b in DATA["FPT"]]


class ListingProvider(FakeProvider):
    @property
    def equity(self):
        return self

    def list_by_exchange(self):
        return self.listing


@pytest.fixture()
def no_wait(monkeypatch):
    monkeypatch.setattr(market, "_limiter", market._RateLimiter(0))
    monkeypatch.setattr(market.time, "sleep", lambda s: None)


def test_fetch_history_keeps_every_bar(monkeypatch, no_wait):
    monkeypatch.setattr(market, "_import_vnstock", lambda: FakeProvider())
    assert len(market.fetch_history("FPT", date(2013, 1, 1))) == len(DATA["FPT"])
    assert len(market.fetch_bars("FPT")) == market.LOOKBACK_DAYS


def test_optional_fetch_tries_once_without_cooldown(monkeypatch, no_wait):
    provider = FakeProvider(error="HTTP 500")
    monkeypatch.setattr(market, "_import_vnstock", lambda: provider)
    with pytest.raises(MarketDataError) as raised:
        market.fetch_optional_history("P01", date(2026, 1, 1))
    assert raised.value.code == "PROVIDER_ERROR"
    assert len(provider.limits) == 1
    market._limiter.acquire()  # would raise PROVIDER_COOLDOWN or wait
    assert market._limiter._next_allowed - market.time.monotonic() < 1


def test_exchange_book_normalises_and_survives_a_failed_refresh(monkeypatch, no_wait):
    book = market._ExchangeBook()
    listing = [{"symbol": "fpt", "exchange": "HSX"}, {"symbol": "ACV", "exchange": "UPCoM"}, {"symbol": "X", "exchange": "BOND"}]
    monkeypatch.setattr(market, "_import_vnstock", lambda: ListingProvider(listing))
    assert book() == {"FPT": "HOSE", "ACV": "UPCOM"}
    monkeypatch.setattr(market, "_import_vnstock", lambda: ListingProvider())
    book._expires = 0
    assert book() == {"FPT": "HOSE", "ACV": "UPCOM"}
