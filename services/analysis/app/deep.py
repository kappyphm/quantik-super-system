"""Deep single-symbol analysis report (FR-ANA-06 / FR-ANA-07).

Implements sections 1 and 5-11 of docs/analysis/analysis-engine-principles.md
with the standard library only (no extra packages):

- Data-quality audit + ADV20 liquidity tiers (section 1).
- Thirteen baseline components (section 5): distribution, stats, vol regime,
  autocorrelation, AR(p) OLS, GARCH(1,1) grid-MLE, HMM documented fallback
  (section 6: hmmlearn is not a dependency), alpha vs index, support /
  resistance, trend, Chaikin money flow, momentum, Hurst.
- Monte Carlo risk simulation: 1000 paths, 10-session horizon, 95% band,
  deterministic seed derived from the symbol. Paths use filtered historical
  simulation (GARCH(1,1) variance recursion driven by bootstrapped
  standardized residuals of the symbol) clipped to the exchange daily price
  limit (decision 0020).
- VNINDEX regime (section 7), directional agreement over the momentum and
  conditional-mean-reversion voters (section 8). The LightGBM cross-sectional
  voter is dropped by decision 0004 and reported as unavailable.
- Round-trip cost, ATR stop/target grid chosen by simulated expectancy net of
  cost, and position sizing (section 9, decision 0020).
- Final absolute score with the twelve section-9 factors, weighted per
  decision 0020, and the regime multiplier; the prototype cross-sectional
  half is dropped by decision 0004. Rank bands and radar axes follow
  section 9. BUY_NOW requires the top band, a non-adverse regime and a valid
  trade plan (decision 0020).

Every number is derived from the bars passed in; raw bars are never returned
or persisted (decision 0002). A failing component is recorded in
``component_errors`` and never fabricates a value (FR-ANA-07). Where the
principles document does not extract a prototype formula (liquidity tier
cut-offs, alpha / momentum / mean-reversion internals, radar mappings), the
report carries a ``method`` label naming the transparent new-system formula
used here instead of claiming prototype parity.
"""
from __future__ import annotations

import hashlib
import math
import random
from datetime import date, timedelta
from typing import Any

POLICY_VERSION = "absolute-deep-2"

# Section 10 constants.
LOOKBACK_DAYS = 252
MIN_HISTORY = 120
RISK_FREE_RATE = 0.045
FORECAST_HORIZON = 10
MONTE_CARLO_SIMS = 1000
CONFIDENCE = 0.95
ATR_PERIOD = 14
MAX_POSITION_RISK = 0.02
ACCOUNT_SIZE_VND = 500_000_000
MAX_POSITION_PCT = 0.15
MAX_ADV_PARTICIPATION = 0.05
BOARD_LOT = 100
COMMISSION_BPS = 15.0
SELL_TAX_BPS = 10.0
MIN_NET_FORECAST = 0.01
FORECAST_DRIFT_SHRINK = 0.25
TP1_FRACTION = 0.5  # partial take-profit halfway to the final target
KELLY_CAP = 0.25
RESEARCH_BINS = 20
MIN_ADV20_VALUE_VND = 5_000_000_000
SLIPPAGE_BPS = {"A": 4.0, "B": 7.0, "C": 12.0, "D": 25.0}
# Prototype tier cut-offs were not extracted in the principles document;
# these ADV20 bands are the new-system policy (see module docstring).
TIER_CUTOFFS_VND = (("A", 50_000_000_000), ("B", 20_000_000_000), ("C", MIN_ADV20_VALUE_VND))
REGIME_MULTIPLIER = {"BULL": 1.08, "NEUTRAL": 1.0, "WEAK": 0.92, "BEAR": 0.85, "CRISIS": 0.70, "UNKNOWN": 1.0}
# Weights per docs/decisions/0020-analysis-scoring-v2.md: the downside-risk
# factor (lock_safety) and trend quality carry the score; short-horizon
# momentum inputs are kept small because their historical rank IC on VN
# equities did not survive 2023-2026 (docs/analysis/analysis-engine-validation.md).
FACTOR_WEIGHTS = {
    "sharpe": 0.02,
    "forecast_ret": 0.10,
    "forecast_conf": 0.01,
    "cmf": 0.06,
    "trend_quality": 0.15,
    "alpha_composite": 0.08,
    "hmm_regime": 0.06,
    "lock_safety": 0.25,
    "vol_regime": 0.04,
    "distribution_quality": 0.01,
    "liquidity": 0.12,
    "data_quality": 0.10,
}
BUY_NOW_MIN_SCORE = 80.0
BUY_NOW_BLOCKED_REGIMES = ("CRISIS", "BEAR", "UNKNOWN")
DQ_FAIL_THRESHOLD = 50.0
# Split-conformal widening of the reported p05-p95 band, estimated on
# 2019-2022 VN equity history (docs/analysis/analysis-engine-validation.md).
BAND_CONFORMAL_SCALE = 1.28


def _r(value: float | None, nd: int = 6) -> float | None:
    if value is None:
        return None
    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        return None
    return round(float(value), nd)


def _mean(values: list[float]) -> float:
    return sum(values) / len(values)


def _std(values: list[float], ddof: int = 1) -> float:
    if len(values) <= ddof:
        return 0.0
    m = _mean(values)
    return math.sqrt(sum((v - m) ** 2 for v in values) / (len(values) - ddof))


def _pct_change(closes: list[float], h: int) -> float | None:
    if len(closes) < h + 1 or closes[-1 - h] == 0:
        return None
    return closes[-1] / closes[-1 - h] - 1


def _returns(closes: list[float]) -> list[float]:
    return [closes[i] / closes[i - 1] - 1 for i in range(1, len(closes)) if closes[i - 1] != 0]


def _log_returns(closes: list[float]) -> list[float]:
    return [math.log(closes[i] / closes[i - 1]) for i in range(1, len(closes)) if closes[i - 1] > 0 and closes[i] > 0]


def _clamp(value: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, value))


def _norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def _drawdowns(returns: list[float]) -> list[float]:
    """Drawdown from the running peak after each session, <= 0."""
    level, peak, out = 1.0, 1.0, []
    for r in returns:
        level *= 1.0 + r
        peak = max(peak, level)
        out.append(level / peak - 1.0)
    return out


def _histogram(values: list[float], bins: int = 20) -> list[dict[str, float]]:
    """Equal-width histogram; probabilities sum to 1."""
    if len(values) < 2:
        return []
    lo, hi = min(values), max(values)
    if hi <= lo:
        return [{"lower": _r(lo), "upper": _r(hi), "probability": 1.0}]
    width = (hi - lo) / bins
    counts = [0] * bins
    for v in values:
        counts[min(bins - 1, int((v - lo) / width))] += 1
    n = len(values)
    return [
        {"lower": _r(lo + i * width), "upper": _r(lo + (i + 1) * width), "probability": _r(c / n)}
        for i, c in enumerate(counts)
    ]


def _quantile(sorted_values: list[float], q: float) -> float:
    idx = min(len(sorted_values) - 1, max(0, int(q * len(sorted_values))))
    return sorted_values[idx]


# MacKinnon (2010) response-surface approximation, constant-only ADF, one series.
_ADF_TAU_MAX, _ADF_TAU_MIN, _ADF_TAU_STAR = 2.74, -18.83, -1.61
_ADF_SMALLP = (2.1659, 1.4412, 0.038269)
_ADF_LARGEP = (1.7339, 0.93202, -0.12745, -0.010368)


def _adf_pvalue(tau: float) -> float:
    if tau > _ADF_TAU_MAX:
        return 1.0
    if tau < _ADF_TAU_MIN:
        return 0.0
    coef = _ADF_SMALLP if tau <= _ADF_TAU_STAR else _ADF_LARGEP
    return _norm_cdf(sum(c * tau**i for i, c in enumerate(coef)))


