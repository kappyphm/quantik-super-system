import dataclasses
import datetime as dt
import json
import os
import uuid

import numpy as np
import pandas as pd
import pytest
from scipy import stats as sps
from synth import FakeSource, bars_from_close, bars_from_returns, calendar

from quantik_screening.criteria import POLICY_VERSION
from quantik_screening.data import Listing
from quantik_screening.market_rules import Exchange
from quantik_screening.pipeline import (
    INPUT_KIND,
    ScreeningConfig,
    ScreeningError,
    Slot,
    run_screening,
)
from quantik_screening.validation.gates import GateInputs, Tier, evaluate_gates

SESSION = dt.date(2026, 12, 4)
NOW = dt.datetime(2026, 12, 4, 8, 30, tzinfo=dt.UTC)


class Bomb(pd.DataFrame):
    """DataFrame subclass whose length lookup fails: simulates an unexpected per-symbol error."""

    def __len__(self) -> int:
        raise RuntimeError("corrupt frame")


def extras():
    rng = np.random.default_rng(1)
    n = 420
    neg = bars_from_close(np.full(n, 30_000.0), 500_000.0, idx=calendar(n)).assign(volume=-1.0)
    short = bars_from_returns(rng, rng.normal(0, 0.01, 60), idx=calendar(60))
    stale = bars_from_returns(rng, rng.normal(0, 0.01, n), idx=calendar(n))
    stale = stale.iloc[:-9]  # last bar 9 sessions old (> max_stale_sessions=5)
    thin = bars_from_returns(rng, rng.normal(0, 0.01, n), base_volume=2_000.0, idx=calendar(n))
    frames = {"NEG": neg, "SHORT": short, "STALE": stale, "THIN": thin, "GARBAGE": "not a frame",  # type: ignore[dict-item]
              "BOMB": Bomb({"a": [1]}),
              "EMPTY": pd.DataFrame()}
    lst = [Listing(k, Exchange.HOSE, "TECH") for k in (*frames, "MISSING")]
    return frames, lst


@pytest.fixture(scope="module")
def run_and_source():
    frames, lst = extras()
    src = FakeSource(extra=frames, extra_listing=lst)
    run = run_screening(src, SESSION, Slot.PM, run_id="fixed-id", now=NOW)
    return run, src


def test_end_to_end_structure(run_and_source):
    run, src = run_and_source
    assert run.run_id == "fixed-id" and run.policy_version == POLICY_VERSION == "screening-tristate-3"
    assert run.slot is Slot.PM and run.input_kind == INPUT_KIND[Slot.PM] == "COMPLETED_DAILY"
    assert INPUT_KIND[Slot.AM] == "PROVISIONAL_DAILY"
    assert run.status == "COMPLETED" and run.n_listed == len(src.items) == len(run.results)
    assert run.data_session == "2026-12-04"
    assert run.layers["criteria"] == "descriptive"
    assert run.composite_tier is Tier.DESCRIPTIVE  # no validation evidence supplied
    assert run.composite_factors["ivol63"] == -1 and run.composite_factors["high52"] == 1


def test_default_run_id_is_uuid():
    run = run_screening(FakeSource(n_symbols=6), SESSION, Slot.AM)
    uuid.UUID(run.run_id)
    assert run.input_kind == "PROVISIONAL_DAILY"


def test_atomic_per_symbol_rejections(run_and_source):
    run, _ = run_and_source
    by = {r.symbol: r for r in run.results}
    assert any(x.startswith("INVALID_OHLCV") for x in by["NEG"].rejection_reasons)
    assert by["NEG"].status == "REJECTED" and by["NEG"].composite is None
    assert all(c["state"] == "UNAVAILABLE" and c["reason"] == "INVALID_OR_MISSING_BARS"
               for c in by["NEG"].criteria.values())
    assert "INSUFFICIENT_HISTORY" in by["SHORT"].rejection_reasons
    assert by["SHORT"].composite is None
    assert "STALE_DATA" in by["STALE"].rejection_reasons
    assert "SCREENING_LOW_LIQUIDITY" in by["THIN"].rejection_reasons and not by["THIN"].hard_pass
    assert by["GARBAGE"].rejection_reasons == ("INVALID_OHLCV:NOT_A_FRAME",)
    assert by["BOMB"].rejection_reasons == ("PROCESSING_ERROR:RuntimeError",)
    assert by["EMPTY"].rejection_reasons == ("NO_DATA",)
    assert by["MISSING"].rejection_reasons == ("NO_DATA",)
    # the rest of the run is intact despite the failures
    scored = [r for r in run.results if r.composite is not None]
    assert len(scored) >= 30
    assert run.rejection_summary["NO_DATA"] == 2 and run.rejection_summary["PROCESSING_ERROR"] == 1
    assert run.rejection_summary["STALE_DATA"] == 1


