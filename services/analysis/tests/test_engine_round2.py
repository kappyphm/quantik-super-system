import numpy as np
import pandas as pd
import pytest
from engine_synth import make_ohlcv, sim_gjr

from quantik_analysis import backtests as bt
from quantik_analysis import probability as pb
from quantik_analysis import quality
from quantik_analysis import score_validation as sv
from quantik_analysis import volatility as vol


# ---- chất lượng: đơn vị và điều chỉnh giá --------------------------------
def test_unit_suspect_flag_for_thousand_dong_prices():
    d = make_ohlcv(np.clip(sim_gjr(200, seed=1), -0.05, 0.05), p0=25.0)
    q = quality.audit(d)
    assert "PRICE_UNIT_SUSPECT" in q.flags and "PRICE_UNIT_SUSPECT" in q.issues
    assert q.score == 90 and q.details["median_close"] < 1000
    ok = quality.audit(make_ohlcv(np.clip(sim_gjr(200, seed=1), -0.05, 0.05)))
    assert ok.flags == ()


def test_unexplained_gap_flags_unadjusted_corporate_action():
    r = np.clip(sim_gjr(200, seed=2), -0.05, 0.05)
    r[100] = np.log(0.5)  # chia tách 2:1 chưa điều chỉnh
    q = quality.audit(make_ohlcv(r))
    assert "SUSPECT_UNADJUSTED_CORPORATE_ACTION" in q.flags
    assert q.details["n_gaps"] == 1 and len(q.details["gap_dates"]) == 1


def test_gap_after_missing_sessions_is_not_flagged():
    r = np.clip(sim_gjr(200, seed=2), -0.05, 0.05)
    r[100] = np.log(0.8)
    d = make_ohlcv(r)
    d = d.drop(d.index[95:100])  # nghỉ giao dịch dài: gap hợp lệ
    assert "SUSPECT_UNADJUSTED_CORPORATE_ACTION" not in quality.audit(d).flags


def test_gap_limit_depends_on_exchange():
    r = np.clip(sim_gjr(200, seed=2), -0.05, 0.05)
    r[100] = np.log(1.12)
    d = make_ohlcv(r)
    assert quality.audit(d, "HOSE").flags
    assert not quality.audit(d, "UPCOM").flags


# ---- GARCH: ngày khoá trần/sàn bị kiểm duyệt -----------------------------
def _censored_sample(n=1200, seed=3, limit=0.07):
    raw = sim_gjr(n, omega=0.2, seed=seed)
    lock = np.abs(raw) >= limit
    return np.clip(raw, -limit, limit), lock


def test_lock_days_excluded_from_garch_fit():
    r, lock = _censored_sample()
    assert lock.sum() >= 5
    m_all, _ = vol.fit_gjr_garch(r)
    m_ex, v_ex = vol.fit_gjr_garch(r, lock)
    assert m_ex != m_all and v_ex > 0
    # bỏ ngày khoá (lợi suất bị cắt) không được làm persistence lệch đáng kể mà vẫn hợp lệ
    assert m_ex.persistence < 1 and m_ex.kind == "gjr_garch_t"


def test_trailing_lock_days_propagate_variance():
    r, _ = _censored_sample()
    lock = np.zeros(len(r), dtype=bool)
    lock[[100, 300, 500]] = True
    clean = lock.copy()
    trailing = lock.copy()
    trailing[-3:] = True
    _, v1 = vol.fit_gjr_garch(r, clean)
    _, v2 = vol.fit_gjr_garch(r, trailing)
    assert v1 > 0 and v2 > 0 and v1 != v2


def test_lock_ignored_when_too_few_observations_left():
    r = sim_gjr(150, seed=1)
    lock = np.ones(150, dtype=bool)
    a = vol.fit_gjr_garch(r, lock)
    b = vol.fit_gjr_garch(r)
    assert a == b


def test_rolling_garch_reports_lock_exclusions_and_cache_hits():
    r, lock = _censored_sample(600)
    rv = vol.rolling_garch(r, 400, 250, 50, lock)
    assert rv.n_lock_excluded == int(lock[-400:].sum()) > 0
    before = len(vol._FIT_CACHE)
    vol.rolling_garch(r, 400, 250, 50, lock)
    assert len(vol._FIT_CACHE) == before  # lần hai toàn cache hit
    vol.clear_fit_cache()
    assert len(vol._FIT_CACHE) == 0


def test_cache_eviction(monkeypatch):
    monkeypatch.setattr(vol, "_FIT_CACHE_SIZE", 2)
    for seed in range(3):
        vol.fit_gjr_garch(sim_gjr(120, seed=seed))
    assert len(vol._FIT_CACHE) == 2


