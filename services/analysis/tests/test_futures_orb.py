"""Opening range breakout: hand-built sessions, equivalence with the research rule, edge health."""

from __future__ import annotations

import random
from datetime import date, datetime, timedelta
from math import sqrt

import pytest

from app.futures.intraday import ICT, IntradayBar
from app.futures.orb import (
    OrbParams,
    OrbTrade,
    edge_health,
    newey_west_t,
    orb_backtest_stats,
    orb_today,
    orb_trades,
)

AM = [f"{h:02d}:{m:02d}" for h in (9, 10) for m in range(0, 60, 5)] + [f"11:{m:02d}" for m in range(0, 30, 5)]
PM = [f"13:{m:02d}" for m in range(0, 60, 5)] + [f"14:{m:02d}" for m in range(0, 30, 5)]
LAB = AM + PM
P = OrbParams()
COST = 2 * (0.057 + 0.1)
DAY = date(2026, 3, 2)


def bar(session: date, label: str, o: float, h: float, low: float, c: float) -> IntradayBar:
    hh, mm = map(int, label.split(":"))
    start = datetime(session.year, session.month, session.day, hh, mm, tzinfo=ICT)
    return IntradayBar(start, "VN30F2603", o, h, low, c)


def flat_session(session: date = DAY, price: float = 1000.0, overrides: dict | None = None) -> list[IntradayBar]:
    """Full grid of quiet bars; range 999-1001; ``overrides`` maps label -> (o, h, l, c)."""
    overrides = overrides or {}
    out = []
    for lab in LAB:
        o, h, low, c = overrides.get(lab, (price, price + 1 if lab < "09:15" else price + 0.5,
                                            price - 1 if lab < "09:15" else price - 0.5, price))
        out.append(bar(session, lab, o, h, low, c))
    return out


# ---------------------------------------------------------------- hand-built sessions

def test_long_breakout_held_to_session_close():
    bars = flat_session(overrides={
        "09:30": (1000, 1002, 1000, 1001.5),
        "09:35": (1001.6, 1003, 1001, 1002),
        "14:25": (1004, 1006, 1003, 1005),
    })
    # every later bar closes at 1000 >= low 999, so no stop
    (t,) = orb_trades(bars)
    assert (t.session, t.side, t.signal_label, t.entry_label) == (DAY, 1, "09:30", "09:35")
    assert (t.entry_price, t.exit_label, t.exit_price, t.exit_reason) == (1001.6, "14:25", 1005, "session_close")
    assert t.gross_points == pytest.approx(3.4)
    assert t.pnl_points == pytest.approx(3.4 - COST)
    assert t.pnl_vnd == round((3.4 - COST) * 100_000)


def test_short_breakout_then_opposite_side_stop_exits_next_open():
    bars = flat_session(overrides={
        "10:00": (999.5, 999.5, 998, 998.5),   # close below 999 -> short
        "10:05": (998.4, 998.6, 997, 997.5),   # entry at this open
        "10:30": (1000, 1002, 1000, 1001.5),   # close above 1001 -> stop
        "10:35": (1001.8, 1002, 1001, 1001.6),  # exit at this open
    })
    (t,) = orb_trades(bars)
    assert (t.side, t.signal_label, t.entry_label, t.entry_price) == (-1, "10:00", "10:05", 998.4)
    assert (t.exit_label, t.exit_price, t.exit_reason) == ("10:35", 1001.8, "opposite_side")
    assert t.gross_points == pytest.approx(-3.4)


def test_no_breakout_no_trade():
    assert orb_trades(flat_session()) == []


def test_breakout_after_last_entry_ignored():
    bars = flat_session(overrides={"14:20": (1000, 1003, 1000, 1002.5)})
    assert orb_trades(bars) == []
    bars = flat_session(overrides={"14:15": (1000, 1003, 1000, 1002.5)})
    (t,) = orb_trades(bars)
    assert (t.entry_label, t.exit_label) == ("14:20", "14:25")


def test_missing_range_bar_skips_session():
    bars = [b for b in flat_session(overrides={"09:30": (1000, 1003, 1000, 1002.5)}) if b.label != "09:05"]
    assert orb_trades(bars) == []
    assert orb_today(bars)["state"] == "no_trade"


def test_one_trade_per_session_no_reentry():
    bars = flat_session(overrides={
        "09:30": (1000, 1002, 1000, 1001.5),
        "09:45": (1000, 1000, 998, 998.5),     # stop on long
        "10:30": (999, 999, 997, 997.5),       # would be a short, ignored
        "11:00": (1000, 1003, 1000, 1002.5),   # would be a long, ignored
    })
    (t,) = orb_trades(bars)
    assert (t.side, t.exit_label, t.exit_reason) == (1, "09:50", "opposite_side")


