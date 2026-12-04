import math

import numpy as np
import pytest

from quantik_analysis.derivatives import scenarios as sc
from quantik_analysis.derivatives.rules import FuturesSpec
from quantik_analysis.derivatives.vanilla import black76_price, bsm_price
from quantik_analysis.derivatives.warrants import FixingSet, Warrant, mm_price

F0, S0, T = 1810.0, 1800.0, 0.25
FUT = sc.FuturesPosition("VN30", 3, F0, S0, T)
CALL = sc.VanillaPosition(
    "VN30", 10, 1800.0, 1800.0, T, 0.2, 0.05, True, 0.02, "bsm", 100_000.0
)
CW = sc.WarrantPosition(
    "HPG",
    10_000,
    Warrant(25_000, 4.0),
    27_000.0,
    0.35,
    0.05,
    0.25,
    FixingSet((0.24, 0.245, 0.248, 0.249, 0.25)),
)


def test_futures_pnl_linear_in_spot():
    grid = sc.pnl_matrix([FUT], [-0.05, 0.0, 0.05])
    assert grid.pnl.shape == (3, 1, 1)
    assert grid.pnl[:, 0, 0] == pytest.approx([-0.05 * F0 * 3e5, 0.0, 0.05 * F0 * 3e5])
    # vol khong anh huong futures; thoi gian troi qua hoi tu basis (carry giu nguyen)
    g2 = sc.pnl_matrix([FUT], [0.0], [-0.1, 0.1], [0.0, 30.0])
    assert g2.pnl[0, 0, 0] == g2.pnl[0, 1, 0] == 0.0
    carry = math.log(F0 / S0) / T
    assert g2.pnl[0, 0, 1] == pytest.approx(
        3e5 * F0 * (math.exp(-carry * 30 / 365) - 1)
    )
    assert g2.at_day(1).shape == (1, 2)


def test_vanilla_zero_shock_zero_pnl_and_theta_decay():
    g = sc.pnl_matrix([CALL], [0.0], [0.0], [0.0, 1.0, 10.0])
    assert g.pnl[0, 0, 0] == 0.0
    assert g.pnl[0, 0, 2] < g.pnl[0, 0, 1] < 0  # long call mat gia tri theo thoi gian
    up = sc.pnl_matrix([CALL], [0.0], [0.05], [0.0]).pnl[0, 0, 0]
    assert up > 0  # long vega
    exp_price = bsm_price(1800 * 1.02, 1800, T, 0.2, 0.05, 0.02, True)
    base = bsm_price(1800, 1800, T, 0.2, 0.05, 0.02, True)
    assert sc.pnl_matrix([CALL], [0.02]).pnl[0, 0, 0] == pytest.approx(
        10 * 1e5 * (exp_price - base)
    )


def test_black76_vanilla_and_expiry_clamp():
    pos = sc.VanillaPosition(
        "VN30F", -2, 1800.0, 1850.0, 0.1, 0.18, 0.04, False, 0.0, "black76", 1.0
    )
    g = sc.pnl_matrix(
        [pos], [0.0], [0.0], [0.0, 365.0]
    )  # troi qua han dao han -> gia tri noi tai
    assert g.pnl[0, 0, 0] == 0.0
    base = black76_price(1800, 1850, 0.1, 0.18, 0.04, False)
    assert g.pnl[0, 0, 1] == pytest.approx(-2 * (50 - base))


def test_warrant_position_values():
    base = 10_000 * mm_price(
        Warrant(25_000, 4.0), 27_000, 0.35, 0.05, 0.0, 0.25, CW.fixings
    )
    assert sc.portfolio_value([CW]) == pytest.approx(base)
    grid = sc.pnl_matrix([CW], [-0.1, 0.0, 0.1], [-0.05, 0.0, 0.05], [0, 5])
    assert grid.pnl.shape == (3, 3, 2)
    assert np.all(np.diff(grid.pnl[:, 1, 0]) > 0)  # tang theo spot
    assert np.all(np.diff(grid.pnl[1, :, 0]) > 0)  # tang theo vol
    assert grid.pnl[1, 1, 1] < 0 and grid.pnl[1, 1, 0] == 0
    assert grid.worst() == grid.pnl.min()
    # qua het han: fixing roi vao t=0 -> khong loi
    assert sc.portfolio_value([CW], days=365.0) >= 0


def test_betas_apply_per_underlying():
    pf = [FUT, CW]
    beta = {"HPG": 1.5}
    a = sc.portfolio_value(pf, 0.02, betas=beta)
    b = sc.portfolio_value([FUT], 0.02) + sc.portfolio_value([CW], 0.03)
    assert a == pytest.approx(b)


def test_cash_delta_and_hedge_ratio():
    assert sc.cash_delta([FUT]) == pytest.approx(3 * 1e5 * F0, rel=1e-9)
    pf = [CALL]
    n_fut = sc.futures_hedge_ratio(pf, F0)
    assert n_fut < 0  # call dai -> ban futures
    hedge = sc.FuturesPosition("VN30", n_fut, F0, S0, T)
    assert sc.cash_delta(pf + [hedge]) == pytest.approx(
        0.0, abs=1e-3 * abs(sc.cash_delta(pf))
    )
    # chi dinh underlying: portfolio hon hop
    assert sc.cash_delta([FUT, CW], "HPG") == pytest.approx(sc.cash_delta([CW]))
    spec = FuturesSpec("M", multiplier=50_000)
    assert sc.futures_hedge_ratio(pf, F0, spec) == pytest.approx(2 * n_fut)
    assert sc.futures_hedge_ratio(pf, F0, beta=2.0) == pytest.approx(n_fut / 2)


def test_futures_expired_value_has_no_carry():
    f = sc.FuturesPosition("X", 1, 1800.0, 1800.0, 0.0)
    assert f.value(0.01, 0.0, 0.5) == pytest.approx(1800 * 1.01 * 100_000)
