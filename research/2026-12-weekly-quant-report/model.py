"""Số liệu của một kỳ báo cáo tuần. Mọi con số trên trang lấy từ dict do build() trả về."""
import math
from datetime import date, timedelta

import context
from engine import LOOKBACK, deep, load, run, week_ends

HISTORY_WEEKS = 26
# Số phiên dùng để chấm lại các tuần cũ; lịch sử dài hơn chỉ dành cho context.py.
ENGINE_BARS = 620
# Trung vị |Δđiểm| giữa hai tuần liền nhau, 18 mã, 07/2025-12/2026 (cadence.py).
TYPICAL_MOVE = 4.7
RANK_CUTS = ((80, "Rất tích cực"), (65, "Tích cực"), (50, "Trung tính"), (35, "Yếu"), (0, "Tiêu cực"))
STOPS, TARGETS = (1.0, 1.5, 2.0, 2.5, 3.0), (1.5, 2.0, 2.5, 3.0, 4.0)


def rank(score: float) -> str:
    return next(name for cut, name in RANK_CUTS if score >= cut)


def spearman(a: list[float], b: list[float]) -> float:
    def ranks(v):
        order, out, i = sorted(range(len(v)), key=v.__getitem__), [0.0] * len(v), 0
        while i < len(v):
            j = i
            while j + 1 < len(v) and v[order[j + 1]] == v[order[i]]:
                j += 1
            for k in range(i, j + 1):
                out[order[k]] = (i + j) / 2
            i = j + 1
        return out
    x, y = ranks(a), ranks(b)
    mx, my = sum(x) / len(x), sum(y) / len(y)
    sx, sy = (math.sqrt(sum((p - m) ** 2 for p in v)) for v, m in ((x, mx), (y, my)))
    return sum((p - mx) * (q - my) for p, q in zip(x, y)) / (sx * sy) if sx and sy else 0.0


def replay(symbol: str, exchange: str, window: list[dict], index: list[dict], step: int = 1) -> list[dict]:
    """Nối từng khối 5 phiên có thật trong cửa sổ vào hiện tại rồi chấm lại điểm.

    Giữ nguyên lợi suất, biên độ, khối lượng tương đối và diễn biến VN-Index cùng ngày, nên biến động và
    tương quan là của dữ liệu thật. Giá đi đều tới một mức giả định sẽ hạ biến động và đẩy điểm lên sai.
    """
    index_close = {b["date"]: b["close"] for b in index}
    days, day = [], date.fromisoformat(window[-1]["date"])
    while len(days) < 5:
        day += timedelta(days=1)
        if day.weekday() < 5:
            days.append(day.isoformat())
    volume = [b["volume"] for b in window]
    mean20 = sum(volume[-20:]) / 20
    usable = [i for i in range(20, len(window) - 4, step)
              if all(b["date"] in index_close for b in window[i - 1: i + 5]) and sum(volume[i - 20: i]) > 0]
    out = []
    for i in usable:
        own, market = list(window), list(index)
        past = sum(volume[i - 20: i]) / 20
        for k, d in enumerate(days):
            src, ref = window[i + k], window[i + k - 1]["close"]
            scale = own[-1]["close"] / ref
            o, h, l, c = (round(src[f] * scale, 2) for f in ("open", "high", "low", "close"))
            own.append({"date": d, "open": o, "high": max(o, h, l, c), "low": min(o, h, l, c), "close": c,
                        "volume": round(src["volume"] / past * mean20)})
            m = market[-1]["close"] * index_close[src["date"]] / index_close[window[i + k - 1]["date"]]
            market.append({"date": d, "open": m, "high": m, "low": m, "close": m, "volume": 1})
        final = run(symbol, own, market, exchange)["final_score"]
        out.append({"own": own[-1]["close"] / window[-1]["close"] - 1,
                    "market": market[-1]["close"] / index[-1]["close"] - 1,
                    "score": final["score"], "multiplier": final["regime_multiplier"]})
    return out


def outcomes(paths, entry, atr, k_stop, k_target):
    """(tỷ lệ chạm dừng lỗ trước, chạm mục tiêu trước, không chạm, kỳ vọng gộp theo ATR, sai số chuẩn)."""
    lo = math.log(max(entry - k_stop * atr, 0.01) / entry)
    hi = math.log((entry + k_target * atr) / entry)
    stop = target = 0
    acc = square = 0.0
    for path in paths:
        value = (math.exp(path[-1]) - 1) * entry / atr
        for step in path[1:]:
            if step >= hi:
                value, target = k_target, target + 1
                break
            if step <= lo:
                value, stop = -k_stop, stop + 1
                break
        acc += value
        square += value * value
    n = len(paths)
    error = math.sqrt(max(square / n - (acc / n) ** 2, 0.0) / n)
    return stop / n, target / n, 1 - (stop + target) / n, acc / n, error


def widen(lo: float, hi: float) -> tuple[float, float]:
    """Giãn dải p05-p95 đúng như engine làm với phiên cuối."""
    a, b = math.log1p(lo), math.log1p(hi)
    mid, k = (a + b) / 2, deep.BAND_CONFORMAL_SCALE
    return math.expm1(mid + k * (a - mid)), math.expm1(mid + k * (b - mid))