# ---- score validation ------------------------------------------------------
def _signal_world(n=1500, strength=0.004, seed=0, h=10):
    """Điểm AR(1) chậm; lợi suất ngày kế tiếp phụ thuộc điểm (tín hiệu cài sẵn)."""
    rng = np.random.default_rng(seed)
    z = np.zeros(n)
    for t in range(1, n):
        z[t] = 0.95 * z[t - 1] + rng.normal()
    score = pd.Series(50 + 15 * z / z.std(), index=pd.bdate_range("2019-01-01", periods=n))
    zs = (z - z.mean()) / z.std()
    r = np.r_[0.0, strength * zs[:-1]] + rng.normal(0, 0.01, n)
    close = pd.Series(100 * np.exp(np.cumsum(r)), index=score.index)
    return score, close, h


def test_validation_passes_planted_signal():
    score, close, h = _signal_world(strength=0.004)
    res = sv.validate_score(score, close, h)
    assert res.passed, res.reasons
    assert res.mean_ic > 0.05 and res.nw_t > 2 and res.positive_fold_share >= 0.6
    assert res.n_folds >= 4 and res.to_dict()["passed"] is True


def test_validation_rejects_noise():
    fails = 0
    for seed in range(6):
        score, close, h = _signal_world(strength=0.0, seed=seed)
        res = sv.validate_score(score, close, h)
        fails += not res.passed
    assert fails >= 5  # nhiễu hầu như không bao giờ qua cổng


def test_validation_rejects_wrong_sign_and_short_history():
    score, close, h = _signal_world(strength=0.004)
    inverted = sv.validate_score(100 - score, close, h)
    assert not inverted.passed and "MEAN_IC_BELOW_MIN" in inverted.reasons
    short = sv.validate_score(score.iloc[:100], close.iloc[:100], h)
    assert not short.passed and short.mean_ic is None and short.reasons[0].startswith("INSUFFICIENT")


def test_validation_unstable_and_few_folds():
    score, close, h = _signal_world(n=400, strength=0.004)
    res = sv.validate_score(score, close, h, fold_len=63)
    assert "TOO_FEW_FOLDS" in res.reasons or res.n_folds >= 4
    # tín hiệu đổi dấu giữa 2 nửa mẫu: IC tổng ~0 và fold bất ổn
    s2, c2, h2 = _signal_world(n=1500, strength=0.004, seed=1)
    flipped = s2.copy()
    flipped.iloc[750:] = 100 - flipped.iloc[750:]
    res2 = sv.validate_score(flipped, c2, h2)
    assert not res2.passed


def test_validation_with_probabilities():
    score, close, h = _signal_world()
    rng = np.random.default_rng(0)
    p = rng.uniform(0.2, 0.8, 600)
    y = (rng.uniform(size=600) < p).astype(float)
    good = sv.validate_score(score, close, h, probs=p, outcomes=y)
    assert good.brier_skill > 0 and good.ece < 0.1 and good.reliability_slope is not None
    liar = sv.validate_score(score, close, h, probs=1 - p, outcomes=y)
    assert {"BRIER_SKILL_NOT_POSITIVE", "RELIABILITY_SLOPE_OUT_OF_RANGE"} <= set(liar.reasons)
    assert not liar.passed


def test_newey_west_t_properties():
    rng = np.random.default_rng(0)
    x = rng.normal(0.2, 1, 500)
    t0 = sv.newey_west_t(x, 0)
    assert t0 == pytest.approx(x.mean() / (x.std() / np.sqrt(500)), rel=1e-9)
    ar = np.zeros(2000)
    for i in range(1, 2000):
        ar[i] = 0.8 * ar[i - 1] + rng.normal()
    ar += 0.1
    assert abs(sv.newey_west_t(ar, 20)) < abs(sv.newey_west_t(ar, 0))  # hiệu chỉnh tự tương quan
    assert sv.newey_west_t(np.zeros(10), 2) == 0.0
    assert np.isnan(sv._rank_ic(np.ones(10), np.arange(10.0)))


# ---- reliability slope -----------------------------------------------------
def test_reliability_slope():
    rng = np.random.default_rng(1)
    p = rng.uniform(0.05, 0.95, 20000)
    y = (rng.uniform(size=20000) < p).astype(float)
    assert bt.reliability_slope(p, y) == pytest.approx(1.0, abs=0.08)
    shrunk = 0.5 + 0.3 * (p - 0.5)  # dự báo co hẹp -> slope ~ 1/0.3 > 1.2
    assert bt.reliability_slope(shrunk, y) > 1.2
    over = np.clip(0.5 + 2 * (p - 0.5), 0.001, 0.999)  # quá tự tin -> slope < 0.8
    assert bt.reliability_slope(over, y) < 0.8
    assert np.isnan(bt.reliability_slope(np.full(100, 0.5), y[:100]))
    assert np.isnan(bt.reliability_slope(np.array([0.1, 0.9]), np.array([0.0, 1.0])))


def test_probability_calibration_reports_slope():
    close = make_ohlcv(sim_gjr(1500, seed=10))["close"]
    cal = pb.probability_calibration(close, 10)
    assert "reliability_slope" in cal and isinstance(cal["slope_in_range"], bool)
    if not cal["slope_in_range"]:
        assert cal["passes_gate"] is False