def test_missing_bars_use_next_present_bar_and_last_bar_close():
    bars = [b for b in flat_session(overrides={
        "09:30": (1000, 1002, 1000, 1001.5),
        "14:20": (1003, 1004, 1002, 1003.5),
    }) if b.label not in ("09:35", "14:25")]
    bars.append(bar(DAY, "14:45", 1010, 1010, 1010, 1010))  # ATC bar is ignored
    (t,) = orb_trades(bars)
    assert (t.entry_label, t.entry_price) == ("09:40", 1000)
    assert (t.exit_label, t.exit_price, t.exit_reason) == ("14:20", 1003.5, "session_close")


def test_costs_round_trip():
    assert 2 * P.cost_per_side == pytest.approx(0.314)
    assert 2 * OrbParams(slippage_ticks=2).cost_per_side == pytest.approx(0.514)


# ---------------------------------------------------------------- research equivalence

def research_s2(days: dict[date, dict[str, tuple[float, float, float, float]]]) -> list[dict]:
    """Pure-python port of research ``s2(N=15, stop='opp', lat=0)``; costs left out."""
    nb, out = 3, []
    for dte, g in days.items():
        o = {k: v[0] for k, v in g.items()}
        h = {k: v[1] for k, v in g.items()}
        lo_ = {k: v[2] for k, v in g.items()}
        c = {k: v[3] for k, v in g.items()}
        hi = max(h[x] for x in LAB[:nb])
        lo = min(lo_[x] for x in LAB[:nb])
        pos, en = 0, None
        for k in range(nb, len(LAB) - 1):
            lab = LAB[k]
            if pos == 0:
                if lab > "14:15":
                    break
                if c[lab] > hi:
                    pos = 1
                elif c[lab] < lo:
                    pos = -1
                if pos:
                    en = o[LAB[min(k + 1, len(LAB) - 1)]]
            else:
                lvl = lo if pos == 1 else hi
                if (pos == 1 and c[lab] < lvl) or (pos == -1 and c[lab] > lvl):
                    out.append({"date": dte, "dir": pos, "entry": en, "exit": o[LAB[min(k + 1, len(LAB) - 1)]]})
                    pos = -2
                    break
        if pos in (1, -1):
            out.append({"date": dte, "dir": pos, "entry": en, "exit": c["14:25"]})
    return out


def random_sessions(n: int, seed: int) -> tuple[list[IntradayBar], dict]:
    rng = random.Random(seed)
    bars, days = [], {}
    d, price = date(2020, 1, 1), 1000.0
    while len(days) < n:
        d += timedelta(days=1)
        if d.weekday() >= 5:
            continue
        price += rng.gauss(0, 8)
        g = {}
        for lab in LAB:
            o = round(price + rng.gauss(0, 0.3), 1)
            c = round(o + rng.gauss(0, 2.0), 1)
            h = round(max(o, c) + abs(rng.gauss(0, 0.8)), 1)
            low = round(min(o, c) - abs(rng.gauss(0, 0.8)), 1)
            g[lab] = (o, h, low, c)
            bars.append(bar(d, lab, o, h, low, c))
            price = c
        bars.append(bar(d, "14:45", price, price, price, price))
        days[d] = g
    return bars, days


def test_matches_research_rule_on_random_sessions():
    bars, days = random_sessions(600, seed=7)
    ref = research_s2(days)
    got = orb_trades(bars)
    assert len(ref) > 300
    assert [(t.session, t.side, t.entry_price, t.exit_price) for t in got] == [
        (r["date"], r["dir"], r["entry"], r["exit"]) for r in ref
    ]
    assert any(t.exit_reason == "opposite_side" for t in got)
    assert any(t.exit_reason == "session_close" for t in got)
    for t, r in zip(got, ref):
        assert t.pnl_points == pytest.approx(r["dir"] * (r["exit"] - r["entry"]) - COST)


# ---------------------------------------------------------------- live state

def test_orb_today_agrees_with_trades_on_full_sessions():
    bars, days = random_sessions(120, seed=11)
    trades = {t.session: t for t in orb_trades(bars)}
    for d in days:
        day = [b for b in bars if b.session == d]
        s = orb_today(day)
        t = trades.get(d)
        if t is None:
            assert s["state"] == "no_trade"
            continue
        assert s["state"] == "exited"
        assert (s["entry_label"], s["entry_price"], s["exit_label"], s["exit_price"], s["exit_reason"]) == (
            t.entry_label, t.entry_price, t.exit_label, t.exit_price, t.exit_reason)
        assert s["pnl_points"] == pytest.approx(t.pnl_points)


def test_orb_today_prefixes_never_contradict_final_trade():
    bars, days = random_sessions(30, seed=3)
    trades = {t.session: t for t in orb_trades(bars)}
    for d in days:
        day = [b for b in bars if b.session == d and b.label in LAB]
        t = trades.get(d)
        for i in range(1, len(day) + 1):
            s = orb_today(day[:i])
            if day[i - 1].label < "09:15":
                assert s["state"] == "forming_range"
                continue
            if t is None:
                assert s["state"] in ("waiting", "no_trade")
                continue
            if s["entry_price"] is not None:
                assert (s["entry_label"], s["entry_price"]) == (t.entry_label, t.entry_price)
            if s["exit_price"] is not None:
                assert s["exit_price"] == t.exit_price


