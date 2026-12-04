"""Nón giá FHS, split conformal, drift, ARIMA kiểm bằng Diebold-Mariano."""

from __future__ import annotations

import numpy as np
from scipy import stats

from quantik_analysis.backtests import conformal_coverage, conformal_quantile
from quantik_analysis.volatility import RollingVol, VolModel, horizon_variance


def fhs_paths(
    model: VolModel, var_next: float, z: np.ndarray, horizon: int, n_sims: int,
    rng: np.random.Generator, limit: float, drift: np.ndarray | None = None,
) -> np.ndarray:
    """Đường lợi suất log luỹ kế (n_sims x horizon) từ phần dư chuẩn hoá GARCH (Filtered HS).

    Lợi suất mỗi ngày bị cắt theo biên độ [ln(1-limit), ln(1+limit)].
    """
    z = np.asarray(z, dtype=float)
    z = (z - z.mean()) / z.std()
    drift = np.zeros(horizon) if drift is None else np.asarray(drift, dtype=float)
    lo, hi = np.log1p(-limit), np.log1p(limit)
    var = np.full(n_sims, float(var_next))
    cum = np.zeros((n_sims, horizon))
    run = np.zeros(n_sims)
    for k in range(horizon):
        e = np.sqrt(var) * rng.choice(z, n_sims)
        r = np.clip(drift[k] + e, lo, hi)
        run = run + r
        cum[:, k] = run
        var = np.maximum(model.next_variance(var, r - drift[k]), 1e-12)
    return cum


def price_cone(
    p0: float, cum: np.ndarray, horizons: tuple[int, ...], pcts: tuple[int, ...] = (5, 50, 95)
) -> dict:
    prices = p0 * np.exp(cum)
    per_h = {}
    for h in horizons:
        if h <= cum.shape[1]:
            q = np.percentile(prices[:, h - 1], pcts)
            per_h[str(h)] = {f"p{p}": float(v) for p, v in zip(pcts, q, strict=True)}
    path = np.percentile(prices, pcts, axis=0)
    return {
        "horizons": per_h,
        "path": {f"p{p}": [float(v) for v in path[i]] for i, p in enumerate(pcts)},
        "method": "filtered_historical_simulation",
    }


def conformal_scores(r: np.ndarray, rv: RollingVol, h: int) -> np.ndarray:
    """Điểm |y - yhat| / sigma_h tại các gốc dự báo OOS; yhat = h*drift 0, y = tổng h lợi suất."""
    n = len(r)
    origins = np.arange(np.flatnonzero(np.isfinite(rv.sigma))[0], n - h + 1)
    y = np.array([r[t : t + h].sum() for t in origins])
    var_h = horizon_variance(rv.sigma[origins] ** 2, rv.omega[origins], rv.pers[origins], h)
    return np.abs(y) / np.sqrt(var_h)


def conformal_interval(
    r: np.ndarray, rv: RollingVol, h: int, alpha: float, p0: float, limit: float,
    cal_max: int = 500, tolerance: float = 0.03, drift_total: float = 0.0,
) -> dict:
    """Khoảng split conformal cho giá sau h phiên; hiệu chuẩn trên OOS cuối (<= cal_max điểm).

    Kiểm coverage: hiệu chuẩn trên 60% điểm đầu, đo trên 40% cuối của cùng tập OOS.
    """
    scores = conformal_scores(r, rv, h)
    if len(scores) < 30:
        return {"horizon": h, "status": "insufficient_data", "n_cal": len(scores)}
    cal = scores[-cal_max:]
    q = conformal_quantile(cal, alpha)
    omega = rv.final_model.omega
    pers = rv.final_model.persistence
    sd = float(np.sqrt(horizon_variance(rv.final_var, omega, pers, h)))
    lo_ret, hi_ret = drift_total - q * sd, drift_total + q * sd
    lo_cap, hi_cap = h * np.log1p(-limit), h * np.log1p(limit)
    lo_ret, hi_ret = max(lo_ret, lo_cap), min(hi_ret, hi_cap)
    split = int(len(cal) * 0.6)
    cov = (
        conformal_coverage(cal[:split], cal[split:], alpha, tolerance)
        if split >= 20 and len(cal) - split >= 20 else None
    )
    if cov is not None:
        cov["horizon"] = h
    return {
        "horizon": h, "status": "ok", "alpha": alpha, "n_cal": len(cal), "q": q,
        "lower": float(p0 * np.exp(lo_ret)), "upper": float(p0 * np.exp(hi_ret)),
        "coverage_check": cov,
    }


