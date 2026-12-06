"""Pure scoring engine for whole-market screening.

No DB, no network. Input is plain python lists/dicts:
  bars: [{"date": "2026-12-01", "open": float, "high": float, "low": float,
          "close": float, "volume": float}, ...] sorted ascending by date.
  index_bars: same shape for VNINDEX, or None.

Implements sections 2-4 of docs/analysis/analysis-engine-principles.md:
features, 21 tristate criteria (S1-S7 / A1-A7 / D1-D7), group scores,
overall_score = max(strong, accumulation), assessment thresholds 57/43,
hard_pass (20-session average traded value >= 1 billion VND), price-limit
checks per exchange, ranking_eligible.

Tristate: each criterion is TRUE / FALSE / UNAVAILABLE with a reason code:
  INVALID_OR_MISSING_BARS, INSUFFICIENT_HISTORY, INPUT_UNAVAILABLE,
  NO_COMPARISON_SESSIONS.
Minimum sessions per rule (from principles doc where given, derived otherwise):
  S1:2, S6:21, A3:39, A6:40, A7:30, D3:29, D7:29; others derived from the
  windows they need (MA20/high20/vol_avg20 -> 20, pct_change_10 -> 11, ...).

Conventions (documented because the prototype doc leaves them implicit):
  - vol_avgN includes the current session; vol_ratio_20 = volume / vol_avg20.
  - pct_change_h = close[-1] / close[-1-h] - 1.
  - Local extrema use order 2 (strictly greater/less than 2 sessions each side).
  - S6 needs >=2 local highs and >=2 local lows in the last 20 sessions and
    the last high > previous high and last low > previous low.
  - Per-session vol_ratio_i uses the 20-session average ending at i (inclusive).
  - D4 compares average volume of down sessions (pct_change_1d < 0) vs up
    sessions (> 0) over the last 10 sessions; empty side -> FALSE.
  - RS joins symbol and index by date without forward-fill.
"""
from __future__ import annotations

import math
from typing import Any

TRUE = "TRUE"
FALSE = "FALSE"
UNAVAILABLE = "UNAVAILABLE"

R_INVALID = "INVALID_OR_MISSING_BARS"
R_HISTORY = "INSUFFICIENT_HISTORY"
R_INPUT = "INPUT_UNAVAILABLE"
R_NO_COMPARISON = "NO_COMPARISON_SESSIONS"

R_BAD_BAR = "UNADJUSTED_OR_BAD_BAR"

MIN_TRADED_VALUE_20_VND = 1_000_000_000

# Daily price limits by exchange. A close-to-close move beyond the limit (plus
# a rounding allowance) cannot be a real session on unadjusted-free data, so it
# marks a corporate action that was not adjusted or a bad bar.
PRICE_LIMITS = {"HOSE": 0.07, "HNX": 0.10, "UPCOM": 0.15}
WIDEST_PRICE_LIMIT = max(PRICE_LIMITS.values())
PRICE_LIMIT_EPS = 0.005
# Close at the high with a move of at least 97% of the limit: buyers could not
# fill at the close, so the symbol is not executable on the long side.
CEILING_LOCK_FRACTION = 0.97
_EXCHANGE_ALIASES = {"HSX": "HOSE", "HOSE": "HOSE", "HNX": "HNX", "UPCOM": "UPCOM", "UPC": "UPCOM"}

# rule_id -> (group, min_sessions)
RULES: dict[str, tuple[str, int]] = {
    "S1": ("strong", 2),
    "S2": ("strong", 20),
    "S3": ("strong", 20),
    "S4": ("strong", 20),
    "S5": ("strong", 20),
    "S6": ("strong", 21),
    "S7": ("strong", 11),
    "A1": ("accumulation", 20),
    "A2": ("accumulation", 20),
    "A3": ("accumulation", 39),
    "A4": ("accumulation", 20),
    "A5": ("accumulation", 20),
    "A6": ("accumulation", 40),
    "A7": ("accumulation", 30),
    "D1": ("distribution", 20),
    "D2": ("distribution", 1),
    "D3": ("distribution", 29),
    "D4": ("distribution", 11),
    "D5": ("distribution", 20),
    "D6": ("distribution", 20),
    "D7": ("distribution", 29),
}

