"""Run integrity: ranking ties, representative data session, publish gates,
target-session cut-off, idempotency, forward-only pointer, orphan sweep."""
from datetime import datetime, timedelta, timezone

from app.db import session_scope
from app.models import ScreeningRun
from app.pipeline import (
    get_published_run,
    representative_session,
    run_screening,
    sweep_orphaned_runs,
    truncate_to_session,
)
from app.provider import RetryableProviderError
from app.scoring import rank_results, score_symbol
from app.config import Settings
from tests.test_pipeline_api import FakeProvider
from tests.test_scoring import flat_index, make_bars, uptrend_bars

# FakeProvider bars are 60 consecutive days ending 2026-03-01.
LAST_FAKE_DATE = "2026-03-01"


def _scored(symbol, volume):
    bars = make_bars([100.0 + i * 0.5 for i in range(60)], volumes=[volume] * 60)
    return score_symbol(symbol, bars, flat_index(60))


def test_ties_broken_by_traded_value_not_alphabet():
    # Identical price paths: only the traded value differs.
    results = [_scored("AAA", 150_000), _scored("ZZZ", 900_000), _scored("MMM", 400_000)]
    ranked = rank_results(results, top_n=3)
    assert [r["symbol"] for r in ranked["overall"]] == ["ZZZ", "MMM", "AAA"]
    # Avoid board: the least liquid comes first among equal distribution scores.
    assert [r["symbol"] for r in ranked["distribution"]] == ["AAA", "MMM", "ZZZ"]
    assert not any(r["rank_overall_tied"] for r in ranked["overall"])


def test_identical_rows_are_flagged_as_tied():
    results = [_scored("BBB", 200_000), _scored("AAA", 200_000), _scored("CCC", 900_000)]
    ranked = rank_results(results, top_n=2)
    by_symbol = {r["symbol"]: r for r in ranked["overall"]}
    assert by_symbol["CCC"]["rank_overall"] == 1 and not by_symbol["CCC"]["rank_overall_tied"]
    # AAA is ranked 2nd and ties with BBB, which fell outside the top 2.
    assert by_symbol["AAA"]["rank_overall"] == 2 and by_symbol["AAA"]["rank_overall_tied"]


def test_representative_session_needs_80_percent_coverage():
    dates = ["2026-03-04"] + ["2026-03-03"] * 9
    assert representative_session(dates) == "2026-03-03"
    dates = ["2026-03-04"] * 8 + ["2026-03-03"] * 2
    assert representative_session(dates) == "2026-03-04"
    assert representative_session([]) is None


def test_truncate_drops_bars_after_target_session():
    bars = make_bars([100.0, 101.0, 102.0])
    kept = truncate_to_session(bars, bars[1]["date"])
    assert [b["date"] for b in kept] == [bars[0]["date"], bars[1]["date"]]


def test_one_fresh_symbol_does_not_make_run_fresh():
    class OneFreshProvider(FakeProvider):
        def __init__(self):
            super().__init__()
            for i in range(9):
                self.bars[f"OLD{i}"] = uptrend_bars(50)  # ends 10 days earlier
            self.universe = ["AAA"] + [f"OLD{i}" for i in range(9)]

        def fetch_universe(self):
            return self.universe

    summary = run_screening(slot="PM", provider=OneFreshProvider(), expected_session=LAST_FAKE_DATE)
    assert summary["data_session"] < LAST_FAKE_DATE
    assert summary["stale_sessions"] > 0


def test_bars_after_target_session_are_not_scored():
    target = make_bars([0.0] * 50)[-1]["date"]  # 10 days before the last fake bar
    with session_scope() as session:
        summary = run_screening(slot="PM", provider=FakeProvider(), session=session, expected_session=target)
        assert summary["data_session"] == target


def test_universe_fallback_is_never_published():
    class NoUniverseProvider(FakeProvider):
        def fetch_universe(self):
            raise RetryableProviderError("VNSTOCK_PROVIDER_ERROR", "down", 60)

    settings = Settings(screening_symbols="AAA,BBB")
    summary = run_screening(slot="PM", provider=NoUniverseProvider(), settings=settings)
    assert summary["status"] == "WAITING_DATA"
    assert "UNIVERSE_FALLBACK" in summary["publish_blocked_reasons"]


def test_missing_index_blocks_publish():
    class NoIndexProvider(FakeProvider):
        def fetch_index_bars(self, lookback=252, end=None):
            raise RetryableProviderError("VNSTOCK_PROVIDER_ERROR", "down", 60)

    summary = run_screening(slot="PM", provider=NoIndexProvider())
    assert summary["status"] == "WAITING_DATA"
    assert "INDEX_UNAVAILABLE" in summary["publish_blocked_reasons"]


def test_second_run_for_same_slot_and_session_reuses_published_run():
    with session_scope() as session:
        first = run_screening(slot="PM", provider=FakeProvider(), session=session, expected_session=LAST_FAKE_DATE)
        runs_before = session.query(ScreeningRun).count()
        second = run_screening(slot="PM", provider=FakeProvider(), session=session, expected_session=LAST_FAKE_DATE)
        assert first["status"] == "PUBLISHED"
        assert second["run_id"] == first["run_id"]
        assert second["duplicate_of_published"] is True
        assert session.query(ScreeningRun).count() == runs_before


def test_pointer_never_moves_back_to_an_older_session():
    older = make_bars([0.0] * 59)[-1]["date"]
    with session_scope() as session:
        newer_run = run_screening(slot="PM", provider=FakeProvider(), session=session, expected_session=LAST_FAKE_DATE)
        late = run_screening(slot="PM", provider=FakeProvider(), session=session, expected_session=older)
        assert late["status"] == "WAITING_DATA"
        assert "OLDER_THAN_PUBLISHED" in late["publish_blocked_reasons"]
        assert get_published_run(session, "PM").id == newer_run["run_id"]
        assert get_published_run(session, "ALL").id == newer_run["run_id"]


def test_orphaned_running_rows_are_marked_failed():
    with session_scope() as session:
        old = ScreeningRun(slot="PM", status="RUNNING", created_at=datetime.now(timezone.utc) - timedelta(hours=3))
        fresh = ScreeningRun(slot="PM", status="RUNNING", created_at=datetime.now(timezone.utc))
        session.add_all([old, fresh])
        session.flush()
        assert sweep_orphaned_runs(session) == 1
        assert old.status == "FAILED" and old.error == "ORPHANED_RUN"
        assert fresh.status == "RUNNING"


def test_run_meta_records_provenance():
    with session_scope() as session:
        summary = run_screening(slot="PM", provider=FakeProvider(), session=session)
        run = session.get(ScreeningRun, summary["run_id"])
        assert run.meta["universe_source"] == "provider"
        assert len(run.meta["params_hash"]) == 16
        assert "code_version" in run.meta
        assert run.meta["fetch_failure_rate"] == 0.0


def test_advisory_key_is_64bit_and_distinct():
    from app.pipeline import _advisory_key

    keys = {
        _advisory_key("AM", "2026-12-01"),
        _advisory_key("PM", "2026-12-01"),
        _advisory_key("AM", "2026-12-02"),
        _advisory_key("ALL", None),
    }
    assert len(keys) == 4
    assert all(-(2**63) <= k < 2**63 for k in keys)
