"""Price one covered warrant on live data and print the summary.

    python -m app.warrants.run --symbol CFPT2601
    python -m app.warrants.run --symbol CFPT2601 --rate 0.045 --vol 0.32
    python -m app.warrants.run --underlying FPT          # list warrants on FPT

Prices stay in memory; only the summary is printed (or written with --out).
Holidays beyond the fixed public ones go in --holidays as comma-separated ISO dates.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict
from datetime import date, timedelta

from app.futures.contracts import ExpiryCalendar

from .data import DailyBar, fetch_terms, fetch_underlying_bars, fetch_warrant_bars, fetch_warrant_list
from .pricing import (
    DAYS_PER_YEAR, Fixing, WarrantModel, greeks, historical_vol, implied_vol, market_metrics, monte_carlo_price,
)
from .terms import WarrantTerms, cash_settlement, settlement_price, settlement_window

HISTORY_DAYS = 200  # calendar days: enough sessions for the 60-session volatility
VOL_WINDOW = 60


def terms_view(t: WarrantTerms, today: date | None = None) -> dict:
    out = {
        "symbol": t.symbol, "underlying": t.underlying, "issuer": t.issuer, "name": t.name,
        "exchange": t.exchange, "strike": t.strike, "ratio": t.ratio,
        "listing_date": t.listing_date.isoformat() if t.listing_date else None,
        "last_trading_date": t.last_trading_date.isoformat(),
        "last_trading_date_inferred": t.last_trading_date_inferred,
        "maturity_date": t.maturity_date.isoformat(),
    }
    if today is not None:
        out["days_to_maturity"] = (t.maturity_date - today).days
    return out


def list_warrants(underlying: str | None = None, *, holidays: frozenset[date] = frozenset(),
                  today: date | None = None) -> dict:
    """Warrants not yet past maturity, by maturity then symbol."""
    today = today or date.today()
    terms = [t for t in fetch_warrant_list(ExpiryCalendar(holidays), underlying) if t.maturity_date >= today]
    terms.sort(key=lambda t: (t.maturity_date, t.symbol))
    return {"underlying": underlying.upper() if underlying else None,
            "warrants": [terms_view(t, today) for t in terms]}


def _bar_view(b: DailyBar) -> dict:
    return {"session": b.session.isoformat(), "open": b.open, "high": b.high, "low": b.low,
            "close": b.close, "volume": b.volume}


def summarize(symbol: str, *, rate: float = 0.04, vol: float | None = None,
              holidays: frozenset[date] = frozenset(), today: date | None = None,
              recent_sessions: int = 120) -> dict:
    today = today or date.today()
    calendar = ExpiryCalendar(holidays)
    terms = fetch_terms(symbol, calendar)
    start = today - timedelta(days=HISTORY_DAYS)
    underlying = fetch_underlying_bars(terms.underlying, start, today)
    cw_bars = fetch_warrant_bars(terms.symbol, start, today)

    last = underlying[-1]
    asof, spot = last.session, last.close
    closes = {b.session: b.close for b in underlying}
    window = settlement_window(terms.maturity_date, calendar, asof, closes.keys())
    fixings = tuple(Fixing(0.0, closes[d]) if d <= asof and d in closes
                    else Fixing(max((d - asof).days, 0) / DAYS_PER_YEAR) for d in window)
    years = max((terms.maturity_date - asof).days, 0) / DAYS_PER_YEAR
    model = WarrantModel(spot, terms.strike, terms.ratio, years, rate, fixings)

    hv, dropped = historical_vol([b.close for b in underlying], VOL_WINDOW)
    ref_vol, ref_source = (vol, "input") if vol is not None else (hv, "hv60")

    cw_last = cw_bars[-1] if cw_bars else None
    market = cw_last.close if cw_last else None
    iv = implied_vol(model, market)
    iv_plain = implied_vol(model, market, price_fn=model.plain_price) if model.has_time_value else None

    greeks_vol, greeks_source = (iv.vol, "implied") if iv.vol is not None else (ref_vol, ref_source)
    g = greeks(model, greeks_vol) if greeks_vol is not None and model.has_time_value else None

    reference = None
    if ref_vol is not None:
        mc, stderr = monte_carlo_price(model, ref_vol)
        reference = {
            "vol": ref_vol, "vol_source": ref_source, "price": model.price(ref_vol),
            "bs_price": model.plain_price(ref_vol), "monte_carlo_price": mc, "monte_carlo_stderr": stderr,
            "mispricing": (market / model.price(ref_vol) - 1) if market and model.price(ref_vol) > 0 else None,
        }

    settle = settlement_price(closes, window)
    out: dict = {
        "symbol": terms.symbol,
        "terms": terms_view(terms, asof),
        "asof": asof.isoformat(),
        "sessions_to_last_trading": calendar.sessions_between(asof, terms.last_trading_date)
        if terms.last_trading_date > asof else 0,
        "expired": terms.maturity_date <= asof,
        "underlying_close": spot,
        "last_price": market,
        "last_price_session": cw_last.session.isoformat() if cw_last else None,
        "last_volume": cw_last.volume if cw_last else None,
        "rate": rate,
        "historical_vol_60": hv,
        "unadjusted_returns": dropped,
        "settlement": {
            "window": [d.isoformat() for d in window],
            "known_closes": [f.close for f in fixings if f.close is not None],
            "effective_strike": model.effective_strike(),
            "settlement_price": settle,
            "cash_per_warrant": cash_settlement(settle, terms) if settle is not None else None,
        },
        "reference": reference,
        "implied_vol": asdict(iv),
        "implied_vol_bs": iv_plain.vol if iv_plain else None,
        "greeks": {**asdict(g), "vol": greeks_vol, "vol_source": greeks_source} if g else None,
        "market": asdict(market_metrics(spot, terms.strike, terms.ratio, market, g.delta if g else None))
        if market else None,
        "bars": [_bar_view(b) | {"underlying_close": closes.get(b.session)} for b in cw_bars[-recent_sessions:]],
        "underlying_bars": [_bar_view(b) for b in underlying[-recent_sessions:]],
    }
    return json.loads(json.dumps(out, default=str))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--symbol", help="warrant symbol, e.g. CFPT2601")
    target.add_argument("--underlying", help="list warrants on this share")
    parser.add_argument("--rate", type=float, default=0.04, help="continuously compounded risk-free rate")
    parser.add_argument("--vol", type=float, help="volatility for the reference price, default HV60")
    parser.add_argument("--holidays", default="", help="comma-separated ISO dates")
    parser.add_argument("--out")
    args = parser.parse_args(argv)
    holidays = frozenset(date.fromisoformat(d.strip()) for d in args.holidays.split(",") if d.strip())
    if args.symbol:
        summary = summarize(args.symbol.upper(), rate=args.rate, vol=args.vol, holidays=holidays)
    else:
        summary = list_warrants(args.underlying, holidays=holidays)
    text = json.dumps(summary, ensure_ascii=False, indent=2)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(text)
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