def test_orb_today_states():
    bars = flat_session(overrides={
        "09:30": (1000, 1002, 1000, 1001.5),
        "10:30": (1000, 1000, 998, 998.5),
    })
    at = lambda lab: orb_today([b for b in bars if b.label <= lab])
    assert at("09:10")["state"] == "forming_range"
    assert orb_today([])["state"] == "forming_range"
    s = at("09:20")
    assert (s["state"], s["range_high"], s["range_low"]) == ("waiting", 1001, 999)
    s = at("09:30")
    assert (s["state"], s["signal_label"], s["entry_price"], s["stop_level"]) == ("long", "09:30", None, 999)
    s = at("10:00")
    assert (s["state"], s["entry_label"], s["entry_price"]) == ("long", "09:35", 1000)
    assert s["pnl_points"] == pytest.approx(-COST)
    s = at("10:30")
    assert (s["state"], s["exit_signal_label"], s["exit_price"]) == ("exited", "10:30", None)
    s = at("10:35")
    assert (s["state"], s["exit_label"], s["exit_price"], s["exit_reason"]) == (
        "exited", "10:35", 1000, "opposite_side")
    quiet = flat_session()
    assert orb_today([b for b in quiet if b.label <= "14:15"])["state"] == "no_trade"
    assert orb_today([b for b in quiet if b.label <= "14:10"])["state"] == "waiting"


# ---------------------------------------------------------------- edge health and stats

def test_newey_west_hand_example():
    x = [1.0, -1.0, 2.0, 0.0]
    # mean 0.5, gamma0 1.25, gamma1 -0.9375, Bartlett w1 = 0.5 -> var 0.3125
    assert newey_west_t(x, lag=1) == pytest.approx(0.5 / sqrt(0.3125 / 4))
    assert newey_west_t(x, lag=0) == pytest.approx(0.5 / sqrt(1.25 / 4))


def fake_trades(pnls: list[float], start: date = date(2025, 1, 1)) -> list[OrbTrade]:
    out, d = [], start
    for p in pnls:
        while d.weekday() >= 5:
            d += timedelta(days=1)
        out.append(OrbTrade(d, 1, "09:15", "09:20", 1000, "14:25", 1000 + p, "session_close",
                            p, p, round(p * 100_000)))
        d += timedelta(days=1)
    return out


def series(mean: float, sd: float, n: int = 40, seed: int = 5) -> list[float]:
    """Seeded noise rescaled to an exact sample mean and standard deviation."""
    rng = random.Random(seed)
    x = [rng.gauss(0, 1) for _ in range(n)]
    m = sum(x) / n
    s = sqrt(sum((v - m) ** 2 for v in x) / n)
    return [mean + sd * (v - m) / s for v in x]


def test_edge_health_thresholds():
    h = edge_health(fake_trades(series(0.2, 3.0)))          # small mean, t < 1
    assert (h.status, h.reason, h.n) == ("paused", "EDGE_DECAYED", 40)
    assert h.expectancy_points == pytest.approx(0.2)
    assert h.t_stat is not None and h.t_stat < 1
    assert h.t_stat == pytest.approx(newey_west_t(series(0.2, 3.0), lag=5))
    h = edge_health(fake_trades(series(0.2, 0.2)))          # small mean but t > 1
    assert h.status == "active" and h.t_stat > 1
    h = edge_health(fake_trades(series(0.5, 5.0)))          # t < 1 but mean above 0.3
    assert h.status == "active" and h.t_stat < 1
    assert edge_health(fake_trades([1.0] * 29)).status == "insufficient_data"


def test_edge_health_window():
    old = fake_trades([-5.0] * 40, start=date(2023, 1, 2))
    recent = fake_trades(series(0.2, 0.2), start=date(2025, 6, 2))
    h = edge_health(old + recent)
    assert (h.status, h.n) == ("active", 40)
    assert h.window_end == recent[-1].session
    sessions = [t.session for t in old + recent]
    h = edge_health(old + recent, window_sessions=50, sessions=sessions)
    assert h.n == 50 and h.window_start == old[30].session


def test_backtest_stats():
    trades = fake_trades([2.0, -1.0, -2.0, 3.0])
    s = orb_backtest_stats(trades)
    assert (s["trades"], s["win_rate"], s["net_pnl_vnd"]) == (4, 0.5, 200_000)
    assert s["expectancy_points"] == pytest.approx(0.5)
    assert s["max_drawdown_vnd"] == -300_000
    sd = sqrt(sum((p - 0.5) ** 2 for p in (2, -1, -2, 3)) / 4)
    assert s["sharpe"] == pytest.approx(0.5 / sd * sqrt(252))
    assert s["by_year"] == [{"year": 2025, "trades": 4, "win_rate": 0.5,
                             "expectancy_points": 0.5, "net_pnl_vnd": 200_000}]
