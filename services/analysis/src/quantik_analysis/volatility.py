"""GJR-GARCH(1,1) Student-t bằng `arch`, rolling, ràng buộc ổn định, fallback EWMA.

Mô hình: s2_t = w + (a + g*1[e_{t-1}<0]) e_{t-1}^2 + b s2_{t-1}, e = r - mu.
Ổn định: a + b + g/2 < 1 (và a,b >= 0, a+g >= 0, nu > 2). Vi phạm hoặc fit lỗi -> EWMA.
Lợi suất bị biên độ ngày kiểm duyệt nên biến động có thể bị đánh giá thấp gần trần/sàn.
"""

from __future__ import annotations

import warnings
from collections import OrderedDict
from dataclasses import dataclass, field

import numpy as np
from arch import arch_model

EWMA_LAMBDA = 0.94
MAX_PERSISTENCE = 0.9999


@dataclass(frozen=True)
class VolModel:
    kind: str  # "gjr_garch_t" | "ewma"
    mu: float
    omega: float
    alpha: float
    gamma: float
    beta: float
    nu: float  # nan với EWMA
    fallback_reason: str | None = None

    @property
    def persistence(self) -> float:
        if self.kind == "ewma":
            return 1.0
        return self.alpha + self.beta + self.gamma / 2

    def next_variance(self, var, e):
        """Phương sai kỳ sau từ phương sai và phần dư (e = r - mu) kỳ này; vector hoá."""
        e = np.asarray(e, dtype=float)
        if self.kind == "ewma":
            return EWMA_LAMBDA * np.asarray(var) + (1 - EWMA_LAMBDA) * e**2
        return self.omega + (self.alpha + self.gamma * (e < 0)) * e**2 + self.beta * np.asarray(var)

    def to_dict(self) -> dict:
        return {
            "kind": self.kind,
            "mu": self.mu,
            "omega": self.omega,
            "alpha": self.alpha,
            "gamma": self.gamma,
            "beta": self.beta,
            "nu": None if np.isnan(self.nu) else self.nu,
            "persistence": self.persistence,
            "fallback_reason": self.fallback_reason,
        }


def ewma_variance(r: np.ndarray, lam: float = EWMA_LAMBDA) -> np.ndarray:
    """Chuỗi phương sai điều kiện EWMA (mu=0) cho từng quan sát."""
    n = len(r)
    var = np.empty(n)
    v = float(np.var(r[: min(20, n)])) if n else 0.0
    v = max(v, 1e-10)
    for i in range(n):
        var[i] = v
        v = lam * v + (1 - lam) * r[i] ** 2
    return var


def _ewma_model(r: np.ndarray, reason: str | None) -> tuple[VolModel, float]:
    var = ewma_variance(r)
    last = float(var[-1])  # var[i] là phương sai dành cho r[i]
    return VolModel("ewma", 0.0, 0.0, 0.0, 0.0, 0.0, float("nan"), reason), last


_FIT_CACHE: OrderedDict[bytes, tuple[VolModel, float]] = OrderedDict()
_FIT_CACHE_SIZE = 256
MIN_FIT_OBS_AFTER_EXCLUDE = 100


def clear_fit_cache() -> None:
    _FIT_CACHE.clear()


def fit_gjr_garch(r: np.ndarray, lock: np.ndarray | None = None) -> tuple[VolModel, float]:
    """Fit trên lợi suất log ngày (phân số), có cache theo nội dung dữ liệu.

    `lock` (bool) đánh dấu ngày khoá trần/sàn: lợi suất ngày đó bị biên độ kiểm duyệt nên bị
    loại khỏi mẫu fit (nếu còn đủ quan sát); phương sai tại quan sát cuối được lan truyền qua
    các ngày khoá ở cuối cửa sổ. Trả (model, phương sai điều kiện tại quan sát cuối).
    """
    r = np.asarray(r, dtype=float)
    lk = None if lock is None else np.asarray(lock, dtype=bool)
    if lk is not None and lk.any() and (~lk).sum() >= MIN_FIT_OBS_AFTER_EXCLUDE:
        key = r.tobytes() + b"|" + lk.tobytes()
    else:
        lk = None
        key = r.tobytes()
    hit = _FIT_CACHE.get(key)
    if hit is not None:
        _FIT_CACHE.move_to_end(key)
        return hit
    out = _fit_uncached(r, lk)
    _FIT_CACHE[key] = out
    if len(_FIT_CACHE) > _FIT_CACHE_SIZE:
        _FIT_CACHE.popitem(last=False)
    return out


