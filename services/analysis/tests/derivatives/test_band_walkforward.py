import math
from datetime import date

import numpy as np
import pandas as pd
import pytest
from hypothesis import given
from hypothesis import strategies as st

from quantik_analysis.derivatives import futures as fut
from quantik_analysis.derivatives.calendar import TradingCalendar
from quantik_analysis.derivatives.rules import VN30F, ArbitrageCosts, FuturesSpec
from quantik_analysis.derivatives.strategies import walkforward as wf
from quantik_analysis.derivatives.strategies.orb import OrbConfig, run_orb

from .synth import NB, make_day, mixed_bars, random_walk_bars

ZERO = ArbitrageCosts(0.0, 0.0, 0.0, 0.0, 0.0, 0.0)
S, T, R = 1800.0, 0.25, 0.05
DIVS = [(0.1, 6.0), (0.2, 4.0)]
FREE = FuturesSpec("F", fee_per_side_vnd=0.0, slippage_ticks=0.0)


# ------------------------------------------------------------------ band
def test_zero_cost_equal_rates_collapse_to_cost_of_carry():
    band = fut.fair_value_band(S, T, DIVS, ZERO, FREE, borrow_rate=R, deposit_rate=R)
    f = fut.theoretical_futures(S, T, R, DIVS)
    assert band.lower == pytest.approx(f) and band.upper == pytest.approx(f)
    assert band.carry_fair == pytest.approx(f) and band.width == pytest.approx(
        0, abs=1e-9
    )


def test_band_by_hand():
    c = ArbitrageCosts(0.001, 0.001, 0.0005, 0.0, 0.08, 0.04)
    band = fut.fair_value_band(S, T, DIVS, c)
    fv = 6 * math.exp(0.04 * 0.15) + 4 * math.exp(0.04 * 0.05)
    cf = 2 * VN30F.cost_points_per_side
    up = (S * 1.0015 * math.exp(0.08 * T) - fv + cf) / (1 - 0.0025)
    lo = (S * (1 - 0.0025) * math.exp(0.04 * T) - fv - cf) / 1.0015
    assert band.upper == pytest.approx(up) and band.lower == pytest.approx(lo)
    assert band.lower < band.carry_fair < band.upper


@given(
    s=st.floats(800, 3000),
    t=st.floats(0.01, 1.0),
    rd=st.floats(0.0, 0.06),
    spread=st.floats(0.0, 0.06),
    fee=st.floats(0.0, 0.004),
    extra=st.floats(0.0, 0.004),
)
def test_band_properties(s, t, rd, spread, fee, extra):
    rb = rd + spread
    narrow = ArbitrageCosts(fee, 0.0, 0.0, 0.0, rb, rd)
    wide = ArbitrageCosts(fee + extra, 0.001, 0.0005, 0.0, rb, rd)
    b1 = fut.fair_value_band(s, t, DIVS, narrow)
    b2 = fut.fair_value_band(s, t, DIVS, wide)
    assert b1.lower <= b1.upper and b2.lower <= b2.upper
    assert (
        b2.upper >= b1.upper - 1e-9 and b2.lower <= b1.lower + 1e-9
    )  # chi phi lam band rong ra
    assert (
        b1.lower - 1e-9 <= b1.carry_fair <= b1.upper + 1e-9
    )  # lai trung binh nam trong band


def test_borrow_fee_lowers_lower_bound():
    base = fut.fair_value_band(S, T, (), ArbitrageCosts())
    fee = fut.fair_value_band(S, T, (), ArbitrageCosts(stock_borrow_fee_rate=0.05))
    assert fee.lower < base.lower and fee.upper == pytest.approx(base.upper)


def test_band_flags_and_validation():
    band = fut.fair_value_band(S, T, DIVS)
    inside = fut.basis_band_check(band.carry_fair, S, T, DIVS)
    assert inside.flag == "inside" and inside.excess_points == 0.0
    above = fut.basis_band_check(band.upper + 3.0, S, T, DIVS)
    assert above.flag == "above" and above.excess_points == pytest.approx(3.0)
    below = fut.basis_band_check(band.lower - 2.5, S, T, DIVS)
    assert below.flag == "below" and below.excess_points == pytest.approx(-2.5)
    assert (
        fut.basis_band_check(band.upper, S, T, DIVS).flag == "inside"
    )  # tren bien: chua arbitrage
    with pytest.raises(ValueError):
        fut.fair_value_band(-1, T)
    with pytest.raises(ValueError):
        fut.fair_value_band(S, -1)
    assert ArbitrageCosts().sell_cost_rate > ArbitrageCosts().buy_cost_rate


# --------------------------------------------------------- walk-forward
CAL = TradingCalendar()


@pytest.fixture(scope="module")
def mixed():
    return mixed_bars(700, seed=4, trend_frac=0.3)


def test_special_days_policies():
    a, b = date(2026, 11, 1), date(2027, 1, 31)
    exp = {date(2026, 11, 19), date(2026, 12, 17), date(2027, 1, 21)}
    roll = {date(2026, 11, 20), date(2026, 12, 18), date(2027, 1, 22)}
    P = wf.SpecialDayPolicy
    assert wf.special_days(a, b, CAL, P.INCLUDE) == set()
    assert wf.special_days(a, b, CAL, P.SKIP_EXPIRY) == exp
    assert wf.special_days(a, b, CAL, P.SKIP_ROLL) == roll
    assert wf.special_days(a, b, CAL, P.SKIP_BOTH) == exp | roll


