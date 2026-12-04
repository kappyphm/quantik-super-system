"""Duong lai suat (input) va lich co tuc roi rac cua ro chi so."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

import numpy as np

from .calendar import year_fraction


@dataclass(frozen=True)
class RateCurve:
    """Lai suat zero lien tuc theo ky han (nam). Noi suy tuyen tinh, ngoai suy phang.

    Mot diem = duong phang. Lai suat la input cua nguoi dung, khong co hang so mac dinh.
    """

    times: tuple[float, ...]
    rates: tuple[float, ...]

    def __post_init__(self) -> None:
        if len(self.times) != len(self.rates) or not self.times:
            raise ValueError("times va rates phai cung do dai va khong rong")
        if any(b <= a for a, b in zip(self.times, self.times[1:], strict=False)):
            raise ValueError("times phai tang chat")
        if self.times[0] < 0:
            raise ValueError("times phai khong am")

    @classmethod
    def flat(cls, rate: float) -> RateCurve:
        return cls((1.0,), (rate,))

    @classmethod
    def from_points(cls, times: Sequence[float], rates: Sequence[float]) -> RateCurve:
        return cls(tuple(times), tuple(rates))

    def zero_rate(self, t: float) -> float:
        return float(np.interp(t, self.times, self.rates))

    def discount(self, t: float) -> float:
        if t < 0:
            raise ValueError("t phai khong am")
        return math.exp(-self.zero_rate(t) * t)

    def forward_rate(self, t1: float, t2: float) -> float:
        """Lai suat forward lien tuc giua t1 < t2."""
        if t2 <= t1:
            raise ValueError("can t2 > t1")
        return (self.zero_rate(t2) * t2 - self.zero_rate(t1) * t1) / (t2 - t1)


@dataclass(frozen=True)
class Dividend:
    """Co tuc quy ra DIEM chi so (tong theo ty trong cua ro) tai ngay giao dich khong huong quyen."""

    ex_date: date
    points: float

    def __post_init__(self) -> None:
        if self.points < 0:
            raise ValueError("co tuc khong am")


@dataclass(frozen=True)
class DividendSchedule:
    items: tuple[Dividend, ...] = ()

    @classmethod
    def of(cls, items: Sequence[tuple[date, float]]) -> DividendSchedule:
        return cls(tuple(Dividend(d, p) for d, p in sorted(items)))

    def between(self, asof: date, until: date) -> list[Dividend]:
        """Co tuc co ex_date trong (asof, until]."""
        return [d for d in self.items if asof < d.ex_date <= until]

    def year_fraction_pairs(
        self, asof: date, until: date, basis: int = 365
    ) -> list[tuple[float, float]]:
        """[(t_i, points_i)] cho cac co tuc truoc ``until``."""
        return [
            (year_fraction(asof, d.ex_date, basis), d.points)
            for d in self.between(asof, until)
        ]

    def present_value(
        self, asof: date, until: date, curve: RateCurve, basis: int = 365
    ) -> float:
        """PV (tai asof) cua co tuc truoc ``until``, tinh bang diem."""
        return sum(
            p * curve.discount(t)
            for t, p in self.year_fraction_pairs(asof, until, basis)
        )

    def future_value(
        self, asof: date, until: date, curve: RateCurve, basis: int = 365
    ) -> float:
        """Gia tri tuong lai tai ``until`` cua cac co tuc."""
        t_end = year_fraction(asof, until, basis)
        return self.present_value(asof, until, curve, basis) / curve.discount(t_end)

    def equivalent_yield(
        self, spot: float, asof: date, until: date, curve: RateCurve, basis: int = 365
    ) -> float:
        """Ty suat co tuc lien tuc tuong duong: S e^{-qT} = S - PV(div)."""
        t = year_fraction(asof, until, basis)
        if t <= 0:
            return 0.0
        pv = self.present_value(asof, until, curve, basis)
        if pv >= spot:
            raise ValueError("PV co tuc >= spot")
        return -math.log(1.0 - pv / spot) / t