def _fit_uncached(r: np.ndarray, lk: np.ndarray | None) -> tuple[VolModel, float]:
    if lk is None:
        return _fit_core(r)
    model, var = _fit_core(r[~lk])
    last_unlocked = int(np.flatnonzero(~lk)[-1])
    for i in range(last_unlocked + 1, len(r)):  # qua các ngày khoá ở cuối cửa sổ
        var = max(float(model.next_variance(var, r[i - 1] - model.mu)), 1e-12)
    return model, var


def _fit_core(r: np.ndarray) -> tuple[VolModel, float]:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            am = arch_model(r * 100, mean="Constant", vol="GARCH", p=1, o=1, q=1, dist="t")
            res = am.fit(disp="off", show_warning=False)
        p = res.params
        model = VolModel(
            "gjr_garch_t",
            float(p["mu"]) / 100,
            float(p["omega"]) / 1e4,
            float(p["alpha[1]"]),
            float(p["gamma[1]"]),
            float(p["beta[1]"]),
            float(p["nu"]),
        )
        last_var = float(res.conditional_volatility[-1] ** 2) / 1e4
    except Exception as exc:  # noqa: BLE001 - mọi lỗi fit đều rơi về EWMA
        return _ewma_model(r, f"FIT_ERROR:{type(exc).__name__}")
    bad = (
        res.convergence_flag != 0
        or not np.isfinite([model.omega, model.alpha, model.gamma, model.beta, model.nu, last_var]).all()
        or model.alpha < 0
        or model.beta < 0
        or model.alpha + model.gamma < 0
        or model.persistence >= MAX_PERSISTENCE
        or model.nu <= 2.05
        or model.omega <= 0
    )
    if bad:
        return _ewma_model(r, "UNSTABLE_OR_NOT_CONVERGED")
    return model, last_var


def horizon_variance(var1, omega, pers, h: int):
    """Tổng phương sai kỳ vọng h bước: v1 = var1, v_{k+1} = omega + pers * v_k (vector hoá)."""
    v = np.asarray(var1, dtype=float)
    total = v.copy()
    for _ in range(h - 1):
        v = omega + pers * v
        total = total + v
    return total


@dataclass(frozen=True)
class RollingVol:
    """Dự báo OOS một bước: sigma[t] dùng thông tin tới t-1 (NaN trước min_train)."""

    sigma: np.ndarray
    mu: np.ndarray
    omega: np.ndarray
    pers: np.ndarray
    nu: np.ndarray
    final_model: VolModel
    final_var: float  # phương sai dự báo cho phiên kế tiếp sau mẫu
    n_fallback: int = 0
    n_lock_excluded: int = 0
    n_fits: int = 0
    events: tuple[str, ...] = field(default_factory=tuple)

    def std_residuals(self, r: np.ndarray) -> np.ndarray:
        z = (r - self.mu) / self.sigma
        return z[np.isfinite(z)]


def rolling_garch(
    r: np.ndarray, window: int = 1000, min_train: int = 250, refit_every: int = 21,
    lock: np.ndarray | None = None,
) -> RollingVol:
    r = np.asarray(r, dtype=float)
    lock_all = None if lock is None else np.asarray(lock, dtype=bool)
    n_excl = 0
    n = len(r)
    if n <= min_train:
        raise ValueError(f"Cần > {min_train} quan sát lợi suất, có {n}")
    sigma = np.full(n, np.nan)
    mu = np.full(n, np.nan)
    omega = np.full(n, np.nan)
    pers = np.full(n, np.nan)
    nu = np.full(n, np.nan)
    model: VolModel | None = None
    prev_var = 0.0
    n_fb = n_fits = 0
    events: list[str] = []
    for t in range(min_train, n + 1):
        if (t - min_train) % refit_every == 0:
            lo = max(0, t - window)
            lk = None if lock_all is None else lock_all[lo:t]
            model, prev_var = fit_gjr_garch(r[lo:t], lk)
            n_excl = int(lk.sum()) if lk is not None else 0
            n_fits += 1
            if model.kind == "ewma":
                n_fb += 1
                events.append(f"t={t}:{model.fallback_reason}")
        assert model is not None
        var = float(model.next_variance(prev_var, r[t - 1] - model.mu))
        var = max(var, 1e-12)
        if t < n:
            sigma[t] = np.sqrt(var)
            mu[t] = model.mu
            omega[t] = model.omega
            pers[t] = model.persistence
            nu[t] = model.nu
        prev_var = var
    assert model is not None
    return RollingVol(sigma, mu, omega, pers, nu, model, prev_var, n_fb, n_excl, n_fits, tuple(events[:10]))