def test_scored_symbol_contents(run_and_source):
    run, _ = run_and_source
    r = next(x for x in run.results if x.composite is not None)
    assert len(r.criteria) == 21 and set(r.groups) == {"strong", "accumulation", "distribution"}
    assert r.criteria_layer == "descriptive"
    assert r.assessment in {"STRONG", "ACCUMULATION", "DISTRIBUTION", "LEAN_STRONG", "LEAN_ACCUM", "NEUTRAL"}
    assert r.overall_score == max(r.groups["strong"].score, r.groups["accumulation"].score)
    assert set(r.factor_z) >= {"ivol63", "amihud63", "max5", "high52", "ceil_freq63"}
    assert all(np.isfinite(v) for v in r.factor_z.values() if v is not None)
    assert r.tier is Tier.DESCRIPTIVE
    assert r.price_summary["bar_date"] == "2026-12-04" and r.volume_context["avg_volume_20"] > 1e5
    assert r.label in (None, "KHOE", "HIDDEN_GEM")
    assert "strength_score" in r.label_detail


def test_composite_prefers_low_volatility(run_and_source):
    run, src = run_and_source
    rows = [(src.idio[r.symbol], r.composite) for r in run.results if r.composite is not None and r.symbol in src.idio]
    vol, comp = zip(*rows, strict=True)
    assert sps.spearmanr(vol, comp).statistic < -0.5  # risk-filter direction: -ivol, -max5, -amihud


def test_pump_dump_decile_removed_from_universe(run_and_source):
    run, _ = run_and_source
    assert run.rejection_summary.get("PUMP_DUMP_TOP_DECILE", 0) >= 1


def test_rankings(run_and_source):
    run, _ = run_and_source
    ranked = {r.symbol: r for r in run.results if r.status == "RANKED"}
    assert set(run.rankings["overall"]) <= set(ranked) and len(run.rankings["overall"]) <= 70
    scores = [ranked[s].overall_score for s in run.rankings["overall"]]
    assert scores == sorted(scores, reverse=True)
    d = [ranked[s].groups["distribution"].score for s in run.rankings["distribution"]]
    assert d == sorted(d, reverse=True)
    small = run_screening(FakeSource(n_symbols=40), SESSION, Slot.PM, ScreeningConfig(top_n=3))
    assert len(small.rankings["overall"]) <= 3


def test_json_serialisable_and_roundtrip(run_and_source):
    run, _ = run_and_source
    text = run.to_json()
    data = json.loads(text)
    assert data["run_id"] == "fixed-id" and data["session"] == "2026-12-04" and data["slot"] == "PM"
    assert len(data["results"]) == len(run.results)
    first = next(r for r in data["results"] if r["composite"] is not None)
    assert first["criteria"]["S1_RS_market"]["state"] in {"TRUE", "FALSE", "UNAVAILABLE"}
    assert first["tier"] == "DESCRIPTIVE"
    assert "NaN" not in text and "Infinity" not in text
    assert json.dumps(run.to_dict(), sort_keys=True, allow_nan=False) == json.dumps(data, sort_keys=True)


def test_immutable(run_and_source):
    run, _ = run_and_source
    with pytest.raises(dataclasses.FrozenInstanceError):
        run.run_id = "x"  # type: ignore[misc]
    with pytest.raises(dataclasses.FrozenInstanceError):
        run.results[0].composite = 1.0  # type: ignore[misc]
    with pytest.raises(TypeError):
        run.rankings["overall"] = ()  # type: ignore[index]
    with pytest.raises(TypeError):
        run.results[0].criteria["x"] = {}  # type: ignore[index]
    assert isinstance(run.results, tuple)
    assert run.result("S00").symbol == "S00"
    with pytest.raises(KeyError):
        run.result("nope")


