"""vnstock fetch layer. In-memory only: raw prices are NEVER persisted.

Rate-limit aware wrapper around the vnstock library (gen 6, DNSE source).
Every provider call goes through _reserve() which enforces a minimum call
interval and a cooldown after retryable errors:
  - auth errors (VNSTOCK_AUTH_*) -> 300s cooldown
  - other retryable errors       -> 60s cooldown
If the vnstock library is unavailable or a call fails, a typed
RetryableProviderError is raised so the pipeline can record a retryable
failure instead of crashing.

API key: env VNSTOCK_API_KEY (bare) or QUANTIK_VNSTOCK_API_KEY via settings.
DNSE credentials, when present, are read from env DNSE_API_KEY / DNSE_API_SECRET
and passed through if the installed vnstock version accepts them.
"""
from __future__ import annotations

from datetime import date
import os
import threading
import time
from typing import Any

from app.config import Settings

AUTH_COOLDOWN_SECONDS = 300
ERROR_COOLDOWN_SECONDS = 60


class RetryableProviderError(Exception):
    def __init__(self, code: str, message: str = "", retry_after_seconds: float | None = None):
        super().__init__(message or code)
        self.code = code
        self.retryable = True
        self.retry_after_seconds = retry_after_seconds


class InvalidSymbolError(RetryableProviderError):
    """Per-symbol rejection (e.g. DNSE HTTP 400 for a warrant/futures code).

    Non-retryable and never trips the provider cooldown: the symbol is
    skipped and the rest of the run continues.
    """

    def __init__(self, message: str = ""):
        super().__init__("VNSTOCK_INVALID_SYMBOL", message or "invalid symbol")
        self.retryable = False
        self.retry_after_seconds = None


def _status_code(exc: BaseException) -> int | None:
    for obj in (exc, getattr(exc, "response", None)):
        code = getattr(obj, "status_code", None) or getattr(obj, "status", None)
        if isinstance(code, int):
            return code
    return None


def _is_invalid_symbol_error(exc: BaseException) -> bool:
    if _status_code(exc) in (400, 404):
        return True
    text = f"{type(exc).__name__} {exc}".lower()
    markers = (
        "invalid symbol",
        "symbol not found",
        "unknown symbol",
        "invalid ticker",
        "ticker not found",
        "400",
    )
    return any(m in text for m in markers) and "symbol" in text or "invalid symbol" in text


def _is_auth_error(exc: BaseException) -> bool:
    text = f"{type(exc).__name__} {exc}".lower()
    markers = ("auth", "401", "403", "api key", "api_key", "token", "unauthorized", "forbidden", "credential")
    return any(m in text for m in markers)


# Provider-declared price units (verified against live DNSE responses:
# equity ohlcv carries attrs price_unit="thousand_vnd", index "point").
# Bars are normalized to VND (equities) / points (index) here so every
# downstream consumer works in one unit. Never infer the unit from prices.
_PRICE_UNIT_FACTORS = {"thousand_vnd": 1000.0, "vnd": 1.0, "point": 1.0}


def _price_factor(raw: Any) -> float:
    attrs = getattr(raw, "attrs", None)
    if not isinstance(attrs, dict) or not attrs:
        return 1.0  # plain list/dict input is already normalized
    unit = attrs.get("price_unit")
    if unit is None:
        raise RetryableProviderError("VNSTOCK_BAD_RESPONSE", "provider response missing price_unit")
    factor = _PRICE_UNIT_FACTORS.get(str(unit).lower())
    if factor is None:
        raise RetryableProviderError("VNSTOCK_BAD_RESPONSE", f"unknown price_unit: {unit!r}")
    return factor


