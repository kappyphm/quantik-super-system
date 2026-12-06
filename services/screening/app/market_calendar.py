"""Vietnamese exchange trading calendar.

Fixed-date public holidays come from the Labour Code (Art. 112): 1 January,
30 April, 1 May and 2 September. Lunar holidays (Tết, Hùng Kings), the second
National Day day and any make-up days change every year and are announced by
the exchanges; they are supplied through QUANTIK_MARKET_HOLIDAYS as
comma-separated ISO dates.
"""
from __future__ import annotations

from datetime import date, timedelta

FIXED_HOLIDAYS = ((1, 1), (4, 30), (5, 1), (9, 2))


def parse_holidays(raw: str | None) -> frozenset[date]:
    days = set()
    for part in (raw or "").split(","):
        part = part.strip()
        if part:
            days.add(date.fromisoformat(part))
    return frozenset(days)


class TradingCalendar:
    def __init__(self, extra_holidays: frozenset[date] = frozenset()):
        self.extra_holidays = extra_holidays

    def is_trading_day(self, day: date) -> bool:
        if day.weekday() >= 5:
            return False
        if (day.month, day.day) in FIXED_HOLIDAYS:
            return False
        return day not in self.extra_holidays

    def previous_trading_day(self, day: date) -> date:
        day -= timedelta(days=1)
        while not self.is_trading_day(day):
            day -= timedelta(days=1)
        return day

    def sessions_between(self, start: date, end: date) -> int:
        """Trading days in (start, end]."""
        count = 0
        day = start
        while day < end:
            day += timedelta(days=1)
            if self.is_trading_day(day):
                count += 1
        return count