def _adf_test(series: list[float]) -> float | None:
    """ADF regression Δy_t = c + γ y_{t-1} + δ Δy_{t-1}; returns the p-value of γ = 0."""
    dy = [series[i] - series[i - 1] for i in range(1, len(series))]
    rows, targets = [], []
    for t in range(1, len(dy)):
        rows.append([1.0, series[t], dy[t - 1]])
        targets.append(dy[t])
    n, k = len(rows), 3
    if n <= k + 5:
        return None
    xtx = [[sum(r[a] * r[b] for r in rows) for b in range(k)] for a in range(k)]
    xty = [sum(rows[i][a] * targets[i] for i in range(n)) for a in range(k)]
    beta = _solve_linear(xtx, xty)
    if beta is None:
        return None
    rss = sum((targets[i] - sum(beta[a] * rows[i][a] for a in range(k))) ** 2 for i in range(n))
    sigma2 = rss / (n - k)
    unit = [0.0, 1.0, 0.0]
    inv_col = _solve_linear(xtx, unit)
    if inv_col is None or inv_col[1] <= 0 or sigma2 <= 0:
        return None
    tau = beta[1] / math.sqrt(sigma2 * inv_col[1])
    return _adf_pvalue(tau)


def _scale(value: float, lo: float, hi: float) -> float:
    """Map value from [lo, hi] to [0, 100], clamped."""
    if hi == lo:
        return 50.0
    return _clamp((value - lo) / (hi - lo) * 100.0, 0.0, 100.0)


# --------------------------------------------------------------------------
# Section 1: data quality + liquidity
# --------------------------------------------------------------------------

def data_quality(bars: list[dict], today: date | None = None) -> dict[str, Any]:
    """Score 0-100 per section 1 deductions; hard defects already gated by
    validate_bars in the pipeline. FAIL below DQ_FAIL_THRESHOLD."""
    today = today or date.today()
    score = 100.0
    deductions: list[dict[str, Any]] = []
    n = len(bars)
    dates = [str(b["date"])[:10] for b in bars]

    def deduct(points: float, code: str, detail: str) -> None:
        nonlocal score
        score -= points
        deductions.append({"code": code, "points": points, "detail": detail})

    if n < MIN_HISTORY:
        deduct(35.0, "SHORT_HISTORY", f"{n} sessions < {MIN_HISTORY}")
    dup = n - len(set(dates))
    if dup:
        deduct(min(2.0 * dup, 20.0), "DUPLICATE_DATES", f"{dup} duplicate dates")
    bad_ohlc = 0
    non_positive = 0
    for b in bars:
        o, h, l, c = float(b["open"]), float(b["high"]), float(b["low"]), float(b["close"])
        if h < max(o, c) or l > min(o, c) or h < l:
            bad_ohlc += 1
        if min(o, h, l, c) <= 0:
            non_positive += 1
    if bad_ohlc:
        deduct(min(5.0 * bad_ohlc, 35.0), "OHLC_INCONSISTENT", f"{bad_ohlc} rows")
    if non_positive:
        deduct(min(10.0 * non_positive, 40.0), "NON_POSITIVE_PRICE", f"{non_positive} rows")
    last20 = bars[-20:]
    if last20:
        zero_ratio = sum(1 for b in last20 if float(b["volume"]) == 0) / len(last20)
        if zero_ratio > 0.20:
            deduct(20.0, "ZERO_VOLUME_RATIO", f"{zero_ratio:.2f} of last 20 sessions")
    if dates:
        try:
            first = date.fromisoformat(dates[0])
            last = date.fromisoformat(dates[-1])
            weekdays = 0
            cursor = first
            while cursor <= last:
                if cursor.weekday() < 5:
                    weekdays += 1
                cursor += timedelta(days=1)
            if weekdays > 0:
                missing_ratio = max(0.0, (weekdays - n) / weekdays)
                if missing_ratio > 0.15:
                    deduct(15.0, "MISSING_SESSIONS", f"missing ratio {missing_ratio:.2f}")
            stale_days = 0
            cursor = last
            while cursor < today:
                cursor += timedelta(days=1)
                if cursor.weekday() < 5:
                    stale_days += 1
            if stale_days > 5:
                deduct(35.0, "STALE_DATA", f"last session {stale_days} working days old")
            if last > today + timedelta(days=1):
                deduct(100.0, "FUTURE_DATA", f"last session {dates[-1]} is in the future")
        except ValueError:
            deduct(100.0, "BAD_DATES", "unparseable session dates")
    score = _clamp(score, 0.0, 100.0)
    hard_codes = {"FUTURE_DATA", "BAD_DATES"}
    return {
        "score": _r(score, 2),
        "status": "FAIL" if score < DQ_FAIL_THRESHOLD else "PASS",
        # Hard defects make the bars untrustworthy as a whole; the pipeline
        # fails the job on these. Score deductions alone (short or stale
        # history) still produce a report whose data_quality factor and
        # deductions show the problem (FR-ANA-07).
        "hard_fail": any(d["code"] in hard_codes for d in deductions),
        "sessions": n,
        "deductions": deductions,
        "method": "principles-section-1",
    }


def liquidity(bars: list[dict]) -> dict[str, Any]:
    last20 = bars[-20:]
    adv20 = _mean([float(b["close"]) * float(b["volume"]) for b in last20]) if last20 else 0.0
    tier = "D"
    for name, cutoff in TIER_CUTOFFS_VND:
        if adv20 >= cutoff:
            tier = name
            break
    return {
        "adv20_vnd": _r(adv20, 2),
        "tier": tier,
        "slippage_bps_per_side": SLIPPAGE_BPS[tier],
        "meets_min_adv20": adv20 >= MIN_ADV20_VALUE_VND,
        "method": "adv20-tier-absolute-1",
    }


# --------------------------------------------------------------------------
# Section 5 baseline components
# --------------------------------------------------------------------------

def _distribution(returns: list[float]) -> dict[str, Any]:
    if len(returns) < 20:
        raise ValueError("INSUFFICIENT_HISTORY")
    m = _mean(returns)
    s = _std(returns)
    if s == 0:
        raise ValueError("ZERO_VARIANCE")
    n = len(returns)
    skew = sum(((r - m) / s) ** 3 for r in returns) / n
    kurt = sum(((r - m) / s) ** 4 for r in returns) / n - 3.0
    jb = n / 6.0 * (skew**2 + kurt**2 / 4.0)
    jb_p = math.exp(-jb / 2.0)  # chi-square df=2 survival function
    within = {}
    for k in (1, 2, 3):
        within[f"within_{k}sigma"] = _r(sum(1 for r in returns if abs(r - m) <= k * s) / n, 4)
    rejects = 0
    if jb_p < 0.05:
        rejects += 1
    if abs(skew) >= 0.5:
        rejects += 1
    if abs(kurt) >= 1.0:
        rejects += 1
    return {
        "available": True,
        "skew": _r(skew, 4),
        "excess_kurtosis": _r(kurt, 4),
        "jarque_bera": _r(jb, 4),
        "jarque_bera_p": _r(jb_p, 4),
        **within,
        "is_gaussian": rejects == 0,
        "reject_count": rejects,
        "method": "moments-jarque-bera",
    }


def _stats(returns: list[float]) -> dict[str, Any]:
    if len(returns) < 20:
        raise ValueError("INSUFFICIENT_HISTORY")
    m = _mean(returns)
    s = _std(returns)
    rf_daily = RISK_FREE_RATE / 252.0
    sharpe = ((m - rf_daily) / s * math.sqrt(252)) if s > 0 else None
    downside = [min(r - rf_daily, 0.0) for r in returns]
    dd_dev = math.sqrt(sum(d * d for d in downside) / len(downside))
    sortino = ((m - rf_daily) / dd_dev * math.sqrt(252)) if dd_dev > 0 else None
    return {
        "available": True,
        "mean_daily": _r(m),
        "std_daily": _r(s),
        "annualized_vol": _r(s * math.sqrt(252), 4) if s else None,
        "sharpe": _r(sharpe, 4),
        "min_daily": _r(min(returns)),
        "max_daily": _r(max(returns)),
        "positive_ratio": _r(sum(1 for r in returns if r > 0) / len(returns), 4),
        "max_drawdown": _r(min(_drawdowns(returns)), 4),
        "sortino": _r(sortino, 4),
        "method": "descriptive-sharpe-rf-4.5pct",
    }


