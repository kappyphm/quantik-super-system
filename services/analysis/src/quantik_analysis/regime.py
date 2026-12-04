"""Chế độ thị trường: HMM đặc trưng [r, ln realized vol 10d] và chế độ VNINDEX.

K in {2,3} theo BIC; chọn K=3 chỉ khi BIC thấp hơn K=2 hơn 10 VÀ mỗi trạng thái chiếm
>=10% VÀ thời gian kỳ vọng tối thiểu >=10 ngày. Hiển thị xác suất FILTERED
P(S_t | r_1..t) bằng thuật toán forward (không dùng smoothed). Trạng thái sắp theo
mean lợi suất sau mỗi lần fit.
"""

from __future__ import annotations

import logging
import warnings
from dataclasses import dataclass

import numpy as np
import pandas as pd
from hmmlearn.hmm import GaussianHMM
from scipy.optimize import linear_sum_assignment
from scipy.special import logsumexp
from scipy.stats import kruskal, multivariate_normal
from threadpoolctl import threadpool_limits

from quantik_analysis.determinism import seed_from_symbol

logging.getLogger("hmmlearn").setLevel(logging.CRITICAL)

BIC_MARGIN = 10.0
MIN_OCCUPANCY = 0.10
MIN_DURATION = 10.0
RV_WINDOW = 10
HMM_TOL = 1e-2  # tổng log-likelihood; ~1e-5 mỗi quan sát, đủ chặt và nhanh hơn 1e-4 ~2x
LABELS = {2: ("BEAR", "BULL"), 3: ("BEAR", "SIDEWAYS", "BULL")}


@dataclass(frozen=True)
class RegimeModel:
    k: int
    startprob: np.ndarray
    transmat: np.ndarray
    means: np.ndarray  # đã chuẩn hoá z, sắp theo mean lợi suất
    covars: np.ndarray
    feat_mean: np.ndarray
    feat_std: np.ndarray
    loglik: float
    bic: float
    bic_by_k: dict
    constraints_ok: bool
    occupancy: np.ndarray
    durations: np.ndarray

    @property
    def labels(self) -> tuple[str, ...]:
        return LABELS[self.k]

    def state_stats(self) -> list[dict]:
        mean_orig = self.means * self.feat_std + self.feat_mean
        out = []
        for i in range(self.k):
            sd_ret = float(np.sqrt(self.covars[i][0, 0]) * self.feat_std[0])
            out.append(
                {
                    "label": self.labels[i],
                    "mean_return": float(mean_orig[i, 0]),
                    "return_std": sd_ret,
                    "mean_ln_rv": float(mean_orig[i, 1]),
                    "occupancy": float(self.occupancy[i]),
                    "expected_duration_days": float(self.durations[i]),
                }
            )
        return out


def regime_features(r: pd.Series) -> pd.DataFrame:
    rv = np.sqrt((r**2).rolling(RV_WINDOW).mean())
    out = pd.DataFrame({"r": r, "ln_rv": np.log(rv + 1e-6)}).dropna()
    return out


def filter_probs(model: RegimeModel, x: np.ndarray) -> np.ndarray:
    """Xác suất filtered (forward algorithm, chuẩn hoá từng bước) — chỉ dùng dữ liệu tới t."""
    log_b = _log_emission(model, x)
    n = len(log_b)
    log_a = np.log(np.clip(model.transmat, 1e-300, None))
    out = np.empty((n, model.k))
    la = np.log(np.clip(model.startprob, 1e-300, None)) + log_b[0]
    out[0] = np.exp(la - logsumexp(la))
    for t in range(1, n):
        pred = logsumexp(np.log(np.clip(out[t - 1], 1e-300, None))[:, None] + log_a, axis=0)
        la = pred + log_b[t]
        out[t] = np.exp(la - logsumexp(la))
    return out