def test_deterministic_given_inputs():
    a = run_screening(FakeSource(), SESSION, Slot.PM, run_id="r", now=NOW).to_json()
    b = run_screening(FakeSource(), SESSION, Slot.PM, run_id="r", now=NOW).to_json()
    assert a == b


def test_no_lookahead_future_bars_ignored():
    """Bars (and index) after the session must not influence the run."""
    src = FakeSource(n_bars=420, future_bars=15)
    session = src.session
    assert session is not None
    got = run_screening(src, session, Slot.PM, run_id="r", now=NOW)
    cut = pd.Timestamp(session)
    trunc = FakeSource(n_bars=420, future_bars=15)
    trunc.frames = {s: f[f.index <= cut] for s, f in trunc.frames.items()}
    trunc.index = trunc.index[trunc.index.index <= cut]
    want = run_screening(trunc, session, Slot.PM, run_id="r", now=NOW)
    assert got.to_json() == want.to_json()
    assert got.data_session == session.isoformat()


def test_gate_report_sets_tier():
    evidence = evaluate_gates(GateInputs(is_composite=True, nw_t=4.0, mean_ic_21=0.04, icir_monthly=0.5, dsr=0.2))
    assert evidence.tier is Tier.EXPERIMENTAL
    run = run_screening(FakeSource(), SESSION, Slot.PM, ScreeningConfig(gate_report=evidence))
    assert run.composite_tier is Tier.EXPERIMENTAL
    scored = [r for r in run.results if r.composite is not None]
    assert scored and all(r.tier is Tier.EXPERIMENTAL for r in scored)
    assert all(r.tier is Tier.DESCRIPTIVE for r in run.results if r.composite is None)


def test_source_failures_raise_screening_error():
    with pytest.raises(ScreeningError, match="SOURCE_FAILURE:ConnectionError"):
        run_screening(FakeSource(fail=True), SESSION, Slot.PM)
    empty = FakeSource(n_symbols=0)
    with pytest.raises(ScreeningError, match="EMPTY_LISTING"):
        run_screening(empty, SESSION, Slot.PM)
    bad_idx = FakeSource(n_symbols=3)
    bad_idx.index = pd.DataFrame({"x": [1, 2]})
    with pytest.raises(ScreeningError, match="INDEX_UNAVAILABLE"):
        run_screening(bad_idx, SESSION, Slot.PM)
    short_idx = FakeSource(n_symbols=3)
    short_idx.index = short_idx.index.iloc[:1]
    with pytest.raises(ScreeningError, match="INDEX_UNAVAILABLE"):
        run_screening(short_idx, SESSION, Slot.PM)


def test_small_universe_is_not_scored():
    run = run_screening(FakeSource(n_symbols=4), SESSION, Slot.PM)
    assert all(r.composite is None for r in run.results)
    assert all("UNIVERSE_TOO_SMALL" in r.rejection_reasons for r in run.results)
    assert all(len(r.criteria) == 21 for r in run.results)  # descriptive layer still produced


def test_composite_failure_does_not_void_run(monkeypatch):
    import quantik_screening.pipeline as pl

    def boom(*a, **k):
        raise RuntimeError("x")

    monkeypatch.setattr(pl, "build_composite", boom)
    run = run_screening(FakeSource(), SESSION, Slot.PM)
    assert run.status == "COMPLETED"
    assert any(any(x.startswith("COMPOSITE_FAILED") for x in r.rejection_reasons) for r in run.results)
    assert all(len(r.criteria) == 21 for r in run.results)


def test_no_files_written(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    before = set(os.listdir(tmp_path))
    run_screening(FakeSource(n_symbols=12), SESSION, Slot.AM)
    assert set(os.listdir(tmp_path)) == before


def test_serialiser_rejects_unknown_types():
    from quantik_screening.pipeline import _jsonable

    with pytest.raises(TypeError):
        _jsonable(object())
    assert _jsonable(np.int64(3)) == 3 and _jsonable(np.bool_(True)) is True
    assert _jsonable(float("nan")) is None and _jsonable(pd.Timestamp("2026-01-02")).startswith("2026-01-02")