def _vol_regime(closes: list[float]) -> dict[str, Any]:
    lr = _log_returns(closes)
    out: dict[str, Any] = {"available": True, "method": "realized-vol-windows"}
    vols: dict[str, float | None] = {}
    for w in (10, 20, 60):
        if len(lr) >= w:
            vols[f"vol_{w}"] = _std(lr[-w:]) * math.sqrt(252)
        else:
            vols[f"vol_{w}"] = None
    for key, value in vols.items():
        out[key] = _r(value, 4)
    if vols["vol_10"] is not None and vols["vol_60"]:
        out["vol_ratio"] = _r(vols["vol_10"] / vols["vol_60"], 4)
    else:
        out["vol_ratio"] = None
    if all(v is None for v in vols.values()):
        raise ValueError("INSUFFICIENT_HISTORY")
    return out


def _autocorr(returns: list[float]) -> dict[str, Any]:
    if len(returns) < 30:
        raise ValueError("INSUFFICIENT_HISTORY")
    m = _mean(returns)
    denom = sum((r - m) ** 2 for r in returns)
    if denom == 0:
        raise ValueError("ZERO_VARIANCE")
    lags = {}
    for lag in range(1, 11):
        num = sum((returns[i] - m) * (returns[i - lag] - m) for i in range(lag, len(returns)))
        lags[f"lag_{lag}"] = _r(num / denom, 4)
    return {"available": True, "autocorr": lags, "method": "sample-autocorrelation"}


def _solve_linear(a: list[list[float]], b: list[float]) -> list[float] | None:
    """Gaussian elimination with partial pivoting (small systems only)."""
    n = len(b)
    m = [row[:] + [b[i]] for i, row in enumerate(a)]
    for col in range(n):
        pivot = max(range(col, n), key=lambda r: abs(m[r][col]))
        if abs(m[pivot][col]) < 1e-12:
            return None
        m[col], m[pivot] = m[pivot], m[col]
        for r in range(n):
            if r != col:
                factor = m[r][col] / m[col][col]
                for c in range(col, n + 1):
                    m[r][c] -= factor * m[col][c]
    return [m[i][n] / m[i][i] for i in range(n)]


def _arima(returns: list[float]) -> dict[str, Any]:
    """AR(p) OLS on daily returns, p in 1..4 chosen by AIC (section 5).

    This is the autoregressive part of ARIMA(p,0,0) on returns; differencing
    is unnecessary on returns and no MA terms are fitted.
    """
    if len(returns) < 40:
        raise ValueError("INSUFFICIENT_HISTORY")
    best: dict[str, Any] | None = None
    for p in range(1, 5):
        rows = []
        targets = []
        for i in range(p, len(returns)):
            rows.append([1.0] + [returns[i - k] for k in range(1, p + 1)])
            targets.append(returns[i])
        k = p + 1
        xtx = [[sum(r[a] * r[b] for r in rows) for b in range(k)] for a in range(k)]
        xty = [sum(rows[i][a] * targets[i] for i in range(len(rows))) for a in range(k)]
        beta = _solve_linear(xtx, xty)
        if beta is None:
            continue
        resid = [targets[i] - sum(beta[a] * rows[i][a] for a in range(k)) for i in range(len(rows))]
        rss = sum(e * e for e in resid)
        n = len(rows)
        sigma2 = rss / max(n - k, 1)
        aic = n * math.log(rss / n) + 2 * k if rss > 0 else float("inf")
        bic = n * math.log(rss / n) + k * math.log(n) if rss > 0 else None
        forecast = beta[0] + sum(beta[a] * returns[-a] for a in range(1, p + 1))
        history = list(returns)
        cumulative, path = 1.0, []
        for _step in range(FORECAST_HORIZON):
            nxt = beta[0] + sum(beta[a] * history[-a] for a in range(1, p + 1))
            history.append(nxt)
            cumulative *= 1.0 + nxt
            path.append(_r(cumulative - 1.0))
        candidate = {
            "_aic_raw": aic,
            "available": True,
            "order": [p, 0, 0],
            "coefficients": [_r(v) for v in beta],
            "sigma": _r(math.sqrt(sigma2)),
            "aic": _r(aic, 2),
            "bic": _r(bic, 2),
            "next_return_forecast": _r(forecast),
            "forecast_path": path,
            "stationary": sum(abs(v) for v in beta[1:]) < 1.0,
            "method": "ar-ols-on-returns-aic",
        }
        if best is None or candidate["_aic_raw"] < best["_aic_raw"]:
            best = candidate
    if best is None:
        raise ValueError("SINGULAR_DESIGN")
    best.pop("_aic_raw")
    best["adf_p"] = _r(_adf_test(returns), 4)
    return best


def _garch(returns: list[float]) -> dict[str, Any]:
    """GARCH(1,1) Gaussian grid-MLE over (alpha, beta) (section 5)."""
    if len(returns) < 40:
        raise ValueError("INSUFFICIENT_HISTORY")
    m = _mean(returns)
    demeaned = [r - m for r in returns]
    uncond = _std(demeaned) ** 2
    if uncond <= 0:
        raise ValueError("ZERO_VARIANCE")

    def loglik(alpha: float, beta: float) -> tuple[float, float]:
        """Gaussian log-likelihood with sigma2_t known before e_t; returns the
        one-step-ahead variance for the session after the last bar."""
        omega = uncond * (1 - alpha - beta)
        if omega <= 0:
            return float("-inf"), uncond
        var = uncond
        ll = 0.0
        for e in demeaned:
            if var <= 0:
                return float("-inf"), var
            ll += -0.5 * (math.log(2 * math.pi * var) + e * e / var)
            var = omega + alpha * e * e + beta * var
        return ll, var

    best: tuple[float, float, float, float] | None = None
    for alpha in (0.03, 0.05, 0.08, 0.10, 0.15, 0.20):
        for beta in (0.70, 0.80, 0.85, 0.90, 0.93):
            if alpha + beta >= 0.999:
                continue
            ll, last_var = loglik(alpha, beta)
            if best is None or ll > best[0]:
                best = (ll, alpha, beta, last_var)
    if best is None:
        raise ValueError("GRID_FAILED")
    ll, alpha, beta, last_var = best
    next_var = last_var  # loglik returns the one-step-ahead variance
    persistence = alpha + beta
    vol_path = [
        _r(math.sqrt(max(uncond + persistence ** (h - 1) * (next_var - uncond), 0.0)))
        for h in range(1, FORECAST_HORIZON + 1)
    ]
    return {
        "available": True,
        "alpha": alpha,
        "beta": beta,
        "omega": _r(uncond * (1 - alpha - beta)),
        "persistence": _r(alpha + beta, 4),
        "conditional_vol_daily": _r(math.sqrt(last_var)),
        "conditional_vol_annualized": _r(math.sqrt(last_var) * math.sqrt(252), 4),
        "forecast_vol_daily": _r(math.sqrt(next_var)),
        "log_likelihood": _r(ll, 2),
        "half_life": _r(math.log(0.5) / math.log(persistence), 2),
        "vol_forecast_path": vol_path,
        "method": "garch11-gaussian-grid-mle",
    }


