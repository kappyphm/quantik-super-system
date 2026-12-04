"""Du lieu nen 5 phut tong hop cho test ORB / walk-forward."""

import numpy as np
import pandas as pd

LABELS = (
    [f"{h:02d}:{m:02d}" for h in (9, 10) for m in range(0, 60, 5)]
    + [f"11:{m:02d}" for m in range(0, 30, 5)]
    + [f"13:{m:02d}" for m in range(0, 60, 5)]
    + [f"14:{m:02d}" for m in range(0, 30, 5)]
)
NB = len(LABELS)  # 09:00..14:25


def make_day(
    date: str, closes: np.ndarray, wick: float = 0.2, first_open: float | None = None
) -> pd.DataFrame:
    idx = pd.to_datetime([f"{date} {lab}" for lab in LABELS])
    o = np.concatenate(([closes[0] if first_open is None else first_open], closes[:-1]))
    hi = np.maximum(o, closes) + wick
    lo = np.minimum(o, closes) - wick
    return pd.DataFrame({"open": o, "high": hi, "low": lo, "close": closes}, index=idx)


def trend_day(
    date: str, direction: int, base: float = 1800.0, slope: float = 0.5
) -> pd.DataFrame:
    closes = np.full(NB, base, dtype=float)
    k = np.arange(NB) - 2  # 3 nen dau di ngang
    closes[3:] = base + direction * slope * k[3:]
    return make_day(date, closes, wick=0.2)


def random_walk_bars(n_days: int, seed: int, step: float = 0.5) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    days = pd.bdate_range("2020-01-01", periods=n_days)
    frames = []
    for d in days:
        closes = 1800 + np.cumsum(rng.normal(0, step, NB))
        frames.append(
            make_day(d.strftime("%Y-%m-%d"), closes, wick=rng.uniform(0, 0.3))
        )
    return pd.concat(frames)


def mixed_bars(
    n_days: int,
    seed: int,
    trend_frac: float = 0.25,
    step: float = 0.4,
    start: str = "2020-01-01",
) -> pd.DataFrame:
    """Random walk nhieu, trong do ``trend_frac`` ngay co xu huong cai san."""
    rng = np.random.default_rng(seed)
    frames = []
    for d in pd.bdate_range(start, periods=n_days):
        ds = d.strftime("%Y-%m-%d")
        if rng.random() < trend_frac:
            frames.append(trend_day(ds, int(rng.choice([-1, 1]))))
        else:
            frames.append(make_day(ds, 1800 + np.cumsum(rng.normal(0, step, NB))))
    return pd.concat(frames)