def _fit_k(z: np.ndarray, k: int, symbol: str, n_init: int, n_iter: int) -> GaussianHMM | None:
    best, best_ll = None, -np.inf
    for i in range(n_init):
        seed = seed_from_symbol(symbol, f"hmm|{k}|{i}")
        m = GaussianHMM(
            n_components=k,
            covariance_type="full",
            n_iter=n_iter,
            tol=HMM_TOL,
            min_covar=1e-3,
            random_state=seed,
        )
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                m.fit(z)
                ll = float(m.score(z))
        except Exception:  # noqa: BLE001, S112 - khởi tạo hỏng bị bỏ qua
            continue
        if np.isfinite(ll) and ll > best_ll:
            best, best_ll = m, ll
    return best


def _to_model(m: GaussianHMM, z: np.ndarray, mu: np.ndarray, sd: np.ndarray) -> RegimeModel:
    k = m.n_components
    order = np.argsort(m.means_[:, 0])
    means = m.means_[order]
    covars = np.array([m.covars_[i] for i in order])
    trans = m.transmat_[np.ix_(order, order)]
    start = m.startprob_[order]
    n, d = z.shape
    ll = float(m.score(z))
    n_params = (k - 1) + k * (k - 1) + k * d + k * d * (d + 1) // 2
    bic = -2 * ll + n_params * np.log(n)
    tmp = RegimeModel(k, start, trans, means, covars, mu, sd, ll, bic, {}, True,
                      np.zeros(k), np.zeros(k))
    occ = filter_probs(tmp, z * sd + mu).mean(axis=0)
    dur = 1.0 / np.clip(1.0 - np.diag(trans), 1e-9, None)
    ok = bool((occ >= MIN_OCCUPANCY).all() and (dur >= MIN_DURATION).all())
    return RegimeModel(k, start, trans, means, covars, mu, sd, ll, bic, {}, ok, occ, dur)


def fit_hmm(
    x: np.ndarray, symbol: str, n_init: int = 10, n_iter: int = 100, ks: tuple[int, ...] = (2, 3)
) -> RegimeModel:
    x = np.asarray(x, dtype=float)
    mu, sd = x.mean(axis=0), x.std(axis=0)
    sd = np.where(sd > 0, sd, 1.0)
    z = (x - mu) / sd
    models: dict[int, RegimeModel] = {}
    # 1 luồng: tổng song song của KMeans/BLAS làm kết quả lệch ở mức 1e-13 giữa các lần chạy
    with threadpool_limits(limits=1):
        for k in ks:
            raw = _fit_k(z, k, symbol, max(n_init, 1), n_iter)
            if raw is not None:
                models[k] = _to_model(raw, z, mu, sd)
    if not models:
        raise RuntimeError("HMM không hội tụ ở mọi khởi tạo")
    bics = {k: m.bic for k, m in models.items()}
    chosen = models.get(2) or next(iter(models.values()))
    if 3 in models and 2 in models:
        m3 = models[3]
        if m3.bic < models[2].bic - BIC_MARGIN and m3.constraints_ok:
            chosen = m3
    return RegimeModel(
        chosen.k, chosen.startprob, chosen.transmat, chosen.means, chosen.covars, mu, sd,
        chosen.loglik, chosen.bic, bics, chosen.constraints_ok, chosen.occupancy, chosen.durations,
    )


def permute_model(m: RegimeModel, order: np.ndarray) -> RegimeModel:
    """Sắp lại trạng thái: trạng thái mới i = trạng thái cũ order[i]."""
    return RegimeModel(
        m.k, m.startprob[order], m.transmat[np.ix_(order, order)], m.means[order],
        m.covars[order], m.feat_mean, m.feat_std, m.loglik, m.bic, m.bic_by_k,
        m.constraints_ok, m.occupancy[order], m.durations[order],
    )