GROUPS = ("strong", "accumulation", "distribution")


def _is_finite_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def validate_bars(bars: Any) -> str | None:
    """Return a reason code if bars are invalid, else None."""
    if not isinstance(bars, list) or not bars:
        return R_INVALID
    prev_date: Any = None
    for bar in bars:
        if not isinstance(bar, dict):
            return R_INVALID
        for key in ("date", "open", "high", "low", "close", "volume"):
            if key not in bar:
                return R_INVALID
        for key in ("open", "high", "low", "close", "volume"):
            if not _is_finite_number(bar[key]):
                return R_INVALID
        if bar["volume"] < 0:
            return R_INVALID
        if min(bar["open"], bar["high"], bar["low"], bar["close"]) <= 0:
            return R_INVALID
        if bar["high"] < max(bar["open"], bar["close"]) or bar["low"] > min(bar["open"], bar["close"]):
            return R_INVALID
        if prev_date is not None and not (bar["date"] > prev_date):
            return R_INVALID
        prev_date = bar["date"]
    return None


def _mean(values: list[float]) -> float:
    return sum(values) / len(values)


def _ma(values: list[float], n: int) -> float | None:
    if len(values) < n:
        return None
    return _mean(values[-n:])


def _pct_change(closes: list[float], h: int) -> float | None:
    if len(closes) < h + 1 or closes[-1 - h] == 0:
        return None
    return closes[-1] / closes[-1 - h] - 1


def _local_extrema(values: list[float], order: int = 2, want_max: bool = True) -> list[int]:
    idx: list[int] = []
    for i in range(order, len(values) - order):
        window = values[i - order : i + order + 1]
        center = values[i]
        if want_max and center == max(window) and window.count(center) == 1:
            idx.append(i)
        elif not want_max and center == min(window) and window.count(center) == 1:
            idx.append(i)
    return idx


def _vol_ratio_at(volumes: list[float], i: int) -> float | None:
    """vol_ratio for session i using the 20-session average ending at i."""
    if i < 19:
        return None
    avg = _mean(volumes[i - 19 : i + 1])
    if avg == 0:
        return None
    return volumes[i] / avg


def normalize_exchange(exchange: str | None) -> str | None:
    if not exchange:
        return None
    return _EXCHANGE_ALIASES.get(str(exchange).strip().upper())


