"""analyze(symbol, ohlcv, index_ohlcv, config) -> AnalysisReport bất biến, serialize JSON.

Không gọi mạng, không đọc đồng hồ, không lưu giá. Lỗi từng thành phần ghi vào
component_errors và không làm hỏng toàn báo cáo.
"""

from __future__ import annotations

import json
import math
from collections.abc import Callable, Mapping
from dataclasses import asdict, dataclass, fields, is_dataclass
from types import MappingProxyType
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats

from quantik_analysis import (
    backtests,
    costs,
    forecast,
    liquidity,
    probability,
    quality,
    regime,
    risk_plan,
    scoring,
    structure,
    volatility,
)
from quantik_analysis.config import AnalysisConfig
from quantik_analysis.determinism import rng_from_symbol
from quantik_analysis.market_rules import price_limit_pct

ENGINE_VERSION = "1.0.0"
SCHEMA_VERSION = 1
DISCLAIMER_KEY = "analysis.disclaimer.not_investment_advice"


def to_jsonable(obj: Any) -> Any:
    if is_dataclass(obj) and not isinstance(obj, type):
        return to_jsonable(asdict(obj))
    if isinstance(obj, Mapping):
        return {str(k): to_jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [to_jsonable(v) for v in obj]
    if isinstance(obj, np.ndarray):
        return to_jsonable(obj.tolist())
    if isinstance(obj, (np.floating, float)):
        f = float(obj)
        return f if math.isfinite(f) else None
    if isinstance(obj, np.integer):
        return int(obj)
    if isinstance(obj, np.bool_):
        return bool(obj)
    if isinstance(obj, pd.Timestamp):
        return obj.date().isoformat()
    return obj


def _freeze(obj: Any) -> Any:
    if isinstance(obj, Mapping):
        return MappingProxyType({k: _freeze(v) for k, v in obj.items()})
    if isinstance(obj, (list, tuple)):
        return tuple(_freeze(v) for v in obj)
    return obj


def _thaw(obj: Any) -> Any:
    if isinstance(obj, Mapping):
        return {k: _thaw(v) for k, v in obj.items()}
    if isinstance(obj, tuple):
        return [_thaw(v) for v in obj]
    return obj


@dataclass(frozen=True)
class AnalysisReport:
    schema_version: int
    engine_version: str
    symbol: str
    as_of: str | None
    config_fingerprint: str
    status: str
    data_quality: Mapping
    liquidity: Mapping
    costs: Mapping
    volatility: Mapping
    regime: Mapping
    market_regime: Mapping
    forecast: Mapping
    backtests: Mapping
    probability: Mapping
    structure: Mapping
    risk_plan: Mapping
    scoring: Mapping
    action: Mapping
    calibration: Mapping
    component_errors: Mapping
    disclaimer_key: str

    def to_dict(self) -> dict:
        return {f.name: _thaw(getattr(self, f.name)) for f in fields(self)}

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), sort_keys=True, ensure_ascii=False, allow_nan=False)


_SECTIONS = ("data_quality", "liquidity", "costs", "volatility", "regime", "market_regime",
             "forecast", "backtests", "probability", "structure", "risk_plan", "scoring",
             "action", "calibration")


def _build(symbol: str, cfg: AnalysisConfig, as_of: str | None, status: str,
           sections: dict, errors: dict) -> AnalysisReport:
    data = {s: to_jsonable(sections.get(s, {})) for s in _SECTIONS}
    data = {k: _freeze(v) for k, v in data.items()}
    return AnalysisReport(
        SCHEMA_VERSION, ENGINE_VERSION, symbol.upper(), as_of, cfg.fingerprint(), status,
        component_errors=_freeze(to_jsonable(errors)), disclaimer_key=DISCLAIMER_KEY, **data,
    )


