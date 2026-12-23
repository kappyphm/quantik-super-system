"""WeeklyReport block computed from in-memory bars.

The engine is called as is, on the 252 sessions ending at each week, with the
week's last session as "today". There is no second scoring formula here.
"""
from __future__ import annotations

import math
from bisect import bisect_right
from datetime import date, timedelta
from typing import Any

from app import deep
from app.scoring import score_symbol, validate_bars
from app.weekly import context
from app.weekly.narrative import narrate

WINDOW = 252
# 80 weeks of history need at most this many sessions.
MAX_WEEKS = 80
ENGINE_BARS = 620
TRADED_WEEKS = 26
FORECAST = 10
# Median absolute score change between consecutive weeks (decision 0028).
TYPICAL_MOVE = 4.7
NOTABLE_MOVE = 5.0
RANKS = ((80, "SWING BUY"), (65, "BUY & HOLD"), (50, "THEO DÕI"), (35, "YẾU"), (0, "TRÁNH"))
STOPS, TARGETS = (1.0, 1.5, 2.0, 2.5, 3.0), (1.5, 2.0, 2.5, 3.0, 4.0)
PARTICIPATION = 0.05
EXIT_SIZES = (1e9, 5e9, 20e9, 100e9)


class WeeklyError(Exception):
    """The report cannot be produced; `code` goes to the caller."""

    def __init__(self, code: str, detail: str = ""):
        super().__init__(code)
        self.code = code
        self.detail = detail


def iso_week(day: str) -> tuple[int, int]:
    return tuple(date.fromisoformat(day).isocalendar()[:2])


def week_ends(bars: list[dict]) -> list[int]:
    """Index of the last session of each ISO week; bars end at a closed week."""
    weeks = [iso_week(b["date"]) for b in bars]
    return [i for i in range(len(bars)) if i + 1 == len(bars) or weeks[i] != weeks[i + 1]]


def engine(symbol: str, bars: list[dict], index: list[dict], exchange: str) -> dict[str, Any]:
    window = bars[-WINDOW:]
    until = window[-1]["date"]
    index_window = [b for b in index if b["date"] <= until][-WINDOW:]
    invalid = validate_bars(window)
    if invalid is not None:
        raise WeeklyError("DATA_QUALITY_FAIL", f"{until}: {invalid}")
    scored = score_symbol(symbol, window, index_window)
    return deep.build_deep_report(symbol, window, index_window, scored, exchange, as_of=date.fromisoformat(until))


def _replay(symbol: str, exchange: str, window: list[dict], index: list[dict], digits: int) -> list[dict]:
    """Append each real 5-session block of the window to today and score again.

    Returns, ranges, relative volume and the same days of VN-Index are kept, so
    volatility and correlation stay real. A smooth path to an assumed price
    would lower volatility and raise the score for no reason.
    """
    index_close = {b["date"]: b["close"] for b in index}
    days, day = [], date.fromisoformat(window[-1]["date"])
    while len(days) < 5:
        day += timedelta(days=1)
        if day.weekday() < 5:
            days.append(day.isoformat())
    volume = [b["volume"] for b in window]
    mean20 = sum(volume[-20:]) / 20
    out = []
    for i in range(20, len(window) - 4):
        past = sum(volume[i - 20: i]) / 20
        if not past or any(b["date"] not in index_close for b in window[i - 1: i + 5]):
            continue
        own, market = list(window), list(index)
        for k, d in enumerate(days):
            src, ref = window[i + k], window[i + k - 1]
            scale = own[-1]["close"] / ref["close"]
            o, h, l, c = (round(src[f] * scale, digits) for f in ("open", "high", "low", "close"))
            own.append({"date": d, "open": o, "high": max(o, h, l, c), "low": min(o, h, l, c), "close": c,
                        "volume": float(round(src["volume"] / past * mean20))})
            m = market[-1]["close"] * index_close[src["date"]] / index_close[ref["date"]]
            market.append({"date": d, "open": m, "high": m, "low": m, "close": m, "volume": 1.0})
        final = engine(symbol, own, market, exchange)["final_score"]
        out.append({"own": own[-1]["close"] / window[-1]["close"] - 1,
                    "index": market[-1]["close"] / index[-1]["close"] - 1,
                    "score": final["score"], "regime_multiplier": final["regime_multiplier"]})
    return out