def price_unit_vnd(bars: list[dict]) -> float:
    """VND per price unit. DNSE equity prices arrive in thousand VND (FPT near
    60.6, not 60600); a median close below 1000 is read as thousand VND."""
    closes = sorted(float(b["close"]) for b in bars)
    if not closes:
        return 1.0
    return 1000.0 if closes[len(closes) // 2] < 1000 else 1.0


def max_abs_daily_move(bars: list[dict]) -> float:
    closes = [float(b["close"]) for b in bars]
    moves = [abs(closes[i] / closes[i - 1] - 1) for i in range(1, len(closes)) if closes[i - 1] > 0]
    return max(moves, default=0.0)


def has_bad_bar(bars: list[dict], exchange: str | None) -> bool:
    limit = PRICE_LIMITS.get(exchange or "", WIDEST_PRICE_LIMIT)
    return max_abs_daily_move(bars) > limit + PRICE_LIMIT_EPS


def is_ceiling_locked(bars: list[dict], exchange: str | None) -> bool | None:
    """Whether the last session closed locked at the ceiling. None when the
    exchange (and so the limit) is unknown."""
    limit = PRICE_LIMITS.get(exchange or "")
    if limit is None or len(bars) < 2:
        return None
    last, prev = bars[-1], bars[-2]
    if float(prev["close"]) <= 0:
        return None
    move = float(last["close"]) / float(prev["close"]) - 1
    return float(last["close"]) >= float(last["high"]) and move >= CEILING_LOCK_FRACTION * limit


def _pct1_at(closes: list[float], i: int) -> float | None:
    if i < 1 or closes[i - 1] == 0:
        return None
    return closes[i] / closes[i - 1] - 1


def compute_features(bars: list[dict], index_bars: list[dict] | None = None) -> dict[str, Any]:
    closes = [float(b["close"]) for b in bars]
    highs = [float(b["high"]) for b in bars]
    lows = [float(b["low"]) for b in bars]
    opens = [float(b["open"]) for b in bars]
    volumes = [float(b["volume"]) for b in bars]
    close = closes[-1]
    high20 = max(highs[-20:]) if len(highs) >= 20 else None
    low20 = min(lows[-20:]) if len(lows) >= 20 else None
    vol_avg20 = _ma(volumes, 20)
    body = abs(close - opens[-1])
    candle_range = highs[-1] - lows[-1]
    upper_shadow = highs[-1] - max(opens[-1], close)
    lower_shadow = min(opens[-1], close) - lows[-1]

    features: dict[str, Any] = {
        "close": close,
        "ma5": _ma(closes, 5),
        "ma10": _ma(closes, 10),
        "ma20": _ma(closes, 20),
        "ma50": _ma(closes, 50),
        "vol_avg5": _ma(volumes, 5),
        "vol_avg10": _ma(volumes, 10),
        "vol_avg20": vol_avg20,
        "vol_ratio_20": (volumes[-1] / vol_avg20) if vol_avg20 else None,
        "high20": high20,
        "low20": low20,
        "high52": max(highs[-260:]) if highs else None,
        "pct_of_high20": (close / high20) if high20 else None,
        "pct_change_1d": _pct_change(closes, 1),
        "pct_change_5d": _pct_change(closes, 5),
        "pct_change_10d": _pct_change(closes, 10),
        "pct_change_20d": _pct_change(closes, 20),
        "range_20d": ((high20 - low20) / low20) if (high20 is not None and low20) else None,
        "candle_body": body,
        "upper_shadow": upper_shadow,
        "lower_shadow": lower_shadow,
        "upper_shadow_ratio": (upper_shadow / candle_range) if candle_range > 0 else None,
        "sessions": len(bars),
    }
    features.update(_relative_strength(bars, index_bars))
    return features


def _relative_strength(bars: list[dict], index_bars: list[dict] | None) -> dict[str, Any]:
    out: dict[str, Any] = {"rs_vs_index_1d": None, "rs_vs_index_10d": None, "rs_reason": None}
    if not index_bars:
        out["rs_reason"] = R_INPUT
        return out
    if validate_bars(index_bars) is not None:
        out["rs_reason"] = R_INPUT
        return out
    index_close = {b["date"]: float(b["close"]) for b in index_bars}
    common = [b for b in bars if b["date"] in index_close]
    if len(common) < 2:
        out["rs_reason"] = R_NO_COMPARISON
        return out
    sym_closes = [float(b["close"]) for b in common]
    idx_closes = [index_close[b["date"]] for b in common]
    for h, key in ((1, "rs_vs_index_1d"), (10, "rs_vs_index_10d")):
        sym_pc = _pct_change(sym_closes, h)
        idx_pc = _pct_change(idx_closes, h)
        if sym_pc is not None and idx_pc is not None:
            out[key] = sym_pc - idx_pc
    if out["rs_vs_index_1d"] is None and out["rs_vs_index_10d"] is None:
        out["rs_reason"] = R_NO_COMPARISON
    return out


def _criterion(state: str, reason: str | None = None) -> dict[str, Any]:
    return {"state": state, "reason": reason}


def _bool_criterion(value: bool) -> dict[str, Any]:
    return _criterion(TRUE if value else FALSE)


def _detect_hh_hl(bars: list[dict]) -> bool:
    window = bars[-20:]
    highs = [float(b["high"]) for b in window]
    lows = [float(b["low"]) for b in window]
    hi_idx = _local_extrema(highs, order=2, want_max=True)
    lo_idx = _local_extrema(lows, order=2, want_max=False)
    if len(hi_idx) < 2 or len(lo_idx) < 2:
        return False
    return highs[hi_idx[-1]] > highs[hi_idx[-2]] and lows[lo_idx[-1]] > lows[lo_idx[-2]]


def _detect_absorption(bars: list[dict]) -> bool:
    closes = [float(b["close"]) for b in bars]
    volumes = [float(b["volume"]) for b in bars]
    for i in range(len(bars) - 20, len(bars)):
        ratio = _vol_ratio_at(volumes, i)
        pc1 = _pct1_at(closes, i)
        if ratio is not None and pc1 is not None and ratio >= 2.0 and pc1 > -0.02:
            return True
    return False


def _detect_spring(bars: list[dict]) -> bool:
    for i in range(len(bars) - 10, len(bars)):
        if i < 20:
            continue
        prior_low20 = min(float(b["low"]) for b in bars[i - 20 : i])
        if float(bars[i]["low"]) < prior_low20 and float(bars[i]["close"]) > float(bars[i]["open"]):
            return True
    return False


def _detect_failed_breakout(bars: list[dict]) -> bool:
    for i in range(len(bars) - 10, len(bars)):
        if i < 20:
            continue
        prior_high20 = max(float(b["high"]) for b in bars[i - 20 : i])
        if float(bars[i]["high"]) > prior_high20 and float(bars[i]["close"]) < prior_high20:
            return True
    return False


def _vol_on_down(bars: list[dict]) -> bool:
    closes = [float(b["close"]) for b in bars]
    volumes = [float(b["volume"]) for b in bars]
    down_vols: list[float] = []
    up_vols: list[float] = []
    for i in range(len(bars) - 10, len(bars)):
        pc1 = _pct1_at(closes, i)
        if pc1 is None:
            continue
        if pc1 < 0:
            down_vols.append(volumes[i])
        elif pc1 > 0:
            up_vols.append(volumes[i])
    if not down_vols or not up_vols:
        return False
    return _mean(down_vols) > _mean(up_vols)


def _count_distribution_sessions(bars: list[dict]) -> int:
    closes = [float(b["close"]) for b in bars]
    volumes = [float(b["volume"]) for b in bars]
    count = 0
    for i in range(len(bars) - 10, len(bars)):
        ratio = _vol_ratio_at(volumes, i)
        pc1 = _pct1_at(closes, i)
        if ratio is not None and pc1 is not None and ratio >= 1.5 and abs(pc1) <= 0.015:
            count += 1
    return count


def _long_accumulation(bars: list[dict]) -> bool:
    tight = 0
    for end in range(len(bars) - 20, len(bars)):
        if end < 19:
            continue
        window = bars[end - 19 : end + 1]
        high20 = max(float(b["high"]) for b in window)
        low20 = min(float(b["low"]) for b in window)
        if low20 > 0 and (high20 - low20) / low20 <= 0.15:
            tight += 1
    return tight >= 15


def evaluate_criteria(bars: list[dict], features: dict[str, Any]) -> dict[str, dict[str, Any]]:
    n = len(bars)
    close = features["close"]
    criteria: dict[str, dict[str, Any]] = {}

    def need(rule: str, value: bool | None, unavailable_reason: str = R_INPUT) -> None:
        _, min_sessions = RULES[rule]
        if n < min_sessions:
            criteria[rule] = _criterion(UNAVAILABLE, R_HISTORY)
        elif value is None:
            criteria[rule] = _criterion(UNAVAILABLE, unavailable_reason)
        else:
            criteria[rule] = _bool_criterion(value)

    rs_reason = features.get("rs_reason") or R_INPUT
    need("S1", None if features["rs_vs_index_1d"] is None else features["rs_vs_index_1d"] > 0, rs_reason)
    need("S2", None if features["vol_ratio_20"] is None else features["vol_ratio_20"] >= 1.5)
    need("S3", None if features["pct_of_high20"] is None else features["pct_of_high20"] >= 0.95)
    need("S4", None if features["vol_avg5"] is None or features["vol_avg20"] is None else features["vol_avg5"] < features["vol_avg20"])
    need("S5", None if features["high20"] is None else close >= features["high20"])
    need("S6", _detect_hh_hl(bars) if n >= RULES["S6"][1] else None)
    need("S7", None if features["rs_vs_index_10d"] is None else features["rs_vs_index_10d"] > 0, rs_reason)

    need("A1", None if features["range_20d"] is None else features["range_20d"] <= 0.15)
    need("A2", None if features["vol_avg5"] is None or features["vol_avg20"] is None else features["vol_avg5"] < features["vol_avg20"])
    need("A3", _detect_absorption(bars) if n >= RULES["A3"][1] else None)
    need("A4", None if features["ma20"] is None else close > features["ma20"])
    need("A5", None if features["pct_of_high20"] is None else features["pct_of_high20"] >= 0.90)
    need("A6", _long_accumulation(bars) if n >= RULES["A6"][1] else None)
    need("A7", _detect_spring(bars) if n >= RULES["A7"][1] else None)

    d1 = None
    if features["vol_ratio_20"] is not None and features["pct_change_1d"] is not None:
        d1 = features["vol_ratio_20"] >= 2.0 and abs(features["pct_change_1d"]) <= 0.01
    need("D1", d1)
    need("D2", None if features["upper_shadow_ratio"] is None else features["upper_shadow_ratio"] >= 0.5)
    need("D3", _detect_failed_breakout(bars) if n >= RULES["D3"][1] else None)
    need("D4", _vol_on_down(bars) if n >= RULES["D4"][1] else None)
    need("D5", None if features["ma20"] is None else close < features["ma20"])
    d6 = None
    if features["high20"]:
        d6 = (features["high20"] - close) / features["high20"] >= 0.05
    need("D6", d6)
    need("D7", _count_distribution_sessions(bars) >= 3 if n >= RULES["D7"][1] else None)
    return criteria


def group_summary(criteria: dict[str, dict[str, Any]], group: str) -> dict[str, Any]:
    rules = [r for r, (g, _) in RULES.items() if g == group]
    states = [criteria[r]["state"] for r in rules]
    true_count = states.count(TRUE)
    false_count = states.count(FALSE)
    unavailable_count = states.count(UNAVAILABLE)
    return {
        "criteria": {r: criteria[r] for r in rules},
        "true_count": true_count,
        "false_count": false_count,
        "unavailable_count": unavailable_count,
        "coverage_ratio": (true_count + false_count) / len(rules),
        "score": true_count / len(rules) * 100,
        "ranking_eligible": unavailable_count == 0,
    }


def assess(strong: float, accumulation: float, distribution: float) -> str:
    if strong >= 57 and distribution < 43:
        return "STRONG"
    if accumulation >= 57 and distribution < 43:
        return "ACCUMULATION"
    if distribution >= 57:
        return "DISTRIBUTION"
    if strong >= 43:
        return "LEAN_STRONG"
    if accumulation >= 43:
        return "LEAN_ACCUM"
    return "NEUTRAL"


def score_symbol(
    symbol: str,
    bars: list[dict],
    index_bars: list[dict] | None = None,
    exchange: str | None = None,
) -> dict[str, Any]:
    invalid = validate_bars(bars)
    if invalid is not None:
        criteria = {rule: _criterion(UNAVAILABLE, invalid) for rule in RULES}
        groups = {g: group_summary(criteria, g) for g in GROUPS}
        return {
            "symbol": symbol,
            "criteria": criteria,
            "groups": groups,
            "overall_score": 0.0,
            "assessment": "NEUTRAL",
            "hard_pass": False,
            "ranking_eligible": False,
            "ceiling_locked": None,
            "exchange": normalize_exchange(exchange),
            "features": {},
            "rejection_reasons": ["INVALID_OR_MISSING_BARS"],
        }

    features = compute_features(bars, index_bars)
    criteria = evaluate_criteria(bars, features)
    groups = {g: group_summary(criteria, g) for g in GROUPS}
    strong = groups["strong"]["score"]
    accumulation = groups["accumulation"]["score"]
    distribution = groups["distribution"]["score"]
    overall = max(strong, accumulation)
    exchange = normalize_exchange(exchange)
    vol_avg20 = features["vol_avg20"]
    traded_value = None
    if vol_avg20 is not None:
        traded_value = features["close"] * price_unit_vnd(bars) * vol_avg20
    features["traded_value_20_vnd"] = traded_value
    hard_pass = traded_value is not None and traded_value >= MIN_TRADED_VALUE_20_VND
    bad_bar = has_bad_bar(bars, exchange)
    any_unavailable = any(c["state"] == UNAVAILABLE for c in criteria.values())
    ranking_eligible = hard_pass and not any_unavailable and not bad_bar

    rejection: list[str] = []
    if vol_avg20 is None:
        rejection.append("SCREENING_INSUFFICIENT_HISTORY")
    elif not hard_pass:
        rejection.append("SCREENING_LOW_LIQUIDITY")
    if any_unavailable and vol_avg20 is not None:
        rejection.append("SCREENING_INSUFFICIENT_HISTORY")
    if bad_bar:
        rejection.append(R_BAD_BAR)

    return {
        "symbol": symbol,
        "criteria": criteria,
        "groups": groups,
        "overall_score": overall,
        "assessment": assess(strong, accumulation, distribution),
        "hard_pass": hard_pass,
        "ranking_eligible": ranking_eligible,
        "ceiling_locked": is_ceiling_locked(bars, exchange),
        "exchange": exchange,
        "features": features,
        "rejection_reasons": rejection,
    }


def traded_value_20(result: dict[str, Any]) -> float:
    """Average traded value over 20 sessions in VND, 0 if unknown."""
    value = (result.get("features") or {}).get("traded_value_20_vnd")
    return float(value) if _is_finite_number(value) else 0.0


def _rank_top(eligible: list[dict[str, Any]], key, top_n: int, rank_field: str, tied_field: str) -> list[dict[str, Any]]:
    """Order by key, number the top_n rows and flag rows tied with a neighbour.

    Symbol is only the last sort key so the order is deterministic; a row whose
    key equals an adjacent row's (also across the top_n cut) is flagged so the
    order between them is not presented as a real ranking difference.
    """
    ordered = sorted(eligible, key=lambda r: (key(r), r["symbol"]))
    keys = [key(r) for r in ordered]
    top = ordered[:top_n]
    for i, r in enumerate(top):
        r[rank_field] = i + 1
        r[tied_field] = (i > 0 and keys[i] == keys[i - 1]) or (
            i + 1 < len(ordered) and keys[i] == keys[i + 1]
        )
    return top


def rank_results(results: list[dict[str, Any]], top_n: int = 70) -> dict[str, list[dict[str, Any]]]:
    """Rank eligible results. Returns {"overall": [...], "distribution": [...]}.

    Group scores take only 8 discrete values, so ties are broken by 20-session
    traded value: more liquid first on the overall board, less liquid first on
    the distribution board (illiquidity is the riskier side). Rows still tied
    after that are flagged with rank_*_tied.
    """
    eligible = [r for r in results if r.get("ranking_eligible")]
    # A symbol locked at the ceiling cannot be bought at the close, so it never
    # enters the overall (buy-side) board; it stays on the distribution board.
    buyable = [r for r in eligible if not r.get("ceiling_locked")]

    def overall_key(r: dict[str, Any]) -> tuple:
        return (
            -r["overall_score"],
            -r["groups"]["strong"]["score"],
            -r["groups"]["accumulation"]["score"],
            r["groups"]["distribution"]["score"],
            -traded_value_20(r),
        )

    def distribution_key(r: dict[str, Any]) -> tuple:
        return (-r["groups"]["distribution"]["score"], traded_value_20(r))

    overall = _rank_top(buyable, overall_key, top_n, "rank_overall", "rank_overall_tied")
    distribution = _rank_top(eligible, distribution_key, top_n, "rank_distribution", "rank_distribution_tied")
    return {"overall": overall, "distribution": distribution}
