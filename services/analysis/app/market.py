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


def _normalize_rows(rows, sessions: int | None = LOOKBACK_DAYS) -> list[dict]:
    """Normalize provider rows (DataFrame or list of dicts) to bar dicts, keeping
    the last `sessions` bars (all when None)."""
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
    return bars if sessions is None else bars[-sessions:]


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
    """
    end = date.today()
    return _fetch(symbol, end - timedelta(days=LOOKBACK_DAYS * 2), end, LOOKBACK_DAYS)


def fetch_history(symbol: str, start: date) -> list[dict]:
    """Fetch every daily bar since `start` (in memory only), with the same
    retries and cooldowns as fetch_bars."""
    return _fetch(symbol, start, date.today(), None)


def fetch_optional_history(symbol: str, start: date) -> list[dict]:
    """Like fetch_history for data a report can do without: one attempt, and a
    failure other than authentication does not put the provider on cooldown for
    other requests."""
    return _fetch(symbol, start, date.today(), None, optional=True)


def _fetch(symbol: str, start: date, end: date, sessions: int | None, optional: bool = False) -> list[dict]:
    vnstock = _import_vnstock()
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
            if "VNSTOCK_AUTH" in message or "auth" in message.lower():
                _limiter.cooldown(300)
                raise MarketDataError("VNSTOCK_AUTH_FAILED", message) from exc
            if optional:
                raise MarketDataError("PROVIDER_ERROR", message) from exc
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
    bars = _normalize_rows(frame, sessions)
    if not bars:
        raise MarketDataError("NO_DATA", f"no bars returned for {symbol}")
    return bars


def _fetch_listing_records() -> list[dict]:
    """Provider listing rows, [] when the provider is unavailable."""
    try:
        vnstock = _import_vnstock()
    except MarketDataError:
        return []
    try:
        _limiter.acquire()
        vnstock.sources.use("DNSE")
        frame = vnstock.Reference().equity.list_by_exchange()
        return frame.to_dict("records") if hasattr(frame, "to_dict") else list(frame)
    except Exception as exc:
        logger.warning("provider listing failed: %s", exc)
        return []


def fetch_listing() -> list[str]:
    """Return listed symbols when the provider is available, else []."""
    return sorted({str(r.get("symbol", "")).upper() for r in _fetch_listing_records() if r.get("symbol")})


EXCHANGE_NAMES = {"HSX": "HOSE", "HOSE": "HOSE", "HNX": "HNX", "UPCOM": "UPCOM", "UPC": "UPCOM"}
EXCHANGES_TTL_SECONDS = 24 * 3600


class _ExchangeBook:
    """Exchange per symbol, kept in process memory for a day. Reference data
    only, no prices. A failed refresh keeps the previous book."""

    def __init__(self):
        self._lock = threading.Lock()
        self._book: dict[str, str] = {}
        self._expires = 0.0

    def __call__(self) -> dict[str, str]:
        with self._lock:
            if time.monotonic() >= self._expires:
                book = {}
                for row in _fetch_listing_records():
                    name = row.get("exchange") or row.get("board") or row.get("comGroupCode")
                    exchange = EXCHANGE_NAMES.get(str(name or "").strip().upper())
                    if row.get("symbol") and exchange:
                        book[str(row["symbol"]).upper()] = exchange
                self._book = book or self._book
                self._expires = time.monotonic() + (EXCHANGES_TTL_SECONDS if book else 300)
            return dict(self._book)


fetch_exchanges = _ExchangeBook()
