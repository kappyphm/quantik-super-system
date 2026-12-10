"""Run the futures analytics on live DNSE data and print a summary.

    python -m app.futures.run --underlying VN30 --start 2023-01-01 --end 2026-12-07
    python -m app.futures.run --underlying VN100 --start 2025-10-10

Prices stay in memory; only the summary is printed (or written with --out).
Holidays beyond the fixed public ones go in --holidays as comma-separated ISO dates.
"""

from __future__ import annotations

import argparse
import json
import threading
import time
from dataclasses import asdict
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from .backtest import run_backtest
from .contracts import CONTRACTS, ExpiryCalendar, parse_holidays
from .data import (
    FuturesDataError,
    fetch_front_month,
    fetch_front_month_intraday,
    fetch_index_closes,
)
from .orb import edge_health, orb_backtest_stats
from .pricing import basis
from .risk import CostModel, size_position
from .signals import TrendParams, atr, realized_vol, trend_signals
from .strategies import LIBRARY

VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")


def vn_today() -> date:
    """Market date in Asia/Ho_Chi_Minh, whatever the server clock zone is."""
    return datetime.now(VN_TZ).date()


class CachedSummary:
    """Summaries kept in process memory for a short time, keyed by request. One
    caller computes a missing key while concurrent callers for it wait, so a
    burst of requests fetches the provider once."""

    def __init__(self, summarize_fn, *, holidays: frozenset[date], ttl_seconds: float = 1200.0,
                 clock=time.monotonic):
        self._fn = summarize_fn
        self._holidays = holidays
        self._ttl = ttl_seconds
        self._clock = clock
        self._lock = threading.Lock()
        self._entries: dict[tuple, tuple[float, dict]] = {}
        self._key_locks: dict[tuple, threading.Lock] = {}

    def __call__(self, underlying: str, start: date, end: date, *, capital_vnd: float) -> dict:
        key = (underlying, start, end, capital_vnd)
        with self._lock:
            hit = self._entries.get(key)
            if hit and self._clock() < hit[0]:
                return hit[1]
            key_lock = self._key_locks.setdefault(key, threading.Lock())
        with key_lock:
            with self._lock:
                hit = self._entries.get(key)
                if hit and self._clock() < hit[0]:
                    return hit[1]
            value = self._fn(underlying, start, end, holidays=self._holidays, capital_vnd=capital_vnd)
            now = self._clock()
            with self._lock:
                self._entries = {k: v for k, v in self._entries.items() if v[0] > now}
                self._entries[key] = (now + self._ttl, value)
                self._key_locks.pop(key, None)
            return value


ORB_UNDERLYINGS = frozenset({"VN30"})  # intraday strategies are researched on VN30F only (ADR 0018)
ORB_HISTORY_DAYS = 400  # covers the 250-session edge-health window and the 60-session sizing window
RECENT_TRADES = 10


def strategy_summaries(underlying: str, end: date, calendar: ExpiryCalendar) -> dict | None:
    """Today's state, edge health, backtest and recent trades of every library strategy.

    None for underlyings without researched intraday strategies. A provider failure on
    intraday bars is reported in ``error`` and does not fail the daily summary.
    """
    if underlying not in ORB_UNDERLYINGS:
        return None
    try:
        bars = fetch_front_month_intraday(underlying, end - timedelta(days=ORB_HISTORY_DAYS), end, calendar)
    except FuturesDataError as exc:
        return {"error": exc.code, "strategies": []}
    finished = [b for b in bars if b.session < end]
    sessions = sorted({b.session for b in finished})
    out = []
    for spec in LIBRARY:
        trades = spec.trades(finished)
        health = edge_health(trades, sessions=sessions)
        out.append({
            "id": spec.id,
            "name": spec.name,
            "status": spec.status,
            "card_id": spec.card_id,
            "evidence": spec.evidence,
            "today": spec.today(bars),
            "health": asdict(health),
            "backtest": orb_backtest_stats(trades),
            "trades": [asdict(t) for t in trades[-RECENT_TRADES:]],
        })
    return {"error": None, "strategies": out}


