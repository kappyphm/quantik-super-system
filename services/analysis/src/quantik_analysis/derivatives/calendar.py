"""Lich giao dich, ngay dao han (thu Nam thu 3) va year fraction ACT/365."""

from __future__ import annotations

import calendar as _cal
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date, timedelta

from .rules import CalendarRules


def year_fraction(start: date, end: date, basis: int = 365) -> float:
    """ACT/basis (mac dinh ACT/365). Co the am neu end < start."""
    return (end - start).days / basis


def nth_weekday(year: int, month: int, weekday: int, nth: int) -> date:
    """Ngay thu ``nth`` (1-based) cua ``weekday`` trong thang."""
    first_weekday, _ = _cal.monthrange(year, month)
    offset = (weekday - first_weekday) % 7
    day = 1 + offset + 7 * (nth - 1)
    if day > _cal.monthrange(year, month)[1]:
        raise ValueError("thang khong du ngay")
    return date(year, month, day)


def third_thursday(year: int, month: int) -> date:
    return nth_weekday(year, month, 3, 3)


@dataclass(frozen=True)
class TradingCalendar:
    """Thu 7, Chu nhat va ``holidays`` (truyen vao) la ngay nghi."""

    holidays: frozenset[date] = field(default_factory=frozenset)
    rules: CalendarRules = field(default_factory=CalendarRules)

    @classmethod
    def from_holidays(
        cls, holidays: Iterable[date], rules: CalendarRules | None = None
    ) -> TradingCalendar:
        return cls(frozenset(holidays), rules or CalendarRules())

    def is_trading_day(self, d: date) -> bool:
        return d.weekday() < 5 and d not in self.holidays

    def next_trading_day(self, d: date, inclusive: bool = False) -> date:
        cur = d if inclusive else d + timedelta(days=1)
        while not self.is_trading_day(cur):
            cur += timedelta(days=1)
        return cur

    def prev_trading_day(self, d: date, inclusive: bool = False) -> date:
        cur = d if inclusive else d - timedelta(days=1)
        while not self.is_trading_day(cur):
            cur -= timedelta(days=1)
        return cur

    def add_trading_days(self, d: date, n: int) -> date:
        cur = d
        step = 1 if n >= 0 else -1
        for _ in range(abs(n)):
            cur = self.next_trading_day(cur) if step > 0 else self.prev_trading_day(cur)
        return cur

    def trading_days_between(self, start: date, end: date) -> int:
        """So ngay giao dich trong (start, end]. Am neu end < start."""
        if end < start:
            return -self.trading_days_between(end, start)
        count = 0
        cur = start + timedelta(days=1)
        while cur <= end:
            count += cur.weekday() < 5 and cur not in self.holidays
            cur += timedelta(days=1)
        return count

    def trading_days(self, start: date, end: date) -> list[date]:
        """Cac ngay giao dich trong [start, end]."""
        out, cur = [], start
        while cur <= end:
            if self.is_trading_day(cur):
                out.append(cur)
            cur += timedelta(days=1)
        return out

    def year_fraction(self, start: date, end: date) -> float:
        return year_fraction(start, end, self.rules.year_basis)

    # --- ngay dao han -------------------------------------------------
    def expiry_date(self, year: int, month: int) -> date:
        """Thu Nam thu 3; neu nghi thi dich theo ``rules.holiday_shift``."""
        d = nth_weekday(year, month, self.rules.expiry_weekday, self.rules.expiry_nth)
        if self.is_trading_day(d):
            return d
        if self.rules.holiday_shift == "previous":
            return self.prev_trading_day(d)
        return self.next_trading_day(d)

    def next_expiry(self, asof: date, skip: int = 0) -> date:
        """Ngay dao han dau tien >= asof (``skip`` bo qua n ky tiep theo)."""
        year, month = asof.year, asof.month
        found = -1
        for _ in range(48):
            e = self.expiry_date(year, month)
            if e >= asof:
                found += 1
                if found == skip:
                    return e
            month += 1
            if month > 12:
                month, year = 1, year + 1
        raise RuntimeError("khong tim duoc ngay dao han")  # pragma: no cover

    def expiries_between(self, start: date, end: date) -> list[date]:
        out = []
        year, month = start.year, start.month
        while date(year, month, 1) <= end:
            e = self.expiry_date(year, month)
            if start <= e <= end:
                out.append(e)
            month += 1
            if month > 12:
                month, year = 1, year + 1
        return out

    def roll_date(self, expiry: date, lag_trading_days: int = 1) -> date:
        """Phien cuon hop dong: ``lag`` phien sau ngay dao han."""
        return self.add_trading_days(expiry, lag_trading_days)