def _standardized_residuals(returns: list[float], garch: dict[str, Any] | None) -> list[float]:
    """Returns divided by their GARCH(1,1) conditional volatility (filtered
    historical simulation input). Without a GARCH fit, plain z-scores."""
    m = _mean(returns)
    demeaned = [r - m for r in returns]
    if garch and garch.get("available") and garch.get("alpha") is not None:
        alpha, beta = float(garch["alpha"]), float(garch["beta"])
        uncond = _std(demeaned) ** 2
        omega = uncond * (1 - alpha - beta)  # same variance targeting as _garch
        var = uncond
        out = []
        for e in demeaned:
            if var <= 0:
                break
            out.append(e / math.sqrt(var))  # sigma2_t uses shocks up to t-1 only
            var = omega + alpha * e * e + beta * var
        if len(out) == len(demeaned):
            return out
    s = _std(demeaned)
    return [e / s for e in demeaned] if s > 0 else []


def _fallback_state(closes: list[float]) -> str:
    """Section-6 fallback rule on the closes up to and including the session."""
    ma20 = _mean(closes[-20:])
    ma50 = _mean(closes[-50:])
    ret20 = _pct_change(closes, 20)
    close = closes[-1]
    if close > ma20 > ma50 and ret20 is not None and ret20 > 0.02:
        return "BULL"
    if close < ma20 < ma50 and ret20 is not None and ret20 < -0.02:
        return "BEAR"
    return "SIDEWAY"


def _hmm_fallback(bars: list[dict], closes: list[float]) -> dict[str, Any]:
    """Documented section-6 fallback: MA20/MA50 + 20-session return ±2%."""
    if len(closes) < 50:
        raise ValueError("INSUFFICIENT_HISTORY")
    state = _fallback_state(closes)
    return {
        "available": True,
        "state": state,
        "probabilities": None,
        "warning": "fallback state only; hmmlearn GaussianHMM not installed",
        "method": "fallback-ma20-ma50-ret20",
    }


def _alpha(bars: list[dict], index_bars: list[dict] | None) -> dict[str, Any]:
    if not index_bars:
        raise ValueError("INDEX_UNAVAILABLE")
    index_close = {b["date"]: float(b["close"]) for b in index_bars}
    common = [b for b in bars if b["date"] in index_close]
    if len(common) < 30:
        raise ValueError("NO_COMPARISON_SESSIONS")
    sym = [float(b["close"]) for b in common]
    idx = [index_close[b["date"]] for b in common]
    rs10 = (_pct_change(sym, 10) or 0) - (_pct_change(idx, 10) or 0)
    rs20 = (_pct_change(sym, 20) or 0) - (_pct_change(idx, 20) or 0)
    sr = _returns(sym)
    ir = _returns(idx)
    pairs = list(zip(sr, ir))
    if len(pairs) < 20:
        raise ValueError("NO_COMPARISON_SESSIONS")
    ms = _mean([p[0] for p in pairs])
    mi = _mean([p[1] for p in pairs])
    var_i = sum((p[1] - mi) ** 2 for p in pairs)
    beta = sum((p[0] - ms) * (p[1] - mi) for p in pairs) / var_i if var_i > 0 else None
    rf_daily = RISK_FREE_RATE / 252.0
    jensen = (ms - rf_daily) - beta * (mi - rf_daily) if beta is not None else None
    composite = _clamp((rs10 + rs20) / 2.0, -0.5, 0.5)
    return {
        "available": True,
        "rs_10d": _r(rs10, 4),
        "rs_20d": _r(rs20, 4),
        "beta": _r(beta, 4),
        "jensen_alpha_daily": _r(jensen),
        "alpha_composite": _r(composite, 4),
        "method": "rs-beta-jensen-absolute-1",
    }


def _sr_levels(bars: list[dict]) -> dict[str, Any]:
    window = bars[-120:]
    if len(window) < 30:
        raise ValueError("INSUFFICIENT_HISTORY")
    highs = [float(b["high"]) for b in window]
    lows = [float(b["low"]) for b in window]
    close = float(window[-1]["close"])
    order = 3
    resistances = []
    supports = []
    for i in range(order, len(window) - order):
        if highs[i] == max(highs[i - order : i + order + 1]) and highs[i - order : i + order + 1].count(highs[i]) == 1:
            resistances.append(highs[i])
        if lows[i] == min(lows[i - order : i + order + 1]) and lows[i - order : i + order + 1].count(lows[i]) == 1:
            supports.append(lows[i])
    above = sorted([r for r in resistances if r > close])
    below = sorted([s for s in supports if s < close], reverse=True)
    return {
        "available": True,
        "resistance": _r(above[0], 2) if above else None,
        "support": _r(below[0], 2) if below else None,
        "resistance_levels": len(resistances),
        "support_levels": len(supports),
        "method": "extrema-order-3-lookback-120",
    }


def _trend(closes: list[float]) -> dict[str, Any]:
    if len(closes) < 21:
        raise ValueError("INSUFFICIENT_HISTORY")
    window = closes[-20:]
    net = abs(window[-1] - window[0])
    path = sum(abs(window[i] - window[i - 1]) for i in range(1, len(window)))
    er = net / path if path > 0 else 0.0
    xs = list(range(len(window)))
    ys = [math.log(c) for c in window]
    mx, my = _mean(xs), _mean(ys)
    denom = sum((x - mx) ** 2 for x in xs)
    slope = sum((xs[i] - mx) * (ys[i] - my) for i in range(len(xs))) / denom if denom else 0.0
    ss_tot = sum((y - my) ** 2 for y in ys)
    ss_res = sum((ys[i] - (my + slope * (xs[i] - mx))) ** 2 for i in range(len(xs)))
    r_squared = 1.0 - ss_res / ss_tot if ss_tot > 0 else None
    return {
        "available": True,
        "efficiency_ratio_20": _r(er, 4),
        "slope_daily_log": _r(slope),
        "slope_annualized_pct": _r((math.exp(slope * 252) - 1) * 100, 2),
        "direction": "UP" if slope > 0 else ("DOWN" if slope < 0 else "FLAT"),
        "r_squared": _r(r_squared, 4),
        "method": "kaufman-er20-linreg-log",
    }


def _flow(bars: list[dict]) -> dict[str, Any]:
    if len(bars) < 20:
        raise ValueError("INSUFFICIENT_HISTORY")
    num = 0.0
    den = 0.0
    for b in bars[-20:]:
        h, l, c, v = float(b["high"]), float(b["low"]), float(b["close"]), float(b["volume"])
        if h == l:
            continue
        mfm = ((c - l) - (h - c)) / (h - l)
        num += mfm * v
        den += v
    if den == 0:
        raise ValueError("ZERO_VOLUME")
    return {"available": True, "cmf_20": _r(num / den, 4), "method": "chaikin-money-flow-20"}


def _momentum(closes: list[float], returns: list[float]) -> dict[str, Any]:
    if len(closes) < 21 or len(returns) < 20:
        raise ValueError("INSUFFICIENT_HISTORY")
    vol20 = _std(returns[-20:])
    parts = []
    for h in (5, 10, 20):
        pc = _pct_change(closes, h)
        if pc is not None and vol20 > 0:
            parts.append(pc / (vol20 * math.sqrt(h)))
    if not parts:
        raise ValueError("ZERO_VARIANCE")
    raw = _mean(parts)
    score = math.tanh(raw)
    drift = _mean(returns[-20:])
    proj = _clamp(FORECAST_DRIFT_SHRINK * drift * FORECAST_HORIZON + score * vol20 * math.sqrt(FORECAST_HORIZON) * 0.5, -0.5, 0.5)
    return {
        "available": True,
        "score": _r(score, 4),
        "direction": 1 if score > 0.1 else (-1 if score < -0.1 else 0),
        "proj_pct_10": _r(proj, 4),
        "method": "vol-normalized-momentum-tanh-1",
    }


