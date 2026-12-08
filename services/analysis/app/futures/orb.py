"""Opening range breakout (ORB) on 5-minute bars of the front-month VN30 future.

Rule, per session (Vietnam time, bar labels are bar opening times):

* The range is the highest high and lowest low of the bars labelled 09:00,
  09:05 and 09:10 (``range_minutes`` = 15). A session missing any of them is
  skipped.
* After the range, the first bar labelled at or before ``last_entry`` whose
  close is above the range high buys at the open of the next bar; a close below
  the range low sells at the open of the next bar. One trade per session, no
  re-entry.
* In a position, a bar close back through the opposite side of the range
  (below the low for a long, above the high for a short) exits at the open of
  the next bar. Otherwise the trade is closed at the close of the
  ``flat_label`` bar, or of the last bar of the session if that bar is missing.
* Only continuous-session bars are used (09:00-11:25, 13:00-``flat_label``);
  ATC and later bars are ignored. When several bars share a label the last one
  wins. A missing bar is simply absent: "next bar" means the next bar present.

Nothing ever looks beyond the open of the bar after a signal bar.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from itertools import pairwise
from math import sqrt
from statistics import fmean, pstdev

from app.futures.intraday import IntradayBar

OPPOSITE_SIDE = "opposite_side"
SESSION_CLOSE = "session_close"


@dataclass(frozen=True)
class OrbParams:
    range_minutes: int = 15
    range_start: str = "09:00"  # "13:00" gives the afternoon range
    last_entry: str = "14:15"
    flat_label: str = "14:25"
    fee_points_per_side: float = 0.057  # (3,000 + 2,700) VND / 100,000 VND per point
    slippage_ticks: int = 1
    tick: float = 0.1
    multiplier: int = 100_000  # VND per index point per contract
    trail_atr_k: float | None = None  # ATR trailing stop instead of the opposite-side stop
    atr_sessions: int = 14
    size_by_range: bool = False  # contracts = min(median range width of prior sessions / today's width, cap)
    size_window: int = 60
    size_min_sessions: int = 20
    size_cap: float = 2.0
    min_session_bars: int = 40  # completed sessions with fewer bars (data gaps) are not traded

    @property
    def cost_per_side(self) -> float:
        return self.fee_points_per_side + self.slippage_ticks * self.tick

    @property
    def range_labels(self) -> tuple[str, ...]:
        grid = [x for x in _grid(self.flat_label) if x >= self.range_start]
        return tuple(grid[: self.range_minutes // 5])


DEFAULT_PARAMS = OrbParams()


@dataclass(frozen=True)
class OrbTrade:
    session: date
    side: int  # +1 long, -1 short
    signal_label: str
    entry_label: str
    entry_price: float
    exit_label: str
    exit_price: float
    exit_reason: str  # "opposite_side" | "session_close"
    gross_points: float
    pnl_points: float
    pnl_vnd: int
    size: float = 1.0  # contracts; pnl fields are per contract


def _grid(flat_label: str) -> list[str]:
    am = [f"{h:02d}:{m:02d}" for h in (9, 10) for m in range(0, 60, 5)]
    am += [f"11:{m:02d}" for m in range(0, 30, 5)]
    pm = [f"{h:02d}:{m:02d}" for h in (13, 14) for m in range(0, 60, 5)]
    return am + [x for x in pm if x <= flat_label]


def _by_session(bars: Iterable[IntradayBar], params: OrbParams) -> dict[date, list[IntradayBar]]:
    """Continuous-session bars per session, one per label (last wins), in time order."""
    allowed = set(_grid(params.flat_label))
    per: dict[date, dict[str, IntradayBar]] = {}
    for bar in sorted(bars, key=lambda b: b.start):
        if bar.label in allowed:
            per.setdefault(bar.session, {})[bar.label] = bar
    return {s: sorted(d.values(), key=lambda b: b.label) for s, d in sorted(per.items())}


@dataclass
class _Run:
    high: float
    low: float
    side: int = 0
    signal: IntradayBar | None = None
    entry: IntradayBar | None = None  # None with side != 0: fill at the next bar's open
    exit_signal: IntradayBar | None = None
    exit: IntradayBar | None = None  # exit fill bar; None with exit_signal: pending
    exit_reason: str | None = None
    entry_closed: bool = False  # scan passed last_entry while flat
    extreme: float | None = None  # best price since entry, for the trailing stop
    trail: float | None = None  # trailing distance in points


def _run(day: Sequence[IntradayBar], params: OrbParams, complete: bool,
         trail: float | None = None) -> _Run | None:
    """Simulate one session. ``complete``: the last bar is the session's final bar.

    With ``trail`` (points) the stop is the best price since entry minus/plus
    ``trail`` instead of the opposite side of the range; the entry bar counts.
    """
    by_label = {b.label: b for b in day}
    rng = params.range_labels
    if any(lab not in by_label for lab in rng):
        return None
    head = [by_label[lab] for lab in rng]
    run = _Run(high=max(b.high for b in head), low=min(b.low for b in head), trail=trail)
    rest = [b for b in day if b.label > rng[-1]]
    for k, bar in enumerate(rest):
        nxt = rest[k + 1] if k + 1 < len(rest) else None
        if nxt is None and complete:
            break  # the final bar is never scanned; it only closes the trade
        if run.side == 0:
            if bar.label > params.last_entry:
                run.entry_closed = True
                break
            if bar.close > run.high:
                run.side = 1
            elif bar.close < run.low:
                run.side = -1
            if run.side:
                run.signal, run.entry = bar, nxt
        else:
            if run.trail is not None:
                if run.side == 1:
                    run.extreme = bar.high if run.extreme is None else max(run.extreme, bar.high)
                    stop = run.extreme - run.trail
                else:
                    run.extreme = bar.low if run.extreme is None else min(run.extreme, bar.low)
                    stop = run.extreme + run.trail
            else:
                stop = run.low if run.side == 1 else run.high
            if (run.side == 1 and bar.close < stop) or (run.side == -1 and bar.close > stop):
                run.exit_signal, run.exit, run.exit_reason = bar, nxt, OPPOSITE_SIDE
                break
    if run.side and run.exit_signal is None and complete:
        run.exit, run.exit_reason = rest[-1], SESSION_CLOSE
    return run


def session_atr(sessions: dict[date, list[IntradayBar]], window: int) -> dict[date, float]:
    """Mean 5-minute true range (within each session) over the ``window`` prior sessions."""
    days = sorted(sessions)
    sums, counts = [], []
    for d in days:
        bars = sessions[d]
        trs = [bars[0].high - bars[0].low] + [
            max(b.high, p.close) - min(b.low, p.close) for p, b in pairwise(bars)]
        sums.append(sum(trs))
        counts.append(len(trs))
    out = {}
    for i, d in enumerate(days):
        if i >= window:
            n = sum(counts[i - window:i])
            if n:
                out[d] = sum(sums[i - window:i]) / n
    return out


def _range_width(day: Sequence[IntradayBar], params: OrbParams) -> float | None:
    """Width of the opening range from the range bars present; None when none is present."""
    head = [b for b in day if b.label in params.range_labels]
    if not head:
        return None
    return max(b.high for b in head) - min(b.low for b in head)


def range_sizes(sessions: dict[date, list[IntradayBar]], params: OrbParams) -> dict[date, float]:
    """Contracts per session = min(median range width over the prior ``size_window`` sessions / today's
    width, cap). Sessions without any range bar count in the window but add no width; fewer than
    ``size_min_sessions`` widths in the window gives 1."""
    from statistics import median

    out: dict[date, float] = {}
    widths: list[float | None] = []
    for d in sorted(sessions):
        w = _range_width(sessions[d], params)
        prior = [x for x in widths[-params.size_window:] if x is not None]
        if w and len(prior) >= params.size_min_sessions:
            out[d] = min(median(prior) / w, params.size_cap)
        else:
            out[d] = 1.0
        widths.append(w)
    return out


def _trail_distance(atr5: float | None, params: OrbParams) -> float | None:
    """Trailing distance: k x 5-minute ATR scaled to one hour (sqrt(12) bars)."""
    if params.trail_atr_k is None or atr5 is None:
        return None
    return params.trail_atr_k * atr5 * sqrt(12)


def _trade(session: date, run: _Run, params: OrbParams, size: float = 1.0) -> OrbTrade:
    assert run.signal and run.entry and run.exit and run.exit_reason
    exit_price = run.exit.open if run.exit_reason == OPPOSITE_SIDE else run.exit.close
    gross = run.side * (exit_price - run.entry.open)
    pnl = gross - 2 * params.cost_per_side
    return OrbTrade(
        session=session,
        side=run.side,
        signal_label=run.signal.label,
        entry_label=run.entry.label,
        entry_price=run.entry.open,
        exit_label=run.exit.label,
        exit_price=exit_price,
        exit_reason=run.exit_reason,
        gross_points=gross,
        pnl_points=pnl,
        pnl_vnd=round(pnl * params.multiplier),
        size=size,
    )


def orb_trades(bars: Iterable[IntradayBar], params: OrbParams = DEFAULT_PARAMS) -> list[OrbTrade]:
    """Every ORB trade in ``bars``; each session is treated as complete.

    With ``trail_atr_k`` the first ``atr_sessions`` sessions have no ATR and are skipped.
    """
    sessions = _by_session(bars, params)
    atr = session_atr(sessions, params.atr_sessions) if params.trail_atr_k is not None else {}
    sizes = range_sizes(sessions, params) if params.size_by_range else {}
    out = []
    for session, day in sessions.items():
        if len(day) < params.min_session_bars:
            continue
        trail = _trail_distance(atr.get(session), params)
        if params.trail_atr_k is not None and trail is None:
            continue
        run = _run(day, params, complete=True, trail=trail)
        if run and run.side:
            out.append(_trade(session, run, params, sizes.get(session, 1.0)))
    return out


def orb_today(bars: Iterable[IntradayBar], params: OrbParams = DEFAULT_PARAMS) -> dict:
    """Live ORB state of the latest session in ``bars`` (completed bars up to now).

    The session counts as complete once its ``flat_label`` bar is present; the
    result then matches ``orb_trades``. ``entry_price`` None while long/short
    means the entry fills at the next bar's open; ``exit_price`` None while
    exited means the stop fired on the last bar and fills at the next open.
    ``pnl_points`` is net of round-trip costs, marked at the last close while open.
    """
    sessions = _by_session(bars, params)
    rng = params.range_labels
    out: dict = {
        "session": None, "state": "forming_range", "range_high": None, "range_low": None,
        "signal_label": None, "entry_label": None, "entry_price": None, "stop_level": None,
        "exit_signal_label": None, "exit_label": None, "exit_price": None,
        "exit_reason": None, "pnl_points": None, "size": None,
    }
    if not sessions:
        return out
    session, day = max(sessions.items())
    out["session"] = session
    if params.size_by_range:
        out["size"] = range_sizes(sessions, params)[session]
    if day[-1].label <= rng[-1]:
        return out
    complete = day[-1].label == params.flat_label
    trail = None
    if params.trail_atr_k is not None:
        trail = _trail_distance(session_atr(sessions, params.atr_sessions).get(session), params)
        if trail is None:
            out["state"] = "no_trade"
            return out
    run = _run(day, params, complete, trail=trail)
    if run is None:
        out["state"] = "no_trade"
        return out
    out.update(range_high=run.high, range_low=run.low)
    if not run.side:
        done = complete or run.entry_closed or day[-1].label >= params.last_entry
        out["state"] = "no_trade" if done else "waiting"
        return out
    assert run.signal
    out.update(
        signal_label=run.signal.label,
        stop_level=(run.extreme - run.side * run.trail if run.trail is not None and run.extreme is not None
                    else None if run.trail is not None else run.low if run.side == 1 else run.high),
        state="long" if run.side == 1 else "short",
    )
    if run.entry is None:
        return out
    entry = run.entry.open
    out.update(entry_label=run.entry.label, entry_price=entry)
    mark = day[-1].close
    if run.exit_reason:
        out.update(state="exited", exit_reason=run.exit_reason)
        if run.exit_signal:
            out["exit_signal_label"] = run.exit_signal.label
        if run.exit:
            mark = run.exit.open if run.exit_reason == OPPOSITE_SIDE else run.exit.close
            out.update(exit_label=run.exit.label, exit_price=mark)
    out["pnl_points"] = run.side * (mark - entry) - 2 * params.cost_per_side
    return out


def newey_west_t(x: Sequence[float], lag: int = 5) -> float | None:
    """t-stat of the mean with a Bartlett-weighted HAC variance (divisor n)."""
    n = len(x)
    if n < 2:
        return None
    m = fmean(x)
    e = [v - m for v in x]
    var = sum(v * v for v in e) / n
    for k in range(1, min(lag, n - 1) + 1):
        w = 1 - k / (lag + 1)
        var += 2 * w * sum(e[i] * e[i - k] for i in range(k, n)) / n
    if var <= 0:
        return None
    return m / sqrt(var / n)


@dataclass(frozen=True)
class EdgeHealth:
    status: str  # "active" | "paused" | "insufficient_data"
    reason: str | None  # "EDGE_DECAYED" when paused
    n: int
    expectancy_points: float | None
    t_stat: float | None
    window_start: date | None
    window_end: date | None


def edge_health(
    trades: Sequence[OrbTrade],
    window_sessions: int = 250,
    min_t: float = 1.0,
    min_expectancy: float = 0.3,
    sessions: Sequence[date] | None = None,
) -> EdgeHealth:
    """Kill rule on the trailing window of per-trade net P&L (points).

    The window is the last ``window_sessions`` trading sessions ending at the
    latest trade. ``sessions`` (all trading sessions, e.g. from the bars) defines
    them when given; otherwise weekdays stand in for trading sessions, so a
    holiday stretches the window by a day. The test runs on per-trade P&L, not on
    a daily series with zero-trade days, because flat days are not in ``trades``.
    Paused iff NW t (lag 5) < ``min_t`` and expectancy < ``min_expectancy``.
    """
    if not trades:
        return EdgeHealth("insufficient_data", None, 0, None, None, None, None)
    end = max(t.session for t in trades)
    if sessions is not None:
        past = sorted({s for s in sessions if s <= end} | {end})
        start = past[-window_sessions:][0]
    else:
        start, counted = end, 1
        while counted < window_sessions:
            start -= timedelta(days=1)
            counted += start.weekday() < 5
    pnl = [t.pnl_points for t in sorted(trades, key=lambda t: t.session) if start <= t.session <= end]
    n = len(pnl)
    if n < 30:
        exp = fmean(pnl) if pnl else None
        return EdgeHealth("insufficient_data", None, n, exp, newey_west_t(pnl), start, end)
    exp, t = fmean(pnl), newey_west_t(pnl)
    weak_t = t is None or t < min_t
    if weak_t and exp < min_expectancy:
        return EdgeHealth("paused", "EDGE_DECAYED", n, exp, t, start, end)
    return EdgeHealth("active", None, n, exp, t, start, end)


def _summary(trades: Sequence[OrbTrade]) -> dict:
    pts = [t.pnl_points * t.size for t in trades]
    return {
        "trades": len(trades),
        "win_rate": sum(p > 0 for p in pts) / len(pts) if pts else None,
        "expectancy_points": fmean(pts) if pts else None,
        "net_pnl_vnd": round(sum(t.pnl_vnd * t.size for t in trades)),
    }


def orb_backtest_stats(trades: Sequence[OrbTrade]) -> dict:
    """Summary of a trade list, weighted by each trade's ``size`` (1 contract without sizing).

    ``max_drawdown_vnd`` is the deepest fall of cumulative ``pnl_vnd`` from its
    running peak (starting at 0), reported as a non-positive number.
    ``sharpe`` treats each trade as one day's return (at most one trade per
    session, flat days left out) annualised by sqrt(252); it overstates the
    Sharpe of the daily series including flat days. None below 2 trades or with
    zero dispersion.
    """
    trades = sorted(trades, key=lambda t: t.session)
    cum = peak = dd = 0
    for t in trades:
        cum += round(t.pnl_vnd * t.size)
        peak = max(peak, cum)
        dd = min(dd, cum - peak)
    pts = [t.pnl_points * t.size for t in trades]
    sd = pstdev(pts) if len(pts) > 1 else 0.0
    years: dict[int, list[OrbTrade]] = {}
    for t in trades:
        years.setdefault(t.session.year, []).append(t)
    return {
        **_summary(trades),
        "max_drawdown_vnd": dd,
        "sharpe": fmean(pts) / sd * sqrt(252) if sd > 0 else None,
        "by_year": [{"year": y, **_summary(ts)} for y, ts in sorted(years.items())],
    }
