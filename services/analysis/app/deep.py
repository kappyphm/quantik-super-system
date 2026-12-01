"""Deep single-symbol analysis report (FR-ANA-06 / FR-ANA-07).

Implements sections 1 and 5-11 of docs/analysis/analysis-engine-principles.md
with the standard library only (no extra packages):

- Data-quality audit + ADV20 liquidity tiers (section 1).
- Thirteen baseline components (section 5): distribution, stats, vol regime,
  autocorrelation, AR(p) OLS, GARCH(1,1) grid-MLE, HMM documented fallback
  (section 6: hmmlearn is not a dependency), alpha vs index, support /
  resistance, trend, Chaikin money flow, momentum, Hurst.
- Monte Carlo risk simulation: 1000 paths, 10-session horizon, 95% band,
  deterministic seed derived from the symbol (section 5).
- VNINDEX regime (section 7), directional agreement over the momentum and
  conditional-mean-reversion voters (section 8). The LightGBM cross-sectional
  voter is dropped by decision 0004 and reported as unavailable.
- Round-trip cost, ATR stop/target grid and position sizing (section 9).
- Final absolute score with the twelve documented factor weights and the
  regime multiplier; the prototype cross-sectional half is dropped by
  decision 0004 (section 9). Rank bands and radar axes follow section 9.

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

POLICY_VERSION = "absolute-deep-1"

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
MIN_ADV20_VALUE_VND = 5_000_000_000
SLIPPAGE_BPS = {"A": 4.0, "B": 7.0, "C": 12.0, "D": 25.0}
# Prototype tier cut-offs were not extracted in the principles document;
# these ADV20 bands are the new-system policy (see module docstring).
TIER_CUTOFFS_VND = (("A", 50_000_000_000), ("B", 20_000_000_000), ("C", MIN_ADV20_VALUE_VND))
REGIME_MULTIPLIER = {"BULL": 1.08, "NEUTRAL": 1.0, "WEAK": 0.92, "BEAR": 0.85, "CRISIS": 0.70, "UNKNOWN": 1.0}
FACTOR_WEIGHTS = {
    "sharpe": 0.08,
    "forecast_ret": 0.12,
    "forecast_conf": 0.05,
    "cmf": 0.08,
    "trend_quality": 0.10,
    "alpha_composite": 0.10,
    "hmm_regime": 0.07,
    "lock_safety": 0.07,
    "vol_regime": 0.05,
    "distribution_quality": 0.04,
    "liquidity": 0.12,
    "data_quality": 0.12,
}
DQ_FAIL_THRESHOLD = 50.0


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
    return {
        "available": True,
        "mean_daily": _r(m),
        "std_daily": _r(s),
        "annualized_vol": _r(s * math.sqrt(252), 4) if s else None,
        "sharpe": _r(sharpe, 4),
        "min_daily": _r(min(returns)),
        "max_daily": _r(max(returns)),
        "positive_ratio": _r(sum(1 for r in returns if r > 0) / len(returns), 4),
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
        forecast = beta[0] + sum(beta[a] * returns[-a] for a in range(1, p + 1))
        candidate = {
            "available": True,
            "order": [p, 0, 0],
            "coefficients": [_r(v) for v in beta],
            "sigma": _r(math.sqrt(sigma2)),
            "aic": _r(aic, 2),
            "next_return_forecast": _r(forecast),
            "stationary": sum(abs(v) for v in beta[1:]) < 1.0,
            "method": "ar-ols-on-returns-aic",
        }
        if best is None or (candidate["aic"] or 0) < (best["aic"] or 0):
            best = candidate
    if best is None:
        raise ValueError("SINGULAR_DESIGN")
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
        omega = uncond * (1 - alpha - beta)
        if omega <= 0:
            return float("-inf"), uncond
        var = uncond
        ll = 0.0
        for e in demeaned:
            var = omega + alpha * e * e + beta * var
            if var <= 0:
                return float("-inf"), var
            ll += -0.5 * (math.log(2 * math.pi * var) + e * e / var)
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
    return {
        "available": True,
        "alpha": alpha,
        "beta": beta,
        "omega": _r(uncond * (1 - alpha - beta)),
        "persistence": _r(alpha + beta, 4),
        "conditional_vol_daily": _r(math.sqrt(last_var)),
        "conditional_vol_annualized": _r(math.sqrt(last_var) * math.sqrt(252), 4),
        "log_likelihood": _r(ll, 2),
        "method": "garch11-gaussian-grid-mle",
    }


def _hmm_fallback(bars: list[dict], closes: list[float]) -> dict[str, Any]:
    """Documented section-6 fallback: MA20/MA50 + 20-session return ±2%."""
    if len(closes) < 50:
        raise ValueError("INSUFFICIENT_HISTORY")
    ma20 = _mean(closes[-20:])
    ma50 = _mean(closes[-50:])
    ret20 = _pct_change(closes, 20)
    close = closes[-1]
    if close > ma20 > ma50 and ret20 is not None and ret20 > 0.02:
        state = "BULL"
    elif close < ma20 < ma50 and ret20 is not None and ret20 < -0.02:
        state = "BEAR"
    else:
        state = "SIDEWAY"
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
    return {
        "available": True,
        "efficiency_ratio_20": _r(er, 4),
        "slope_daily_log": _r(slope),
        "slope_annualized_pct": _r((math.exp(slope * 252) - 1) * 100, 2),
        "direction": "UP" if slope > 0 else ("DOWN" if slope < 0 else "FLAT"),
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


def _simulate(symbol: str, closes: list[float], daily_vol: float | None) -> tuple[dict[str, Any], list[list[float]]]:
    returns = _returns(closes)
    if len(returns) < 20:
        raise ValueError("INSUFFICIENT_HISTORY")
    drift = FORECAST_DRIFT_SHRINK * _mean(returns[-60:])
    vol = daily_vol if daily_vol else _std(returns[-20:])
    if not vol or vol <= 0:
        raise ValueError("ZERO_VARIANCE")
    rng = random.Random(_seed_for(symbol))
    terminals: list[float] = []
    paths: list[list[float]] = []
    for _ in range(MONTE_CARLO_SIMS):
        path = [0.0]
        acc = 0.0
        for _step in range(FORECAST_HORIZON):
            acc += drift + vol * rng.gauss(0.0, 1.0)
            path.append(acc)
        paths.append(path)
        terminals.append(math.exp(acc) - 1)
    terminals.sort()

    def quantile(q: float) -> float:
        idx = min(len(terminals) - 1, max(0, int(q * len(terminals))))
        return terminals[idx]

    prob_up = sum(1 for t in terminals if t > 0) / len(terminals)
    lock_risk = sum(1 for t in terminals if t < -0.03) / len(terminals)
    summary = {
        "available": True,
        "sims": MONTE_CARLO_SIMS,
        "horizon_sessions": FORECAST_HORIZON,
        "confidence": CONFIDENCE,
        "prob_up": _r(prob_up, 4),
        "lock_risk_prob_loss_gt_3pct": _r(lock_risk, 4),
        "return_p05": _r(quantile(0.05), 4),
        "return_p50": _r(quantile(0.50), 4),
        "return_p95": _r(quantile(0.95), 4),
        "drift_daily_shrunk": _r(drift),
        "vol_daily": _r(vol),
        "method": "gbm-monte-carlo-blake2b-seed",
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


def _tick_size(price: float) -> float:
    """HOSE tick steps (section 9); exchange is not part of the bar feed."""
    if price < 10_000:
        return 10.0
    if price < 50_000:
        return 50.0
    return 100.0


def _round_tick(price: float) -> float:
    tick = _tick_size(price)
    return round(price / tick) * tick


def _trade_plan(
    closes: list[float],
    atr: float | None,
    paths: list[list[float]],
    net_forecast: float | None,
    adv20_vnd: float,
    avg_volume20: float | None,
) -> dict[str, Any]:
    entry = closes[-1]
    if not atr or atr <= 0:
        return {"valid": False, "reason": "ATR_UNAVAILABLE", "entry": _r(entry, 2), "method": "atr-grid-expectancy-1"}
    best: tuple[float, float, float] | None = None
    for k_stop in (1.0, 1.5, 2.0, 2.5, 3.0):
        for k_target in (1.5, 2.0, 2.5, 3.0, 4.0):
            stop_log = math.log(max(entry - k_stop * atr, 0.01) / entry)
            target_log = math.log((entry + k_target * atr) / entry)
            wins = losses = 0
            for path in paths:
                outcome = 0
                for step in path[1:]:
                    if step >= target_log:
                        outcome = 1
                        break
                    if step <= stop_log:
                        outcome = -1
                        break
                if outcome == 1:
                    wins += 1
                elif outcome == -1:
                    losses += 1
            total = len(paths) or 1
            expectancy = (wins / total) * k_target - (losses / total) * k_stop
            if best is None or expectancy > best[0]:
                best = (expectancy, k_stop, k_target)
    assert best is not None
    expectancy, k_stop, k_target = best
    stop_loss = _round_tick(entry - k_stop * atr)
    take_profit = _round_tick(entry + k_target * atr)
    if stop_loss >= entry:
        stop_loss = entry - _tick_size(entry)
    if take_profit <= entry:
        take_profit = entry + _tick_size(entry)
    risk_per_share = entry - stop_loss
    quantity = 0
    if risk_per_share > 0:
        by_risk = int(ACCOUNT_SIZE_VND * MAX_POSITION_RISK / risk_per_share)
        by_position = int(ACCOUNT_SIZE_VND * MAX_POSITION_PCT / entry) if entry > 0 else 0
        by_adv = int(MAX_ADV_PARTICIPATION * avg_volume20) if avg_volume20 else by_risk
        quantity = (min(by_risk, by_position, by_adv) // BOARD_LOT) * BOARD_LOT
    valid = quantity >= BOARD_LOT and net_forecast is not None and net_forecast >= MIN_NET_FORECAST and expectancy > 0
    reason = None
    if not valid:
        if quantity < BOARD_LOT:
            reason = "SIZE_BELOW_BOARD_LOT"
        elif net_forecast is None or net_forecast < MIN_NET_FORECAST:
            reason = "NET_FORECAST_BELOW_MIN"
        else:
            reason = "NON_POSITIVE_EXPECTANCY"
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
        "quantity_shares": quantity,
        "position_value_vnd": _r(quantity * entry, 0),
        "risk_vnd": _r(quantity * risk_per_share, 0) if risk_per_share > 0 else None,
        "account_size_vnd": ACCOUNT_SIZE_VND,
        "max_position_risk_pct": MAX_POSITION_RISK,
        "settlement": "T+2",
        "min_hold_sessions": 2,
        "tick_assumption": "HOSE-default",
        "method": "atr-grid-expectancy-1",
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
        "method": "absolute-only-1-cross-sectional-dropped-0004",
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


def _action(final: dict[str, Any], agreement: dict[str, Any], plan: dict[str, Any]) -> dict[str, Any]:
    score = final.get("score") or 0.0
    timing = agreement.get("timing")
    reasons: list[str] = []
    if score >= 65 and timing == "READY" and plan.get("valid"):
        action = "BUY_NOW"
        reasons.append("SCORE_TIMING_PLAN_OK")
    elif score < 35:
        action = "AVOID"
        reasons.append("SCORE_BELOW_35")
    elif timing == "BLOCKED" and score < 50:
        action = "AVOID"
        reasons.append("TIMING_BLOCKED_LOW_SCORE")
    else:
        action = "WATCH"
        if timing != "READY":
            reasons.append(f"TIMING_{timing}")
        if not plan.get("valid"):
            reasons.append(f"PLAN_{plan.get('reason') or 'INVALID'}")
        if score < 65:
            reasons.append("SCORE_BELOW_65")
    return {"action": action, "reason_codes": reasons, "method": "action-absolute-1"}


# --------------------------------------------------------------------------
# Entry point
# --------------------------------------------------------------------------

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
) -> dict[str, Any]:
    """Build the FR-ANA-06 deep report. Never raises for component failures;
    data-quality FAIL is reported in the payload for the pipeline to gate on.
    All money values in the report are VND (see _price_scale).
    """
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
    dq = data_quality(bars)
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

    garch_vol = modules.get("garch", {}).get("conditional_vol_daily") if isinstance(modules.get("garch"), dict) else None
    try:
        simulation, paths = _simulate(symbol, closes, garch_vol)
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
    plan = _trade_plan(closes, atr, paths, net_forecast, liq["adv20_vnd"] or 0.0, avg_vol20) if paths else {"valid": False, "reason": "SIMULATION_UNAVAILABLE", "method": "atr-grid-expectancy-1"}
    final = _final_score(modules, agreement, simulation, liq, dq, regime)
    action = _action(final, agreement, plan)
    radar = _radar(modules, agreement, simulation, plan, regime)

    return {
        "policy": POLICY_VERSION,
        "price_unit": "VND",
        "price_scale_applied": scale,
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
        "component_errors": errors,
    }