def _normalize_bars(raw: Any, lookback: int) -> list[dict[str, Any]]:
    """Normalize vnstock output (DataFrame or list of dicts) to bar dicts in VND."""
    rows: list[dict[str, Any]] = []
    if raw is None:
        return rows
    factor = _price_factor(raw)
    if hasattr(raw, "to_dict"):  # pandas DataFrame
        records = raw.to_dict("records")
    elif isinstance(raw, list):
        records = raw
    else:
        raise RetryableProviderError("VNSTOCK_BAD_RESPONSE", f"unexpected provider payload: {type(raw)}")
    for rec in records:
        try:
            date = rec.get("time") or rec.get("date") or rec.get("trading_date")
            rows.append(
                {
                    "date": str(date)[:10],
                    "open": float(rec["open"]) * factor,
                    "high": float(rec["high"]) * factor,
                    "low": float(rec["low"]) * factor,
                    "close": float(rec["close"]) * factor,
                    "volume": float(rec["volume"]),
                }
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise RetryableProviderError("VNSTOCK_BAD_RESPONSE", f"bad bar record {rec!r}: {exc}") from exc
    rows.sort(key=lambda b: b["date"])
    return rows[-lookback:]


class VnstockProvider:
    def __init__(
        self,
        settings: Settings | None = None,
        min_interval_seconds: float = 0.35,
        clock=time.monotonic,
        sleeper=time.sleep,
    ):
        self.settings = settings or Settings()
        self.min_interval_seconds = min_interval_seconds
        self._clock = clock
        self._sleeper = sleeper
        self._lock = threading.Lock()
        self._last_call_at: float | None = None
        self._cooldown_until: float = 0.0
        self._cooldown_code: str = ""
        self._exchanges: dict[str, str] = {}

    # -- rate limiting / cooldown -------------------------------------------
    def _reserve(self) -> None:
        with self._lock:
            now = self._clock()
            if now < self._cooldown_until:
                raise RetryableProviderError(
                    self._cooldown_code or "VNSTOCK_COOLDOWN",
                    "provider in cooldown",
                    retry_after_seconds=self._cooldown_until - now,
                )
            if self._last_call_at is not None:
                wait = self.min_interval_seconds - (now - self._last_call_at)
                if wait > 0:
                    self._sleeper(wait)
            self._last_call_at = self._clock()

    def _trip_cooldown(self, code: str, seconds: float) -> None:
        with self._lock:
            self._cooldown_until = self._clock() + seconds
            self._cooldown_code = code

    def _api_key(self) -> str:
        return os.environ.get("VNSTOCK_API_KEY") or self.settings.vnstock_api_key or ""

    # -- library access ------------------------------------------------------
    def _load_vnstock(self):
        try:
            import vnstock  # type: ignore
        except ImportError:
            try:
                import vnstock3 as vnstock  # type: ignore
            except ImportError as exc:
                raise RetryableProviderError(
                    "VNSTOCK_UNAVAILABLE",
                    "vnstock library is not installed in this environment",
                ) from exc
        return vnstock

    def _call(self, fn, *args, **kwargs):
        """Call provider with bounded retries.

        Non-auth errors retry up to provider_max_retries times with
        exponential backoff (1s, 2s, ...). Auth errors never retry and
        trip the 300s cooldown immediately. The 60s error cooldown trips
        only after retries are exhausted.
        """
        max_retries = max(int(getattr(self.settings, "provider_max_retries", 2)), 0)
        attempt = 0
        while True:
            self._reserve()
            try:
                return fn(*args, **kwargs)
            except RetryableProviderError:
                raise
            except Exception as exc:
                if _is_invalid_symbol_error(exc):
                    raise InvalidSymbolError(str(exc)) from exc
                if _is_auth_error(exc):
                    self._trip_cooldown("VNSTOCK_AUTH_ERROR", AUTH_COOLDOWN_SECONDS)
                    raise RetryableProviderError("VNSTOCK_AUTH_ERROR", str(exc), AUTH_COOLDOWN_SECONDS) from exc
                if attempt < max_retries:
                    self._sleeper(float(2**attempt))
                    attempt += 1
                    continue
                self._trip_cooldown("VNSTOCK_PROVIDER_ERROR", ERROR_COOLDOWN_SECONDS)
                raise RetryableProviderError("VNSTOCK_PROVIDER_ERROR", str(exc), ERROR_COOLDOWN_SECONDS) from exc

    # -- public API ----------------------------------------------------------
    def _market(self):
        vnstock = self._load_vnstock()
        if self._api_key():
            os.environ["VNSTOCK_API_KEY"] = self._api_key()
        vnstock.sources.use("DNSE")
        return vnstock.Market()

    def fetch_bars(self, symbol: str, lookback: int = 252, end: date | None = None) -> list[dict[str, Any]]:
        from datetime import timedelta
        end = end or date.today()
        start = end - timedelta(days=lookback * 2)
        limit = min(20000, (end - start).days + 1)

        def _fetch():
            return self._market().equity(symbol).ohlcv(
                start=start.isoformat(), end=end.isoformat(), interval="1D", limit=limit)

        return _normalize_bars(self._call(_fetch), lookback)

    def fetch_index_bars(self, lookback: int = 252, end: date | None = None) -> list[dict[str, Any]]:
        from datetime import timedelta
        end = end or date.today()
        start = end - timedelta(days=lookback * 2)
        limit = min(20000, (end - start).days + 1)

        def _fetch():
            return self._market().index("VNINDEX").ohlcv(
                start=start.isoformat(), end=end.isoformat(), interval="1D", limit=limit)

        return _normalize_bars(self._call(_fetch), lookback)

    def fetch_universe(self) -> list[str]:
        vnstock = self._load_vnstock()

        def _fetch():
            if self._api_key():
                os.environ["VNSTOCK_API_KEY"] = self._api_key()
            vnstock.sources.use("DNSE")
            frame = vnstock.Reference().equity.list_by_exchange()
            records = frame.to_dict("records") if hasattr(frame, "to_dict") else list(frame)
            # list_by_exchange mixes equities with warrants/futures/bonds/ETFs;
            # DNSE rejects non-equity codes with HTTP 400. Keep stocks only
            # when the type field is available.
            if any(r.get("type") for r in records):
                records = [r for r in records if str(r.get("type", "")).lower() == "stock"]
            return records

        records = self._call(_fetch)
        symbols = []
        exchanges = {}
        for record in records:
            symbol = str(record.get("symbol") or record.get("ticker"))
            if not symbol or symbol == "None":
                continue
            symbols.append(symbol)
            exchange = record.get("exchange") or record.get("board") or record.get("comGroupCode")
            if exchange:
                exchanges[symbol.upper()] = str(exchange)
        self._exchanges = exchanges
        return symbols

    def exchanges(self) -> dict[str, str]:
        """Exchange per symbol from the last universe fetch (may be empty)."""
        return dict(self._exchanges)
