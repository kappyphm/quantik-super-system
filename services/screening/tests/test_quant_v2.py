"""pit-v2 factors, cross-sectional ranks and the time-decayed, penalty-searched ridge."""
import random
from datetime import date, datetime, timedelta

import pytest

from app.research import factors as f
from app.research.model import (
    RECOMMENDED_MODEL_CONFIG, VN_TZ, FeatureObservation, LabeledObservation, MaturedLabel, ModelConfig, fit_model,
)
from tests.test_quant_factors import DAYS, N, at, make_bars, snapshot, walk


def test_v2_extends_v1_and_v1_stays_available():
    bench = make_bars(DAYS, walk(N, seed=9))
    bars = make_bars(DAYS, walk(N, seed=4))
    v1 = f.factor_values(bars, bench, "pit-v1")
    v2 = f.factor_values(bars, bench, "pit-v2")
    assert len(v1) == len(f.FACTOR_SETS["pit-v1"]) and len(v2) == len(f.FACTOR_NAMES)
    assert v2[: len(v1)] == pytest.approx(v1)
    with pytest.raises(ValueError):
        f.factor_values(bars, bench, "pit-v9")


def test_v2_needs_the_long_window():
    bench = make_bars(DAYS, walk(N, seed=9))
    need = f.MIN_SESSIONS_BY_VERSION["pit-v2"]
    assert f.factor_values(make_bars(DAYS[: need - 1], walk(need - 1)), bench) is None
    assert f.factor_values(make_bars(DAYS[:need], walk(need)), bench[:need]) is not None
    assert f.factor_values(make_bars(DAYS[: need - 1], walk(need - 1)), bench, "pit-v1") is not None


def test_v2_factor_definitions_on_a_steady_uptrend():
    closes = [10_000 * 1.002**i for i in range(N)]
    bench = make_bars(DAYS, walk(N, seed=9))
    values = dict(zip(f.FACTOR_NAMES, f.factor_values(make_bars(DAYS, closes), bench)))
    assert values["momentum_120_20"] == pytest.approx(closes[-21] / closes[-121] - 1)
    assert values["high_120_gap"] == pytest.approx(0.0)  # at its high
    assert values["trend_quality_60"] == pytest.approx(1.0)
    assert values["max_return_20"] == pytest.approx(0.002, rel=1e-6)
    falling = [10_000 * 0.998**i for i in range(N)]
    down = dict(zip(f.FACTOR_NAMES, f.factor_values(make_bars(DAYS, falling), bench)))
    assert down["trend_quality_60"] == pytest.approx(-1.0)
    assert down["high_120_gap"] < 0


def test_value_trend_reads_a_recent_volume_surge():
    bench = make_bars(DAYS, walk(N, seed=9))
    closes = walk(N, seed=5)
    calm = make_bars(DAYS, closes)
    surge = calm[:-5] + make_bars(DAYS[-5:], closes[-5:], volume=800_000)
    i = f.FACTOR_NAMES.index("value_trend_5_60")
    assert abs(f.factor_values(calm, bench)[i]) < 0.2  # constant volume, value moves only with price
    assert f.factor_values(surge, bench)[i] > 0.5


def _obs(name, cutoff, values):
    return FeatureObservation(name, cutoff, cutoff, values)


def test_cross_sectional_ranks_keep_order_and_leave_market_factors_raw():
    names = ("rs_20", "market_return_20")
    c1 = at(DAYS[-1], 16)
    rows = [_obs("A", c1, (5.0, 0.01)), _obs("B", c1, (-1.0, 0.01)), _obs("C", c1, (100.0, 0.01))]
    out = f.cross_sectional_normalize(rows, names)
    scores = [o.values[0] for o in out]
    assert scores[1] < scores[0] < scores[2]  # order kept, outlier bounded
    assert sum(scores) == pytest.approx(0.0, abs=1e-12)
    assert max(abs(s) for s in scores) < 1.0
    assert all(o.values[1] == 0.01 for o in out)


def test_cross_sectional_ranks_use_only_the_same_cutoff():
    names = ("rs_20", "market_return_20")
    c1, c2 = at(DAYS[-2], 16), at(DAYS[-1], 16)
    early = [_obs("A", c1, (1.0, 0.0)), _obs("B", c1, (2.0, 0.0))]
    alone = f.cross_sectional_normalize(early, names)
    later = [_obs("A", c2, (-50.0, 0.0)), _obs("B", c2, (90.0, 0.0)), _obs("C", c2, (3.0, 0.0))]
    mixed = f.cross_sectional_normalize(early + later, names)
    assert [o.values for o in mixed[:2]] == [o.values for o in alone]


def test_cross_sectional_ranks_average_ties_and_skip_unavailable():
    names = ("rs_20", "market_return_20")
    c1 = at(DAYS[-1], 16)
    missing = FeatureObservation("Z", c1, c1, None)
    rows = [_obs("A", c1, (1.0, 0.0)), _obs("B", c1, (1.0, 0.0)), missing]
    out = f.cross_sectional_normalize(rows, names)
    assert out[0].values[0] == out[1].values[0] == pytest.approx(0.0)
    assert out[2] is missing