def align_to_previous(new: RegimeModel, prev: RegimeModel) -> tuple[RegimeModel, bool]:
    """Ghép trạng thái lần refit mới với lần trước bằng Hungarian trên (mean r, mean ln vol).

    Chỉ ghép khi cùng K; khác K thì giữ thứ tự sắp theo mean lợi suất và trả False.
    """
    if new.k != prev.k:
        return new, False

    def sig(m: RegimeModel) -> np.ndarray:
        return (m.means * m.feat_std + m.feat_mean) / prev.feat_std

    cost = np.linalg.norm(sig(new)[:, None, :] - sig(prev)[None, :, :], axis=2)
    rows, cols = linear_sum_assignment(cost)
    order = rows[np.argsort(cols)]
    return permute_model(new, order), True


def _log_emission(model: RegimeModel, x: np.ndarray) -> np.ndarray:
    z = (np.asarray(x, dtype=float) - model.feat_mean) / model.feat_std
    return np.column_stack(
        [multivariate_normal(model.means[i], model.covars[i], allow_singular=True).logpdf(z)
         for i in range(model.k)]
    ).reshape(len(z), model.k)


def _oos_loglik(model: RegimeModel, x: np.ndarray, probs: np.ndarray, lo: int, hi: int) -> float:
    """Tổng log-likelihood dự báo một bước trên [lo, hi) (cần lo >= 1)."""
    pred = probs[lo - 1 : hi - 1] @ model.transmat
    b = _log_emission(model, x[lo:hi])
    return float(np.sum(logsumexp(np.log(np.clip(pred, 1e-300, None)) + b, axis=1)))


def forward_vol_test(labels: np.ndarray, r: np.ndarray, horizon: int = 5, min_group: int = 8) -> dict:
    """Vol thực hiện của h phiên SAU t, theo trạng thái filtered tại t (mẫu thưa, cách h phiên)."""
    n = len(r)
    ts = np.arange(0, n - horizon, horizon)
    fwd = np.array([np.sqrt(np.mean(r[t + 1 : t + 1 + horizon] ** 2)) for t in ts])
    groups: dict[str, np.ndarray] = {}
    for lab in sorted({str(labels[t]) for t in ts}):
        sel = np.array([str(labels[t]) == lab for t in ts])
        if sel.sum() >= min_group:
            groups[lab] = fwd[sel]
    out = {"horizon": horizon, "by_state": {k: {"n": len(v), "mean_forward_vol": float(v.mean())}
                                           for k, v in groups.items()}}
    if len(groups) < 2:
        return {**out, "status": "insufficient_oos", "kruskal_p": None, "significant": False}
    p = float(kruskal(*groups.values()).pvalue)
    return {**out, "status": "ok", "kruskal_p": p, "significant": bool(p < 0.05)}


def rule_based_regime(r: pd.Series) -> dict:
    """Fallback khi thiếu lịch sử cho HMM: MA20/MA50 và lợi suất 20 phiên (ngưỡng +-2%)."""
    price = np.exp(r.cumsum())
    if len(price) < 21:
        return {"state": "UNKNOWN"}
    ret20 = float(price.iloc[-1] / price.iloc[-21] - 1)
    ma20 = float(price.tail(20).mean())
    last = float(price.iloc[-1])
    if ret20 > 0.02 and last > ma20:
        state = "BULL"
    elif ret20 < -0.02 and last < ma20:
        state = "BEAR"
    else:
        state = "SIDEWAYS"
    return {"state": state, "ret_20d": ret20}