def _scenarios(points: list[dict], multiplier: float) -> dict[str, Any]:
    n = len(points)
    scores = sorted(p["score"] for p in points)
    rank_of = [next(name for cut, name in RANKS if s >= cut) for s in scores]
    return {"method": "replay-5-session-blocks-1", "points": points, "median_score": scores[n // 2],
            "rank_shares": [{"rank": name, "share": rank_of.count(name) / n} for _, name in RANKS],
            "regime_change_share": sum(p["regime_multiplier"] != multiplier for p in points) / n}


def _outcomes(paths: list[list[float]], unit: float, k_stop: float, k_target: float) -> tuple[float, float, float, float]:
    """(stop first, target first, gross expectancy in ATR, its standard error).
    `unit` is ATR over price."""
    lo, hi = math.log(max(1 - k_stop * unit, 1e-9)), math.log(1 + k_target * unit)
    stop = target = 0
    total = square = 0.0
    for path in paths:
        value = (math.exp(path[-1]) - 1) / unit
        for step in path[1:]:
            if step >= hi:
                value, target = k_target, target + 1
                break
            if step <= lo:
                value, stop = -k_stop, stop + 1
                break
        total += value
        square += value * value
    n = len(paths)
    return stop / n, target / n, total / n, math.sqrt(max(square / n - (total / n) ** 2, 0.0) / n)


def _plan_grid(paths: list[list[float]], unit: float, report: dict) -> dict[str, Any]:
    plan, cost = report["trade_plan"], report["cost"]["roundtrip_bps"] / 1e4 / unit
    i, j = STOPS.index(plan["stop_atr_multiple"]), TARGETS.index(plan["target_atr_multiple"])
    stop, target, gross, error = _outcomes(paths, unit, STOPS[i], TARGETS[j])
    if not plan["valid"]:
        state = "NONE"
    else:
        state = "POSITIVE" if gross - cost > 2 * error else "FLAT"
    return {"stop_atr": list(STOPS), "target_atr": list(TARGETS),
            "net_expectancy_atr": [[_outcomes(paths, unit, s, t)[2] - cost for t in TARGETS] for s in STOPS],
            "best": {"stop_index": i, "target_index": j, "stop_first": stop, "target_first": target,
                     "neither": 1 - stop - target, "standard_error_atr": error},
            "state": state}


def _cone(paths: list[list[float]]) -> list[dict]:
    """Percentiles per session, p05 and p95 widened as the engine widens the
    last one."""
    out = []
    for step in range(1, len(paths[0])):
        v = sorted(math.expm1(p[step]) for p in paths)
        lo, p25, p50, p75, hi = (deep._quantile(v, q) for q in (0.05, 0.25, 0.5, 0.75, 0.95))
        a, b = math.log1p(lo), math.log1p(hi)
        mid, k = (a + b) / 2, deep.BAND_CONFORMAL_SCALE
        out.append({"session": step, "p05": math.expm1(mid + k * (a - mid)), "p25": p25, "p50": p50, "p75": p75,
                    "p95": math.expm1(mid + k * (b - mid))})
    return out


def _change(now: dict, before: dict) -> dict[str, Any]:
    """score = multiplier * sum(weight * factor), so the change splits into
    factor moves at the new multiplier and the multiplier move at the old sum."""
    f0, f1 = before["final_score"], now["final_score"]
    w, m0, m1 = f1["weights"], f0["regime_multiplier"], f1["regime_multiplier"]
    delta = f1["score"] - f0["score"]
    return {"score_delta": delta, "typical_abs_delta": TYPICAL_MOVE, "notable": abs(delta) >= NOTABLE_MOVE,
            "factor_points": {k: w[k] * (f1["factors"][k] - f0["factors"][k]) * m1 for k in w},
            "market_points": sum(f0["factors"][k] * w[k] for k in w) * (m1 - m0)}


def _history(bars: list[dict], ends: list[int], reports: list[dict]) -> tuple[list[dict], dict]:
    points = []
    for e, report in zip(ends, reports):
        sim, after = report["simulation_risk"], e + FORECAST
        points.append({"last_session": bars[e]["date"], "score": report["final_score"]["score"],
                       "band_p05": sim["return_p05"], "band_p95": sim["return_p95"],
                       "realized_return": bars[after]["close"] / bars[e]["close"] - 1 if after < len(bars) else None})
    graded = [p for p in points if p["realized_return"] is not None]
    return points, {
        "graded": len(graded),
        "covered": sum(p["band_p05"] <= p["realized_return"] <= p["band_p95"] for p in graded),
        "score_return_rank_corr": context.rank_correlation(
            [p["score"] for p in graded], [p["realized_return"] for p in graded]) if len(graded) > 3 else None}


def _relative(bars: list[dict], index: list[dict], adv20_vnd: float, scale: float) -> dict[str, Any]:
    index_dates = [b["date"] for b in index]
    index_close = {b["date"]: b["close"] for b in index}
    common = [b for b in bars[-121:] if b["date"] in index_close]
    base = common[0]

    def index_at(day: str) -> float:
        return index[max(bisect_right(index_dates, day) - 1, 0)]["close"]

    ends, weeks = week_ends(bars), []
    for a, b in list(zip(ends, ends[1:]))[-TRADED_WEEKS:]:
        first, last = bars[a], bars[b]
        traded = [x["close"] * scale * x["volume"] for x in bars[a + 1: b + 1]]
        weeks.append({"last_session": last["date"], "own": last["close"] / first["close"] - 1,
                      "index": index_at(last["date"]) / index_at(first["date"]) - 1,
                      "traded_value_ratio": sum(traded) / len(traded) / adv20_vnd})
    return {"start": base["date"],
            "series": [{"date": b["date"], "own": b["close"] / base["close"] - 1,
                        "index": index_close[b["date"]] / index_close[base["date"]] - 1} for b in common],
            "weeks": weeks}


def _volatility(bars: list[dict]) -> dict[str, Any]:
    r = [math.log(b["close"] / a["close"]) for a, b in zip(bars, bars[1:])]
    n = len(bars)
    series = [{"date": bars[i]["date"], "value": deep._std(r[i - 20: i]) * math.sqrt(252)}
              for i in range(n - WINDOW + 21, n)]
    v = [x["value"] for x in series]
    return {"series": series, "median": sorted(v)[len(v) // 2], "percentile": sum(x <= v[-1] for x in v) / len(v)}


def _tidy(x: Any) -> Any:
    if isinstance(x, float):
        if not math.isfinite(x):
            raise WeeklyError("ANALYSIS_ERROR", "non-finite value")
        return round(x, 6)
    if isinstance(x, dict):
        return {k: _tidy(v) for k, v in x.items()}
    return [_tidy(v) for v in x] if isinstance(x, (list, tuple)) else x


def measure(symbol: str, exchange: str, bars: list[dict], index: list[dict],
            others: dict[str, tuple[str | None, list[dict]]]) -> tuple[dict, dict]:
    """(DeepReport at the last session, WeeklyReport).

    bars and index end at the last closed week, in provider units, ascending.
    `others` maps a symbol to (exchange, bars) for the peer comparison.
    """
    if iso_week(bars[-1]["date"]) != iso_week(index[-1]["date"]):
        raise WeeklyError("NO_SESSION_IN_WEEK", f"last session {bars[-1]['date']}")
    recent = bars[-ENGINE_BARS:]
    ends = [e for e in week_ends(recent) if e + 1 >= WINDOW][-MAX_WEEKS:]
    if len(ends) < 2:
        raise WeeklyError("INSUFFICIENT_HISTORY", f"{len(bars)} sessions")
    reports = [engine(symbol, recent[: e + 1], index, exchange) for e in ends]
    now, before = reports[-1], reports[-2]
    if now["data_quality"]["hard_fail"]:
        raise WeeklyError("DATA_QUALITY_FAIL", ",".join(d["code"] for d in now["data_quality"]["deductions"]))
    adv20 = now["liquidity"]["adv20_vnd"]
    if not adv20:
        raise WeeklyError("DATA_QUALITY_FAIL", "no trading in the last 20 sessions")
    if any(not r["simulation_risk"].get("sims") for r in reports) or "stop_atr_multiple" not in now["trade_plan"]:
        raise WeeklyError("ANALYSIS_ERROR", "simulation or trade plan unavailable")

    window, scale = recent[-WINDOW:], now["price_scale_applied"]
    closes = [b["close"] * scale for b in window]
    _, paths = deep._simulate(symbol, closes, now["modules"]["garch"], deep.PRICE_LIMITS[exchange])
    # The engine's own ATR, not the rounded one of the report.
    unit = deep.atr14(window) / window[-1]["close"]
    history, band_check = _history(recent, ends, reports)
    own, market = context.daily_returns(bars, exchange), context.daily_returns(index, None)
    peer_returns = {s: context.daily_returns(b, ex) for s, (ex, b) in others.items() if s != symbol}
    year, week = iso_week(index[-1]["date"])
    previous = before["final_score"]
    multiplier = now["final_score"]["regime_multiplier"]
    index_window = [b for b in index if b["date"] <= window[-1]["date"]]
    weekly = {
        "schema_version": 1,
        "week": f"{year}-W{week:02d}",
        "exchange": exchange,
        "previous": {"last_session": recent[ends[-2]]["date"], **{k: previous[k] for k in ("score", "rank", "regime_multiplier", "factors")}},
        "change": _change(now, before),
        "history": history,
        "band_check": band_check,
        "relative": _relative(recent, index_window, adv20, scale),
        "volatility": _volatility(recent),
        "exit": {"participation": PARTICIPATION,
                 "positions": [{"value_vnd": v, "sessions": v / (PARTICIPATION * adv20)} for v in EXIT_SIZES]},
        "cone": _cone(paths),
        "scenarios": _scenarios(_replay(symbol, exchange, window, index_window, 5 if scale != 1.0 else 2), multiplier),
        "plan_grid": _plan_grid(paths, unit, now),
        "peers": context.peers(own, market, peer_returns),
        "patterns": context.patterns(symbol, own, market, window[-1]["date"]),
    }
    weekly["narrative"] = narrate(symbol, now, weekly)
    return now, _tidy(weekly)
