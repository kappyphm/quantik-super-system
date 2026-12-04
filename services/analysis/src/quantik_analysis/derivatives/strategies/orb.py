"""Opening Range Breakout (ORB15/ORB30) tren nen 5 phut, stop o canh doi dien, dong truoc ATC.

Quy tac (khop nghien cuu VN30F 2026-11):
* Khoang mo cua = high/low cua cac nen dau phien (3 nen cho ORB15, 6 nen cho ORB30).
* Tin hieu: dong cua cua mot nen vuot high (mua) hoac thung low (ban); vao lenh tai GIA MO CUA
  nen KE TIEP (``latency_bars`` them tre). Khong vao sau nen ``last_entry``. Moi ngay 1 lenh.
* Thoat: dong cua cua nen quay lai thung canh doi dien (stop="opposite") -> thoat tai mo cua nen ke
  tiep; neu khong, dong tai gia dong cua nen cuoi truoc ATC (``exit_bar``).
* Chi phi: phi + truot gia moi chieu theo ``FuturesSpec``. Phi VSDC qua dem KHONG ap dung vi
  lenh luon dong trong ngay (truoc ATC).
* ``skip_dates``: bo qua cac ngay (vd. ngay dao han/cuon hop dong).

Khong nhin tuong lai: quyet dinh o nen k chi dung du lieu den het nen k.
"""

from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass
from datetime import date, time
from typing import Literal

import numpy as np
import pandas as pd

from ..rules import VN30F, FuturesSpec

TRADE_COLUMNS = [
    "date",
    "direction",
    "entry_time",
    "entry_price",
    "exit_time",
    "exit_price",
    "exit_reason",
    "gross_pts",
    "cost_pts",
    "net_pts",
    "net_vnd",
]


def _minutes(t: time) -> int:
    return t.hour * 60 + t.minute


@dataclass(frozen=True)
class OrbConfig:
    range_minutes: int = 15
    bar_minutes: int = 5
    session_open: time = time(9, 0)
    last_entry: time = time(
        14, 15
    )  # nhan (gio bat dau) nen cuoi duoc phep phat tin hieu
    exit_bar: time = time(14, 25)  # nen cuoi dong truoc ATC (dong luc 14:30)
    stop: Literal["opposite", "mid"] = "opposite"
    latency_bars: int = 0

    @classmethod
    def orb15(cls, **kw) -> OrbConfig:
        return cls(range_minutes=15, **kw)

    @classmethod
    def orb30(cls, **kw) -> OrbConfig:
        return cls(range_minutes=30, **kw)

    @property
    def range_bars(self) -> int:
        return self.range_minutes // self.bar_minutes


def _trade_day(day: pd.DataFrame, cfg: OrbConfig, spec: FuturesSpec) -> dict | None:
    labs = np.array([ts.hour * 60 + ts.minute for ts in day.index])
    keep = labs <= _minutes(cfg.exit_bar)
    day, labs = day[keep], labs[keep]
    nb = cfg.range_bars
    start = _minutes(cfg.session_open)
    if len(day) <= nb + 1 or not np.array_equal(
        labs[:nb], start + cfg.bar_minutes * np.arange(nb)
    ):
        return None  # thieu nen khoang mo cua
    o, h, lo_, c = (day[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    hi, lo = h[:nb].max(), lo_[:nb].min()
    mid = 0.5 * (hi + lo)
    last = len(day) - 1
    last_entry = _minutes(cfg.last_entry)

    pos = 0
    entry_idx = -1
    for k in range(nb, last):
        if labs[k] > last_entry:
            break
        if c[k] > hi:
            pos = 1
        elif c[k] < lo:
            pos = -1
        if pos:
            entry_idx = min(k + 1 + cfg.latency_bars, last)
            break
    if not pos:
        return None
    entry = o[entry_idx]
    exit_idx, reason, exit_price = last, "eod", c[last]
    for j in range(entry_idx, last):
        level = mid if cfg.stop == "mid" else (lo if pos == 1 else hi)
        if (pos == 1 and c[j] < level) or (pos == -1 and c[j] > level):
            exit_idx = min(j + 1 + cfg.latency_bars, last)
            exit_price, reason = o[exit_idx], "stop"
            break
    gross = pos * (exit_price - entry)
    cost = 2.0 * spec.cost_points_per_side
    return {
        "date": day.index[0].normalize(),
        "direction": pos,
        "entry_time": day.index[entry_idx],
        "entry_price": float(entry),
        "exit_time": day.index[exit_idx],
        "exit_price": float(exit_price),
        "exit_reason": reason,
        "gross_pts": float(gross),
        "cost_pts": cost,
        "net_pts": float(gross - cost),
        "net_vnd": float((gross - cost) * spec.multiplier),
    }


def run_orb(
    bars: pd.DataFrame,
    cfg: OrbConfig | None = None,
    spec: FuturesSpec = VN30F,
    skip_dates: Collection[date] | None = None,
) -> pd.DataFrame:
    """Chay ORB tren nen 5 phut. ``bars``: DatetimeIndex (gio dia phuong, nhan = gio bat dau nen),
    cot open/high/low/close. Tra ve DataFrame cac lenh (cot ``TRADE_COLUMNS``)."""
    cfg = cfg or OrbConfig()
    missing = {"open", "high", "low", "close"} - set(bars.columns)
    if missing:
        raise ValueError(f"thieu cot: {sorted(missing)}")
    if not isinstance(bars.index, pd.DatetimeIndex):
        raise TypeError("bars phai co DatetimeIndex")
    bars = bars.sort_index()
    rows = []
    skip = {pd.Timestamp(d).normalize() for d in skip_dates or ()}
    for stamp, day in bars.groupby(bars.index.normalize()):
        if stamp in skip:
            continue
        trade = _trade_day(day, cfg, spec)
        if trade is not None:
            rows.append(trade)
    return pd.DataFrame(rows, columns=TRADE_COLUMNS)


def daily_pnl(trades: pd.DataFrame, days: pd.DatetimeIndex) -> pd.Series:
    """P&L rong (diem) theo ngay, 0 khi dung ngoai thi truong."""
    s = (
        trades.groupby("date")["net_pts"].sum()
        if len(trades)
        else pd.Series(dtype=float)
    )
    return s.reindex(days.normalize()).fillna(0.0)
