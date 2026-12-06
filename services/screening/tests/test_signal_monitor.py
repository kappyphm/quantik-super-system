"""Signal monitoring: rank statistics, HAC t, decay label, pipeline storage."""
import random

from app import monitor
from app.db import session_scope
from app.models import ScreeningRun, SignalMonitor
from app.pipeline import run_screening
from tests.test_pipeline_api import FakeProvider
from tests.test_scoring import flat_index, make_bars


def test_average_ranks_share_ties():
    assert monitor.average_ranks([10, 20, 20, 30]) == [1.0, 2.5, 2.5, 4.0]


def test_spearman_and_quintile_spread():
    xs = list(range(20))
    assert monitor.spearman(xs, [x * 2 for x in xs]) == 1.0
    assert monitor.spearman(xs, [-x for x in xs]) == -1.0
    assert monitor.spearman([1, 1, 1], [1, 2, 3]) is None
    spread = monitor.quintile_spread(xs, [x / 100 for x in xs])
    assert abs(spread - 0.16) < 1e-12  # top 4 mean 0.175 - bottom 4 mean 0.015


def test_newey_west_matches_iid_t_at_lag_zero():
    values = [0.03, 0.01, 0.05, -0.02, 0.04, 0.02]
    n = len(values)
    mean = sum(values) / n
    sd_pop = (sum((v - mean) ** 2 for v in values) / n) ** 0.5
    assert abs(monitor.newey_west_t(values, 0) - mean / (sd_pop / n ** 0.5)) < 1e-12


def _path(drift, n=80, volume=300_000):
    return make_bars([20.0 * (1 + drift) ** i for i in range(n)], volumes=[volume] * n)


def test_collector_needs_minimum_cross_section():
    collector = monitor.CrossSectionCollector(flat_index(80), lambda *a: {"ranking_eligible": True, "overall_score": 1.0, "groups": {"distribution": {"score": 0.0}}})
    collector.add("AAA", _path(0.001), None)
    assert all(section.rank_ic is None for section in collector.results())


def test_collector_measures_predictive_signal():
    # Fake scorer: the past signal equals the drift that then continues.
    drifts = {f"S{i:02d}": (i - 15) / 2000 for i in range(30)}

    def score(symbol, bars, index_bars, exchange):
        return {"ranking_eligible": True, "overall_score": drifts[symbol], "groups": {"distribution": {"score": -drifts[symbol]}}}

    collector = monitor.CrossSectionCollector(flat_index(80), score)
    for symbol, drift in drifts.items():
        collector.add(symbol, _path(drift), None)
    sections = {s.board: s for s in collector.results()}
    assert sections["overall"].rank_ic == 1.0
    assert sections["distribution"].rank_ic == -1.0
    assert sections["overall"].quintile_spread > 0


def test_rolling_status_needs_history():
    assert monitor.rolling_status([0.05] * 10)["status"] == monitor.STATUS_INSUFFICIENT


def test_healthy_signal_is_ok():
    rng = random.Random(1)
    ics = [0.06 + rng.gauss(0, 0.02) for _ in range(120)]
    status = monitor.rolling_status(ics)
    assert status["status"] == monitor.STATUS_OK
    assert status["rolling_t_nw"] > 3


def test_sign_flip_triggers_decay_watch():
    rng = random.Random(2)
    healthy = [0.06 + rng.gauss(0, 0.02) for _ in range(60)]
    flipped = [-0.06 + rng.gauss(0, 0.02) for _ in range(200)]
    assert monitor.rolling_status(healthy + flipped[:20])["status"] == monitor.STATUS_OK
    assert monitor.rolling_status(healthy + flipped)["status"] == monitor.STATUS_DECAY_WATCH


class WideProvider(FakeProvider):
    def __init__(self):
        super().__init__()
        for i in range(25):
            self.bars[f"S{i:02d}"] = _path((i - 12) / 3000)
        self.bars["VNINDEX"] = flat_index(80)

    def fetch_universe(self):
        return [f"S{i:02d}" for i in range(25)]


def test_pm_run_stores_only_aggregates():
    with session_scope() as session:
        summary = run_screening(slot="PM", provider=WideProvider(), session=session)
        assert summary["status"] == "PUBLISHED"
        rows = session.query(SignalMonitor).filter_by(run_id=summary["run_id"]).all()
        assert sorted(r.board for r in rows) == ["distribution", "overall"]
        assert all(r.horizon == monitor.HORIZON and r.n >= monitor.MIN_CROSS_SECTION for r in rows)
        meta = session.get(ScreeningRun, summary["run_id"]).meta["signal_monitor"]
        assert meta["overall"]["status"] == monitor.STATUS_INSUFFICIENT
        columns = set(SignalMonitor.__table__.columns.keys())
        assert not columns & {"symbol", "close", "price", "return"}


def test_am_run_does_not_monitor():
    with session_scope() as session:
        summary = run_screening(slot="AM", provider=WideProvider(), session=session)
        assert session.query(SignalMonitor).filter_by(run_id=summary["run_id"]).count() == 0
