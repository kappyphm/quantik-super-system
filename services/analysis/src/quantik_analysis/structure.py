"""Cấu trúc giá: hỗ trợ/kháng cự, chất lượng xu hướng, ER Kaufman, CMF, Hurst."""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.signal import argrelextrema

SR_ORDER = 3
SR_LOOKBACK = 120
SR_CLUSTER_PCT = 0.015


def trend_quality_series(close: pd.Series, window: int = 60) -> pd.Series:
    """R^2 của hồi quy ln(giá) theo thời gian x dấu độ dốc, trong [-1, 1]."""
    lc = np.log(close)
    t = pd.Series(np.arange(len(close), dtype=float), index=close.index)
    corr = lc.rolling(window).corr(t)
    return np.sign(corr) * corr**2


def efficiency_ratio_series(close: pd.Series, window: int = 20) -> pd.Series:
    change = (close - close.shift(window)).abs()
    path = close.diff().abs().rolling(window).sum()
    return (change / path.replace(0, np.nan)).clip(0, 1)


def cmf_series(df: pd.DataFrame, window: int = 20) -> pd.Series:
    rng = (df["high"] - df["low"]).replace(0, np.nan)
    mfm = (((df["close"] - df["low"]) - (df["high"] - df["close"])) / rng).fillna(0.0)
    mfv = mfm * df["volume"]
    vol = df["volume"].rolling(window).sum().replace(0, np.nan)
    return mfv.rolling(window).sum() / vol


def hurst_exponent(close: pd.Series, max_lag: int = 20) -> float:
    """Hurst từ độ lệch chuẩn của chênh lệch ln(giá) theo độ trễ: std ~ lag^H."""
    lc = np.log(close.to_numpy(dtype=float))
    lags = np.arange(2, max_lag + 1)
    if len(lc) < 4 * max_lag:
        return float("nan")
    tau = np.array([np.std(lc[lag:] - lc[:-lag]) for lag in lags])
    if (tau <= 0).any():
        return float("nan")
    return float(np.polyfit(np.log(lags), np.log(tau), 1)[0])


def hurst_label(h: float) -> str:
    if not np.isfinite(h):
        return "UNKNOWN"
    if h > 0.55:
        return "PERSISTENT"
    if h < 0.45:
        return "MEAN_REVERTING"
    return "RANDOM_WALK"


def support_resistance(df: pd.DataFrame, lookback: int = SR_LOOKBACK, order: int = SR_ORDER) -> dict:
    tail = df.tail(lookback)
    close = float(df["close"].iloc[-1])
    highs = tail["high"].to_numpy(dtype=float)
    lows = tail["low"].to_numpy(dtype=float)
    n = len(highs)

    def confirmed(idx: np.ndarray) -> list[int]:  # cực trị chưa đủ `order` phiên mỗi phía thì chưa xác nhận
        return [int(i) for i in idx if order <= i < n - order]

    pts = [highs[i] for i in confirmed(argrelextrema(highs, np.greater_equal, order=order)[0])]
    pts += [lows[i] for i in confirmed(argrelextrema(lows, np.less_equal, order=order)[0])]
    clusters: list[list[float]] = []
    for p in sorted(pts):
        if clusters and p <= clusters[-1][0] * (1 + SR_CLUSTER_PCT):
            clusters[-1].append(p)
        else:
            clusters.append([p])
    levels = [(float(np.mean(c)), len(c)) for c in clusters]
    below = [lv for lv in levels if lv[0] < close]
    above = [lv for lv in levels if lv[0] > close]
    sup = max(below, key=lambda x: x[0]) if below else None
    res = min(above, key=lambda x: x[0]) if above else None
    return {
        "support": None if sup is None else {"price": sup[0], "touches": sup[1]},
        "resistance": None if res is None else {"price": res[0], "touches": res[1]},
        "levels": [{"price": p, "touches": n} for p, n in levels],
        "lookback": int(min(lookback, len(df))),
    }


def analyze_structure(df: pd.DataFrame) -> dict:
    close = df["close"]
    tq = trend_quality_series(close)
    er = efficiency_ratio_series(close)
    cmf = cmf_series(df)
    h = hurst_exponent(close.tail(250))
    out = {
        "trend_quality": float(tq.iloc[-1]),
        "efficiency_ratio": float(er.iloc[-1]),
        "cmf20": float(cmf.iloc[-1]),
        "hurst": h,
        "hurst_regime": hurst_label(h),
        "support_resistance": support_resistance(df),
    }
    return {k: (None if isinstance(v, float) and not np.isfinite(v) else v) for k, v in out.items()}
