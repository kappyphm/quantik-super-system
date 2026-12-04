import math

import numpy as np
import pytest
from scipy import stats

from quantik_analysis import backtests as bt


def test_kupiec_matches_hand_computation():
    # T=250, x=5, p=1%: LR = -2[(245 ln .99 + 5 ln .01) - (245 ln .98 + 5 ln .02)]
    t, x, p = 250, 5, 0.01
    ph = x / t
    hand = -2 * ((t - x) * math.log(1 - p) + x * math.log(p)) + 2 * (
        (t - x) * math.log(1 - ph) + x * math.log(ph))
    lr, pv = bt.kupiec_pof(x, t, p)
    assert lr == pytest.approx(hand) == pytest.approx(1.956809788, abs=1e-8)
    assert pv == pytest.approx(stats.chi2.sf(hand, 1))
    assert pv == pytest.approx(0.16185, abs=1e-4)
    # critical value: LR = 3.841 <-> p = 0.05 với chi2(1)
    assert stats.chi2.sf(3.841458820694124, 1) == pytest.approx(0.05)


def test_kupiec_edges():
    lr, pv = bt.kupiec_pof(0, 250, 0.01)
    assert lr == pytest.approx(-2 * 250 * math.log(0.99))
    assert pv < 0.2
    lr0, pv0 = bt.kupiec_pof(int(0.05 * 200), 200, 0.05)
    assert lr0 == pytest.approx(0, abs=1e-9) and pv0 == pytest.approx(1)


def test_christoffersen_independence_by_hand():
    hits = np.array([0, 0, 1, 1, 0, 0, 0, 1, 0, 0, 0, 0])
    # chuyển trạng thái: n00=6, n01=2, n10=2, n11=1 (đếm tay)
    n00, n01, n10, n11 = 6, 2, 2, 1
    pi = (n01 + n11) / 11
    p01, p11 = n01 / (n00 + n01), n11 / (n10 + n11)
    hand = -2 * ((n00 + n10) * math.log(1 - pi) + (n01 + n11) * math.log(pi)) + 2 * (
        n00 * math.log(1 - p01) + n01 * math.log(p01) + n10 * math.log(1 - p11) + n11 * math.log(p11))
    lr, pv = bt.christoffersen_independence(hits)
    assert lr == pytest.approx(hand) == pytest.approx(0.0745103, abs=1e-6)
    assert pv == pytest.approx(stats.chi2.sf(hand, 1))


def test_christoffersen_detects_clustering_and_cc_is_sum():
    clustered = np.zeros(500, dtype=int)
    clustered[100:110] = 1
    clustered[300:310] = 1
    lr_ind, p_ind = bt.christoffersen_independence(clustered)
    assert p_ind < 0.001
    lr_cc, p_cc = bt.christoffersen_cc(clustered, 0.04)
    lr_uc, _ = bt.kupiec_pof(20, 500, 0.04)
    assert lr_cc == pytest.approx(lr_uc + lr_ind)
    assert p_cc == pytest.approx(stats.chi2.sf(lr_cc, 2))
    assert stats.chi2.sf(5.991464547107979, 2) == pytest.approx(0.05)
    assert bt.christoffersen_independence(np.array([0]))[1] == 1.0
    assert bt.christoffersen_independence(np.zeros(50, dtype=int))[0] == pytest.approx(0)


def test_basel_traffic_light_at_250_days_99():
    zones = {e: bt.basel_traffic_light(e, 250, 0.99) for e in range(14)}
    assert all(zones[e] == "green" for e in range(5))
    assert all(zones[e] == "yellow" for e in range(5, 10))
    assert all(zones[e] == "red" for e in range(10, 14))


