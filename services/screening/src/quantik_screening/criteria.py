"""The 21 tristate screening criteria (S1-S7 strong, A1-A7 accumulation, D1-D7 distribution).

Layer: DESCRIPTIVE. These describe the current state of a stock; they are not
forecasts and carry no validated predictive claim.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum

import numpy as np
import pandas as pd

from .data import validate_ohlcv
from .features import compute_features, local_extrema

LAYER = "descriptive"
POLICY_VERSION = "screening-tristate-3"
MIN_AVG_VOLUME = 100_000  # hard_pass: 20-session average volume (shares)


class State(StrEnum):
    TRUE = "TRUE"
    FALSE = "FALSE"
    UNAVAILABLE = "UNAVAILABLE"


class Reason(StrEnum):
    INVALID_OR_MISSING_BARS = "INVALID_OR_MISSING_BARS"
    INSUFFICIENT_HISTORY = "INSUFFICIENT_HISTORY"
    INPUT_UNAVAILABLE = "INPUT_UNAVAILABLE"
    NO_COMPARISON_SESSIONS = "NO_COMPARISON_SESSIONS"


@dataclass(frozen=True, slots=True)
class CriterionResult:
    id: str
    state: State
    reason: Reason | None
    min_sessions: int


class _Unavailable(Exception):
    def __init__(self, reason: Reason) -> None:
        super().__init__(reason.value)
        self.reason = reason


# id -> (group, minimum sessions). Minimums follow the legacy RULES: S1 2, S6 21,
# A3 39, A6 40, A7 30, D3/D7 29; the rest derive from their longest window.
RULES: dict[str, tuple[str, int]] = {
    "S1_RS_market": ("strong", 2),
    "S2_vol_spike": ("strong", 20),
    "S3_near_high20": ("strong", 20),
    "S4_vol_dry_pullback": ("strong", 20),
    "S5_breakout_high20": ("strong", 20),
    "S6_hh_hl_structure": ("strong", 21),
    "S7_RS_10d": ("strong", 11),
    "A1_tight_range": ("accumulation", 20),
    "A2_vol_declining": ("accumulation", 20),
    "A3_absorption": ("accumulation", 39),
    "A4_above_ma20": ("accumulation", 20),
    "A5_near_resistance": ("accumulation", 20),
    "A6_long_accumulation": ("accumulation", 40),
    "A7_spring": ("accumulation", 30),
    "D1_vol_no_price_up": ("distribution", 20),
    "D2_long_upper_shadow": ("distribution", 1),
    "D3_failed_breakout": ("distribution", 29),
    "D4_vol_on_down": ("distribution", 11),
    "D5_below_ma20": ("distribution", 20),
    "D6_drop_from_peak": ("distribution", 20),
    "D7_multi_dist_sessions": ("distribution", 29),
}
GROUPS = ("strong", "accumulation", "distribution")


def _num(x: float) -> float:
    if x is None or not np.isfinite(x):
        raise _Unavailable(Reason.INPUT_UNAVAILABLE)
    return float(x)


def _rs(f: pd.DataFrame, col: str) -> float:
    x = f[col].iloc[-1]
    if not np.isfinite(x):
        raise _Unavailable(Reason.NO_COMPARISON_SESSIONS)
    return float(x)


def _tail(s: pd.Series, n: int) -> np.ndarray:
    a = s.iloc[-n:].to_numpy(dtype=float)
    if not np.isfinite(a).all():
        raise _Unavailable(Reason.INPUT_UNAVAILABLE)
    return a


def _s6(b: pd.DataFrame, f: pd.DataFrame) -> bool:
    w = b.iloc[-21:]
    peaks, troughs = local_extrema(w["high"].to_numpy(float), w["low"].to_numpy(float))
    if len(peaks) < 2 or len(troughs) < 2:
        return False
    h, lo = w["high"].to_numpy(float), w["low"].to_numpy(float)
    return bool(h[peaks[-1]] > h[peaks[-2]] and lo[troughs[-1]] > lo[troughs[-2]])


def _a6(f: pd.DataFrame) -> bool:
    return int((_tail(f["range_20d"], 20) <= 0.15).sum()) >= 15


def _a3(f: pd.DataFrame) -> bool:
    vr, p = _tail(f["vol_ratio_20"], 20), _tail(f["pct1"], 20)
    return bool(((vr >= 2.0) & (p > -0.02)).any())


def _a7(b: pd.DataFrame, f: pd.DataFrame) -> bool:
    low20p = _tail(f["low20_prev"], 10)
    lo, c, o = (b[k].iloc[-10:].to_numpy(float) for k in ("low", "close", "open"))
    return bool(((lo < low20p) & (c > o)).any())


def _d3(b: pd.DataFrame, f: pd.DataFrame) -> bool:
    h20p = _tail(f["high20_prev"], 10)
    hi, c = (b[k].iloc[-10:].to_numpy(float) for k in ("high", "close"))
    return bool(((hi > h20p) & (c < h20p)).any())


def _d4(b: pd.DataFrame, f: pd.DataFrame) -> bool:
    p, v = _tail(f["pct1"], 10), b["volume"].iloc[-10:].to_numpy(float)
    up, down = v[p > 0], v[p < 0]
    if len(up) == 0 or len(down) == 0:
        raise _Unavailable(Reason.NO_COMPARISON_SESSIONS)
    return bool(down.mean() > up.mean())


def _d7(f: pd.DataFrame) -> bool:
    vr, p = _tail(f["vol_ratio_20"], 10), _tail(f["pct1"], 10)
    return int(((vr >= 1.5) & (np.abs(p) <= 0.015)).sum()) >= 3


_Fn = Callable[[pd.DataFrame, pd.DataFrame], bool]
_CHECKS: dict[str, _Fn] = {
    "S1_RS_market": lambda b, f: _rs(f, "rs_1d") > 0,
    "S2_vol_spike": lambda b, f: _num(f["vol_ratio_20"].iloc[-1]) >= 1.5,
    "S3_near_high20": lambda b, f: _num(f["pct_of_high20"].iloc[-1]) >= 0.95,
    "S4_vol_dry_pullback": lambda b, f: _num(f["vol_avg5"].iloc[-1]) < _num(f["vol_avg20"].iloc[-1]),
    "S5_breakout_high20": lambda b, f: float(b["close"].iloc[-1]) >= _num(f["high20"].iloc[-1]),
    "S6_hh_hl_structure": _s6,
    "S7_RS_10d": lambda b, f: _rs(f, "rs_10d") > 0,
    "A1_tight_range": lambda b, f: _num(f["range_20d"].iloc[-1]) <= 0.15,
    "A2_vol_declining": lambda b, f: _num(f["vol_avg5"].iloc[-1]) < _num(f["vol_avg20"].iloc[-1]),
    "A3_absorption": lambda b, f: _a3(f),
    "A4_above_ma20": lambda b, f: float(b["close"].iloc[-1]) > _num(f["ma20"].iloc[-1]),
    "A5_near_resistance": lambda b, f: _num(f["pct_of_high20"].iloc[-1]) >= 0.90,
    "A6_long_accumulation": lambda b, f: _a6(f),
    "A7_spring": _a7,
    "D1_vol_no_price_up": lambda b, f: (
        _num(f["vol_ratio_20"].iloc[-1]) >= 2.0 and abs(_num(f["pct1"].iloc[-1])) <= 0.01
    ),
    "D2_long_upper_shadow": lambda b, f: _num(f["upper_shadow_ratio"].iloc[-1]) >= 0.5,
    "D3_failed_breakout": _d3,
    "D4_vol_on_down": _d4,
    "D5_below_ma20": lambda b, f: float(b["close"].iloc[-1]) < _num(f["ma20"].iloc[-1]),
    "D6_drop_from_peak": lambda b, f: _num(f["drop_from_high20"].iloc[-1]) >= 0.05,
    "D7_multi_dist_sessions": lambda b, f: _d7(f),
}
assert set(_CHECKS) == set(RULES)


def evaluate_criteria(
    bars: pd.DataFrame, index_close: pd.Series | None = None
) -> dict[str, CriterionResult]:
    """Evaluate all 21 criteria at the last bar of ``bars`` (data <= t only)."""
    valid = validate_ohlcv(bars).ok
    n = len(bars)
    feats = compute_features(bars, index_close) if valid else None
    out: dict[str, CriterionResult] = {}
    for cid, (_, need) in RULES.items():
        if not valid:
            out[cid] = CriterionResult(cid, State.UNAVAILABLE, Reason.INVALID_OR_MISSING_BARS, need)
            continue
        if n < need:
            out[cid] = CriterionResult(cid, State.UNAVAILABLE, Reason.INSUFFICIENT_HISTORY, need)
            continue
        try:
            assert feats is not None
            res = _CHECKS[cid](bars, feats)
            out[cid] = CriterionResult(cid, State.TRUE if res else State.FALSE, None, need)
        except _Unavailable as e:
            out[cid] = CriterionResult(cid, State.UNAVAILABLE, e.reason, need)
    return out


@dataclass(frozen=True, slots=True)
class GroupScore:
    group: str
    true_count: int
    false_count: int
    unavailable_count: int
    coverage_ratio: float
    score: float  # true_count / 7 * 100
    ranking_eligible: bool


def score_groups(
    results: dict[str, CriterionResult], hard_pass: bool
) -> dict[str, GroupScore]:
    out: dict[str, GroupScore] = {}
    for g in GROUPS:
        rs = [r for cid, r in results.items() if RULES[cid][0] == g]
        t = sum(r.state is State.TRUE for r in rs)
        fl = sum(r.state is State.FALSE for r in rs)
        un = sum(r.state is State.UNAVAILABLE for r in rs)
        out[g] = GroupScore(g, t, fl, un, (t + fl) / len(rs), t / len(rs) * 100.0, hard_pass and un == 0)
    return out


def overall_score(groups: dict[str, GroupScore]) -> float:
    return max(groups["strong"].score, groups["accumulation"].score)


def assess(groups: dict[str, GroupScore]) -> str:
    s, a, d = (groups[g].score for g in GROUPS)
    if d >= 57:
        return "DISTRIBUTION"
    if s >= 57 and d < 43:
        return "STRONG"
    if a >= 57 and d < 43:
        return "ACCUMULATION"
    if s >= 43:
        return "LEAN_STRONG"
    if a >= 43:
        return "LEAN_ACCUM"
    return "NEUTRAL"


def hard_pass(bars: pd.DataFrame) -> bool:
    if len(bars) < 20:
        return False
    v = bars["volume"].iloc[-20:].astype(float)
    return bool(np.isfinite(v).all() and v.mean() >= MIN_AVG_VOLUME)
