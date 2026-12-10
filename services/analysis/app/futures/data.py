"""Front-month VN30 / VN100 futures and index bars from vnstock (DNSE), in memory only.

vnstock returns the continuous series ``VN30F1M`` / ``VN100F1M``: each session
is the contract that was front month that day. Each bar is labelled with its
contract from the expiry calendar (the front month rolls the session after the
last trading day), so the signal and backtest never treat a roll as a move.

Intraday bars keep only the continuous sessions (bar opening 09:00-11:25 and
13:00-14:25 Vietnam time), the window an opening-range strategy trades in.

DNSE signs every request with HMAC: ``DNSE_API_KEY`` and ``DNSE_API_SECRET``
must be set in the process environment.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, time
from typing import Any

from .contracts import CONTRACTS, ExpiryCalendar
from .intraday import ICT, IntradayBar
from .signals import FuturesBar


class FuturesDataError(Exception):
    def __init__(self, code: str, detail: str = ""):
        super().__init__(f"{code}: {detail}" if detail else code)
        self.code = code


def contract_label(underlying: str, session: date, calendar: ExpiryCalendar) -> str:
    """Contract that is front month on ``session``, e.g. ``41I1-2026-12``."""
    expiry = calendar.series(session)["F1M"]
    return f"{CONTRACTS[underlying].code_prefix}-{expiry:%Y-%m}"


def _records(frame: Any) -> list[dict]:
    if hasattr(frame, "to_dict"):
        return frame.to_dict("records")
    return list(frame or [])


def _check_unit(frame: Any) -> None:
    unit = (getattr(frame, "attrs", None) or {}).get("price_unit")
    if unit not in (None, "point"):
        raise FuturesDataError("UNEXPECTED_PRICE_UNIT", f"price_unit={unit!r}, expected index points")


def _session(row: dict) -> date | None:
    raw = row.get("time") or row.get("date") or row.get("trading_date")
    return date.fromisoformat(str(raw)[:10]) if raw is not None else None


def to_futures_bars(frame: Any, underlying: str, calendar: ExpiryCalendar) -> list[FuturesBar]:
    """Provider rows to labelled bars. Rows that are not valid OHLC bars are dropped."""
    _check_unit(frame)
    bars: dict[date, FuturesBar] = {}
    for row in _records(frame):
        day = _session(row)
        if day is None:
            continue
        try:
            bar = FuturesBar(
                day, contract_label(underlying, day, calendar),
                float(row["open"]), float(row["high"]), float(row["low"]), float(row["close"]),
                float(row.get("volume") or 0),
            )
        except (KeyError, TypeError, ValueError):
            continue
        bars[day] = bar
    return [bars[d] for d in sorted(bars)]


CONTINUOUS_SESSIONS = ((time(9, 0), time(11, 25)), (time(13, 0), time(14, 25)))
BARS_PER_SESSION_5M = 54


def _bar_start(raw: Any) -> datetime | None:
    """Bar opening time as an aware datetime.

    vnstock returns ``time`` as a timezone-aware pandas Timestamp in Asia/Ho_Chi_Minh.
    A naive value (string or Timestamp) is read as Vietnam time (UTC+7), the zone
    vnstock itself assumes for DNSE timestamps without an offset. Numbers are Unix
    epoch, in seconds or milliseconds (above 1e11 is milliseconds).
    """
    if raw is None or isinstance(raw, bool):
        return None
    if isinstance(raw, (int, float)):
        seconds = raw / 1000 if abs(raw) > 1e11 else raw
        return datetime.fromtimestamp(seconds, tz=UTC)
    if isinstance(raw, datetime):  # includes pandas.Timestamp
        moment = raw
    else:
        text = str(raw).strip()
        if not text:
            return None
        moment = datetime.fromisoformat(text)
    if hasattr(moment, "to_pydatetime"):
        moment = moment.to_pydatetime()
    return moment.replace(tzinfo=ICT) if moment.tzinfo is None else moment


def _in_continuous_session(start: datetime) -> bool:
    clock = start.astimezone(ICT).time()
    return any(first <= clock <= last for first, last in CONTINUOUS_SESSIONS)


def to_intraday_bars(frame: Any, underlying: str, calendar: ExpiryCalendar) -> list[IntradayBar]:
    """Provider intraday rows to labelled bars of the continuous sessions.

    Rows that are not valid OHLC bars are dropped; a repeated bar start keeps the last row.
    """
    _check_unit(frame)
    bars: dict[datetime, IntradayBar] = {}
    for row in _records(frame):
        try:
            start = _bar_start(row.get("time"))
            if start is None or not _in_continuous_session(start):
                continue
            session = start.astimezone(ICT).date()
            bar = IntradayBar(
                start, contract_label(underlying, session, calendar),
                float(row["open"]), float(row["high"]), float(row["low"]), float(row["close"]),
                float(row.get("volume") or 0),
            )
        except (KeyError, TypeError, ValueError, OverflowError, OSError):
            continue
        bars[start] = bar
    return [bars[t] for t in sorted(bars)]


def to_index_closes(frame: Any) -> dict[date, float]:
    _check_unit(frame)
    out = {}
    for row in _records(frame):
        day = _session(row)
        if day is not None and row.get("close") is not None:
            out[day] = float(row["close"])
    return out


def _vnstock():
    try:
        import vnstock
    except ImportError as exc:
        raise FuturesDataError("VNSTOCK_NOT_INSTALLED", str(exc)) from exc
    vnstock.sources.use("DNSE")
    return vnstock


def _call(fetch):
    from app.market import MarketDataError, throttle_provider

    try:
        throttle_provider()
        return fetch()
    except MarketDataError as exc:
        raise FuturesDataError(exc.code, exc.detail) from exc
    except FuturesDataError:
        raise
    except Exception as exc:  # provider errors come in many types
        message = str(exc)
        if "CREDENTIAL_MISSING" in message:
            raise FuturesDataError("DNSE_CREDENTIAL_MISSING", "set DNSE_API_KEY and DNSE_API_SECRET") from exc
        if "auth" in message.lower() or "401" in message or "403" in message:
            raise FuturesDataError("PROVIDER_AUTH_FAILED", message) from exc
        raise FuturesDataError("PROVIDER_ERROR", message) from exc


def fetch_front_month(underlying: str, start: date, end: date, calendar: ExpiryCalendar) -> list[FuturesBar]:
    """Daily front-month bars of ``VN30`` or ``VN100`` futures between two dates."""
    if underlying not in CONTRACTS:
        raise FuturesDataError("UNKNOWN_UNDERLYING", underlying)
    vnstock = _vnstock()
    limit = min(20000, (end - start).days + 1)
    frame = _call(lambda: vnstock.Market().futures(f"{underlying}F1M").ohlcv(
        start=start.isoformat(), end=end.isoformat(), interval="1D", limit=limit))
    bars = to_futures_bars(frame, underlying, calendar)
    if not bars:
        raise FuturesDataError("NO_DATA", f"no {underlying}F1M bars between {start} and {end}")
    return bars


def fetch_index_closes(underlying: str, start: date, end: date) -> dict[date, float]:
    """Daily closes of the VN30 or VN100 index, for basis against the futures."""
    vnstock = _vnstock()
    limit = min(20000, (end - start).days + 1)
    frame = _call(lambda: vnstock.Market().index(underlying).ohlcv(
        start=start.isoformat(), end=end.isoformat(), interval="1D", limit=limit))
    return to_index_closes(frame)


def fetch_front_month_intraday(
    underlying: str, start: date, end: date, calendar: ExpiryCalendar, interval: str = "5m",
) -> list[IntradayBar]:
    """Intraday front-month bars of ``VN30`` or ``VN100`` futures between two dates, both included.

    vnstock keeps the newest ``limit`` rows, so the limit covers every calendar day
    of the range with room for the ATC and out-of-session bars that are dropped.
    """
    if underlying not in CONTRACTS:
        raise FuturesDataError("UNKNOWN_UNDERLYING", underlying)
    if interval != "5m":
        raise FuturesDataError("UNSUPPORTED_INTERVAL", interval)
    vnstock = _vnstock()
    limit = ((end - start).days + 1) * (BARS_PER_SESSION_5M + 6)
    frame = _call(lambda: vnstock.Market().futures(f"{underlying}F1M").ohlcv(
        start=start.isoformat(), end=end.isoformat(), interval=interval, limit=limit))
    bars = to_intraday_bars(frame, underlying, calendar)
    if not bars:
        raise FuturesDataError("NO_DATA", f"no {underlying}F1M {interval} bars between {start} and {end}")
    return bars
