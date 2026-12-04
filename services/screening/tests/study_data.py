"""Synthetic panels for harness tests."""

from __future__ import annotations

import numpy as np
import pandas as pd
from synth import bars_from_returns, calendar, market, stock_returns

from quantik_screening.data import Prepared, prepare


def study_panel(planted: bool, n_sym: int = 100, n: int = 900, seed: int = 21,
                redraw_from: int | None = None, redraw_seed: int = 999):
    """Low-vol-premium panel; ``redraw_from`` re-draws every return (stocks and market) from that row on."""
    rng = np.random.default_rng(seed)
    m, idx = market(rng, n)
    rng2 = np.random.default_rng(redraw_seed)
    m2, _ = market(rng2, n)
    if redraw_from is not None:
        m = np.concatenate([m[:redraw_from], m2[redraw_from:]])
        idx = pd.DataFrame({"close": 1000.0 * np.cumprod(1.0 + m)}, index=calendar(n))
    prep: dict[str, Prepared] = {}
    for i in range(n_sym):
        idio = 0.010 + 0.025 * i / (n_sym - 1)
        r = stock_returns(rng, m, 1.0, idio)
        r2 = stock_returns(rng2, m, 1.0, idio)
        if redraw_from is not None:
            r = np.concatenate([r[:redraw_from], r2[redraw_from:]])
        if planted:  # persistent low-volatility premium discoverable through ivol63/max5
            r = np.clip(r + 0.0012 - 0.07 * idio, -0.055, 0.055)
        bars = bars_from_returns(rng, r, price0=30_000.0, base_volume=float(rng.uniform(5e5, 1.2e6)),
                                 idx=calendar(n))
        prep[f"P{i:03d}"] = prepare(f"P{i:03d}", bars, "HOSE")
    return prep, idx["close"]
