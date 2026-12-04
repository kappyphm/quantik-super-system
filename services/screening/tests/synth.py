"""Deterministic synthetic market data (numpy, fixed seeds). No network, no files."""

from __future__ import annotations

import datetime as dt
from collections.abc import Mapping, Sequence

import numpy as np
import pandas as pd

from quantik_screening.data import Listing
from quantik_screening.market_rules import Exchange

END = pd.Timestamp("2026-12-04")


def calendar(n: int) -> pd.DatetimeIndex:
    return pd.bdate_range(end=END, periods=n)


def bars_from_close(
    close: np.ndarray, volume: np.ndarray | float = 1000.0, idx: pd.DatetimeIndex | None = None,
    spread: float = 0.005,
) -> pd.DataFrame:
    """Open = close; high/low symmetric around close (flat-market helper for criteria tests)."""
    c = np.asarray(close, dtype=float)
    n = len(c)
    return pd.DataFrame(
        {
            "open": c,
            "high": c * (1 + spread * 0.8),
            "low": c * (1 - spread * 1.2),
            "close": c,
            "volume": np.broadcast_to(np.asarray(volume, dtype=float), n).copy(),
        },
        index=calendar(n) if idx is None else idx,
    )


def bars_from_returns(
    rng: np.random.Generator, ret: np.ndarray, price0: float = 30_000.0,
    base_volume: float = 600_000.0, idx: pd.DatetimeIndex | None = None,
) -> pd.DataFrame:
    n = len(ret)
    close = price0 * np.cumprod(1.0 + ret)
    prev = np.concatenate([[price0], close[:-1]])
    open_ = prev * (1.0 + rng.normal(0, 0.002, n))
    high = np.maximum(open_, close) * (1.0 + np.abs(rng.normal(0, 0.004, n)))
    low = np.minimum(open_, close) * (1.0 - np.abs(rng.normal(0, 0.004, n)))
    volume = base_volume * rng.uniform(0.6, 1.4, n)
    return pd.DataFrame(
        {"open": open_, "high": high, "low": low, "close": close, "volume": volume},
        index=calendar(n) if idx is None else idx,
    )


def market(rng: np.random.Generator, n: int, vol: float = 0.01) -> tuple[np.ndarray, pd.DataFrame]:
    m = np.clip(rng.normal(0.0003, vol, n), -0.04, 0.04)
    close = 1000.0 * np.cumprod(1.0 + m)
    return m, pd.DataFrame({"close": close}, index=calendar(n))


def stock_returns(rng: np.random.Generator, m: np.ndarray, beta: float, idio: float) -> np.ndarray:
    return np.clip(beta * m + rng.normal(0.0, idio, len(m)), -0.055, 0.055)


class FakeSource:
    """In-memory PriceSource. ``extra`` overrides/adds raw frames; ``fail`` raises on fetch."""

    def __init__(
        self,
        n_symbols: int = 40,
        n_bars: int = 420,
        seed: int = 7,
        extra: Mapping[str, pd.DataFrame] | None = None,
        extra_listing: Sequence[Listing] = (),
        fail: bool = False,
        future_bars: int = 0,
    ) -> None:
        rng = np.random.default_rng(seed)
        total = n_bars + future_bars
        m, idx = market(rng, total)
        self.index = idx
        self.frames: dict[str, pd.DataFrame] = {}
        self.items: list[Listing] = []
        self.idio: dict[str, float] = {}
        exch = [Exchange.HOSE, Exchange.HNX, Exchange.UPCOM]
        sectors = ["BANK", "REAL", "TECH", "FOOD"]
        for i in range(n_symbols):
            sym = f"S{i:02d}"
            idio = 0.010 + 0.025 * (i / max(n_symbols - 1, 1))
            self.idio[sym] = idio
            self.frames[sym] = bars_from_returns(
                rng, stock_returns(rng, m, 0.8 + 0.4 * rng.random(), idio),
                price0=20_000 + 1000 * i, base_volume=float(rng.uniform(500_000, 1_500_000)),
            )
            self.items.append(Listing(sym, exch[i % 3], sectors[i % 4]))
        self.frames.update(extra or {})
        self.items.extend(extra_listing)
        self.fail = fail
        self.calls = 0
        self.session = idx.index[n_bars - 1].date() if future_bars else None

    def listing(self) -> list[Listing]:
        return list(self.items)

    def fetch_ohlcv(self, symbols: Sequence[str], end: dt.date) -> Mapping[str, pd.DataFrame]:
        self.calls += 1
        if self.fail:
            raise ConnectionError("boom")
        return {s: self.frames[s] for s in symbols if s in self.frames}

    def fetch_index(self, end: dt.date) -> pd.DataFrame:
        return self.index