def test_var_backtest_calibrated_vs_miscalibrated():
    rng = np.random.default_rng(0)
    n = 1500
    sigma = np.full(n, 0.01)
    nu = np.full(n, 6.0)
    z = rng.standard_t(6, n) * math.sqrt(4 / 6)
    r = sigma * z
    ok = bt.var_backtest(r, np.zeros(n), sigma, nu, 0.95)
    assert ok["status"] == "pass" and ok["n"] == n and ok["basel_zone"] == "green"
    bad = bt.var_backtest(r * 2.0, np.zeros(n), sigma, nu, 0.99)
    assert bad["status"] == "fail"
    short = bt.var_backtest(r[:300], np.zeros(300), sigma[:300], nu[:300], 0.95)
    assert short["status"] == "insufficient_oos"
    tiny = bt.var_backtest(r[:10], np.zeros(10), sigma[:10], nu[:10], 0.95)
    assert tiny["status"] == "insufficient_data"
    normal = bt.var_backtest(r, np.zeros(n), sigma, np.full(n, np.nan), 0.95)
    assert normal["n"] == n


def test_conformal_quantile_and_coverage():
    scores = np.arange(1.0, 100.0)  # 99 điểm
    # k = ceil((n+1)(1-a)) = ceil(100*0.9) = 90
    assert bt.conformal_quantile(scores, 0.1) == 90.0
    assert math.isnan(bt.conformal_quantile(np.array([]), 0.1))
    assert bt.conformal_quantile(np.array([1.0, 2.0]), 0.001) == 2.0


def test_conformal_coverage_close_to_nominal_on_synthetic():
    rng = np.random.default_rng(1)
    cal = np.abs(rng.standard_normal(5000))
    test = np.abs(rng.standard_normal(20000))
    for alpha in (0.05, 0.1, 0.2):
        res = bt.conformal_coverage(cal, test, alpha)
        assert abs(res["coverage"] - (1 - alpha)) < 0.03
        assert res["within_tolerance"]
    off = bt.conformal_coverage(cal, test * 3, 0.1)
    assert not off["within_tolerance"]
    assert bt.conformal_coverage(cal, np.array([]), 0.1)["within_tolerance"] is False


def test_wilson_ci():
    lo, hi = bt.wilson_ci(54, 100)
    assert (lo, hi) == (pytest.approx(0.44265, abs=1e-4), pytest.approx(0.63439, abs=1e-4))
    assert bt.wilson_ci(0, 10)[0] == 0.0 and bt.wilson_ci(10, 10)[1] == pytest.approx(1.0)
    assert math.isnan(bt.wilson_ci(0, 0)[0])


def test_brier_skill_ece_reliability():
    y = np.array([1, 0, 1, 1, 0, 0, 1, 0, 1, 1], dtype=float)
    p = np.full(10, y.mean())
    assert bt.brier(p, y) == pytest.approx(y.mean() * (1 - y.mean()))
    assert bt.brier_skill(p, y) == pytest.approx(0.0)
    perfect = bt.brier_skill(y, y)
    assert perfect == pytest.approx(1.0)
    assert bt.brier_skill(np.zeros(3), np.zeros(3)) == 0.0
    assert bt.brier_skill(p, y, base_p=0.5) == pytest.approx(0.04)
    assert bt.ece(p, y) == pytest.approx(0.0, abs=1e-12)
    liar = np.where(y == 1, 0.1, 0.9)
    assert bt.ece(liar, y) == pytest.approx(0.9)
    rel = bt.reliability(np.linspace(0.05, 0.95, 100), np.tile([0.0, 1.0], 50))
    assert len(rel) == 10 and sum(b["n"] for b in rel) == 100


def test_calibration_status_labels():
    ok = {"level": 0.95, "status": "pass"}
    assert bt.calibration_status([ok], [])["status"] == "calibrated"
    fail = bt.calibration_status([{"level": 0.99, "status": "fail"}], [])
    assert fail["status"] == "not_calibrated" and fail["label"] == "model not calibrated"
    insuf = bt.calibration_status([{"level": 0.99, "status": "insufficient_oos"}], [])
    assert insuf["status"] == "insufficient_data"
    cov = bt.calibration_status([ok], [{"within_tolerance": False, "horizon": 5}])
    assert cov["status"] == "not_calibrated"
    assert bt.calibration_status([], [])["status"] == "insufficient_data"