def _hurst(closes: list[float]) -> dict[str, Any]:
    series = _log_returns(closes)
    if len(series) < 40:
        raise ValueError("INSUFFICIENT_HISTORY")
    points = []
    for window in (10, 20, 40, 80):
        if len(series) < window:
            continue
        rs_values = []
        for start in range(0, len(series) - window + 1, window):
            chunk = series[start : start + window]
            m = _mean(chunk)
            dev = []
            running = 0.0
            for v in chunk:
                running += v - m
                dev.append(running)
            r = max(dev) - min(dev)
            s = _std(chunk, ddof=0)
            if s > 0:
                rs_values.append(r / s)
        if rs_values:
            points.append((math.log(window), math.log(_mean(rs_values))))
    if len(points) < 2:
        raise ValueError("INSUFFICIENT_HISTORY")
    mx = _mean([p[0] for p in points])
    my = _mean([p[1] for p in points])
    denom = sum((p[0] - mx) ** 2 for p in points)
    h = sum((p[0] - mx) * (p[1] - my) for p in points) / denom if denom else 0.5
    regime = "PERSISTENT" if h > 0.55 else ("MEAN_REVERTING" if h < 0.45 else "RANDOM")
    return {"available": True, "hurst": _r(h, 4), "regime": regime, "method": "rescaled-range"}


def _mean_reversion(closes: list[float], atr: float | None) -> dict[str, Any]:
    if len(closes) < 20 or not atr:
        raise ValueError("INSUFFICIENT_HISTORY")
    ma20 = _mean(closes[-20:])
    z = (closes[-1] - ma20) / atr
    direction = -1 if z > 1.5 else (1 if z < -1.5 else 0)
    proj = _clamp(-z * 0.01, -0.1, 0.1)
    return {
        "available": True,
        "z_vs_ma20_atr": _r(z, 4),
        "direction": direction,
        "proj_pct_10": _r(proj, 4),
        "method": "ma20-atr-zscore-reversion-1",
    }


def atr14(bars: list[dict]) -> float | None:
    if len(bars) < ATR_PERIOD + 1:
        return None
    trs = []
    for i in range(1, len(bars)):
        h, l = float(bars[i]["high"]), float(bars[i]["low"])
        pc = float(bars[i - 1]["close"])
        trs.append(max(h - l, abs(h - pc), abs(l - pc)))
    return _mean(trs[-ATR_PERIOD:])


# --------------------------------------------------------------------------
# Simulation, regime, agreement, cost, trade plan, final score
# --------------------------------------------------------------------------

def _seed_for(symbol: str) -> int:
    return int.from_bytes(hashlib.blake2b(symbol.encode(), digest_size=8).digest(), "big")


def _simulate(
    symbol: str,
    closes: list[float],
    garch: dict[str, Any] | None,
    price_limit: float,
) -> tuple[dict[str, Any], list[list[float]]]:
    """Filtered historical simulation: GARCH(1,1) variance recursion driven by
    bootstrapped standardized residuals of the symbol's own returns, with each
    simulated session clipped to the exchange daily price limit."""
    returns = _returns(closes)
    if len(returns) < 20:
        raise ValueError("INSUFFICIENT_HISTORY")
    drift = FORECAST_DRIFT_SHRINK * _mean(returns[-60:])
    z = _standardized_residuals(returns, garch)
    if len(z) < 20:
        raise ValueError("ZERO_VARIANCE")
    hist_vol = _std(returns[-60:])
    garch_ok = bool(garch and garch.get("available") and garch.get("forecast_vol_daily"))
    if garch_ok:
        alpha, beta = float(garch["alpha"]), float(garch["beta"])
        uncond = _std([r - _mean(returns) for r in returns]) ** 2
        omega = uncond * (1 - alpha - beta)
        var0 = float(garch["forecast_vol_daily"]) ** 2
    else:
        alpha = beta = 0.0
        omega = (hist_vol or _std(returns[-20:])) ** 2
        var0 = omega
    if var0 <= 0:
        raise ValueError("ZERO_VARIANCE")
    var_cap = (3.0 * hist_vol) ** 2 if hist_vol > 0 else var0 * 9.0
    lim_lo, lim_hi = -price_limit, price_limit
    rng = random.Random(_seed_for(symbol))
    n_z = len(z)
    terminals: list[float] = []
    paths: list[list[float]] = []
    for _ in range(MONTE_CARLO_SIMS):
        path = [0.0]
        acc = 0.0
        var = var0
        for _step in range(FORECAST_HORIZON):
            shock = math.sqrt(var) * z[rng.randrange(n_z)]
            ret = _clamp(drift + shock, lim_lo, lim_hi)
            acc += math.log1p(ret)
            path.append(acc)
            var = min(omega + alpha * shock * shock + beta * var, var_cap) if garch_ok else var0
        paths.append(path)
        terminals.append(math.exp(acc) - 1)
    terminals.sort()

    def quantile(q: float) -> float:
        idx = min(len(terminals) - 1, max(0, int(q * len(terminals))))
        return terminals[idx]

    prob_up = sum(1 for t in terminals if t > 0) / len(terminals)
    lock_risk = sum(1 for t in terminals if t < -0.03) / len(terminals)
    lo, hi = math.log1p(quantile(0.05)), math.log1p(quantile(0.95))
    mid = (lo + hi) / 2.0
    band_lo = math.expm1(mid + BAND_CONFORMAL_SCALE * (lo - mid))
    band_hi = math.expm1(mid + BAND_CONFORMAL_SCALE * (hi - mid))
    summary = {
        "available": True,
        "sims": MONTE_CARLO_SIMS,
        "horizon_sessions": FORECAST_HORIZON,
        "confidence": CONFIDENCE,
        "prob_up": _r(prob_up, 4),
        "lock_risk_prob_loss_gt_3pct": _r(lock_risk, 4),
        "return_p05": _r(band_lo, 4),
        "return_p50": _r(quantile(0.50), 4),
        "return_p95": _r(band_hi, 4),
        "band_scale": BAND_CONFORMAL_SCALE,
        "band_method": "split-conformal-2019-2022",
        "drift_daily_shrunk": _r(drift),
        "vol_daily": _r(math.sqrt(var0)),
        "price_limit_pct": price_limit,
        "innovations": "garch-filtered-bootstrap" if garch_ok else "iid-bootstrap",
        # Historical validation shows no skill of prob_up over the base rate
        # (docs/analysis/analysis-engine-validation.md); it is a model
        # quantity, not a calibrated probability.
        "prob_up_calibrated": False,
        "method": "fhs-garch-bootstrap-limit-1",
    }
    return summary, paths


def _index_regime(index_bars: list[dict] | None) -> dict[str, Any]:
    if not index_bars or len(index_bars) < 51:
        return {"regime": "UNKNOWN", "method": "principles-section-7"}
    closes = [float(b["close"]) for b in index_bars]
    close = closes[-1]
    ma20 = _mean(closes[-20:])
    ma50 = _mean(closes[-50:])
    ret1 = _pct_change(closes, 1) or 0.0
    ret5 = _pct_change(closes, 5) or 0.0
    ret20 = _pct_change(closes, 20) or 0.0
    if (ret1 < -0.02 and ret5 < -0.05) or ret5 < -0.075 or ret1 < -0.03:
        regime = "CRISIS"
    elif close > ma20 > ma50 and ret20 > 0.02:
        regime = "BULL"
    elif close < ma20 < ma50 and ret20 < -0.02:
        regime = "BEAR"
    elif close < ma20 and ret5 < -0.01:
        regime = "WEAK"
    else:
        regime = "NEUTRAL"
    return {
        "regime": regime,
        "ret_1d": _r(ret1, 4),
        "ret_5d": _r(ret5, 4),
        "ret_20d": _r(ret20, 4),
        "ma20": _r(ma20, 2),
        "ma50": _r(ma50, 2),
        "method": "principles-section-7",
    }


PRICE_LIMITS = {"HOSE": 0.07, "HNX": 0.10, "UPCOM": 0.15}


