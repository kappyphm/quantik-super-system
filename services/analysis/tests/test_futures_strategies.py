"""ATR trailing stop, range-width sizing, the afternoon add-on and the strategy library."""

from __future__ import annotations

from datetime import timedelta
from math import sqrt

import pytest

from app.futures.orb import OrbParams, orb_today, orb_trades, range_sizes, session_atr
from app.futures.strategies import (
    AFTERNOON,
    BY_ID,
    LIBRARY,
    orb_with_afternoon_addon,
    today_with_afternoon_addon,
)
from tests.test_futures_orb import COST, DAY, LAB, flat_session


def history(n: int, start=DAY):
    """``n`` quiet sessions before ``start`` (weekdays), each with true range 1 on range bars, 1 elsewhere."""
    out, d = [], start
    while len(out) < n:
        d -= timedelta(days=1)
        if d.weekday() < 5:
            out.append(flat_session(d))
    return [b for s in reversed(out) for b in s]


def test_session_atr_uses_only_prior_sessions():
    bars = history(14) + flat_session()
    from app.futures.orb import _by_session
    atr = session_atr(_by_session(bars, OrbParams()), 14)
    assert set(atr) == {DAY}
    # quiet session: 3 range bars with TR 2, the rest TR 1, plus no gap
    expected = (3 * 2 + (len(LAB) - 3) * 1) / len(LAB)
    assert atr[DAY] == pytest.approx(expected)


def test_atr_trail_exits_after_giveback_and_skips_warm_up():
    p = OrbParams(trail_atr_k=1.0)
    assert orb_trades(flat_session(), p) == []  # no ATR history yet
    d = (3 * 2 + (len(LAB) - 3)) / len(LAB) * sqrt(12)
    day = flat_session(overrides={
        "09:30": (1000, 1002, 1000, 1001.5),   # breakout
        "09:35": (1001.6, 1010, 1001, 1009),   # entry at 1001.6, high 1010
        "09:40": (1009, 1009, 1004, 1010 - d - 0.1),  # close below 1010 - d -> stop
        "09:45": (1005, 1006, 1004, 1005),     # exit at this open
    })
    (t,) = orb_trades(history(14) + day, p)
    assert (t.entry_price, t.exit_label, t.exit_price, t.exit_reason) == (1001.6, "09:45", 1005, "opposite_side")
    # the opposite-side rule would have held: every later close stays above 999
    (base,) = orb_trades(day)
    assert base.exit_reason == "session_close"


def test_trailing_stop_level_in_live_state():
    p = OrbParams(trail_atr_k=1.0)
    d = (3 * 2 + (len(LAB) - 3)) / len(LAB) * sqrt(12)
    day = flat_session(overrides={
        "09:30": (1000, 1002, 1000, 1001.5),
        "09:35": (1001.6, 1010, 1001, 1009),
    })
    live = [b for b in day if b.label <= "09:35"]
    state = orb_today(history(14) + live, p)
    assert state["state"] == "long" and state["stop_level"] == pytest.approx(1010 - d)


def test_range_sizes_scale_inverse_to_width_with_cap():
    p = OrbParams(size_by_range=True)
    from app.futures.orb import _by_session
    narrow = flat_session(overrides={lab: (1000, 1000.5, 999.5, 1000) for lab in ("09:00", "09:05", "09:10")})
    sizes = range_sizes(_by_session(history(20) + narrow, p), p)
    assert sizes[DAY] == pytest.approx(2.0)  # median width 2 / width 1
    tiny = flat_session(overrides={lab: (1000, 1000.2, 999.8, 1000) for lab in ("09:00", "09:05", "09:10")})
    assert range_sizes(_by_session(history(20) + tiny, p), p)[DAY] == 2.0  # capped
    assert range_sizes(_by_session(history(5) + narrow, p), p)[DAY] == 1.0  # too little history


def test_sized_trade_scales_backtest_not_per_contract_pnl():
    from app.futures.orb import orb_backtest_stats
    p = OrbParams(size_by_range=True)
    day = flat_session(overrides={
        "09:00": (1000, 1000.5, 999.5, 1000), "09:05": (1000, 1000.5, 999.5, 1000),
        "09:10": (1000, 1000.5, 999.5, 1000),
        "09:30": (1000, 1002, 1000, 1001.5), "09:35": (1001.6, 1003, 1001, 1002),
        "14:25": (1004, 1006, 1003, 1005),
    })
    (t,) = orb_trades(history(20) + day, p)
    assert t.size == pytest.approx(2.0) and t.pnl_points == pytest.approx(3.4 - COST)
    assert orb_backtest_stats([t])["net_pnl_vnd"] == round(2 * (3.4 - COST) * 100_000)


def test_afternoon_addon_only_when_morning_is_flat():
    afternoon_break = {
        "13:00": (1000, 1001, 999, 1000), "13:05": (1000, 1001, 999, 1000), "13:10": (1000, 1001, 999, 1000),
        "13:30": (1000, 1002, 1000, 1001.5), "13:35": (1001.6, 1003, 1001, 1002),
    }
    quiet_morning = flat_session(overrides=afternoon_break)
    trades = orb_with_afternoon_addon(quiet_morning)
    assert [(t.entry_label, t.side) for t in trades] == [("13:35", 1)]
    busy = dict(afternoon_break, **{"09:30": (1000, 1002, 1000, 1001.5), "09:35": (1001.6, 1003, 1001, 1002)})
    held = orb_with_afternoon_addon(flat_session(overrides=busy))
    assert [t.entry_label for t in held] == ["09:35"]  # morning held to the close blocks the afternoon leg
    assert orb_trades(quiet_morning, AFTERNOON)[0].entry_label == "13:35"


def test_addon_live_state_switches_to_afternoon_leg():
    day = flat_session(overrides={
        "13:00": (1000, 1001, 999, 1000), "13:05": (1000, 1001, 999, 1000), "13:10": (1000, 1001, 999, 1000),
        "13:30": (1000, 1002, 1000, 1001.5),
    })
    morning_only = [b for b in day if b.label <= "11:00"]
    assert today_with_afternoon_addon(morning_only)["leg"] == "morning"
    afternoon = [b for b in day if b.label <= "13:30"]
    state = today_with_afternoon_addon(afternoon)
    assert state["leg"] == "afternoon" and state["state"] == "long"


def test_library_statuses_and_reference():
    assert LIBRARY[0].id == "orb15"
    assert BY_ID["orb15"].status == "reference"
    assert {s.status for s in LIBRARY} == {"reference", "experimental"}
    assert all(s.evidence["holdout_sharpe"] > 0 for s in LIBRARY)