def test_skip_dates_in_run_orb():
    bars = mixed_bars(10, seed=1, trend_frac=1.0)
    full = run_orb(bars, OrbConfig())
    skip = {full.date.iloc[0].date()}
    part = run_orb(bars, OrbConfig(), skip_dates=skip)
    assert len(part) == len(full) - 1 and full.date.iloc[0] not in set(part.date)


def test_variant_names_and_defaults():
    names = [v.name for v in wf.DEFAULT_VARIANTS]
    assert names == ["ORB15_opposite", "ORB15_mid", "ORB30_opposite", "ORB30_mid"]
    assert wf.DEFAULT_VARIANTS[2].config().range_bars == 6


def test_walk_forward_structure_and_oos_on_seeded_edge(mixed):
    res = wf.walk_forward_orb(
        mixed, CAL, train_days=300, test_days=100, policy=wf.SpecialDayPolicy.INCLUDE
    )
    assert len(res.folds) == 4
    for f in res.folds:
        assert f.train_end < f.test_start and f.n_test_days == 100
    for a, b in zip(res.folds, res.folds[1:], strict=False):
        assert b.test_start > a.test_end and b.train_start > a.train_start
    assert len(res.oos_returns) == 400 and res.oos_returns.index.is_unique
    assert res.oos_returns.index.min() > pd.Timestamp(res.folds[0].train_end)
    assert res.oos_sharpe > 1.0 and res.oos_nw_t > 1.5  # trend cai san: co edge OOS
    assert res.n_trials == 4 and res.dsr is not None and 0 <= res.dsr.probability <= 1
    assert sum(res.variant_counts.values()) == 4
    assert set(res.full_sample_sharpe) == {v.name for v in wf.DEFAULT_VARIANTS}
    assert res.oos_max_dd_margin <= 0
    assert res.oos_pnl_pts.sum() > 0


def test_selection_uses_train_only(mixed):
    kw = {"train_days": 300, "test_days": 100, "policy": wf.SpecialDayPolicy.INCLUDE}
    base = wf.walk_forward_orb(mixed, CAL, **kw)
    # pha huy du lieu cua cac ngay TEST cua fold 0 (sau ngay train cuoi) -> bien the chon fold 0 khong doi
    cutoff = pd.Timestamp(base.folds[0].test_start)
    noisy = mixed.copy()
    rng = np.random.default_rng(0)
    mask = noisy.index.normalize() >= cutoff
    noisy.loc[mask, ["open", "high", "low", "close"]] = 1800 + rng.normal(
        0, 1, (int(mask.sum()), 1)
    )
    again = wf.walk_forward_orb(noisy, CAL, **kw)
    assert again.folds[0].variant == base.folds[0].variant
    assert again.folds[0].train_sharpe == pytest.approx(base.folds[0].train_sharpe)


def test_random_walk_has_no_edge_after_selection_and_deflation():
    bars = random_walk_bars(700, seed=8, step=0.5)
    res = wf.walk_forward_orb(bars, CAL, train_days=300, test_days=100)
    assert res.oos_sharpe < 1.0
    assert res.dsr is None or res.dsr.probability < 0.9
    assert res.oos_pnl_pts.sum() < 0 or res.oos_sharpe < 1.0


def test_policy_changes_trade_set_and_overrides(mixed):
    kw = {"train_days": 300, "test_days": 100, "variants": wf.DEFAULT_VARIANTS[:1]}
    inc = wf.walk_forward_orb(mixed, CAL, policy=wf.SpecialDayPolicy.INCLUDE, **kw)
    both = wf.walk_forward_orb(
        mixed, CAL, policy=wf.SpecialDayPolicy.SKIP_BOTH, n_trials=5, **kw
    )
    assert (
        both.n_trials == 5 and inc.n_trials == 1 and inc.dsr is None
    )  # 1 trial: khong DSR
    assert (both.oos_returns != 0).sum() < (inc.oos_returns != 0).sum()


def test_walk_forward_validation(mixed):
    with pytest.raises(ValueError):
        wf.walk_forward_orb(mixed, CAL, train_days=10)
    with pytest.raises(ValueError):
        wf.walk_forward_orb(mixed, CAL, train_days=600, test_days=200)
    with pytest.raises(ValueError):
        wf.walk_forward_orb(mixed, CAL, variants=())


def test_no_overnight_fee_in_orb_costs():
    """ORB dong trong ngay: chi phi chi gom phi + truot gia, khong co VSDC qua dem."""
    bars = pd.concat([make_day("2024-03-04", np.linspace(1800, 1830, NB))])
    t = run_orb(bars, OrbConfig(), VN30F).iloc[0]
    assert t.cost_pts == pytest.approx(2 * (5_700 / 100_000 + 0.1))
    assert t.cost_pts == pytest.approx(2 * VN30F.cost_points_per_side)
    huge_vsdc = FuturesSpec("H", vsdc_fee_per_night_vnd=1e9)
    assert run_orb(bars, OrbConfig(), huge_vsdc).iloc[0].cost_pts == t.cost_pts
