"""Index futures listed on HNX: VN30 and VN100 contract terms and expiry calendar.

Both contracts share the same terms: 100,000 VND per index point, 0.1 point
tick, ±7% daily limit, cash settlement on the average of the index over the last
30 minutes of the last trading day. Four series trade at any time: the current
month, the next month and the last months of the next two quarters. The last
trading day is the third Thursday of the expiry month, moved to the previous
trading day when it is a holiday.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from datetime import date, time, timedelta
from pathlib import Path

logger = logging.getLogger(__name__)

FIXED_HOLIDAYS = ((1, 1), (4, 30), (5, 1), (9, 2))
QUARTER_MONTHS = (3, 6, 9, 12)
SERIES = ("F1M", "F2M", "F1Q", "F2Q")
# End of the ATC session on the derivatives market, Vietnam time.
SESSION_CLOSE = time(14, 45)
HOLIDAY_FILE = Path(__file__).with_name("market_holidays.json")


@dataclass(frozen=True)
class ContractSpec:
    underlying: str
    code_prefix: str  # HNX/KRX instrument code prefix
    multiplier_vnd: float = 100_000.0
    tick_points: float = 0.1
    price_limit: float = 0.07

    def notional_vnd(self, price: float, contracts: int = 1) -> float:
        return price * self.multiplier_vnd * contracts

    def round_to_tick(self, price: float) -> float:
        return round(round(price / self.tick_points) * self.tick_points, 10)


VN30 = ContractSpec("VN30", "41I1")
VN100 = ContractSpec("VN100", "41I2")
CONTRACTS = {"VN30": VN30, "VN100": VN100}


def parse_holidays(raw: str | None) -> frozenset[date]:
    """Comma-separated ISO dates; an entry that is not a date is logged and skipped."""
    days = set()
    for item in (raw or "").split(","):
        item = item.strip()
        if not item:
            continue
        try:
            days.add(date.fromisoformat(item))
        except ValueError:
            logger.error("ignoring invalid market holiday %r (expected YYYY-MM-DD)", item)
    return frozenset(days)


@dataclass(frozen=True)
class HolidayBook:
    """Exchange holidays beyond the fixed ones, and the years whose list was
    checked against an official HNX or HOSE announcement."""

    days: frozenset[date]
    confirmed_years: frozenset[int]


def load_holiday_book(path: Path = HOLIDAY_FILE, extra: frozenset[date] = frozenset()) -> HolidayBook:
    """Read the per-year holiday file and add `extra` days (the env list).
    Extra days never make a year confirmed."""
    raw = json.loads(path.read_text(encoding="utf-8"))
    days, confirmed = set(extra), set()
    for year, entry in raw.items():
        for item in entry.get("days", []):
            day = date.fromisoformat(item)
            if day.year != int(year):
                raise ValueError(f"holiday {item} filed under {year}")
            days.add(day)
        if entry.get("confirmed") is True:
            if not entry.get("source"):
                raise ValueError(f"holiday year {year} is confirmed without a source")
            confirmed.add(int(year))
    return HolidayBook(frozenset(days), frozenset(confirmed))


class ExpiryCalendar:
    """Trading days and expiry dates. Lunar and announced holidays are supplied
    by the caller; fixed public holidays and weekends are built in."""

    def __init__(self, holidays: frozenset[date] = frozenset()):
        self.holidays = holidays

    def is_trading_day(self, day: date) -> bool:
        return day.weekday() < 5 and (day.month, day.day) not in FIXED_HOLIDAYS and day not in self.holidays

    def previous_trading_day(self, day: date) -> date:
        while not self.is_trading_day(day):
            day -= timedelta(days=1)
        return day

    def next_trading_day(self, day: date) -> date:
        """First trading day strictly after `day`."""
        day += timedelta(days=1)
        while not self.is_trading_day(day):
            day += timedelta(days=1)
        return day

    def last_trading_day(self, year: int, month: int) -> date:
        first = date(year, month, 1)
        third_thursday = first + timedelta(days=(3 - first.weekday()) % 7 + 14)
        return self.previous_trading_day(third_thursday)

    def sessions_between(self, start: date, end: date) -> int:
        """Trading days in (start, end]."""
        count, day = 0, start
        while day < end:
            day += timedelta(days=1)
            count += self.is_trading_day(day)
        return count

    def series(self, on: date) -> dict[str, date]:
        """Last trading day of each listed series on a given day."""
        months: list[tuple[int, int]] = []
        year, month = on.year, on.month
        if on > self.last_trading_day(year, month):
            year, month = _next_month(year, month)
        months.append((year, month))
        months.append(_next_month(year, month))
        y, m = months[-1]
        while len(months) < 4:
            y, m = _next_month(y, m)
            if m in QUARTER_MONTHS:
                months.append((y, m))
        return {name: self.last_trading_day(y, m) for name, (y, m) in zip(SERIES, months, strict=True)}


def _next_month(year: int, month: int) -> tuple[int, int]:
    return (year + 1, 1) if month == 12 else (year, month + 1)
