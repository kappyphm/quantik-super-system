"""Expiry calendar of the four listed index futures series (ADR 0026).

Computed from the expiry rule and the holiday list only; no price data.
Series aliases move by day: on its last trading day the expiring contract is
still F1M, and its state turns from LAST_TRADING_DAY to
CLOSED_PENDING_SETTLEMENT at the end of the ATC session.
"""

from __future__ import annotations

from datetime import date, datetime, time
from zoneinfo import ZoneInfo

from .contracts import SESSION_CLOSE, ExpiryCalendar

VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")
FIRST_YEAR = 2017  # VN30 index futures started trading in August 2017


def parse_as_of(raw: str | None, now: datetime) -> datetime:
    """ISO date or date-time; naive values are Vietnam time. Raises ValueError
    when unreadable or outside FIRST_YEAR..current year + 1."""
    if raw is None or not raw.strip():
        value = now
    else:
        text = raw.strip()
        if len(text) == 10:
            value = datetime.combine(date.fromisoformat(text), time())
        else:
            value = datetime.fromisoformat(text)
    if value.tzinfo is None:
        value = value.replace(tzinfo=VN_TZ)
    value = value.astimezone(VN_TZ)
    if not FIRST_YEAR <= value.year <= now.astimezone(VN_TZ).year + 1:
        raise ValueError("as_of out of range")
    return value


def expiry_schedule(underlying: str, as_of: datetime, calendar: ExpiryCalendar,
                    confirmed_years: frozenset[int]) -> dict:
    as_of = as_of.astimezone(VN_TZ)
    today, closed = as_of.date(), as_of.time() >= SESSION_CLOSE
    session_today = calendar.is_trading_day(today) and not closed
    rows = []
    for name, last in calendar.series(today).items():
        settlement = calendar.next_trading_day(last)
        if last != today:
            state = "TRADING"
        else:
            state = "CLOSED_PENDING_SETTLEMENT" if closed else "LAST_TRADING_DAY"
        rows.append({
            "series": name,
            "contract_month": f"{last.year:04d}-{last.month:02d}",
            "last_trading_day": last.isoformat(),
            "settlement_date": settlement.isoformat(),
            "days_to_last_trading_day": (last - today).days,
            "sessions_to_last_trading_day": calendar.sessions_between(today, last) + int(session_today),
            "state": state,
            "holidays_confirmed": last.year in confirmed_years and settlement.year in confirmed_years,
        })
    return {
        "underlying": underlying,
        "as_of": as_of.isoformat(timespec="seconds"),
        "session_close": SESSION_CLOSE.strftime("%H:%M"),
        "calendar_status": "CONFIRMED" if all(r["holidays_confirmed"] for r in rows) else "UNCONFIRMED",
        "series": rows,
    }
