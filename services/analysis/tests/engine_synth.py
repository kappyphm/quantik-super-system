"""Dữ liệu tổng hợp seed cố định cho test engine (không mạng, không dữ liệu thật)."""

from __future__ import annotations

import numpy as np
import pandas as pd


def sim_gjr(n, omega=0.02, alpha=0.05, gamma=0.08, beta=0.87, nu=6.0, mu=0.05, seed=0):
    """Lợi suất log GJR-GARCH(1,1)-t (tham số theo thang %^2); trả phân số."""
    rng = np.random.default_rng(seed)
    z = rng.standard_t(nu, n) * np.sqrt((nu - 2) / nu)
    r = np.empty(n)
    v = omega / (1 - alpha - beta - gamma / 2)
    for t in range(n):
        e = np.sqrt(v) * z[t]
        r[t] = mu + e
        v = omega + (alpha + gamma * (e < 0)) * e**2 + beta * v
    return r / 100


def sim_two_regime(n=1500, seed=0, stay=0.98):
    """Hai chế độ sticky: (mean +0.10%, sd 1%) và (mean -0.15%, sd 3%). Trả (r, nhãn thật 0/1)."""
    rng = np.random.default_rng(seed)
    state = np.zeros(n, dtype=int)
    for t in range(1, n):
        state[t] = state[t - 1] if rng.random() < stay else 1 - state[t - 1]
    mean = np.where(state == 0, 0.001, -0.0015)
    sd = np.where(state == 0, 0.01, 0.03)
    return mean + sd * rng.standard_normal(n), state


def make_ohlcv(r, p0=25_000.0, seed=1, vol=2e6, start="2021-01-04"):
    rng = np.random.default_rng(seed)
    n = len(r)
    c = p0 * np.exp(np.cumsum(r))
    o = np.r_[p0, c[:-1]]
    hi = np.maximum(o, c) * (1 + np.abs(rng.normal(0, 0.004, n)))
    lo = np.minimum(o, c) * (1 - np.abs(rng.normal(0, 0.004, n)))
    idx = pd.bdate_range(start, periods=n)
    volume = rng.integers(int(vol * 0.5), int(vol * 1.5), n).astype(float)
    return pd.DataFrame({"open": o, "high": hi, "low": lo, "close": c, "volume": volume}, index=idx)


def make_pair(n=800, seed=3):
    r = np.clip(sim_gjr(n, omega=0.05, seed=seed), -0.069, 0.069)
    ri = sim_gjr(n, seed=seed + 2, mu=0.02)
    return make_ohlcv(r), make_ohlcv(ri, 1200.0, seed=2)
