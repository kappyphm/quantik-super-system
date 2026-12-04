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
from scipy.special import logsumexp
from scipy.stats import multivariate_normal
from threadpoolctl import threadpool_limits

from quantik_analysis.determinism import seed_from_symbol

logging.getLogger("hmmlearn").setLevel(logging.CRITICAL)

BIC_MARGIN = 10.0
MIN_OCCUPANCY = 0.10
MIN_DURATION = 10.0
RV_WINDOW = 10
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
    z = (np.asarray(x, dtype=float) - model.feat_mean) / model.feat_std
    n = len(z)
    log_b = np.column_stack(
        [
            multivariate_normal(model.means[i], model.covars[i], allow_singular=True).logpdf(z)
            for i in range(model.k)
        ]
    ).reshape(n, model.k)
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
            tol=1e-4,
            min_covar=1e-3,
            random_state=seed,
        )
        try:
            # 1 luồng: tổng song song của KMeans/BLAS làm kết quả lệch ở mức 1e-13 giữa các lần chạy
            with warnings.catch_warnings(), threadpool_limits(limits=1):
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


def analyze_regime(
    r: pd.Series, symbol: str, min_obs: int = 500, refit_every: int = 63,
    n_init: int = 10, n_iter: int = 100,
) -> dict:
    """Fit tại mốc (min_obs + m*refit_every) gần cuối nhất, lọc toàn chuỗi bằng forward."""
    feats = regime_features(r)
    n = len(feats)
    if n < min_obs:
        raise ValueError(f"HMM cần >= {min_obs} quan sát, có {n}")
    fit_end = min_obs + ((n - min_obs) // refit_every) * refit_every
    model = fit_hmm(feats.to_numpy()[:fit_end], symbol, n_init, n_iter)
    probs = filter_probs(model, feats.to_numpy())
    last = probs[-1]
    labels = np.array(model.labels)
    oos = None
    if fit_end < n:
        # log-likelihood OOS mỗi quan sát theo dự báo một bước: log sum_i pred_i * b_i
        z = (feats.to_numpy()[fit_end:] - model.feat_mean) / model.feat_std
        prev = probs[fit_end - 1 : n - 1]
        pred = prev @ model.transmat
        b = np.column_stack(
            [multivariate_normal(model.means[i], model.covars[i], allow_singular=True).logpdf(z)
             for i in range(model.k)]
        ).reshape(len(z), model.k)
        oos = float(np.mean(logsumexp(np.log(np.clip(pred, 1e-300, None)) + b, axis=1)))
    return {
        "k": model.k,
        "bic_by_k": {str(k): float(v) for k, v in model.bic_by_k.items()},
        "constraints_ok": model.constraints_ok,
        "n_obs": n,
        "fit_end_index": int(fit_end),
        "state_stats": model.state_stats(),
        "current_state": str(labels[int(np.argmax(last))]),
        "filtered_probabilities": {labels[i]: float(last[i]) for i in range(model.k)},
        "low_confidence": bool(last.max() < 0.6),
        "transition_matrix": model.transmat.tolist(),
        "recent_labels": [str(v) for v in labels[np.argmax(probs[-20:], axis=1)]],
        "oos_loglik_per_obs": oos,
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