def _exchange(exchange: str | None) -> str:
    """Exchange is not part of the bar feed; HOSE rules apply when unknown."""
    ex = (exchange or "").upper()
    return ex if ex in PRICE_LIMITS else "HOSE"


def _tick_size(price: float, exchange: str = "HOSE") -> float:
    """Section 9 tick steps: HOSE by price band, HNX/UPCOM 100 VND."""
    if exchange in ("HNX", "UPCOM"):
        return 100.0
    if price < 10_000:
        return 10.0
    if price < 50_000:
        return 50.0
    return 100.0


def _round_tick(price: float, exchange: str = "HOSE") -> float:
    tick = _tick_size(price, exchange)
    return round(price / tick) * tick


def _kelly_fraction(
    paths: list[list[float]], entry: float, atr: float, k_stop: float, k_target: float, roundtrip_bps: float
) -> float | None:
    """Continuous Kelly mean/variance of simulated per-trade returns at the chosen
    stop/target, net of round-trip cost, capped at KELLY_CAP."""
    if not paths or entry <= 0:
        return None
    stop_log = math.log(max(entry - k_stop * atr, 0.01) / entry)
    target_log = math.log((entry + k_target * atr) / entry)
    cost = roundtrip_bps / 10_000.0
    outcomes = []
    for path in paths:
        ret = math.exp(path[-1]) - 1.0
        for step in path[1:]:
            if step >= target_log:
                ret = k_target * atr / entry
                break
            if step <= stop_log:
                ret = -k_stop * atr / entry
                break
        outcomes.append(ret - cost)
    m = _mean(outcomes)
    var = sum((o - m) ** 2 for o in outcomes) / len(outcomes)
    if var <= 0:
        return None
    return _clamp(m / var, 0.0, KELLY_CAP)