def diebold_mariano(loss_base: np.ndarray, loss_alt: np.ndarray, h: int = 1) -> tuple[float, float]:
    """DM với hiệu chỉnh Harvey-Leybourne-Newbold. Trả (stat, p một phía: alt tốt hơn base)."""
    d = np.asarray(loss_base, dtype=float) - np.asarray(loss_alt, dtype=float)
    n = len(d)
    dbar = d.mean()
    dc = d - dbar
    gamma0 = float(np.mean(dc**2))
    var = gamma0
    for lag in range(1, h):
        var += 2 * float(np.mean(dc[lag:] * dc[:-lag]))
    if var <= 0 or n < 3:
        return 0.0, 1.0
    stat = dbar / np.sqrt(var / n)
    stat *= np.sqrt((n + 1 - 2 * h + h * (h - 1) / n) / n)
    return float(stat), float(stats.t.sf(stat, n - 1))


def _ar_fit(y: np.ndarray, p: int) -> tuple[np.ndarray, float]:
    """AR(p) có hằng số bằng OLS. Trả (hệ số [c, phi_1..phi_p], AIC)."""
    n = len(y) - p
    cols = [np.ones(n)] + [y[p - k - 1 : len(y) - k - 1] for k in range(p)]
    x = np.column_stack(cols)
    t = y[p:]
    beta, *_ = np.linalg.lstsq(x, t, rcond=None)
    sse = float(np.sum((t - x @ beta) ** 2))
    aic = n * np.log(max(sse / n, 1e-300)) + 2 * (p + 2)
    return beta, aic


def _ar_forecast(y: np.ndarray, beta: np.ndarray, steps: int) -> np.ndarray:
    p = len(beta) - 1
    hist = list(y[len(y) - p :]) if p else []
    out = []
    for _ in range(steps):
        v = beta[0] + sum(beta[k + 1] * hist[-1 - k] for k in range(p))
        out.append(v)
        if p:
            hist.append(v)
    return np.array(out)


def arima_vs_random_walk(r: np.ndarray, horizon: int, n_eval: int = 250, refit_every: int = 21,
                         max_p: int = 3) -> dict:
    """ARIMA(p,0,0) (= AR(p) bằng OLS, p chọn theo AIC) 1 bước, kiểm Diebold-Mariano so với
    random walk (dự báo lợi suất = 0). Refit mở rộng mỗi `refit_every` phiên; bậc chọn một lần
    trên phần huấn luyện đầu.
    """
    r = np.asarray(r, dtype=float) * 100
    n = len(r)
    n_eval = min(n_eval, n // 3)
    if n_eval < 30:
        raise ValueError("Không đủ dữ liệu để kiểm ARIMA")
    start = n - n_eval
    aics = {p: _ar_fit(r[:start], p)[1] for p in range(max_p + 1)}
    best = min(aics, key=lambda p: aics[p])
    preds = np.empty(n_eval)
    beta = None
    for i in range(n_eval):
        if i % refit_every == 0:
            beta, _ = _ar_fit(r[: start + i], best)
        preds[i] = _ar_forecast(r[: start + i], beta, 1)[0]
    actual = r[start:]
    stat, p_value = diebold_mariano(actual**2, (actual - preds) ** 2, 1)
    beats = bool(p_value < 0.05)
    drift = None
    if beats:
        beta, _ = _ar_fit(r, best)
        drift = (_ar_forecast(r, beta, horizon) / 100).tolist()
    return {"order": [best, 0, 0], "dm_stat": stat, "p_value": p_value,
            "beats_random_walk": beats, "n_eval": n_eval, "drift_path": drift}


def choose_drift(r: np.ndarray, horizon: int, mode: str, shrink: float,
                 arima: dict | None) -> tuple[np.ndarray, str]:
    """Drift theo ngày: ARIMA nếu thắng RW; else momentum co ngót hoặc 0."""
    if arima and arima.get("beats_random_walk") and arima.get("drift_path"):
        return np.asarray(arima["drift_path"], dtype=float), "arima"
    if mode == "momentum" and len(r) >= 60:
        return np.full(horizon, shrink * float(np.mean(r[-60:]))), "momentum_shrunk"
    return np.zeros(horizon), "zero"