def build(symbol: str, exchange: str, cutoff: str | None = None) -> dict:
    bars, index = load(symbol), load("VNINDEX")
    if cutoff:
        bars = [b for b in bars if b["date"] <= cutoff]
    bars = bars[-ENGINE_BARS:]
    ends = [e for e in week_ends(bars) if e + 1 >= LOOKBACK]
    if len(ends) < 2:
        raise ValueError(f"{symbol}: chưa đủ {LOOKBACK} phiên cho hai kỳ tuần")
    last, bars = ends[-1], bars[: ends[-1] + 1]
    index = [b for b in index if b["date"] <= bars[-1]["date"]]
    index_close = {b["date"]: b["close"] for b in index}

    weeks = []
    for e in ends:
        d = run(symbol, bars[: e + 1], index, exchange)
        sim = d["simulation_risk"]
        weeks.append({"date": bars[e]["date"], "score": d["final_score"]["score"], "report": d,
                      "lo": sim["return_p05"], "hi": sim["return_p95"],
                      "realized": bars[e + 10]["close"] / bars[e]["close"] - 1 if e + 10 <= last else None})
    now, before = weeks[-1]["report"], weeks[-2]["report"]
    window, closes = bars[-LOOKBACK:], [b["close"] for b in bars[-LOOKBACK:]]
    close, atr = closes[-1], deep.atr14(window)

    # Phân rã thay đổi điểm: Δ = Σ w·(f1−f0)·m1 + raw0·(m1−m0).
    f0, f1 = before["final_score"], now["final_score"]
    w, m0, m1 = f1["weights"], f0["regime_multiplier"], f1["regime_multiplier"]
    raw0 = sum(f0["factors"][k] * w[k] for k in w)
    raw1 = sum(f1["factors"][k] * w[k] for k in w)
    deltas = {k: w[k] * (f1["factors"][k] - f0["factors"][k]) * m1 for k in w}
    market_delta = raw0 * (m1 - m0)
    assert abs(sum(deltas.values()) + market_delta - (f1["score"] - f0["score"])) < 0.05

    _, paths = deep._simulate(symbol, closes, now["modules"]["garch"], deep.PRICE_LIMITS[exchange])
    cone = []
    for step in range(len(paths[0])):
        v = sorted(math.expm1(p[step]) for p in paths)
        lo, p25, p50, p75, hi = (deep._quantile(v, q) for q in (0.05, 0.25, 0.5, 0.75, 0.95))
        cone.append((*widen(lo, hi), p25, p50, p75))
    sim = now["simulation_risk"]
    assert abs(cone[-1][0] - sim["return_p05"]) < 2e-4 and abs(cone[-1][1] - sim["return_p95"]) < 2e-4

    ratio = [b["close"] for b in bars]
    log_ret = [math.log(b / a) for a, b in zip(ratio, ratio[1:])]
    vol20 = [(bars[i]["date"], deep._std(log_ret[i - 20:i]) * math.sqrt(252)) for i in range(len(bars) - LOOKBACK + 21, len(bars))]
    drawdown = list(zip([b["date"] for b in window[1:]], deep._drawdowns(deep._returns(closes))))

    common = [b for b in bars[-121:] if b["date"] in index_close]
    relative = [(b["date"], b["close"] / common[0]["close"] - 1, index_close[b["date"]] / index_close[common[0]["date"]] - 1)
                for b in common]

    all_ends = week_ends(bars)
    weekly = []
    for a, b in list(zip(all_ends, all_ends[1:]))[-HISTORY_WEEKS:]:
        own = bars[b]["close"] / bars[a]["close"] - 1
        mkt = index_close[bars[b]["date"]] / index_close[bars[a]["date"]] - 1
        traded = [x["close"] * x["volume"] for x in bars[a + 1: b + 1]]
        weekly.append({"date": bars[b]["date"], "own": own, "market": mkt, "excess": own - mkt,
                       "value": sum(traded) / len(traded)})

    scenarios = replay(symbol, exchange, window, index)
    rank_probs = [(name, sum(rank(x["score"]) == name for x in scenarios) / len(scenarios)) for _, name in RANK_CUTS]

    cost_atr = now["cost"]["roundtrip_bps"] / 1e4 * close / atr
    expectancy = [[outcomes(paths, close, atr, s, t)[3] - cost_atr for t in TARGETS] for s in STOPS]
    plan = now["trade_plan"]
    best = (STOPS.index(plan["stop_atr_multiple"]), TARGETS.index(plan["target_atr_multiple"]))
    assert abs(expectancy[best[0]][best[1]] - plan["expectancy_net_atr"]) < 2e-3

    graded = [x for x in weeks if x["realized"] is not None]
    return {
        "symbol": symbol, "exchange": exchange, "date": bars[-1]["date"], "close": close, "atr": atr,
        "now": now, "score": f1["score"], "prev_score": f0["score"], "rank": rank(f1["score"]),
        "raw": raw1, "multiplier": m1, "prev_multiplier": m0, "weights": w,
        "factors": f1["factors"], "prev_factors": f0["factors"], "deltas": deltas, "market_delta": market_delta,
        "weeks": weeks[-HISTORY_WEEKS:], "all_weeks": weeks, "graded": graded,
        "covered": sum(x["lo"] <= x["realized"] <= x["hi"] for x in graded),
        "rho": spearman([x["score"] for x in graded], [x["realized"] for x in graded]) if len(graded) > 3 else 0.0,
        "relative": relative, "weekly": weekly, "vol20": vol20, "drawdown": drawdown,
        "paths": paths, "cone": cone, "terminal": now["research"]["terminal_distribution"],
        "tail": now["research"]["risk_metrics"], "scenarios": scenarios, "rank_probs": rank_probs,
        "expectancy": expectancy, "best": best, "plan": plan,
        "outcome": outcomes(paths, close, atr, plan["stop_atr_multiple"], plan["target_atr_multiple"]),
        "adv": now["liquidity"]["adv20_vnd"],
        "peers": context.peers(symbol, bars[-1]["date"]), "analogs": context.analogs(symbol, bars[-1]["date"]),
        "season": context.seasonality(symbol, bars[-1]["date"]),
    }
