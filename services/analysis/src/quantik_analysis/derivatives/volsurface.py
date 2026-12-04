"""Mat cong volatility SVI (raw) khong arbitrage tu IV thi truong cua cac CW cung CKCS.

w(k) = a + b (rho (k - m) + sqrt((k - m)^2 + sigma^2)),  k = ln(K / F),  w = IV^2 T.
Khong arbitrage butterfly: g(k) >= 0 (Durrleman) va w_min >= 0.
Khong arbitrage calendar: w(k, T) khong giam theo T tai moi k.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import pairwise

import numpy as np
from scipy.optimize import least_squares

K_GRID = np.linspace(-1.5, 1.5, 301)


class SviFitError(ValueError):
    """Khong du du lieu hoac khong fit duoc SVI hop le."""


@dataclass(frozen=True)
class SviParams:
    a: float
    b: float
    rho: float
    m: float
    sigma: float

    def __post_init__(self) -> None:
        if self.b < 0 or abs(self.rho) >= 1 or self.sigma <= 0:
            raise ValueError("SVI can b >= 0, |rho| < 1, sigma > 0")

    @property
    def min_variance(self) -> float:
        return self.a + self.b * self.sigma * math.sqrt(1.0 - self.rho**2)


def svi_total_variance(k: np.ndarray | float, p: SviParams) -> np.ndarray:
    k = np.asarray(k, float)
    x = k - p.m
    return p.a + p.b * (p.rho * x + np.sqrt(x * x + p.sigma**2))


def durrleman_g(k: np.ndarray | float, p: SviParams) -> np.ndarray:
    """g(k) = (1 - k w'/(2w))^2 - (w'^2/4)(1/w + 1/4) + w''/2 ; mat do xac suat am neu g < 0."""
    k = np.asarray(k, float)
    x = k - p.m
    r = np.sqrt(x * x + p.sigma**2)
    w = p.a + p.b * (p.rho * x + r)
    w1 = p.b * (p.rho + x / r)
    w2 = p.b * p.sigma**2 / r**3
    with np.errstate(divide="ignore", invalid="ignore"):
        g = (1.0 - k * w1 / (2.0 * w)) ** 2 - w1**2 / 4.0 * (1.0 / w + 0.25) + w2 / 2.0
    return np.where(w > 0, g, -np.inf)


def butterfly_min_g(p: SviParams, grid: np.ndarray = K_GRID) -> float:
    return float(np.min(durrleman_g(grid, p)))


def is_butterfly_free(
    p: SviParams, grid: np.ndarray = K_GRID, tol: float = 1e-8
) -> bool:
    return p.min_variance >= -tol and butterfly_min_g(p, grid) >= -tol


@dataclass(frozen=True)
class SviSlice:
    t: float
    params: SviParams
    rmse_vol: float = 0.0  # sai so IV (don vi vol) tren diem fit
    n_points: int = 0

    def total_variance(self, k: np.ndarray | float) -> np.ndarray:
        return svi_total_variance(k, self.params)

    def implied_vol(self, k: np.ndarray | float) -> np.ndarray:
        return np.sqrt(np.maximum(self.total_variance(k), 0.0) / self.t)

    @property
    def butterfly_free(self) -> bool:
        return is_butterfly_free(self.params)


def fit_svi(
    k: Sequence[float],
    w: Sequence[float],
    t: float,
    weights: Sequence[float] | None = None,
    previous: SviSlice | None = None,
    sigma_default: float = 0.1,
    penalty: float = 1e3,
) -> SviSlice:
    """Fit SVI raw bang binh phuong toi thieu co rang buoc (phat g < 0, w_min < 0, cat calendar).

    >= 5 diem: fit du 5 tham so. 3-4 diem: co dinh m = 0, sigma = ``sigma_default``, fit (a, b, rho).
    ``previous`` la lat cat ky han ngan hon: phat khi w nho hon w_prev.
    """
    k, w = np.asarray(k, float), np.asarray(w, float)
    n = len(k)
    if n != len(w) or n < 3:
        raise SviFitError("can it nhat 3 diem (k, w) cung do dai")
    if np.any(w <= 0) or t <= 0:
        raise SviFitError("w va t phai duong")
    wt = np.ones(n) if weights is None else np.asarray(weights, float)
    full = n >= 5
    wmax = float(w.max())
    prev_w = previous.total_variance(K_GRID) if previous is not None else None

    def unpack(x: np.ndarray) -> SviParams:
        if full:
            return SviParams(*(float(v) for v in x[:5]))
        return SviParams(float(x[0]), float(x[1]), float(x[2]), 0.0, sigma_default)

    def residuals(x: np.ndarray) -> np.ndarray:
        p = unpack(x)
        fit = (svi_total_variance(k, p) - w) * wt / max(wmax, 1e-12)
        g = durrleman_g(K_GRID, p)
        pen = [
            np.minimum(g, 0.0) * penalty * 0.01,
            [min(p.min_variance, 0.0) * penalty],
        ]
        if prev_w is not None:
            pen.append(
                np.minimum(svi_total_variance(K_GRID, p) - prev_w, 0.0) * penalty
            )
        return np.concatenate([fit, *[np.ravel(a) for a in pen]])

    kmin, kmax = float(k.min()), float(k.max())
    span = max(kmax - kmin, 0.1)
    base_m = float(k[np.argmin(w)])
    starts = []
    for rho0 in (-0.5, 0.0, 0.5):
        for sig0 in (0.05, 0.2, 0.5):
            for b0 in (0.05, 0.3):
                x0 = [wmax * 0.3, b0 * wmax / span, rho0, base_m, sig0]
                starts.append(x0 if full else [x0[0], x0[1], x0[2]])
    lo = [-wmax, 0.0, -0.999, kmin - 1.0, 1e-4] if full else [-wmax, 0.0, -0.999]
    hi = [wmax * 2, 50.0, 0.999, kmax + 1.0, 2.0] if full else [wmax * 2, 50.0, 0.999]
    best = None
    for x0 in starts:
        x0 = np.clip(x0, np.array(lo) + 1e-9, np.array(hi) - 1e-9)
        res = least_squares(
            residuals,
            x0,
            bounds=(lo, hi),
            xtol=1e-14,
            ftol=1e-14,
            gtol=1e-14,
            max_nfev=400,
        )
        if best is None or res.cost < best.cost:
            best = res
    params = unpack(best.x)
    vol_fit = np.sqrt(np.maximum(svi_total_variance(k, params), 0.0) / t)
    rmse = float(np.sqrt(np.mean((vol_fit - np.sqrt(w / t)) ** 2)))
    return SviSlice(t, params, rmse, n)


@dataclass(frozen=True)
class VolQuote:
    strike: float
    t: float
    forward: float
    iv: float
    weight: float = 1.0


@dataclass(frozen=True)
class SurfaceReport:
    butterfly_min_g: dict[float, float]
    calendar_violations: list[
        tuple[float, float, float]
    ]  # (t_ngan, t_dai, k) noi w giam

    @property
    def arbitrage_free(self) -> bool:
        return not self.calendar_violations and all(
            g >= -1e-8 for g in self.butterfly_min_g.values()
        )


@dataclass(frozen=True)
class VolSurface:
    """Cac lat SVI theo ky han; noi suy tuyen tinh tong phuong sai theo T tai k co dinh."""

    slices: tuple[SviSlice, ...]

    def __post_init__(self) -> None:
        if not self.slices:
            raise ValueError("can it nhat 1 lat")
        ts = [s.t for s in self.slices]
        if any(b <= a for a, b in pairwise(ts)):
            raise ValueError("cac lat phai co T tang chat")

    def total_variance(self, k: float, t: float) -> float:
        if t <= 0:
            raise ValueError("t phai duong")
        sl = self.slices
        if t <= sl[0].t:
            return float(sl[0].total_variance(k)) * t / sl[0].t
        if t >= sl[-1].t:
            return float(sl[-1].total_variance(k)) * t / sl[-1].t
        for a, b in pairwise(sl):
            if a.t <= t <= b.t:
                alpha = (t - a.t) / (b.t - a.t)
                return float(
                    (1 - alpha) * a.total_variance(k) + alpha * b.total_variance(k)
                )
        raise RuntimeError("unreachable")  # pragma: no cover

    def implied_vol(self, strike: float, t: float, forward: float) -> float:
        k = math.log(strike / forward)
        return math.sqrt(max(self.total_variance(k, t), 0.0) / t)

    def check(self, grid: np.ndarray = K_GRID) -> SurfaceReport:
        bf = {s.t: butterfly_min_g(s.params, grid) for s in self.slices}
        cal = []
        for a, b in pairwise(self.slices):
            diff = b.total_variance(grid) - a.total_variance(grid)
            for i in np.flatnonzero(diff < -1e-10):
                cal.append((a.t, b.t, float(grid[i])))
        return SurfaceReport(bf, cal)


def fit_surface(
    quotes: Sequence[VolQuote], min_points: int = 3
) -> tuple[VolSurface, list[float]]:
    """Fit mat cong tu bao gia IV cac CW. Nhom theo ky han (lam tron ngay).

    Tra ve (mat cong, cac ky han bi bo vi < ``min_points`` diem). Lat fit tuan tu tu ngan den
    dai voi phat calendar.
    """
    groups: dict[int, list[VolQuote]] = {}
    for q in quotes:
        if q.strike <= 0 or q.forward <= 0 or q.iv <= 0 or q.t <= 0:
            raise SviFitError("bao gia khong hop le")
        groups.setdefault(round(q.t * 365), []).append(q)
    slices: list[SviSlice] = []
    skipped: list[float] = []
    for key in sorted(groups):
        qs = groups[key]
        t = float(np.mean([q.t for q in qs]))
        if len(qs) < min_points:
            skipped.append(t)
            continue
        k = [math.log(q.strike / q.forward) for q in qs]
        w = [q.iv**2 * q.t for q in qs]
        slices.append(
            fit_svi(
                k, w, t, [q.weight for q in qs], previous=slices[-1] if slices else None
            )
        )
    if not slices:
        raise SviFitError("khong ky han nao du diem de fit")
    return VolSurface(tuple(slices)), skipped
