"""Backtest hiệu chuẩn: VaR (Kupiec, Christoffersen, Basel), conformal, Brier/ECE, Wilson CI."""

from __future__ import annotations

import numpy as np
from scipy import stats
from scipy.special import xlogy


def wilson_ci(k: int, n: int, conf: float = 0.95) -> tuple[float, float]:
    if n <= 0:
        return (float("nan"), float("nan"))
    z = stats.norm.ppf(0.5 + conf / 2)
    p = k / n
    denom = 1 + z**2 / n
    centre = (p + z**2 / (2 * n)) / denom
    half = z * np.sqrt(p * (1 - p) / n + z**2 / (4 * n**2)) / denom
    return (float(max(0.0, centre - half)), float(min(1.0, centre + half)))


def kupiec_pof(x: int, t: int, p: float) -> tuple[float, float]:
    """LR_uc = -2 ln[(1-p)^(T-x) p^x] + 2 ln[(1-x/T)^(T-x) (x/T)^x] ~ chi2(1)."""
    phat = x / t
    ll0 = xlogy(t - x, 1 - p) + xlogy(x, p)
    ll1 = xlogy(t - x, 1 - phat) + xlogy(x, phat)
    lr = float(max(0.0, -2 * (ll0 - ll1)))
    return lr, float(stats.chi2.sf(lr, 1))


def christoffersen_independence(hits: np.ndarray) -> tuple[float, float]:
    h = np.asarray(hits, dtype=int)
    a, b = h[:-1], h[1:]
    n00 = int(((a == 0) & (b == 0)).sum())
    n01 = int(((a == 0) & (b == 1)).sum())
    n10 = int(((a == 1) & (b == 0)).sum())
    n11 = int(((a == 1) & (b == 1)).sum())
    total = n00 + n01 + n10 + n11
    if total == 0:
        return 0.0, 1.0
    pi = (n01 + n11) / total
    pi01 = n01 / (n00 + n01) if n00 + n01 else 0.0
    pi11 = n11 / (n10 + n11) if n10 + n11 else 0.0
    ll0 = xlogy(n00 + n10, 1 - pi) + xlogy(n01 + n11, pi)
    ll1 = (xlogy(n00, 1 - pi01) + xlogy(n01, pi01)
           + xlogy(n10, 1 - pi11) + xlogy(n11, pi11))
    lr = float(max(0.0, -2 * (ll0 - ll1)))
    return lr, float(stats.chi2.sf(lr, 1))


def christoffersen_cc(hits: np.ndarray, p: float) -> tuple[float, float]:
    """LR_cc = LR_uc + LR_ind ~ chi2(2)."""
    h = np.asarray(hits, dtype=int)
    lr_uc, _ = kupiec_pof(int(h.sum()), len(h), p)
    lr_ind, _ = christoffersen_independence(h)
    lr = lr_uc + lr_ind
    return lr, float(stats.chi2.sf(lr, 2))


def basel_traffic_light(exceedances: int, t: int, level: float = 0.99) -> str:
    """Vùng Basel theo xác suất nhị thức tích luỹ: xanh <95%, vàng <99,99%, đỏ còn lại."""
    cdf = stats.binom.cdf(exceedances, t, 1 - level)
    if cdf < 0.95:
        return "green"
    if cdf < 0.9999:
        return "yellow"
    return "red"


def var_backtest(
    r: np.ndarray, mu: np.ndarray, sigma: np.ndarray, nu: np.ndarray, level: float,
    min_oos: int = 500, alpha: float = 0.05,
) -> dict:
    """VaR 1 ngày phía thua lỗ. `nu` NaN -> phân phối chuẩn."""
    a = 1 - level
    q_t = stats.t.ppf(a, np.where(np.isnan(nu), 10.0, nu)) * np.sqrt(
        (np.where(np.isnan(nu), 10.0, nu) - 2) / np.where(np.isnan(nu), 10.0, nu)
    )
    q = np.where(np.isnan(nu), stats.norm.ppf(a), q_t)
    var_line = mu + q * sigma
    ok = np.isfinite(var_line) & np.isfinite(r)
    hits = (r[ok] < var_line[ok]).astype(int)
    t = len(hits)
    if t < 30:
        return {"level": level, "n": t, "status": "insufficient_data"}
    x = int(hits.sum())
    lr_uc, p_uc = kupiec_pof(x, t, a)
    lr_ind, p_ind = christoffersen_independence(hits)
    lr_cc, p_cc = christoffersen_cc(hits, a)
    passed = p_uc > alpha and p_ind > alpha and p_cc > alpha
    status = "pass" if passed else "fail"
    if t < min_oos:
        status = "insufficient_oos" if passed else "fail"
    return {
        "level": level, "n": t, "exceedances": x, "expected": float(a * t),
        "rate": x / t, "kupiec_lr": lr_uc, "kupiec_p": p_uc,
        "independence_lr": lr_ind, "independence_p": p_ind,
        "cc_lr": lr_cc, "cc_p": p_cc,
        "basel_zone": basel_traffic_light(x, t, level),
        "status": status,
    }