def _trade_plan(
    closes: list[float],
    atr: float | None,
    paths: list[list[float]],
    net_forecast: float | None,
    adv20_vnd: float,
    avg_volume20: float | None,
    roundtrip_bps: float,
    exchange: str,
) -> dict[str, Any]:
    """ATR stop/target grid chosen by simulated expectancy net of round-trip
    cost. A path that hits neither level within the horizon contributes its
    terminal return (not zero). Expectancy is in ATR units."""
    entry = closes[-1]
    if not atr or atr <= 0:
        return {"valid": False, "reason": "ATR_UNAVAILABLE", "entry": _r(entry, 2), "method": "atr-grid-net-expectancy-2"}
    total = len(paths) or 1
    terminal_atr = [(math.exp(p[-1]) - 1.0) * entry / atr for p in paths]
    cost_atr = roundtrip_bps / 10_000.0 * entry / atr
    best: tuple[float, float, float, float] | None = None
    for k_stop in (1.0, 1.5, 2.0, 2.5, 3.0):
        for k_target in (1.5, 2.0, 2.5, 3.0, 4.0):
            stop_log = math.log(max(entry - k_stop * atr, 0.01) / entry)
            target_log = math.log((entry + k_target * atr) / entry)
            acc = 0.0
            for path, term in zip(paths, terminal_atr):
                outcome = term
                for step in path[1:]:
                    if step >= target_log:
                        outcome = k_target
                        break
                    if step <= stop_log:
                        outcome = -k_stop
                        break
                acc += outcome
            gross = acc / total
            net = gross - cost_atr
            if best is None or net > best[0]:
                best = (net, gross, k_stop, k_target)
    assert best is not None
    expectancy_net, expectancy, k_stop, k_target = best
    tick = _tick_size(entry, exchange)
    stop_loss = _round_tick(entry - k_stop * atr, exchange)
    take_profit = _round_tick(entry + k_target * atr, exchange)
    if stop_loss >= entry:
        stop_loss = entry - tick
    if take_profit <= entry:
        take_profit = entry + tick
    risk_per_share = entry - stop_loss
    kelly = _kelly_fraction(paths, entry, atr, k_stop, k_target, roundtrip_bps)
    quantity = 0
    if risk_per_share > 0:
        by_risk = int(ACCOUNT_SIZE_VND * MAX_POSITION_RISK / risk_per_share)
        by_position = int(ACCOUNT_SIZE_VND * MAX_POSITION_PCT / entry) if entry > 0 else 0
        by_adv = int(MAX_ADV_PARTICIPATION * avg_volume20) if avg_volume20 else by_risk
        quantity = (min(by_risk, by_position, by_adv) // BOARD_LOT) * BOARD_LOT
    valid = quantity >= BOARD_LOT and expectancy_net > 0
    reason = None
    if not valid:
        reason = "SIZE_BELOW_BOARD_LOT" if quantity < BOARD_LOT else "NON_POSITIVE_NET_EXPECTANCY"
    tp1 = _round_tick(entry + TP1_FRACTION * (take_profit - entry), exchange)
    ladder_ok = valid and 0 < stop_loss < entry < tp1 < take_profit
    return {
        "valid": valid,
        "reason": reason,
        "entry": _r(entry, 2),
        "stop_loss": _r(stop_loss, 2),
        "take_profit": _r(take_profit, 2),
        "stop_pct": _r(stop_loss / entry - 1, 4) if entry else None,
        "target_pct": _r(take_profit / entry - 1, 4) if entry else None,
        "reward_risk": _r((take_profit - entry) / risk_per_share, 2) if risk_per_share > 0 else None,
        "atr14": _r(atr, 2),
        "stop_atr_multiple": k_stop,
        "target_atr_multiple": k_target,
        "expectancy_atr": _r(expectancy, 4),
        "cost_atr": _r(cost_atr, 4),
        "expectancy_net_atr": _r(expectancy_net, 4),
        "net_forecast_ret": _r(net_forecast, 4),
        "quantity_shares": quantity,
        "position_value_vnd": _r(quantity * entry, 0),
        "risk_vnd": _r(quantity * risk_per_share, 0) if risk_per_share > 0 else None,
        "account_size_vnd": ACCOUNT_SIZE_VND,
        "max_position_risk_pct": MAX_POSITION_RISK,
        "settlement": "T+2",
        "min_hold_sessions": 2,
        "tick_assumption": exchange,
        "tp1": _r(tp1, 2) if ladder_ok else None,
        "tp2": _r(take_profit, 2) if ladder_ok else None,
        "kelly_fraction": _r(kelly, 4) if valid else None,
        "method": "atr-grid-net-expectancy-2",
    }


def _final_score(
    modules: dict[str, Any],
    agreement: dict[str, Any],
    simulation: dict[str, Any],
    liquidity_info: dict[str, Any],
    dq: dict[str, Any],
    regime: str,
) -> dict[str, Any]:
    def mod(name: str) -> dict[str, Any]:
        value = modules.get(name)
        return value if isinstance(value, dict) else {}

    sharpe = mod("stats").get("sharpe")
    cmf = mod("flow").get("cmf_20")
    er = mod("trend").get("efficiency_ratio_20")
    slope = mod("trend").get("slope_daily_log")
    alpha_c = mod("alpha").get("alpha_composite")
    hmm_state = mod("hmm").get("state")
    lock = simulation.get("lock_risk_prob_loss_gt_3pct")
    vol_ratio = mod("vol").get("vol_ratio")
    rejects = mod("dist").get("reject_count")
    forecast = agreement.get("forecast_ret")
    support = agreement.get("support")

    factors = {
        "sharpe": _scale(sharpe, -1.0, 2.0) if sharpe is not None else 50.0,
        "forecast_ret": _scale(forecast, -0.10, 0.10) if forecast is not None else 50.0,
        "forecast_conf": _scale(support, 0.0, 1.0) if support is not None else 50.0,
        "cmf": _scale(cmf, -0.3, 0.3) if cmf is not None else 50.0,
        "trend_quality": _clamp(((_scale(er, 0.0, 0.6) if er is not None else 50.0) + (_scale(slope, -0.005, 0.005) if slope is not None else 50.0)) / 2.0, 0.0, 100.0),
        "alpha_composite": _scale(alpha_c, -0.10, 0.10) if alpha_c is not None else 50.0,
        "hmm_regime": {"BULL": 85.0, "SIDEWAY": 50.0, "BEAR": 15.0}.get(hmm_state, 50.0),
        "lock_safety": _scale(lock, 0.5, 0.0) if lock is not None else 50.0,
        "vol_regime": _scale(vol_ratio, 2.0, 0.7) if vol_ratio is not None else 50.0,
        "distribution_quality": _scale(rejects, 3.0, 0.0) if rejects is not None else 50.0,
        "liquidity": {"A": 100.0, "B": 80.0, "C": 60.0, "D": 25.0}.get(liquidity_info.get("tier"), 50.0),
        "data_quality": float(dq.get("score") or 0.0),
    }
    raw = sum(factors[name] * weight for name, weight in FACTOR_WEIGHTS.items())
    multiplier = REGIME_MULTIPLIER.get(regime, 1.0)
    score = _clamp(raw * multiplier, 0.0, 100.0)
    if score >= 80:
        rank = "SWING BUY"
    elif score >= 65:
        rank = "BUY & HOLD"
    elif score >= 50:
        rank = "THEO DÕI"
    elif score >= 35:
        rank = "YẾU"
    else:
        rank = "TRÁNH"
    return {
        "score": _r(score, 2),
        "rank": rank,
        "factors": {name: _r(value, 2) for name, value in factors.items()},
        "weights": FACTOR_WEIGHTS,
        "regime_multiplier": multiplier,
        "index_regime": regime,
        "method": "absolute-only-2-cross-sectional-dropped-0004",
    }


def _radar(modules: dict[str, Any], agreement: dict[str, Any], simulation: dict[str, Any], plan: dict[str, Any], regime: str) -> dict[str, Any]:
    def mod(name: str) -> dict[str, Any]:
        value = modules.get(name)
        return value if isinstance(value, dict) else {}

    rejects = mod("dist").get("reject_count")
    arima_fc = mod("arima").get("next_return_forecast")
    garch_vol = mod("garch").get("conditional_vol_annualized")
    alpha_c = mod("alpha").get("alpha_composite")
    lock = simulation.get("lock_risk_prob_loss_gt_3pct")
    rr = plan.get("reward_risk")
    return {
        "distribution": _r(_scale(rejects, 3.0, 0.0) if rejects is not None else 50.0, 2),
        "arima": _r(_scale(arima_fc, -0.02, 0.02) if arima_fc is not None else 50.0, 2),
        "garch": _r(_scale(garch_vol, 0.8, 0.15) if garch_vol is not None else 50.0, 2),
        "context": _r({"BULL": 85.0, "NEUTRAL": 55.0, "WEAK": 40.0, "BEAR": 25.0, "CRISIS": 10.0, "UNKNOWN": 50.0}.get(regime, 50.0), 2),
        "directional_alpha": _r(_scale(alpha_c, -0.10, 0.10) if alpha_c is not None else 50.0, 2),
        "simulation_risk": _r(_scale(lock, 0.5, 0.0) if lock is not None else 50.0, 2),
        "trade_plan": _r(_scale(rr, 0.5, 3.0) if rr is not None else 50.0, 2),
        "method": "radar-absolute-1",
    }


def _action(final: dict[str, Any], agreement: dict[str, Any], plan: dict[str, Any], regime: str) -> dict[str, Any]:
    """BUY_NOW needs the top score band, a market regime that is not CRISIS /
    BEAR / UNKNOWN and a valid trade plan. The directional-agreement timing
    no longer gates BUY_NOW (decision 0020); it still informs AVOID."""
    score = final.get("score") or 0.0
    timing = agreement.get("timing")
    reasons: list[str] = []
    if score >= BUY_NOW_MIN_SCORE and regime not in BUY_NOW_BLOCKED_REGIMES and plan.get("valid"):
        action = "BUY_NOW"
        reasons.append("SCORE_REGIME_PLAN_OK")
    elif score < 35:
        action = "AVOID"
        reasons.append("SCORE_BELOW_35")
    elif timing == "BLOCKED" and score < 50:
        action = "AVOID"
        reasons.append("TIMING_BLOCKED_LOW_SCORE")
    else:
        action = "WATCH"
        if score < BUY_NOW_MIN_SCORE:
            reasons.append("SCORE_BELOW_80")
        if regime in BUY_NOW_BLOCKED_REGIMES:
            reasons.append(f"REGIME_{regime}")
        if not plan.get("valid"):
            reasons.append(f"PLAN_{plan.get('reason') or 'INVALID'}")
    return {"action": action, "reason_codes": reasons, "method": "action-absolute-2"}


# --------------------------------------------------------------------------
# Entry point
# --------------------------------------------------------------------------

def _research(
    bars: list[dict],
    closes: list[float],
    returns: list[float],
    paths: list[list[float]],
    final: dict[str, Any],
) -> dict[str, Any]:
    """Chart series for the report. Returns, percentages, labels and dates only;
    no price, volume or OHLC leaves this function."""
    dates = [str(b["date"])[:10] for b in bars]
    out: dict[str, Any] = {
        "schema_version": 1,
        "observations": len(closes),
        "start": dates[0] if dates else None,
        "end": dates[-1] if dates else None,
        "horizon_sessions": FORECAST_HORIZON,
        "simulation_count": len(paths),
        "cone": [],
        "terminal_distribution": [],
        "return_distribution": _histogram(returns, RESEARCH_BINS),
        "regime": [],
        "drawdown": [],
        "factors": [],
        "risk_metrics": {"var_95": None, "cvar_95": None},
    }
    if len(returns) == len(closes) - 1:
        out["drawdown"] = [{"date": d, "value": _r(v)} for d, v in zip(dates[1:], _drawdowns(returns))]
    out["regime"] = [{"date": dates[i], "state": _fallback_state(closes[: i + 1])} for i in range(49, len(closes))]
    if paths:
        for step in range(1, len(paths[0])):
            values = sorted(math.expm1(p[step]) for p in paths)
            q = [_quantile(values, x) for x in (0.05, 0.25, 0.50, 0.75, 0.95)]
            out["cone"].append({"session": step, **{k: _r(v) for k, v in zip(("p05", "p25", "p50", "p75", "p95"), q)}})
        terminals = sorted(math.expm1(p[-1]) for p in paths)
        out["terminal_distribution"] = _histogram(terminals, RESEARCH_BINS)
        var = _quantile(terminals, 1 - CONFIDENCE)
        tail = [t for t in terminals if t <= var]
        out["risk_metrics"] = {"var_95": _r(min(var, 0.0)), "cvar_95": _r(min(_mean(tail), 0.0)) if tail else None}
    factors = final.get("factors") if isinstance(final, dict) else None
    if isinstance(factors, dict):
        out["factors"] = [
            {"id": k, "value": v, "min": 0.0, "max": 100.0} for k, v in factors.items() if isinstance(v, (int, float))
        ]
    return out


def _price_scale(bars: list[dict]) -> float:
    """DNSE equity OHLC arrives in thousand VND (FPT closes near 45.6, not
    45600); the principles document normalizes prices to VND. Index bars are
    in points and are never scaled. Equity medians below 1000 are treated as
    thousand-VND units."""
    closes = sorted(float(b["close"]) for b in bars)
    if not closes:
        return 1.0
    median = closes[len(closes) // 2]
    return 1000.0 if median < 1000 else 1.0


def build_deep_report(
    symbol: str,
    bars: list[dict],
    index_bars: list[dict] | None,
    scored: dict[str, Any],
    exchange: str | None = None,
    as_of: date | None = None,
) -> dict[str, Any]:
    """Build the FR-ANA-06 deep report. Never raises for component failures;
    data-quality FAIL is reported in the payload for the pipeline to gate on.
    All money values in the report are VND (see _price_scale). `as_of` is the
    day data freshness is judged against, today when omitted.
    """
    exch = _exchange(exchange)
    price_limit = PRICE_LIMITS[exch]
    scale = _price_scale(bars)
    if scale != 1.0:
        bars = [
            {
                **b,
                "open": float(b["open"]) * scale,
                "high": float(b["high"]) * scale,
                "low": float(b["low"]) * scale,
                "close": float(b["close"]) * scale,
            }
            for b in bars
        ]
    closes = [float(b["close"]) for b in bars]
    returns = _returns(closes)
    dq = data_quality(bars, as_of)
    liq = liquidity(bars)
    atr = atr14(bars)
    regime_info = _index_regime(index_bars)
    regime = regime_info["regime"]

    modules: dict[str, Any] = {}
    errors: dict[str, str] = {}

    def run(name: str, fn) -> None:
        try:
            modules[name] = fn()
        except Exception as exc:  # FR-ANA-07: record, never fabricate
            modules[name] = {"available": False, "reason": str(exc) or type(exc).__name__}
            errors[name] = str(exc) or type(exc).__name__

    run("dist", lambda: _distribution(returns))
    run("stats", lambda: _stats(returns))
    run("vol", lambda: _vol_regime(closes))
    run("ac", lambda: _autocorr(returns))
    run("arima", lambda: _arima(returns))
    run("garch", lambda: _garch(returns))
    run("hmm", lambda: _hmm_fallback(bars, closes))
    run("alpha", lambda: _alpha(bars, index_bars))
    run("sr", lambda: _sr_levels(bars))
    run("trend", lambda: _trend(closes))
    run("flow", lambda: _flow(bars))
    run("momentum_alpha", lambda: _momentum(closes, returns))
    run("hurst", lambda: _hurst(closes))
    run("mean_reversion", lambda: _mean_reversion(closes, atr))

    garch_mod = modules.get("garch") if isinstance(modules.get("garch"), dict) else None
    try:
        simulation, paths = _simulate(symbol, closes, garch_mod, price_limit)
    except Exception as exc:
        simulation = {"available": False, "reason": str(exc) or type(exc).__name__}
        errors["simulation_risk"] = str(exc) or type(exc).__name__
        paths = []

    # Section 8 agreement over the two absolute voters.
    voters: list[dict[str, Any]] = []
    mom = modules.get("momentum_alpha", {})
    mr = modules.get("mean_reversion", {})
    hurst_regime = modules.get("hurst", {}).get("regime") if isinstance(modules.get("hurst"), dict) else None
    hmm_state = modules.get("hmm", {}).get("state") if isinstance(modules.get("hmm"), dict) else None
    w_mom, w_mr = 0.40, 0.15
    if hurst_regime == "PERSISTENT":
        w_mom *= 1.25
        w_mr = 0.0
    elif hurst_regime == "MEAN_REVERTING":
        w_mom *= 0.75
        w_mr *= 1.50
    p_trend = 1.0 if hmm_state in ("BULL", "BEAR") else 0.0
    p_side = 1.0 if hmm_state == "SIDEWAY" else 0.0
    w_mom *= 0.75 + 0.50 * p_trend
    w_mr *= 0.50 + p_side
    if isinstance(mom, dict) and mom.get("available"):
        voters.append({"model": "momentum", "weight": _r(w_mom, 4), "direction": mom.get("direction", 0), "forecast_ret": mom.get("proj_pct_10")})
    if isinstance(mr, dict) and mr.get("available") and w_mr > 0:
        voters.append({"model": "conditional_mean_reversion", "weight": _r(w_mr, 4), "direction": mr.get("direction", 0), "forecast_ret": mr.get("proj_pct_10")})
    voters.append({"model": "lightgbm_cross_sectional", "weight": 0.0, "direction": 0, "forecast_ret": None, "available": False, "reason": "DROPPED_CROSS_SECTIONAL_DECISION_0004"})

    active = [v for v in voters if v.get("available", True) and (v.get("weight") or 0) > 0]
    total_weight = sum(v["weight"] for v in active) or 0.0
    vote = sum(v["weight"] * (v["direction"] or 0) for v in active)
    forecast = None
    if total_weight > 0:
        forecast = sum(v["weight"] * (v["forecast_ret"] or 0.0) for v in active) / total_weight
    direction = 0
    if forecast is not None and vote != 0:
        vote_sign = 1 if vote > 0 else -1
        if abs(forecast) > 0.005 and (1 if forecast > 0 else -1) == vote_sign:
            direction = vote_sign
    if forecast is not None:
        if regime == "CRISIS":
            forecast = _clamp(forecast, -0.06, 0.02)
        elif regime == "BEAR":
            forecast = _clamp(forecast, -0.20, 0.04)
    coverage = len(active) / 2.0
    agreeing = sum(v["weight"] for v in active if (v["direction"] or 0) == direction and direction != 0)
    agreement_ratio = (agreeing / total_weight) if total_weight > 0 else 0.0
    support = agreement_ratio * coverage
    lock_risk = simulation.get("lock_risk_prob_loss_gt_3pct") if isinstance(simulation, dict) else None
    signal_strong = bool(
        direction > 0
        and forecast is not None
        and forecast > 0.02
        and len(active) >= 2
        and coverage >= 0.60
        and agreement_ratio >= 0.65
        and support >= 0.25
    )
    if direction <= 0 or regime in ("UNKNOWN", "CRISIS"):
        timing = "BLOCKED"
    elif regime in ("BEAR", "WEAK") or not signal_strong or (lock_risk is not None and lock_risk >= 0.20):
        timing = "WATCH"
    else:
        timing = "READY"

    slippage = liq["slippage_bps_per_side"]
    roundtrip_bps = 2 * COMMISSION_BPS + SELL_TAX_BPS + 2 * slippage
    net_forecast = (forecast - roundtrip_bps / 10_000.0) if forecast is not None else None
    agreement = {
        "direction": direction,
        "forecast_ret": _r(forecast, 4),
        "net_forecast_ret": _r(net_forecast, 4),
        "voters": voters,
        "active_models": len(active),
        "coverage": _r(coverage, 4),
        "agreement": _r(agreement_ratio, 4),
        "support": _r(support, 4),
        "signal_strong": signal_strong,
        "timing": timing,
        "method": "agreement-absolute-1",
    }
    cost = {
        "commission_bps_per_side": COMMISSION_BPS,
        "sell_tax_bps": SELL_TAX_BPS,
        "slippage_bps_per_side": slippage,
        "roundtrip_bps": roundtrip_bps,
        "min_net_forecast": MIN_NET_FORECAST,
        "method": "principles-section-9",
    }

    avg_vol20 = scored.get("features", {}).get("vol_avg20") if isinstance(scored.get("features"), dict) else None
    plan = (
        _trade_plan(closes, atr, paths, net_forecast, liq["adv20_vnd"] or 0.0, avg_vol20, roundtrip_bps, exch)
        if paths
        else {"valid": False, "reason": "SIMULATION_UNAVAILABLE", "method": "atr-grid-net-expectancy-2"}
    )
    final = _final_score(modules, agreement, simulation, liq, dq, regime)
    action = _action(final, agreement, plan, regime)
    radar = _radar(modules, agreement, simulation, plan, regime)
    try:
        research = _research(bars, closes, returns, paths, final)
    except Exception as exc:
        research = {"schema_version": 1}
        errors["research"] = str(exc) or type(exc).__name__

    return {
        "policy": POLICY_VERSION,
        "price_unit": "VND",
        "price_scale_applied": scale,
        "exchange_assumption": exch,
        "data_quality": dq,
        "liquidity": liq,
        "modules": modules,
        "simulation_risk": simulation,
        "index_regime": regime_info,
        "agreement": agreement,
        "cost": cost,
        "trade_plan": plan,
        "final_score": final,
        "action": action,
        "radar": radar,
        "research": research,
        "component_errors": errors,
    }
