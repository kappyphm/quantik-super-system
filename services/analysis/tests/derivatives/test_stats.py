import math

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from quantik_analysis.derivatives.strategies import stats as s


def test_sharpe():
    x = np.array([1.0, -1.0, 2.0, 0.0])
    assert s.sharpe(x) == pytest.approx(x.mean() / x.std() * math.sqrt(252))
    assert s.sharpe(x, periods=12) == pytest.approx(x.mean() / x.std() * math.sqrt(12))
    assert s.sharpe(np.ones(5)) == 0.0


def test_nw_t_lag0_equals_plain_and_autocorr_penalty():
    rng = np.random.default_rng(0)
    x = rng.normal(0.1, 1, 500)
    assert s.nw_t(x, lag=0) == pytest.approx(x.mean() / (x.std() / math.sqrt(len(x))))
    # chuoi tu tuong quan duong: |t| NW nho hon t thuong
    e = rng.normal(size=3000)
    ar = np.empty_like(e)
    ar[0] = e[0]
    for i in range(1, len(e)):
        ar[i] = 0.7 * ar[i - 1] + e[i]
    ar += 0.1
    assert abs(s.nw_t(ar, lag=10)) < abs(s.nw_t(ar, lag=0))
    assert s.nw_t(np.ones(10)) == 0.0
    with pytest.raises(ValueError):
        s.nw_t(np.array([1.0]))


@given(st.integers(5, 60), st.floats(1, 20), st.integers(0, 10_000))
def test_bootstrap_indices_valid(n, block, seed):
    idx = s.stationary_bootstrap_indices(n, 50, block, np.random.default_rng(seed))
    assert idx.shape == (50, n) and idx.min() >= 0 and idx.max() < n
    # tiep noi lien tuc (mod n) hoac nhay: ty le nhay ~ 1/block
    cont = (idx[:, 1:] == (idx[:, :-1] + 1) % n).mean()
    assert cont >= 1 - 1 / block - 0.25


def test_bootstrap_block_length_and_errors():
    n, block = 400, 8.0
    idx = s.stationary_bootstrap_indices(n, 400, block, np.random.default_rng(3))
    jumps = (idx[:, 1:] != (idx[:, :-1] + 1) % n).mean()
    assert jumps == pytest.approx(1 / block * (1 - 1 / n), abs=0.01)
    with pytest.raises(ValueError):
        s.stationary_bootstrap_indices(10, 5, 0.5, np.random.default_rng(0))


def test_bootstrap_ci_covers_truth_and_reproducible():
    rng = np.random.default_rng(4)
    x = rng.normal(0.05, 1.0, 750)
    lo, hi = s.bootstrap_ci(x, reps=600, mean_block=5)
    assert lo < s.sharpe(x) < hi and hi - lo > 0.3
    assert s.bootstrap_ci(x, reps=600, mean_block=5) == (lo, hi)
    mlo, mhi = s.bootstrap_ci(x, stat=np.mean, reps=600)
    assert mlo < x.mean() < mhi
    # chuoi tu tuong quan: CI rong hon khi block dai
    ar = np.cumsum(rng.normal(size=750)) * 0.02 + rng.normal(size=750) * 0.2
    short = s.bootstrap_ci(np.diff(ar), reps=500, mean_block=1)
    assert short[1] > short[0]


def test_dsr_properties():
    rng = np.random.default_rng(1)
    x = rng.normal(0.1, 1.0, 1000)
    p1 = s.deflated_sharpe(x, 2, 0.01)
    p2 = s.deflated_sharpe(x, 100, 0.01)
    assert 0 < p2.probability < p1.probability < 1
    assert p2.sr0_annual > p1.sr0_annual > 0
    assert p1.sr_annual == pytest.approx(s.sharpe(x) * 1.0, rel=0.05)
    strong = s.deflated_sharpe(rng.normal(0.5, 1.0, 1000), 21, 0.0005)
    assert strong.probability > 0.999
    weak = s.deflated_sharpe(rng.normal(0.0, 1.0, 1000), 100, 0.01)
    assert weak.probability < 0.2
    with pytest.raises(ValueError):
        s.deflated_sharpe(np.ones(10), 5, 0.1)
    with pytest.raises(ValueError):
        s.expected_max_sharpe(1, 0.1)


def test_expected_max_sharpe_matches_formula():
    from scipy.stats import norm

    n, var = 21, 0.0004
    g = s.EULER_GAMMA
    ref = math.sqrt(var) * (
        (1 - g) * norm.ppf(1 - 1 / n) + g * norm.ppf(1 - 1 / (n * math.e))
    )
    assert s.expected_max_sharpe(n, var) == pytest.approx(ref)


def test_max_drawdown():
    assert s.max_drawdown(np.array([1.0, -2.0, 1.0, -1.0])) == -2.0
    assert s.max_drawdown(np.array([1.0, 2.0])) == 0.0
    assert s.max_drawdown(np.array([-1.0, -1.0])) == -2.0  # tinh tu dinh khoi dau = 0
    assert s.max_drawdown(np.array([])) == 0.0


def test_margin_returns_and_drawdown():
    pnl = np.array([10.0, -20.0, 5.0])
    price = np.array([1800.0, 1800.0, 1800.0])
    r = s.returns_on_margin(pnl, price, 0.17)
    assert r == pytest.approx(pnl / (0.17 * 1800))
    assert s.max_drawdown_on_margin(pnl, price, 0.17) == pytest.approx(
        -20 / (0.17 * 1800)
    )
    assert s.returns_on_margin(np.array([1.0]), 100.0, 0.2) == pytest.approx([0.05])