def conformal_coverage(cal_scores: np.ndarray, test_scores: np.ndarray, alpha: float,
                       tolerance: float = 0.03) -> dict:
    q = conformal_quantile(cal_scores, alpha)
    n = len(test_scores)
    covered = int((test_scores <= q).sum())
    lo, hi = wilson_ci(covered, n)
    cov = covered / n if n else float("nan")
    nominal = 1 - alpha
    within = bool(n > 0 and (abs(cov - nominal) <= tolerance or lo <= nominal <= hi))
    return {"nominal": nominal, "coverage": cov, "n_test": n, "ci": [lo, hi],
            "q": q, "within_tolerance": within}


def conformal_quantile(scores: np.ndarray, alpha: float) -> float:
    s = np.sort(np.asarray(scores, dtype=float))
    n = len(s)
    if n == 0:
        return float("nan")
    k = int(np.ceil((n + 1) * (1 - alpha)))
    return float(s[min(k, n) - 1])


def brier(p: np.ndarray, y: np.ndarray) -> float:
    return float(np.mean((np.asarray(p) - np.asarray(y)) ** 2))


def brier_skill(p: np.ndarray, y: np.ndarray, base_p: np.ndarray | float | None = None) -> float:
    y = np.asarray(y, dtype=float)
    ref = y.mean() if base_p is None else base_p
    b_ref = float(np.mean((ref - y) ** 2))
    if b_ref == 0:
        return 0.0
    return 1.0 - brier(p, y) / b_ref


def reliability(p: np.ndarray, y: np.ndarray, bins: int = 10) -> list[dict]:
    """Bin đồng khối lượng (equal-mass) theo phân vị của p; giá trị p trùng nhau cùng một bin."""
    p, y = np.asarray(p, dtype=float), np.asarray(y, dtype=float)
    edges = np.unique(np.quantile(p, np.linspace(0, 1, bins + 1)[1:-1]))
    which = np.searchsorted(edges, p, side="right")
    out = []
    for b in np.unique(which):
        m = which == b
        out.append({"mean_pred": float(p[m].mean()), "freq": float(y[m].mean()), "n": int(m.sum())})
    return out


def ece(p: np.ndarray, y: np.ndarray, bins: int = 10) -> float:
    rel = reliability(p, y, bins)
    n = sum(b["n"] for b in rel)
    return float(sum(b["n"] / n * abs(b["mean_pred"] - b["freq"]) for b in rel))


def reliability_slope(p: np.ndarray, y: np.ndarray, bins: int = 10) -> float:
    """Độ dốc hồi quy có trọng số của tần suất thực tế theo xác suất dự báo trên các bin (lý tưởng = 1)."""
    rel = reliability(p, y, bins)
    if len(rel) < 3:
        return float("nan")
    x = np.array([b["mean_pred"] for b in rel])
    f = np.array([b["freq"] for b in rel])
    w = np.array([b["n"] for b in rel], dtype=float)
    xm, fm = np.average(x, weights=w), np.average(f, weights=w)
    var = np.sum(w * (x - xm) ** 2)
    if var <= 1e-12:
        return float("nan")
    return float(np.sum(w * (x - xm) * (f - fm)) / var)


SLOPE_RANGE = (0.8, 1.2)


def calibration_status(var_results: list[dict], coverage: list[dict]) -> dict:
    """'not_calibrated' khi trượt kiểm định; 'insufficient_data' khi chưa đủ mẫu; còn lại 'calibrated'."""
    reasons: list[str] = []
    failed = False
    insufficient = False
    for v in var_results:
        s = v.get("status")
        if s == "fail":
            failed = True
            reasons.append(f"VAR_{int(v['level'] * 100)}_FAILED")
        elif s in ("insufficient_data", "insufficient_oos"):
            insufficient = True
            reasons.append(f"VAR_{int(v['level'] * 100)}_INSUFFICIENT_OOS")
    for c in coverage:
        if c and not c.get("within_tolerance", True):
            failed = True
            reasons.append(f"CONFORMAL_H{c.get('horizon')}_COVERAGE_OFF")
    if failed:
        return {"status": "not_calibrated", "label": "model not calibrated", "reasons": reasons}
    if insufficient or not var_results:
        return {"status": "insufficient_data", "label": "model not calibrated", "reasons": reasons}
    return {"status": "calibrated", "label": "calibrated", "reasons": reasons}
