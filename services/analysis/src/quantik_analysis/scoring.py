"""Điểm tổng hợp: tuyệt đối [0,100] + percentile so với lịch sử 3 năm của CHÍNH mã.

Không có thành phần cross-sectional (ADR 0004). Điểm là mô tả (score_kind="descriptive")
cho tới khi qua cổng kiểm định (methodology-spec §3); không phải "điểm lợi suất kỳ vọng".
"""

from __future__ import annotations

from collections.abc import Mapping

import numpy as np
import pandas as pd

from quantik_analysis import score_validation
from quantik_analysis.structure import cmf_series, trend_quality_series

SERIES_FACTORS = ("trend_quality", "momentum", "relative_strength", "cmf", "vol_calm")
MIN_CORE_FACTORS = 3
TIER_UNIT = {"A": 1.0, "B": 0.75, "C": 0.5, "D": 0.2}


def percentile_rank(history: np.ndarray, value: float) -> float | None:
    h = np.asarray(history, dtype=float)
    h = h[np.isfinite(h)]
    if len(h) == 0 or not np.isfinite(value):
        return None
    return float(100.0 * (np.mean(h < value) + 0.5 * np.mean(h == value)))


def band(pct: float | None) -> str | None:
    if pct is None:
        return None
    return "low" if pct < 20 else "high" if pct > 80 else "mid"


def to_unit(name: str, value: float | None) -> float | None:
    """Quy mỗi yếu tố về [0,1] (tuyệt đối, tham số cố định); không hữu hạn -> None."""
    if value is None or not np.isfinite(value):
        return None
    v = float(value)
    if name == "trend_quality":
        u = (v + 1) / 2
    elif name == "cmf":
        u = np.clip(v, -0.5, 0.5) + 0.5
    elif name == "momentum":  # z = lợi suất 60d / (vol ngày * sqrt(60))
        u = (np.clip(v, -3, 3) + 3) / 6
    elif name == "relative_strength":
        u = (np.clip(v, -0.3, 0.3) + 0.3) / 0.6
    else:  # vol_calm, hmm_regime, liquidity, data_quality đã ở [0,1]
        u = v
    return float(np.clip(u, 0.0, 1.0))


def composite_score(factors: Mapping[str, float | None], weights: Mapping[str, float],
                    regime: str, multipliers: Mapping[str, float]) -> dict:
    """Điểm tuyệt đối: trung bình có trọng số các yếu tố khả dụng x hệ số regime, cắt [0,100]."""
    used, total_w, acc = {}, 0.0, 0.0
    for name, w in weights.items():
        u = to_unit(name, factors.get(name))
        if u is None or not np.isfinite(w) or w <= 0:
            continue
        used[name] = u
        total_w += w
        acc += w * u
    if total_w <= 0:
        return {"score": None, "raw": None, "regime_multiplier": None, "factors_used": {}}
    raw = 100.0 * acc / total_w
    mult = float(multipliers.get(regime, 1.0))
    return {"score": float(np.clip(raw * mult, 0.0, 100.0)), "raw": raw,
            "regime_multiplier": mult, "factors_used": used}


def factor_frame(ohlcv: pd.DataFrame, index_close: pd.Series | None, window_hist: int = 756) -> pd.DataFrame:
    close = ohlcv["close"]
    lr = np.log(close).diff()
    rv20 = lr.rolling(20).std()
    ret60 = close / close.shift(60) - 1
    momentum = ret60 / (rv20 * np.sqrt(60))
    rank = rv20.rolling(window_hist, min_periods=120).apply(
        lambda w: float(np.mean(w[:-1] < w[-1])), raw=True
    )
    if index_close is not None and len(index_close):
        ic = index_close.reindex(close.index)  # không forward-fill phiên chỉ số thiếu
        rs = ret60 - (ic / ic.shift(60) - 1)
    else:
        rs = pd.Series(np.nan, index=close.index)
    return pd.DataFrame({
        "trend_quality": trend_quality_series(close),
        "momentum": momentum.replace([np.inf, -np.inf], np.nan),
        "relative_strength": rs,
        "cmf": cmf_series(ohlcv),
        "vol_calm": 1 - rank,
        "rv20": rv20,
    })


def technical_core_series(frame: pd.DataFrame, weights: Mapping[str, float]) -> pd.Series:
    """Điểm 0-100 theo ngày chỉ từ các yếu tố có chuỗi lịch sử (không nhân regime)."""
    names = [n for n in SERIES_FACTORS if weights.get(n, 0) > 0]
    units = pd.DataFrame({n: frame[n].map(lambda v, n=n: to_unit(n, v)) for n in names}, dtype=float)
    w = pd.Series({n: weights[n] for n in names})
    avail = units.notna()
    num = (units.fillna(0) * w).sum(axis=1)
    den = (avail * w).sum(axis=1).replace(0, np.nan)
    enough = avail.sum(axis=1) >= MIN_CORE_FACTORS  # tránh lịch sử đầu chuỗi chỉ dựa 1-2 yếu tố
    return (100 * num / den).where(enough)


