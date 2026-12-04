"""Kiểm định điểm của CHÍNH mã theo thời gian (time-series), không dùng thông tin toàn sàn.

- Rank IC chuỗi thời gian: Spearman(score_t, lợi suất h phiên tới), chỉ dùng t đã có kết quả.
- t Newey-West (Bartlett, lag h-1) vì lợi suất h phiên chồng lấn.
- Walk-forward: chia phần sau warmup thành các fold liên tiếp; IC trong từng fold, tỉ lệ fold IC>0.
- Brier/ECE/reliability slope nếu điểm được truyền kèm xác suất.
Điểm chỉ được gọi là "validated" khi qua toàn bộ cổng (tương tự spec §3 nhưng cho 1 mã).
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from scipy import stats

from quantik_analysis.backtests import SLOPE_RANGE, brier_skill, ece, reliability_slope

MIN_OBS = 250
MIN_IC = 0.02
MIN_T = 2.0
MIN_POSITIVE_FOLDS = 0.6
MIN_FOLDS = 4


@dataclass(frozen=True)
class ScoreValidation:
    passed: bool
    n: int
    horizon: int
    mean_ic: float | None
    nw_t: float | None
    n_folds: int
    fold_ics: tuple[float, ...] = ()
    positive_fold_share: float | None = None
    brier_skill: float | None = None
    ece: float | None = None
    reliability_slope: float | None = None
    reasons: tuple[str, ...] = field(default_factory=tuple)

    def to_dict(self) -> dict:
        return {
            "passed": self.passed, "n": self.n, "horizon": self.horizon, "mean_ic": self.mean_ic,
            "nw_t": self.nw_t, "n_folds": self.n_folds, "fold_ics": list(self.fold_ics),
            "positive_fold_share": self.positive_fold_share, "brier_skill": self.brier_skill,
            "ece": self.ece, "reliability_slope": self.reliability_slope,
            "reasons": list(self.reasons),
        }


def newey_west_t(x: np.ndarray, lags: int) -> float:
    """t của trung bình x với phương sai dài hạn Bartlett (lags >= 0)."""
    x = np.asarray(x, dtype=float)
    n = len(x)
    xc = x - x.mean()
    lrv = float(np.mean(xc**2))
    for k in range(1, lags + 1):
        lrv += 2 * (1 - k / (lags + 1)) * float(np.mean(xc[k:] * xc[:-k]))
    if lrv <= 0 or n < 2:
        return 0.0
    return float(x.mean() / np.sqrt(lrv / n))


def _rank_ic(a: np.ndarray, b: np.ndarray) -> float:
    if len(a) < 5 or np.ptp(a) == 0 or np.ptp(b) == 0:
        return float("nan")
    return float(stats.spearmanr(a, b).statistic)


def forward_returns(close: pd.Series, horizon: int) -> pd.Series:
    return close.shift(-horizon) / close - 1


def validate_score(
    score: pd.Series, close: pd.Series, horizon: int = 10, fold_len: int = 63,
    probs: np.ndarray | None = None, outcomes: np.ndarray | None = None,
) -> ScoreValidation:
    df = pd.DataFrame({"s": score, "f": forward_returns(close, horizon)}).dropna()
    n = len(df)
    reasons: list[str] = []
    if n < MIN_OBS:
        return ScoreValidation(False, n, horizon, None, None, 0,
                               reasons=(f"INSUFFICIENT_OBS_{n}_LT_{MIN_OBS}",))
    s, f = df["s"].to_numpy(), df["f"].to_numpy()
    u = stats.rankdata(s)
    v = stats.rankdata(f)
    u, v = (u - u.mean()) / u.std(), (v - v.mean()) / v.std()
    prod = u * v  # mean(prod) = Spearman IC
    ic = float(prod.mean())
    t = newey_west_t(prod, max(horizon - 1, 0))
    fold_ics: list[float] = []
    for lo in range(0, n - fold_len + 1, fold_len):
        hi = lo + fold_len
        fold_ics.append(_rank_ic(s[lo:hi], f[lo:hi]))
    valid = [x for x in fold_ics if np.isfinite(x)]
    share = float(np.mean([x > 0 for x in valid])) if valid else None
    if ic < MIN_IC:
        reasons.append("MEAN_IC_BELOW_MIN")
    if t < MIN_T:
        reasons.append("NW_T_BELOW_MIN")
    if len(valid) < MIN_FOLDS:
        reasons.append("TOO_FEW_FOLDS")
    elif share is not None and share < MIN_POSITIVE_FOLDS:
        reasons.append("UNSTABLE_ACROSS_FOLDS")
    bs = ec = slope = None
    if probs is not None and outcomes is not None and len(probs) >= 50:
        bs = brier_skill(probs, outcomes)
        ec = ece(probs, outcomes)
        sl = reliability_slope(probs, outcomes)
        slope = sl if np.isfinite(sl) else None
        if bs <= 0:
            reasons.append("BRIER_SKILL_NOT_POSITIVE")
        if ec > 0.03:
            reasons.append("ECE_ABOVE_0.03")
        if slope is None or not SLOPE_RANGE[0] <= slope <= SLOPE_RANGE[1]:
            reasons.append("RELIABILITY_SLOPE_OUT_OF_RANGE")
    return ScoreValidation(not reasons, n, horizon, ic, t, len(valid), tuple(valid), share,
                           bs, ec, slope, tuple(reasons))
