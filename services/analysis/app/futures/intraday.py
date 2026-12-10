"""Intraday bars of a front-month futures contract, in memory only."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from math import isfinite

ICT = timezone(timedelta(hours=7))


@dataclass(frozen=True)
class IntradayBar:
    """One bar; ``start`` is the bar's opening time, timezone-aware."""

    start: datetime
    contract: str
    open: float
    high: float
    low: float
    close: float
    volume: float = 0.0

    def __post_init__(self) -> None:
        if self.start.tzinfo is None:
            raise ValueError("bar start must be timezone-aware")
        values = (self.open, self.high, self.low, self.close)
        if not all(isfinite(v) and v > 0 for v in values):
            raise ValueError("prices must be positive and finite")
        if self.high < max(self.open, self.close) or self.low > min(self.open, self.close):
            raise ValueError("high/low must bound open and close")

    @property
    def local(self) -> datetime:
        return self.start.astimezone(ICT)

    @property
    def session(self) -> date:
        return self.local.date()

    @property
    def label(self) -> str:
        """Bar opening time in Vietnam, ``HH:MM``."""
        return self.local.strftime("%H:%M")