def test_build_samples_ranks_v2_and_not_v1():
    bench = make_bars(DAYS, walk(N, seed=99))
    snap = snapshot({f"S{k}": make_bars(DAYS, walk(N, drift=k * 0.001, seed=k)) for k in range(6)})
    cutoffs = [at(DAYS[-15], 16)]
    v2 = f.build_samples(snap, bench, cutoffs, horizon=5)
    v1 = f.build_samples(snap, bench, cutoffs, horizon=5, version="pit-v1")
    i = f.FACTOR_NAMES.index("rs_20")
    ranked = sorted(round(s.observation.values[i], 9) for s in v2)
    assert ranked == pytest.approx(sorted(-x for x in ranked))  # symmetric rank scores
    raw = {s.observation.instrument_id: s.observation.values[0] for s in v1}
    order_v1 = sorted(raw, key=raw.get)
    order_v2 = sorted((s.observation for s in v2), key=lambda o: o.values[i])
    assert [o.instrument_id for o in order_v2] == order_v1


# --- model ---------------------------------------------------------------

def _day_cutoff(day: date) -> datetime:
    return datetime.combine(day, datetime.min.time(), tzinfo=VN_TZ).replace(hour=16)


def _rows(days, slope, *, names=8, seed=0, noise=0.0):
    rng = random.Random(seed)
    out = []
    for day in days:
        c = _day_cutoff(day)
        for k in range(names):
            x = rng.gauss(0, 1)
            obs = FeatureObservation(f"S{k}", c, c, (x,))
            done = c + timedelta(hours=1)
            y = slope * x + rng.gauss(0, noise)
            out.append(LabeledObservation(obs, MaturedLabel(f"S{k}", c, c + timedelta(minutes=1), done, done, y)))
    return out


def _dates(n, start=date(2026, 1, 5)):
    return [start + timedelta(days=i) for i in range(n)]


def test_time_decay_follows_a_regime_change():
    days = _dates(80)
    train = _rows(days[:40], +0.01) + _rows(days[40:70], -0.01, seed=1)
    calib = _rows(days[70:79], -0.01, seed=2)
    as_of = _day_cutoff(days[79]) + timedelta(days=1)
    plain = fit_model(train, calib, as_of=as_of, config=ModelConfig(min_train=2, min_calibration=2))
    decayed = fit_model(train, calib, as_of=as_of, config=ModelConfig(min_train=2, min_calibration=2, half_life_days=5))
    assert plain.coefficients[0] > decayed.coefficients[0]
    assert decayed.coefficients[0] < 0


def test_huge_half_life_matches_equal_weights():
    days = _dates(30)
    train, calib = _rows(days[:20], 0.02, noise=0.01), _rows(days[20:29], 0.02, seed=3, noise=0.01)
    as_of = _day_cutoff(days[29]) + timedelta(days=1)
    base = ModelConfig(min_train=2, min_calibration=2)
    a = fit_model(train, calib, as_of=as_of, config=base)
    b = fit_model(train, calib, as_of=as_of, config=ModelConfig(min_train=2, min_calibration=2, half_life_days=1e12))
    assert b.coefficients[0] == pytest.approx(a.coefficients[0], rel=1e-9)
    assert b.intercept == pytest.approx(a.intercept, abs=1e-12)


def test_penalty_search_picks_from_the_grid_and_is_recorded():
    days = _dates(60)
    train, calib = _rows(days[:50], 0.02, noise=0.005), _rows(days[50:59], 0.02, seed=4, noise=0.005)
    as_of = _day_cutoff(days[59]) + timedelta(days=1)
    grid = (0.1, 1.0, 1e6)
    model = fit_model(train, calib, as_of=as_of, config=ModelConfig(min_train=2, min_calibration=2, ridge_grid=grid))
    assert model.ridge in grid and model.ridge != 1e6  # crushing a real signal ranks worse
    single = fit_model(train, calib, as_of=as_of, config=ModelConfig(min_train=2, min_calibration=2, ridge_grid=(7.0,)))
    assert single.ridge == 7.0


def test_penalty_search_purges_labels_not_known_before_the_inner_split():
    """A label that matures after the inner split must not fit the inner model."""
    days = _dates(40)
    train = _rows(days[:30], 0.02, noise=0.005)
    # Rewrite the last inner-train date so its labels become known inside the inner window.
    split_day = days[24]
    leaked = []
    for row in train:
        obs, label = row.observation, row.label
        if obs.cutoff_at.date() == days[23]:
            late = _day_cutoff(days[29])
            label = MaturedLabel(label.instrument_id, label.cutoff_at, label.entry_at, label.completed_at, late,
                                 label.gross_return)
        leaked.append(LabeledObservation(obs, label))
    calib = _rows(days[30:39], 0.02, seed=5)
    as_of = _day_cutoff(days[39]) + timedelta(days=1)
    from app.research import model as m

    seen = []
    original = m._prepare

    def spy(rows, half_life):
        seen.append({r[2].date() for r in rows})
        return original(rows, half_life)

    m._prepare = spy
    try:
        fit_model(leaked, calib, as_of=as_of,
                  config=ModelConfig(min_train=2, min_calibration=2, ridge_grid=(0.5, 5.0), inner_fraction=0.2))
    finally:
        m._prepare = original
    inner_fits = seen[:-1]
    assert inner_fits and all(days[23] not in dates and split_day not in dates for dates in inner_fits)
    assert days[23] in seen[-1]  # the final fit still uses every training row known before calibration


def test_recommended_config_is_valid():
    assert RECOMMENDED_MODEL_CONFIG.half_life_days and len(RECOMMENDED_MODEL_CONFIG.ridge_grid) > 1
    with pytest.raises(ValueError):
        ModelConfig(half_life_days=0)
    with pytest.raises(ValueError):
        ModelConfig(ridge_grid=(1.0, -1.0))