def analyze_regime(
    r: pd.Series, symbol: str, min_obs: int = 750, refit_every: int = 63,
    n_init: int = 10, n_iter: int = 100, fwd_horizon: int = 5,
) -> dict:
    """HMM expanding refit theo quý trên toàn chuỗi, ghép nhãn Hungarian giữa các lần refit.

    Mốc fit e_j = min_obs + j*refit_every. Xác suất tại t >= e_0 dùng mô hình fit CHỈ trên dữ liệu
    [0, e_j) với e_j <= t (ngoài mẫu), lọc forward từ đầu chuỗi. Thiếu lịch sử: fallback quy tắc
    MA/lợi suất, đặt cờ `fallback`.
    """
    feats = regime_features(r)
    n = len(feats)
    if n < min_obs:
        rule = rule_based_regime(r)
        return {
            "status": "insufficient_history", "fallback": True,
            "fallback_reason": f"HMM_NEEDS_{min_obs}_OBS_HAVE_{n}",
            "probability_kind": "rule_based", "current_state": rule["state"],
            "n_obs": n, "rule": rule,
        }
    x = feats.to_numpy()
    rets = feats["r"].to_numpy()
    ends = list(range(min_obs, n + 1, refit_every))
    models: list[RegimeModel] = []
    aligned_flags: list[bool] = []
    labels = np.array([""] * n, dtype=object)
    ll_sum, ll_n = 0.0, 0
    prev: RegimeModel | None = None
    for j, e in enumerate(ends):
        m = fit_hmm(x[:e], symbol, n_init, n_iter)
        ok = False
        if prev is not None:
            m, ok = align_to_previous(m, prev)
        models.append(m)
        aligned_flags.append(ok)
        prev = m
        hi = ends[j + 1] if j + 1 < len(ends) else n
        probs = filter_probs(m, x[:hi])
        lab = np.array(m.labels, dtype=object)
        labels[e:hi] = lab[np.argmax(probs[e:hi], axis=1)]
        if hi > e:
            ll_sum += _oos_loglik(m, x, probs, e, hi)
            ll_n += hi - e
    model = models[-1]
    last = probs[-1]  # lần lọc cuối: mô hình cuối trên toàn chuỗi
    lab_final = np.array(model.labels)
    oos_start = ends[0]
    return {
        "status": "ok", "fallback": False,
        "k": model.k,
        "bic_by_k": {str(k): float(v) for k, v in model.bic_by_k.items()},
        "constraints_ok": model.constraints_ok,
        "n_obs": n,
        "fit_end_index": int(ends[-1]),
        "n_refits": len(ends),
        "refit_ends": [int(e) for e in ends[-5:]],
        "k_changed": bool(len({m.k for m in models}) > 1),
        "hungarian_aligned": [bool(a) for a in aligned_flags[1:]],
        "state_stats": model.state_stats(),
        "current_state": str(lab_final[int(np.argmax(last))]),
        "filtered_probabilities": {lab_final[i]: float(last[i]) for i in range(model.k)},
        "low_confidence": bool(last.max() < 0.6),
        "transition_matrix": model.transmat.tolist(),
        "recent_labels": [str(v) for v in lab_final[np.argmax(probs[-20:], axis=1)]],
        "oos_loglik_per_obs": (ll_sum / ll_n) if ll_n else None,
        "forward_vol_test": forward_vol_test(labels[oos_start:], rets[oos_start:], fwd_horizon),
        "probability_kind": "filtered",
    }


def detect_index_regime(index_close: pd.Series) -> dict:
    """CRISIS/BULL/BEAR/WEAK/NEUTRAL theo VNINDEX; thiếu dữ liệu -> UNKNOWN."""
    c = index_close.dropna()
    if len(c) < 51:
        return {"label": "UNKNOWN", "reason": "INSUFFICIENT_INDEX_HISTORY"}
    r1 = float(c.iloc[-1] / c.iloc[-2] - 1)
    r5 = float(c.iloc[-1] / c.iloc[-6] - 1)
    r20 = float(c.iloc[-1] / c.iloc[-21] - 1)
    ma20 = float(c.tail(20).mean())
    ma50 = float(c.tail(50).mean())
    last = float(c.iloc[-1])
    if (r1 < -0.02 and r5 < -0.05) or r5 < -0.075 or r1 < -0.03:
        label = "CRISIS"
    elif last > ma20 > ma50 and r20 > 0.02:
        label = "BULL"
    elif last < ma20 < ma50 and r20 < -0.02:
        label = "BEAR"
    elif last < ma20 and r5 < -0.01:
        label = "WEAK"
    else:
        label = "NEUTRAL"
    return {"label": label, "ret_1d": r1, "ret_5d": r5, "ret_20d": r20, "ma20": ma20, "ma50": ma50}
