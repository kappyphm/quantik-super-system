"""Xác suất tăng N phiên dạng TẦN SUẤT THỰC NGHIỆM của setup tương tự trong lịch sử chính mã.

Đây không phải dự báo chắc chắn: "trong n lần setup tương tự trước đây, k lần giá tăng".
Mẫu chồng lấn được thưa hoá (cách nhau >= N phiên) để Wilson CI không quá hẹp.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from quantik_analysis.backtests import (
    SLOPE_RANGE,
    brier,
    brier_skill,
    ece,
    reliability,
    reliability_slope,
    wilson_ci,
)


def setup_keys(close: pd.Series) -> np.ndarray:
    """Mã setup rời rạc: (trên MA50?, lợi suất 20d > 0?, tercile biến động mở rộng). -1 nếu thiếu."""
    ma50 = close.rolling(50).mean()
    ret20 = close / close.shift(20) - 1
    rv = np.log(close).diff().rolling(20).std()
    q1 = rv.expanding(min_periods=60).quantile(1 / 3)
    q2 = rv.expanding(min_periods=60).quantile(2 / 3)
    vb = (rv > q1).astype(int) + (rv > q2).astype(int)
    key = (close > ma50).astype(int) * 6 + (ret20 > 0).astype(int) * 3 + vb
    valid = ma50.notna() & ret20.notna() & rv.notna() & q1.notna()
    return np.where(valid, key, -1).astype(int)


def _thin(idx: np.ndarray, spacing: int) -> np.ndarray:
    out: list[int] = []
    last = -10**9
    for i in idx:
        if i - last >= spacing:
            out.append(int(i))
            last = i
    return np.array(out, dtype=int)


def _freq(y: np.ndarray, idx: np.ndarray, spacing: int) -> dict:
    sel = _thin(idx, spacing)
    n = len(sel)
    k = int(y[sel].sum()) if n else 0
    lo, hi = wilson_ci(k, n)
    return {"n": n, "n_raw": len(idx), "k": k,
            "p": (k / n) if n else None, "ci95": [lo, hi] if n else None}


def empirical_up_probability(close: pd.Series, horizon: int, min_samples: int = 15) -> dict:
    c = close.to_numpy(dtype=float)
    n = len(c)
    keys = setup_keys(close)
    fwd = np.full(n, np.nan)
    fwd[: n - horizon] = c[horizon:] / c[: n - horizon] - 1
    realized = np.flatnonzero(np.isfinite(fwd) & (keys >= 0))
    y = (fwd > 0).astype(int)
    cur = keys[-1]
    base = _freq(y, np.flatnonzero(np.isfinite(fwd)), horizon)
    out = {"horizon": horizon, "current_setup_known": bool(cur >= 0), "unconditional": base,
           "kind": "empirical_frequency",
           "note": "Tần suất thực nghiệm của setup tương tự trong lịch sử mã, không phải dự báo."}
    if cur < 0:
        out["similar"] = {"status": "no_setup"}
        return out
    sim = _freq(y, realized[keys[realized] == cur], horizon)
    sim["status"] = "ok" if sim["n"] >= min_samples else "insufficient_samples"
    if sim["status"] != "ok":
        sim["p"], sim["ci95"] = None, None
    out["similar"] = sim
    return out


def probability_calibration(close: pd.Series, horizon: int, min_past: int = 30,
                            start: int = 250) -> dict:
    """Walk-forward: dự báo p_t bằng tần suất setup tương tự đã THỰC HIỆN xong trước t."""
    c = close.to_numpy(dtype=float)
    n = len(c)
    keys = setup_keys(close)
    if n - horizon <= start + 50:
        return {"status": "insufficient_data"}
    fwd_up = np.zeros(n)
    fwd_up[: n - horizon] = (c[horizon:] > c[: n - horizon]).astype(float)
    ps, ys, bases = [], [], []
    for t in range(start, n - horizon):
        if keys[t] < 0:
            continue
        known = np.arange(0, t - horizon + 1)  # kết quả đã biết tại t
        if len(known) < min_past:
            continue
        base = fwd_up[known].mean()
        same = known[keys[known] == keys[t]]
        p = fwd_up[same].mean() if len(same) >= min_past else base
        ps.append(p)
        ys.append(fwd_up[t])
        bases.append(base)
    if len(ps) < 50:
        return {"status": "insufficient_data"}
    p, y, b = np.array(ps), np.array(ys), np.array(bases)
    skill = brier_skill(p, y, b)
    e = ece(p, y)
    slope = reliability_slope(p, y)
    slope_ok = bool(np.isfinite(slope) and SLOPE_RANGE[0] <= slope <= SLOPE_RANGE[1])
    return {"status": "ok", "n": len(p), "brier": brier(p, y), "brier_skill": float(skill),
            "ece": e, "reliability": reliability(p, y),
            "reliability_slope": slope if np.isfinite(slope) else None,
            "slope_in_range": slope_ok,
            "passes_gate": bool(skill > 0 and e <= 0.03 and slope_ok)}
