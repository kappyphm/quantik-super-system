"""Fresh market data from vnstock, in memory only.

Raw bars returned here are compute input for one analysis run and are
discarded by the caller after scoring. They are never persisted
(decision 0002: no price storage).

The vnstock library is not currently installable from PyPI (the package
returns 404) and the upstream git repository is not a Python project at
its root, so it is imported optionally. When it is missing every fetch
fails with VNSTOCK_NOT_INSTALLED and the job is marked FAILED with a
quota refund. Wiring the real library (gen 6, DNSE source, API key via
environment per screening-spec) only requires installing it; the
adapter below already speaks the Vnstock().stock().quote.history API.
"""

import logging
import re
import threading
import time
from datetime import date, timedelta

LOOKBACK_DAYS = 252
MAX_RETRIES = 2

logger = logging.getLogger(__name__)


class MarketDataError(Exception):
    def __init__(self, code: str, detail: str = ""):
        super().__init__(code)
        self.code = code
        self.detail = detail


class _RateLimiter:
    """Serializes provider calls with a minimum interval and cooldowns.

    Auth failures (VNSTOCK_AUTH_*) cool down 300s, other provider errors
    60s, mirroring the prototype provider gate.
    """

    def __init__(self, min_interval_seconds: float = 1.0):
        self._lock = threading.Lock()
        self._min_interval = min_interval_seconds
        self._next_allowed = 0.0

    def acquire(self) -> None:
        with self._lock:
            wait = self._next_allowed - time.monotonic()
            self._next_allowed = max(self._next_allowed, time.monotonic()) + self._min_interval
        if wait > 0:
            if wait > 65:
                raise MarketDataError("PROVIDER_COOLDOWN", f"retry after {wait:.0f}s")
            time.sleep(wait)

    def cooldown(self, seconds: float) -> None:
        with self._lock:
            self._next_allowed = max(self._next_allowed, time.monotonic() + seconds)


_limiter = _RateLimiter()


def throttle_provider() -> None:
    """Wait for the shared provider rate limiter; every vnstock call goes through it."""
    _limiter.acquire()


def configure_rate_limiter(min_interval_seconds: float) -> None:
    global _limiter
    _limiter = _RateLimiter(min_interval_seconds)


def _import_vnstock():
    try:
        import vnstock  # noqa: F401
    except ImportError as exc:
        raise MarketDataError("VNSTOCK_NOT_INSTALLED", str(exc)) from exc
    return vnstock


def _normalize_rows(rows) -> list[dict]:
    """Normalize provider rows (DataFrame or list of dicts) to bar dicts."""
    if hasattr(rows, "to_dict"):
        records = rows.to_dict("records")
    else:
        records = list(rows)
    bars = []
    for row in records:
        day = row.get("time") or row.get("date") or row.get("trading_date")
        if day is None:
            continue
        bars.append(
            {
                "date": str(day)[:10],
                "open": float(row["open"]),
                "high": float(row["high"]),
                "low": float(row["low"]),
                "close": float(row["close"]),
                "volume": float(row["volume"]),
            }
        )
    bars.sort(key=lambda b: b["date"])
    return bars[-LOOKBACK_DAYS:]


def _rejects_symbol(exc: BaseException) -> bool:
    """The provider answered and refused this symbol; the provider itself is healthy."""
    for source in (exc, getattr(exc, "response", None)):
        status = getattr(source, "status_code", None) or getattr(source, "status", None)
        if isinstance(status, int):
            return status in (400, 404)
    text = str(exc).lower()
    if re.search(r"\b(?:http|status)(?: code)?[ :=]*(?:400|404)\b", text):
        return True
    return any(marker in text for marker in ("invalid symbol", "symbol not found", "unknown symbol"))


def _fetch_frame(vnstock, symbol: str, start: date, end: date):
    vnstock.sources.use("DNSE")
    limit = min(20000, (end - start).days + 1)
    if symbol.upper() == "VNINDEX":
        return vnstock.Market().index(symbol).ohlcv(
            start=start.isoformat(), end=end.isoformat(), interval="1D", limit=limit)
    return vnstock.Market().equity(symbol).ohlcv(
        start=start.isoformat(), end=end.isoformat(), interval="1D", limit=limit)


def fetch_bars(symbol: str) -> list[dict]:
    """Fetch up to 252 fresh daily bars for one symbol (in memory only).

    Non-auth provider errors retry up to MAX_RETRIES times with
    exponential backoff. Auth errors fail immediately with a 300s
    cooldown; the 60s cooldown trips only after retries are exhausted.
    A symbol the provider rejects fails at once as NO_DATA, without
    retry or cooldown.
    """
    vnstock = _import_vnstock()
    end = date.today()
    start = end - timedelta(days=LOOKBACK_DAYS * 2)
    frame = None
    attempt = 0
    while True:
        _limiter.acquire()
        try:
            frame = _fetch_frame(vnstock, symbol, start, end)
            break
        except MarketDataError:
            raise
        except Exception as exc:
            message = str(exc)
            if _rejects_symbol(exc):
                # One wrong symbol must not pause every other reader.
                raise MarketDataError("NO_DATA", f"provider rejected {symbol}: {message}") from exc
            if "VNSTOCK_AUTH" in message or "auth" in message.lower():
                _limiter.cooldown(300)
                raise MarketDataError("VNSTOCK_AUTH_FAILED", message) from exc
            if attempt < MAX_RETRIES:
                logger.warning(
                    "provider fetch failed symbol=%s attempt=%d error=%s",
                    symbol,
                    attempt + 1,
                    message,
                )
                time.sleep(float(2**attempt))
                attempt += 1
                continue
            _limiter.cooldown(60)
            raise MarketDataError("PROVIDER_ERROR", message) from exc
    bars = _normalize_rows(frame)
    if not bars:
        raise MarketDataError("NO_DATA", f"no bars returned for {symbol}")
    return bars


def fetch_listing() -> list[str]:
    """Return listed symbols when the provider is available, else []."""
    try:
        vnstock = _import_vnstock()
    except MarketDataError:
        return []
    try:
        _limiter.acquire()
        vnstock.sources.use("DNSE")
        frame = vnstock.Reference().equity.list_by_exchange()
        records = frame.to_dict("records") if hasattr(frame, "to_dict") else list(frame)
        symbols = sorted({str(r.get("symbol", "")).upper() for r in records if r.get("symbol")})
        return symbols
    except Exception:
        return []