def _vol_section(rv: volatility.RollingVol, r: np.ndarray) -> dict:
    z = rv.std_residuals(r)
    hist = rv.sigma[np.isfinite(rv.sigma)]
    cur = float(np.sqrt(rv.final_var))
    return {
        "model": rv.final_model.to_dict(),
        "next_day_sigma": cur,
        "next_day_sigma_annualized": cur * math.sqrt(252),
        "sigma_percentile_vs_oos_history": scoring.percentile_rank(hist, cur),
        "n_oos": len(hist),
        "n_refits": rv.n_fits,
        "n_fallback_ewma": rv.n_fallback,
        "n_lock_days_excluded_from_fit": rv.n_lock_excluded,
        "fallback_events": list(rv.events),
        "std_resid_skew": float(stats.skew(z)),
        "std_resid_excess_kurtosis": float(stats.kurtosis(z)),
        "warning": "Biên độ ngày kiểm duyệt lợi suất; biến động có thể bị đánh giá thấp gần trần/sàn.",
    }


def analyze(symbol: str, ohlcv: pd.DataFrame, index_ohlcv: pd.DataFrame,
            config: AnalysisConfig | None = None) -> AnalysisReport:
    cfg = config or AnalysisConfig()
    errors: dict[str, str] = {}
    sections: dict[str, Any] = {}

    qr = quality.audit(ohlcv, cfg.exchange, cfg.as_of, cfg.min_history, cfg.max_stale_bdays)
    sections["data_quality"] = qr
    if qr.status == "FAIL":
        errors["data_quality"] = "DATA_QUALITY_FAIL"
        sections["action"] = {
            "label": "KHONG_DU_DIEU_KIEN",
            "reasons": [{"code": "DATA_QUALITY_FAIL",
                         "text": "Dữ liệu không đạt cổng chất lượng nên không phân tích."}],
        }
        sections["calibration"] = {"status": "not_run", "label": "model not calibrated",
                                   "reasons": ["DATA_QUALITY_FAIL"]}
        return _build(symbol, cfg, None, "DATA_QUALITY_FAIL", sections, errors)

    df = quality.normalize_frame(ohlcv)[list(quality.REQUIRED_COLUMNS)].astype(float)
    try:
        idx_close = quality.normalize_frame(index_ohlcv)["close"].astype(float)
    except Exception as exc:  # noqa: BLE001
        idx_close = pd.Series(dtype=float)
        errors["index_data"] = f"{type(exc).__name__}: {exc}"
    as_of = df.index[-1].date().isoformat()
    close = df["close"]
    r_series = np.log(close).diff().dropna()
    r = r_series.to_numpy()
    limit = price_limit_pct(cfg.exchange)

    def run(name: str, fn: Callable[[], Any], deps: tuple[str, ...] = ()) -> Any:
        bad = [d for d in deps if d in errors]
        if bad:
            errors[name] = f"DEPENDENCY_FAILED:{','.join(bad)}"
            return None
        try:
            out = fn()
        except Exception as exc:  # noqa: BLE001 - cô lập lỗi từng thành phần
            errors[name] = f"{type(exc).__name__}: {exc}"
            return None
        return out

    liq = run("liquidity", lambda: liquidity.analyze_liquidity(df, cfg.min_adv20_vnd))
    sections["liquidity"] = liq or {}
    tier = liq.tier if liq else "D"
    sections["costs"] = run("costs", lambda: costs.cost_report(tier), ("liquidity",)) or {}

    lock = None
    if cfg.garch_exclude_locks:
        lock = (quality.lock_flags(df, cfg.exchange).reindex(r_series.index).fillna(0) != 0).to_numpy()
    rv = run("volatility", lambda: volatility.rolling_garch(
        r, cfg.garch_window, cfg.garch_min_train, cfg.garch_refit_every, lock))
    if rv is not None:
        sections["volatility"] = _vol_section(rv, r)

    arima = run("arima", lambda: forecast.arima_vs_random_walk(r, max(cfg.horizons)))
    drift, drift_kind = forecast.choose_drift(
        r, max(cfg.horizons), cfg.drift_mode, cfg.drift_shrink, arima)

    def _forecast() -> dict:
        z = rv.std_residuals(r)
        rng = rng_from_symbol(symbol, "fhs")
        cum = forecast.fhs_paths(rv.final_model, rv.final_var, z, max(cfg.horizons),
                                 cfg.cone_sims, rng, limit, drift)
        p0 = float(close.iloc[-1])
        cone = forecast.price_cone(p0, cum, cfg.horizons)
        conf = [forecast.conformal_interval(
            r, rv, h, cfg.conformal_alpha, p0, limit, cfg.conformal_cal_max,
            cfg.coverage_tolerance, float(np.sum(drift[:h]))) for h in cfg.horizons]
        return {"last_close": p0, "cone": cone, "conformal": conf, "drift_kind": drift_kind,
                "arima_test": None if arima is None else {k: v for k, v in arima.items()
                                                          if k != "drift_path"},
                "price_limit_pct": limit}

    sections["forecast"] = run("forecast", _forecast, ("volatility",)) or {}

    def _backtests() -> dict:
        ok = np.isfinite(rv.sigma)
        var = [backtests.var_backtest(r[ok], rv.mu[ok], rv.sigma[ok], rv.nu[ok], lvl,
                                      cfg.min_oos_for_var_gate) for lvl in cfg.var_levels]
        cov = [c["coverage_check"] for c in sections["forecast"].get("conformal", [])
               if isinstance(c, dict) and c.get("coverage_check")]
        return {"var": var, "conformal_coverage": cov}

    bt = run("backtests", _backtests, ("volatility", "forecast"))
    sections["backtests"] = bt or {}
    if bt is not None:
        sections["calibration"] = backtests.calibration_status(bt["var"], bt["conformal_coverage"])
    else:
        sections["calibration"] = {"status": "not_run", "label": "model not calibrated",
                                   "reasons": ["BACKTEST_UNAVAILABLE"]}

    stock_regime = run("regime", lambda: regime.analyze_regime(
        r_series, symbol, cfg.hmm_min_obs, cfg.hmm_refit_every, cfg.hmm_n_init, cfg.hmm_n_iter))
    sections["regime"] = stock_regime or {}
    mkt = run("market_regime", lambda: regime.detect_index_regime(idx_close))
    sections["market_regime"] = mkt or {"label": "UNKNOWN"}
    idx_label = sections["market_regime"].get("label", "UNKNOWN")

    sections["structure"] = run("structure", lambda: structure.analyze_structure(df)) or {}

    def _prob() -> dict:
        out = {"by_horizon": [probability.empirical_up_probability(close, h, cfg.prob_min_samples)
                              for h in cfg.horizons]}
        out["calibration"] = probability.probability_calibration(close, cfg.prob_horizon)
        return out

    sections["probability"] = run("probability", _prob) or {}
    sections["risk_plan"] = run("risk_plan", lambda: risk_plan.build_risk_plan(
        df, cfg.exchange, tier, cfg), ("liquidity",)) or {}

    hmm_bull = None
    if stock_regime and not stock_regime.get("fallback"):
        probs = stock_regime["filtered_probabilities"]
        hmm_bull = float(probs.get("BULL", 0.0)) + 0.5 * float(probs.get("SIDEWAYS", 0.0))
    extras = {"hmm_regime": hmm_bull, "liquidity": scoring.TIER_UNIT.get(tier),
              "data_quality": qr.score / 100}
    sc = run("scoring", lambda: scoring.build_scoring(df, idx_close, extras, idx_label, cfg))
    sections["scoring"] = sc or {}

    def _action() -> dict:
        sr = stock_regime or {}
        return scoring.decide_action(
            (sc or {}).get("score"), tier=tier, tradable=bool(liq and liq.tradable),
            index_regime=idx_label, last_day_lock=qr.last_day_lock, quality_status=qr.status,
            stock_regime=sr.get("current_state"),
            stock_regime_prob=(sr.get("filtered_probabilities") or {}).get(sr.get("current_state")))

    sections["action"] = run("action", _action) or {"label": "THAN_TRONG", "reasons": []}
    return _build(symbol, cfg, as_of, "OK" if not errors else "PARTIAL", sections, errors)
