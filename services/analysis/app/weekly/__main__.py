"""Build one weekly report from live prices and write it as JSON.

    python -m app.weekly FPT /tmp/fpt.json

Runs inside the service container. Nothing is saved to the database and no
quota is used; the file holds the report only, no prices series.
"""
import json
import sys
import time
from datetime import datetime, timezone

from app.config import Settings
from app.market import MarketDataError, configure_rate_limiter
from app.weekly.measure import WeeklyError
from app.weekly.run import compute, load


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__, file=sys.stderr)
        return 2
    symbol, path = sys.argv[1].upper(), sys.argv[2]
    settings = Settings()
    configure_rate_limiter(settings.provider_min_interval_seconds)
    started = time.monotonic()
    try:
        inputs = load(symbol, datetime.now(timezone.utc), settings)
        fetched = time.monotonic()
        report = compute(inputs)
    except (WeeklyError, MarketDataError) as exc:
        print(f"{exc.code} {exc.detail}", file=sys.stderr)
        return 1
    with open(path, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False)
    weekly = report["weekly"]
    print(f"{symbol} {weekly['week']} score={report['final_score']} peers={len(inputs.others)} "
          f"peers_block={'yes' if weekly['peers'] else 'no'} patterns_block={'yes' if weekly['patterns'] else 'no'} "
          f"fetch={fetched - started:.0f}s compute={time.monotonic() - fetched:.0f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
