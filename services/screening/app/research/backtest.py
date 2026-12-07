"""Run the walk-forward study on provider data.

    python -m app.research.backtest --start 2023-01-01 --end 2025-12-31 \
        --listing-history listings.csv --cost 0.004 --out report.json

Without --listing-history the universe is today's listings only (CURRENT_ONLY):
delisted names are missing and results are biased upward. Prices stay in memory;
only the aggregate report is written.
"""

from __future__ import annotations

import argparse
import csv
import json
from datetime import date, datetime, time, timedelta

from app.config import get_settings
from app.market_calendar import TradingCalendar, parse_holidays
from app.provider import VnstockProvider
from app.research.data import ListingHistoryAdapter, VnstockAdapter, clean_bars, load_snapshot
from app.research.evaluation import run_study
from app.research.factors import FACTOR_SETS, FACTOR_VERSION
from app.research.model import RECOMMENDED_MODEL_CONFIG, VN_TZ, ModelConfig

SLOTS = {"09": time(9), "12": time(12), "16": time(16)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--start", type=date.fromisoformat, required=True)
    parser.add_argument("--end", type=date.fromisoformat, required=True)
    parser.add_argument("--listing-history", help="CSV: instrument_id,exchange,listed_on,delisted_on")
    parser.add_argument("--slots", default="16", help="comma list of 09,12,16")
    parser.add_argument("--cost", type=float, default=0.004, help="round-trip cost as a return fraction")
    parser.add_argument("--horizon", type=int, default=10)
    parser.add_argument("--warmup-days", type=int, default=200, help="calendar days of history before --start")
    parser.add_argument("--factor-version", default=FACTOR_VERSION, choices=sorted(FACTOR_SETS))
    parser.add_argument("--model", default="recommended", choices=("recommended", "plain"),
                        help="recommended: time decay + penalty search; plain: fixed ridge 1.0, equal weights")
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)

    settings = get_settings()
    calendar = TradingCalendar(parse_holidays(settings.market_holidays))
    provider = VnstockProvider(settings)
    adapter = VnstockAdapter(provider)
    if args.listing_history:
        with open(args.listing_history, newline="", encoding="utf-8") as fh:
            adapter = ListingHistoryAdapter(adapter, list(csv.DictReader(fh)))
    fetch_start = args.start - timedelta(days=args.warmup_days)
    fetch_end = args.end + timedelta(days=args.horizon * 2 + 10)
    snapshot = load_snapshot(adapter, start=fetch_start, end=fetch_end, calendar=calendar)
    lookback = (fetch_end - fetch_start).days + 1
    index_rows = provider.fetch_index_bars(lookback=lookback, end=fetch_end)
    benchmark, _ = clean_bars("VNINDEX", index_rows, exchange=None, calendar=calendar)

    cutoffs = []
    day = args.start
    while day <= args.end:
        if calendar.is_trading_day(day):
            cutoffs += [datetime.combine(day, SLOTS[s], tzinfo=VN_TZ) for s in args.slots.split(",")]
        day += timedelta(days=1)

    model_config = RECOMMENDED_MODEL_CONFIG if args.model == "recommended" else ModelConfig()
    report = run_study(
        snapshot, benchmark, cutoffs, roundtrip_cost=args.cost, horizon=args.horizon,
        model_config=model_config, factor_version=args.factor_version,
    )
    out = report.to_dict()
    out["failed_instruments"] = len(snapshot.failed)
    out["bar_issues"] = len(snapshot.issues)
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=2, default=str)
    print(json.dumps({"development": out["development"], "holdout": out["holdout"],
                      "listing_coverage": out["listing_coverage"]}, ensure_ascii=False, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
