import math

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from quantik_analysis.derivatives.jumps import merton_price, merton_price_forward
from quantik_analysis.derivatives.vanilla import black76_price, bsm_price

S, K, T, SIG, R, Q = 100.0, 100.0, 0.5, 0.2, 0.05, 0.02


@given(
    k=st.floats(70, 140),
    t=st.floats(0.05, 2),
    sg=st.floats(0.1, 0.6),
    call=st.booleans(),
    mj=st.floats(-0.3, 0.2),
    dj=st.floats(0, 0.4),
)
def test_lambda_zero_equals_bsm(k, t, sg, call, mj, dj):
    a = merton_price(S, k, t, sg, R, Q, 0.0, mj, dj, call)
    assert a == pytest.approx(bsm_price(S, k, t, sg, R, Q, call), rel=1e-13, abs=1e-13)


def test_zero_jump_size_reduces_to_bsm_for_any_intensity():
    a = merton_price(S, K, T, SIG, R, Q, 3.0, 0.0, 0.0)
    assert a == pytest.approx(bsm_price(S, K, T, SIG, R, Q), rel=1e-12)


@settings(deadline=None)
@given(
    st.floats(0.1, 4),
    st.floats(-0.2, 0.1),
    st.floats(0.01, 0.3),
    st.floats(80, 125),
    st.booleans(),
)
def test_put_call_parity_and_martingale(lam, mj, dj, k, call):
    c = merton_price(S, k, T, SIG, R, Q, lam, mj, dj, True)
    p = merton_price(S, k, T, SIG, R, Q, lam, mj, dj, False)
    fwd = S * math.exp((R - Q) * T)
    assert c - p == pytest.approx(math.exp(-R * T) * (fwd - k), abs=1e-9)
    assert (c if call else p) >= 0


def test_jumps_add_tail_value_and_matches_monte_carlo():
    import numpy as np

    lam, mj, dj = 1.5, -0.1, 0.15
    base_otm = bsm_price(S, 130, T, SIG, R, Q, True)
    assert merton_price(S, 130, T, SIG, R, Q, lam, mj, dj, True) > base_otm
    rng = np.random.default_rng(7)
    n = 400_000
    kappa = math.exp(mj + 0.5 * dj**2) - 1
    cnt = rng.poisson(lam * T, n)
    jumps = rng.normal(mj * cnt, dj * np.sqrt(cnt))
    z = rng.standard_normal(n)
    drift = (R - Q - 0.5 * SIG**2 - lam * kappa) * T
    st_ = S * np.exp(drift + SIG * math.sqrt(T) * z + jumps)
    payoff = math.exp(-R * T) * np.maximum(st_ - 105, 0)
    mc, se = payoff.mean(), payoff.std() / math.sqrt(n)
    assert merton_price(S, 105, T, SIG, R, Q, lam, mj, dj, True) == pytest.approx(
        mc, abs=4 * se
    )


def test_large_positive_jumps_need_tilted_tail():
    # Gia tri call khong bi cat sai khi nhay duong lon (duoi Poisson nghieng)
    p = merton_price(S, 100, 2.0, 0.2, R, Q, 8.0, 0.4, 0.3, True)
    p2 = merton_price_forward(
        S * math.exp((R - Q) * 2.0),
        100,
        2.0,
        R,
        0.2,
        8.0,
        0.4,
        0.3,
        True,
        tol=1e-15,
        max_terms=2000,
    )
    assert p == pytest.approx(p2, rel=1e-10)
    fwd = S * math.exp((R - Q) * 2.0)
    c = p
    pp = merton_price_forward(fwd, 100, 2.0, R, 0.2, 8.0, 0.4, 0.3, False)
    assert c - pp == pytest.approx(math.exp(-R * 2.0) * (fwd - 100), abs=1e-8)


def test_validation_and_nonconvergence():
    with pytest.raises(ValueError):
        merton_price(S, K, T, SIG, R, Q, -1.0, 0.0, 0.1)
    with pytest.raises(RuntimeError):
        merton_price_forward(100, 100, 1.0, 0.0, 0.2, 50.0, 0.0, 0.1, True, max_terms=5)


def test_t_zero():
    assert merton_price(110, 100, 0.0, 0.2, R, Q, 2.0, 0.0, 0.1) == pytest.approx(
        black76_price(110, 100, 0.0, 0.2, R)
    )
