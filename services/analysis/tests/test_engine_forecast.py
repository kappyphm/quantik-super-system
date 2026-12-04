import numpy as np
import pytest
from engine_synth import sim_gjr

from quantik_analysis import forecast as fc
from quantik_analysis import volatility as vol


@pytest.fixture(scope="module")
def rolled():
    r = sim_gjr(1500, seed=21)
    return r, vol.rolling_garch(r, window=1000, min_train=250, refit_every=63)


def test_fhs_paths_are_limit_clipped_and_deterministic(rolled):
    r, rv = rolled
    z = rv.std_residuals(r)
    limit = 0.07
    a = fc.fhs_paths(rv.final_model, rv.final_var * 400, z * 5, 10, 500,
                     np.random.default_rng(1), limit)
    b = fc.fhs_paths(rv.final_model, rv.final_var * 400, z * 5, 10, 500,
                     np.random.default_rng(1), limit)
    assert np.array_equal(a, b)
    daily = np.diff(np.c_[np.zeros(len(a)), a], axis=1)
    assert daily.max() <= np.log1p(limit) + 1e-12
    assert daily.min() >= np.log1p(-limit) - 1e-12
    assert np.isclose(daily.max(), np.log1p(limit))  # biên bị chạm vì vol bơm lớn


def test_fhs_cone_ordering_and_widening(rolled):
    r, rv = rolled
    z = rv.std_residuals(r)
    cum = fc.fhs_paths(rv.final_model, rv.final_var, z, 21, 3000, np.random.default_rng(2), 0.07)
    cone = fc.price_cone(10_000.0, cum, (5, 10, 21, 40))
    h = cone["horizons"]
    assert "40" not in h
    for k in ("5", "10", "21"):
        assert h[k]["p5"] < h[k]["p50"] < h[k]["p95"]
    assert (h["21"]["p95"] - h["21"]["p5"]) > (h["5"]["p95"] - h["5"]["p5"])
    assert len(cone["path"]["p50"]) == 21
    assert cone["method"] == "filtered_historical_simulation"


def test_fhs_drift_shifts_median(rolled):
    r, rv = rolled
    z = rv.std_residuals(r)
    up = fc.fhs_paths(rv.final_model, rv.final_var, z, 10, 3000, np.random.default_rng(3), 0.07,
                      np.full(10, 0.01))
    assert np.median(up[:, -1]) == pytest.approx(0.10, abs=0.03)


def test_conformal_interval_coverage_matches_nominal():
    # Điểm conformal trên dữ liệu GJR-t dài: hiệu chuẩn trên OOS cuối, đo ở phần sau
    r = sim_gjr(4000, seed=33)
    rv = vol.rolling_garch(r, window=1000, min_train=250, refit_every=63)
    for h in (1, 5, 10):
        scores = fc.conformal_scores(r, rv, h)
        cal, test = scores[:1500], scores[1500:]
        from quantik_analysis.backtests import conformal_coverage

        res = conformal_coverage(cal, test, 0.1)
        assert abs(res["coverage"] - 0.9) < 0.03, (h, res)


def test_conformal_interval_output_and_limits(rolled):
    r, rv = rolled
    out = fc.conformal_interval(r, rv, 5, 0.1, 20_000.0, 0.07)
    assert out["status"] == "ok" and out["lower"] < 20_000 < out["upper"]
    assert out["n_cal"] <= 500
    assert out["coverage_check"]["horizon"] == 5
    assert out["upper"] <= 20_000 * 1.07**5 + 1e-6
    assert out["lower"] >= 20_000 * 0.93**5 - 1e-6
    short = fc.conformal_interval(r[:270], vol.rolling_garch(r[:270], min_train=250),
                                  5, 0.1, 100.0, 0.07)
    assert short["status"] == "insufficient_data"
    nocheck = fc.conformal_interval(r[:290], vol.rolling_garch(r[:290], min_train=250,
                                                               refit_every=20),
                                    5, 0.1, 100.0, 0.07)
    assert nocheck["coverage_check"] is None


def test_diebold_mariano():
    rng = np.random.default_rng(0)
    base = rng.normal(1, 0.2, 400) ** 2
    better = base * 0.6
    stat, p = fc.diebold_mariano(base, better)
    assert stat > 5 and p < 0.001
    stat, p = fc.diebold_mariano(better, base)
    assert stat < 0 and p > 0.99
    assert fc.diebold_mariano(base, base) == (0.0, 1.0)
    _s2, p2 = fc.diebold_mariano(base, better, h=3)
    assert p2 < 0.05
    same = rng.normal(0, 1, 500) ** 2
    other = rng.normal(0, 1, 500) ** 2
    assert fc.diebold_mariano(same, other)[1] > 0.01


def test_arima_does_not_beat_random_walk_on_white_noise():
    r = np.random.default_rng(5).normal(0, 0.01, 600)
    res = fc.arima_vs_random_walk(r, 10)
    assert res["beats_random_walk"] is False and res["drift_path"] is None
    assert res["p_value"] > 0.05
    drift, kind = fc.choose_drift(r, 10, "zero", 0.25, res)
    assert kind == "zero" and not drift.any()


def test_arima_wins_on_strong_ar_and_supplies_drift():
    rng = np.random.default_rng(6)
    e = rng.normal(0, 0.01, 800)
    r = np.zeros(800)
    for t in range(1, 800):
        r[t] = 0.7 * r[t - 1] + e[t]
    res = fc.arima_vs_random_walk(r, 5)
    assert res["beats_random_walk"] and len(res["drift_path"]) == 5
    drift, kind = fc.choose_drift(r, 5, "zero", 0.25, res)
    assert kind == "arima" and len(drift) == 5
    with pytest.raises(ValueError):
        fc.arima_vs_random_walk(r[:50], 5)


def test_choose_drift_momentum():
    r = np.full(100, 0.002)
    d, kind = fc.choose_drift(r, 4, "momentum", 0.25, None)
    assert kind == "momentum_shrunk" and d == pytest.approx(np.full(4, 0.0005))
    d, kind = fc.choose_drift(r[:30], 4, "momentum", 0.25, None)
    assert kind == "zero"