def own_history_percentiles(frame: pd.DataFrame, days: int) -> dict:
    out = {}
    for col in ("trend_quality", "momentum", "relative_strength", "cmf", "rv20"):
        s = frame[col].dropna()
        hist = s.tail(days)
        if len(hist) < 60:
            out[col] = {"value": None, "percentile": None, "band": None, "n": len(hist)}
            continue
        v = float(s.iloc[-1])
        p = percentile_rank(hist.to_numpy(), v)
        out[col] = {"value": v, "percentile": p, "band": band(p), "n": len(hist),
                    "window_days": days}
    return out


def build_scoring(ohlcv: pd.DataFrame, index_close: pd.Series | None, extras: Mapping[str, float | None],
                  regime_label: str, cfg) -> dict:
    frame = factor_frame(ohlcv, index_close, cfg.score_history_days)
    last = frame.iloc[-1]
    factors = {n: float(last[n]) for n in SERIES_FACTORS}
    factors.update(extras)
    comp = composite_score(factors, cfg.score_weights, regime_label, cfg.regime_multipliers)
    core = technical_core_series(frame, cfg.score_weights).dropna()
    hist = core.tail(cfg.score_history_days)
    validation = score_validation.validate_score(core, ohlcv["close"], cfg.validation_horizon)
    pct = None
    if len(hist) >= 60 and len(core):
        pct = percentile_rank(hist.to_numpy(), float(core.iloc[-1]))
    return {
        "score": comp["score"], "raw_score": comp["raw"],
        "regime": regime_label, "regime_multiplier": comp["regime_multiplier"],
        "factors": {k: (None if not np.isfinite(v) else float(v)) if v is not None else None
                    for k, v in factors.items()},
        "factors_unit": comp["factors_used"],
        "weights": dict(cfg.score_weights),
        "percentile_vs_own_history": pct,
        "percentile_basis": "technical_core_score",
        "percentile_window_days": len(hist),
        "metric_percentiles": own_history_percentiles(frame, cfg.score_history_days),
        "score_kind": "validated" if validation.passed else "descriptive",
        "validation": validation.to_dict(),
        "validation_basis": "technical_core_score",
        "score_note": (
            "Điểm đã qua kiểm định chuỗi thời gian của chính mã (lõi kỹ thuật)."
            if validation.passed else
            "Điểm mô tả, chưa qua kiểm định dự báo; không phải điểm lợi suất kỳ vọng."
        ),
    }


def decide_action(score: float | None, *, tier: str, tradable: bool, index_regime: str,
                  last_day_lock: int, quality_status: str, stock_regime: str | None,
                  stock_regime_prob: float | None) -> dict:
    """Nhãn trung tính TICH_CUC / THEO_DOI / THAN_TRONG / RUI_RO_CAO kèm lý do."""
    reasons: list[dict] = []
    risk = False
    if not tradable:
        risk = True
        reasons.append({"code": "ILLIQUID", "text": "Thanh khoản dưới ngưỡng tối thiểu."})
    if tier == "D":
        risk = True
        reasons.append({"code": "LIQUIDITY_TIER_D", "text": "Hạng thanh khoản thấp nhất (D)."})
    if index_regime == "CRISIS":
        risk = True
        reasons.append({"code": "MARKET_CRISIS", "text": "VNINDEX đang ở chế độ khủng hoảng."})
    if last_day_lock != 0:
        risk = True
        reasons.append({"code": "LIMIT_LOCK",
                        "text": "Phiên gần nhất khoá trần/sàn, dữ liệu giá bị kiểm duyệt."})
    if stock_regime == "BEAR" and (stock_regime_prob or 0) >= 0.6:
        reasons.append({"code": "STOCK_BEAR_REGIME",
                        "text": "Xác suất chế độ giảm của mã cao (filtered >= 60%)."})
    if quality_status == "WARN":
        reasons.append({"code": "DATA_QUALITY_WARN", "text": "Dữ liệu có cảnh báo chất lượng."})
    if risk:
        label = "RUI_RO_CAO"
    elif score is None:
        label = "THAN_TRONG"
        reasons.append({"code": "NO_SCORE", "text": "Không đủ yếu tố để chấm điểm."})
    elif score >= 65 and index_regime not in ("WEAK", "BEAR") and stock_regime != "BEAR":
        label = "TICH_CUC"
        reasons.append({"code": "SCORE_HIGH", "text": f"Điểm mô tả cao ({score:.0f}/100)."})
    elif score >= 50:
        label = "THEO_DOI"
        reasons.append({"code": "SCORE_MID",
                        "text": f"Điểm mô tả trung bình hoặc bối cảnh chưa thuận ({score:.0f}/100)."})
    else:
        label = "THAN_TRONG"
        reasons.append({"code": "SCORE_LOW", "text": f"Điểm mô tả thấp ({score:.0f}/100)."})
    return {"label": label, "reasons": reasons}
