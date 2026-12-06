import random
from datetime import date, datetime, time, timedelta

from sqlalchemy import select

from app.config import Settings
from app.db import session_scope
from app.market_calendar import TradingCalendar
from app.models import PublishedScreening, QuantShadowPick, QuantShadowRun
from app.research import data as d
from app.research.model import VN_TZ
from app.scheduler import TZ, _next_trigger

CAL = TradingCalendar()
TODAY = date(2026, 3, 16)


def sessions_until(end, n):
    out, day = [], end
    while len(out) < n:
        if CAL.is_trading_day(day):
            out.append(day)
        day -= timedelta(days=1)
    return sorted(out)


DAYS = sessions_until(TODAY, 300)


def walk(drift, seed, start=20_000.0):
    rng = random.Random(seed)
    out, c = [], start
    for _ in DAYS:
        c *= 1 + drift + rng.gauss(0, 0.01)
        out.append({"open": c, "high": c * 1.005, "low": c * 0.995, "close": c, "volume": 200_000})
    return [{"date": day.isoformat(), **bar} for day, bar in zip(DAYS, out)]


class Adapter:
    source = "fake"
    listing_coverage = d.CURRENT_ONLY

    def __init__(self, n=25, fail=()):
        self.rows = {f"S{k:02d}": walk((k - n / 2) * 0.0002, k) for k in range(n)}
        self.fail = set(fail)

    def listings(self):
        return [d.Listing(i, "HOSE") for i in self.rows]

    def daily_bars(self, instrument_id, start, end):
        if instrument_id in self.fail:
            raise RuntimeError("down")
        return [r for r in self.rows[instrument_id] if start.isoformat() <= r["date"] <= end.isoformat()]


def index_rows(lookback=0, end=None):
    return [r for r in walk(0.0, 99) if r["date"] <= end.isoformat()]


SETTINGS = Settings(quant_training_days=60)


def run(slot="Q16", adapter=None, at=time(16, 5)):
    from app.research.shadow import run_shadow

    return run_shadow(slot, datetime.combine(TODAY, at, tzinfo=VN_TZ), adapter=adapter or Adapter(),
                      index_rows_fetcher=index_rows, settings=SETTINGS)


def test_shadow_stores_two_lists_and_never_publishes():
    summary = run()
    assert summary["status"] == "COMPLETED"
    assert len(summary["good"]) <= 5 and len(summary["avoid"]) <= 5
    with session_scope() as s:
        shadow = s.scalars(select(QuantShadowRun)).one()
        picks = s.scalars(select(QuantShadowPick)).all()
        assert shadow.meta["listing_coverage"] == d.CURRENT_ONLY
        assert shadow.meta["params_hash"] and shadow.meta["fold_status"] == "READY"
        assert [p.instrument_id for p in picks if p.board == "GOOD"] == summary["good"]
        assert all(p.expected_net_return is not None for p in picks if p.board == "GOOD")
        assert s.scalars(select(PublishedScreening)).first() is None


def test_shadow_is_idempotent_per_cutoff():
    first = run()
    second = run()
    assert second == {"run_id": first["run_id"], "status": "COMPLETED", "duplicate": True}


def test_shadow_waits_when_too_many_fetches_fail():
    summary = run(adapter=Adapter(fail={f"S{k:02d}" for k in range(5)}))
    assert summary["status"] == "WAITING_DATA"
    assert "FETCH_FAILURE_RATE_EXCEEDED" in summary["blocked_reasons"]


def test_noon_shadow_does_not_see_todays_bar():
    adapter = Adapter()
    for rows in adapter.rows.values():
        rows[-1] = {**rows[-1], "close": rows[-1]["close"] * 1.06, "high": rows[-1]["close"] * 1.07}
    tampered = run("Q12", adapter=adapter, at=time(12, 1))
    with session_scope() as s:
        s.query(QuantShadowPick).delete()
        s.query(QuantShadowRun).delete()
    clean = run("Q12", adapter=Adapter(), at=time(12, 1))
    assert (tampered["good"], tampered["avoid"]) == (clean["good"], clean["avoid"])


def test_shadow_slots_join_the_schedule_only_when_enabled():
    morning = datetime(2026, 3, 16, 8, 0, tzinfo=TZ)
    assert _next_trigger(morning, CAL, shadow=False)[1] == "AM"
    assert _next_trigger(morning, CAL, shadow=True)[1] == "Q09"
    assert _next_trigger(datetime(2026, 3, 16, 15, 30, tzinfo=TZ), CAL, shadow=True)[1] == "Q16"


def test_only_listed_slots_route_to_shadow():
    from app.scheduler import SHADOW_SLOTS

    assert SHADOW_SLOTS == {"Q09", "Q12", "Q16"}
    assert "QX" not in SHADOW_SLOTS
