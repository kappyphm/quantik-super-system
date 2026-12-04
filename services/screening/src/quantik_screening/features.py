"""Descriptive feature engine for the 21 screening criteria.

All features at row ``t`` use bars ``<= t`` only (trailing windows). Rolling
windows include the current bar unless the name says ``prev``.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def compute_features(bars: pd.DataFrame, index_close: pd.Series | None = None) -> pd.DataFrame:
    """Per-bar feature frame. ``index_close`` is aligned by date without forward fill."""
    o, h, lo, c, v = (bars[k].astype(float) for k in ("open", "high", "low", "close", "volume"))
    f = pd.DataFrame(index=bars.index)
    f["ma20"] = c.rolling(20).mean()
    f["vol_avg5"] = v.rolling(5).mean()
    f["vol_avg20"] = v.rolling(20).mean()
    f["vol_ratio_20"] = v / f["vol_avg20"].replace(0.0, np.nan)
    f["high20"] = h.rolling(20).max()
    f["low20"] = lo.rolling(20).min()
    f["high20_prev"] = f["high20"].shift(1)
    f["low20_prev"] = f["low20"].shift(1)
    f["pct_of_high20"] = c / f["high20"]
    f["pct1"] = c.pct_change(1, fill_method=None)
    f["pct10"] = c.pct_change(10, fill_method=None)
    f["range_20d"] = (f["high20"] - f["low20"]) / f["low20"]
    top = np.maximum(o, c)
    span = (h - lo).replace(0.0, np.nan)
    f["upper_shadow_ratio"] = (h - top) / span
    f["drop_from_high20"] = (f["high20"] - c) / f["high20"]
    if index_close is None:
        f["rs_1d"] = np.nan
        f["rs_10d"] = np.nan
    else:
        idx = index_close.astype(float).reindex(bars.index)  # no forward fill
        f["rs_1d"] = f["pct1"] - idx.pct_change(1, fill_method=None)
        f["rs_10d"] = f["pct10"] - idx.pct_change(10, fill_method=None)
    return f


def local_extrema(h: np.ndarray, lo: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Indices of local peaks (high above both neighbours) and troughs (low below both)."""
    if len(h) < 3:
        return np.array([], dtype=int), np.array([], dtype=int)
    mid = slice(1, -1)
    peaks = np.where((h[mid] > h[:-2]) & (h[mid] > h[2:]))[0] + 1
    troughs = np.where((lo[mid] < lo[:-2]) & (lo[mid] < lo[2:]))[0] + 1
    return peaks, troughs