class CachedIntraday:
    """Strategy library state per underlying and market date, kept a short time and shared by
    every caller: one provider fetch per ``ttl_seconds`` however many users refresh."""

    def __init__(self, compute=None, *, holidays: frozenset[date], ttl_seconds: float = 60.0,
                 clock=time.monotonic, today=None):
        self._compute = compute or strategy_summaries
        self._calendar = ExpiryCalendar(holidays)
        self._ttl = ttl_seconds
        self._clock = clock
        self._today = today or vn_today
        self._lock = threading.Lock()
        self._entries: dict[tuple, tuple[float, dict | None]] = {}
        self._key_locks: dict[tuple, threading.Lock] = {}

    def __call__(self, underlying: str) -> dict | None:
        key = (underlying, self._today())
        with self._lock:
            hit = self._entries.get(key)
            if hit and self._clock() < hit[0]:
                return hit[1]
            key_lock = self._key_locks.setdefault(key, threading.Lock())
        with key_lock:
            with self._lock:
                hit = self._entries.get(key)
                if hit and self._clock() < hit[0]:
                    return hit[1]
            value = self._compute(underlying, key[1], self._calendar)
            now = self._clock()
            with self._lock:
                self._entries = {k: v for k, v in self._entries.items() if v[0] > now}
                self._entries[key] = (now + self._ttl, value)
                self._key_locks.pop(key, None)
            return value


def summarize(underlying: str, start: date, end: date, *, holidays: frozenset[date] = frozenset(),
              capital_vnd: float = 1_000_000_000.0, rate: float = 0.04,
              costs: CostModel = CostModel(), params: TrendParams = TrendParams(),
              recent_sessions: int = 250) -> dict:
    calendar = ExpiryCalendar(holidays)
    spec = CONTRACTS[underlying]
    bars = fetch_front_month(underlying, start, end, calendar)
    spot = fetch_index_closes(underlying, start, end)
    last = bars[-1]
    expiry = calendar.series(last.session)["F1M"]
    days = (expiry - last.session).days
    signals = trend_signals(bars, params)
    level = atr(bars)
    result = run_backtest(bars, spec, capital_vnd=capital_vnd, params=params, costs=costs)
    out: dict = {
        "underlying": underlying,
        "sessions": len(bars),
        "first_session": bars[0].session.isoformat(),
        "last_session": last.session.isoformat(),
        "front_contract": last.contract,
        "front_expiry": expiry.isoformat(),
        "last_close": last.close,
        "atr14_points": level,
        "realized_vol_20": realized_vol(bars),
        "signal": asdict(signals[-1]) if signals else None,
        "sizing": asdict(size_position(capital_vnd, last.close, level or 0.0, spec, costs)),
        "backtest": {k: v for k, v in asdict(result).items() if k not in ("trades", "equity_curve")},
        "trades": [asdict(t) for t in result.trades[-10:]],
        "bars": [{"session": b.session.isoformat(), "contract": b.contract, "open": b.open, "high": b.high,
                  "low": b.low, "close": b.close, "volume": b.volume, "spot": spot.get(b.session)}
                 for b in bars[-recent_sessions:]],
    }
    out["intraday"] = strategy_summaries(underlying, end, calendar)
    if last.session in spot:
        out["basis"] = asdict(basis(last.close, spot[last.session], rate, days))
    return json.loads(json.dumps(out, default=str))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--underlying", choices=sorted(CONTRACTS), required=True)
    parser.add_argument("--start", type=date.fromisoformat, required=True)
    parser.add_argument("--end", type=date.fromisoformat, default=vn_today())
    parser.add_argument("--capital", type=float, default=1_000_000_000.0)
    parser.add_argument("--rate", type=float, default=0.04, help="risk-free rate for fair value")
    parser.add_argument("--margin", type=float, default=0.17, help="VSDC initial margin rate")
    parser.add_argument("--holidays", default="", help="comma-separated ISO dates")
    parser.add_argument("--out")
    args = parser.parse_args(argv)
    holidays = parse_holidays(args.holidays)
    summary = summarize(args.underlying, args.start, args.end, holidays=holidays, capital_vnd=args.capital,
                        rate=args.rate, costs=CostModel(initial_margin_rate=args.margin))
    text = json.dumps(summary, ensure_ascii=False, indent=2)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(text)
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
