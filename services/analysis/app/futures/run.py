"""Run the futures analytics on live DNSE data and print a summary.

    python -m app.futures.run --underlying VN30 --start 2023-01-01 --end 2026-12-07
    python -m app.futures.run --underlying VN100 --start 2025-10-10

Prices stay in memory; only the summary is printed (or written with --out).
Holidays beyond the fixed public ones go in --holidays as comma-separated ISO dates.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict
from datetime import date

from .backtest import run_backtest
from .contracts import CONTRACTS, ExpiryCalendar
from .data import fetch_front_month, fetch_index_closes
from .pricing import basis
from .risk import CostModel, size_position
from .signals import TrendParams, atr, realized_vol, trend_signals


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
    if last.session in spot:
        out["basis"] = asdict(basis(last.close, spot[last.session], rate, days))
    return json.loads(json.dumps(out, default=str))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--underlying", choices=sorted(CONTRACTS), required=True)
    parser.add_argument("--start", type=date.fromisoformat, required=True)
    parser.add_argument("--end", type=date.fromisoformat, default=date.today())
    parser.add_argument("--capital", type=float, default=1_000_000_000.0)
    parser.add_argument("--rate", type=float, default=0.04, help="risk-free rate for fair value")
    parser.add_argument("--margin", type=float, default=0.17, help="VSDC initial margin rate")
    parser.add_argument("--holidays", default="", help="comma-separated ISO dates")
    parser.add_argument("--out")
    args = parser.parse_args(argv)
    holidays = frozenset(date.fromisoformat(d.strip()) for d in args.holidays.split(",") if d.strip())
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
