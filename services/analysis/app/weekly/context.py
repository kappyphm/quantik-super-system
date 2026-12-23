"""Descriptive context of one symbol: symbols that move with it, past episodes
that look like now, and month-of-year effects. None of it feeds the score."""
from __future__ import annotations

import math
import random

from app.deep import PRICE_LIMITS, _std

PEER_WINDOW, GROUP_SIZE, PEER_ROWS = 120, 5, 10
MIN_COMMON = 100
MIN_PEERS = 20
ANALOGS, GAP, HORIZON, MIN_HISTORY = 12, 20, 10, 500
SHUFFLES = 2000
# An unchanged price is not a rise, whatever the last float digit says.
FLAT = 1e-9
# Widest index move kept; beyond it the bar is a data error.
INDEX_LIMIT = 0.12

Returns = dict[str, float]


def daily_returns(bars: list[dict], exchange: str | None) -> Returns:
    """Close-to-close returns by date. A move beyond the exchange limit is an
    unadjusted corporate action or a listing day, so it is dropped."""
    limit = PRICE_LIMITS[exchange] + 0.005 if exchange in PRICE_LIMITS else INDEX_LIMIT
    out = {}
    for a, b in zip(bars, bars[1:]):
        change = b["close"] / a["close"] - 1
        if abs(change) <= limit:
            out[b["date"]] = change
    return out


def correlation(x: list[float], y: list[float]) -> float:
    mx, my = sum(x) / len(x), sum(y) / len(y)
    sx = math.sqrt(sum((a - mx) ** 2 for a in x))
    sy = math.sqrt(sum((b - my) ** 2 for b in y))
    return sum((a - mx) * (b - my) for a, b in zip(x, y)) / (sx * sy) if sx and sy else 0.0


def rank_correlation(a: list[float], b: list[float]) -> float:
    def ranks(v: list[float]) -> list[float]:
        order, out, i = sorted(range(len(v)), key=v.__getitem__), [0.0] * len(v), 0
        while i < len(v):
            j = i
            while j + 1 < len(v) and v[order[j + 1]] == v[order[i]]:
                j += 1
            for k in range(i, j + 1):
                out[order[k]] = (i + j) / 2
            i = j + 1
        return out

    return correlation(ranks(a), ranks(b))


def _residuals(own: Returns, market: Returns, days: list[str]) -> Returns:
    """Return left after beta times VN-Index, both estimated inside `days`."""
    d = [x for x in days if x in own and x in market]
    if len(d) < MIN_COMMON:
        return {}
    mo, mm = sum(own[x] for x in d) / len(d), sum(market[x] for x in d) / len(d)
    spread = sum((market[x] - mm) ** 2 for x in d)
    beta = sum((own[x] - mo) * (market[x] - mm) for x in d) / spread if spread else 0.0
    return {x: own[x] - mo - beta * (market[x] - mm) for x in d}


def _pair(a: Returns, b: Returns) -> float | None:
    d = [x for x in a if x in b]
    return correlation([a[x] for x in d], [b[x] for x in d]) if len(d) >= MIN_COMMON - 10 else None


def _cumulative(days: list[str], value) -> list[float]:
    total, out = 1.0, [0.0]
    for day in days:
        total *= 1 + value(day)
        out.append(total - 1)
    return out


def peers(own: Returns, market: Returns, others: dict[str, Returns]) -> dict | None:
    """The group is chosen on the previous window and measured on the recent
    one, so its strength is not the result of picking the best fit."""
    days = sorted(market)[-2 * PEER_WINDOW:]
    if len(days) < 2 * PEER_WINDOW:
        return None
    previous, recent = days[:PEER_WINDOW], days[PEER_WINDOW:]
    own_previous, own_recent = _residuals(own, market, previous), _residuals(own, market, recent)
    recent_of, rows = {}, []
    for symbol in sorted(others):
        recent_of[symbol] = _residuals(others[symbol], market, recent)
        before = _pair(own_previous, _residuals(others[symbol], market, previous))
        after = _pair(own_recent, recent_of[symbol])
        if before is not None and after is not None:
            rows.append((symbol, before, after))
    if len(rows) < MIN_PEERS:
        return None
    rows.sort(key=lambda r: -r[1])
    group = [r[0] for r in rows[:GROUP_SIZE]]
    basket = {}
    for day in recent:
        values = [recent_of[s][day] for s in group if day in recent_of[s]]
        if values:
            basket[day] = sum(values) / len(values)
    common = [x for x in recent if x in own]
    market_share = correlation([own[x] for x in common], [market[x] for x in common]) ** 2
    link = _pair(own_recent, basket) or 0.0
    group_share = (1 - market_share) * max(link, 0.0) ** 2

    def group_return(day: str) -> float:
        values = [others[s][day] for s in group if day in others[s]]
        return sum(values) / len(values) if values else 0.0

    path = recent[-60:]
    noise = 2 / math.sqrt(PEER_WINDOW)
    return {
        "window_sessions": PEER_WINDOW,
        "universe_count": len(rows),
        "noise_level": noise,
        "group_link": link,
        "held": link > noise,
        "market_share": market_share,
        "group_share": group_share,
        "own_share": 1 - market_share - group_share,
        "members": [{"symbol": s, "in_group": s in group, "corr_previous": a, "corr_recent": b}
                    for s, a, b in rows[:PEER_ROWS]],
        "returns": [{"date": d, "own": a, "group": b} for d, a, b in zip(
            recent[-61:], _cumulative(path, lambda x: own.get(x, 0.0)), _cumulative(path, group_return))],
    }


def _feature_table(own: Returns, market: Returns) -> tuple[list[str], list[float], list[tuple | None]]:
    days = sorted(set(own) & set(market))
    level, index = [], []
    a = b = 1.0
    for d in days:
        a *= 1 + own[d]
        b *= 1 + market[d]
        level.append(a)
        index.append(b)
    r = [own[d] for d in days]
    rows: list[tuple | None] = []
    for i in range(len(days)):
        if i < 252:
            rows.append(None)
            continue
        r20, m20 = level[i] / level[i - 20] - 1, index[i] / index[i - 20] - 1
        rows.append((r20, level[i] / level[i - 60] - 1, _std(r[i - 19: i + 1]) * math.sqrt(252),
                     level[i] / max(level[i - 251: i + 1]) - 1, r20 - m20, m20))
    return days, level, rows


def _nearest(rows: list, at: int, last: int) -> list[int]:
    """Sessions in [252, last] closest to `at`, at least GAP sessions apart."""
    pool = range(252, last + 1)
    n = len(rows[at])
    mean = [sum(rows[i][k] for i in pool) / len(pool) for k in range(n)]
    sd = [math.sqrt(sum((rows[i][k] - mean[k]) ** 2 for i in pool) / len(pool)) or 1.0 for k in range(n)]
    order = sorted(pool, key=lambda i: sum(((rows[i][k] - rows[at][k]) / sd[k]) ** 2 for k in range(n)))
    picked: list[int] = []
    for i in order:
        if all(abs(i - j) >= GAP for j in picked):
            picked.append(i)
            if len(picked) == ANALOGS:
                break
    return picked


def _analogs(own: Returns, market: Returns) -> tuple[str, dict] | None:
    days, level, rows = _feature_table(own, market)
    at = len(days) - 1
    if at - 2 * HORIZON - 252 < MIN_HISTORY:
        return None
    picked = _nearest(rows, at, at - 2 * HORIZON)

    def rose(i: int) -> bool:
        return level[i + HORIZON] / level[i] - 1 > FLAT

    ahead = [rose(i) for i in range(252, at - HORIZON + 1)]
    return days[252], {
        "horizon_sessions": HORIZON,
        "up_count": sum(rose(i) for i in picked),
        "base_up_rate": sum(ahead) / len(ahead),
        "paths": [{"date": days[i], "returns": [level[i + k] / level[i] - 1 for k in range(2 * HORIZON + 1)]}
                  for i in picked],
    }


def _month_stats(cells: dict[tuple[int, int], float]) -> dict[int, tuple[float, float, int]]:
    """month -> (mean, standard error, years)."""
    out = {}
    for month in range(1, 13):
        v = [x for (_, m), x in cells.items() if m == month]
        if len(v) >= 4:
            mean = sum(v) / len(v)
            out[month] = (mean, math.sqrt(sum((x - mean) ** 2 for x in v) / (len(v) - 1) / len(v)), len(v))
    return out


def _peak(stats: dict[int, tuple[float, float, int]]) -> float:
    return max(abs(mean / se) if se else 0.0 for mean, se, _ in stats.values())


def _seasonality(symbol: str, own: Returns, market: Returns, cutoff: str) -> dict | None:
    months: dict[tuple[int, int], list] = {}
    for d in sorted(set(own) & set(market)):
        a = months.setdefault((int(d[:4]), int(d[5:7])), [1.0, 1.0, 0])
        a[0] *= 1 + own[d]
        a[1] *= 1 + market[d]
        a[2] += 1
    current = (int(cutoff[:4]), int(cutoff[5:7]))
    cells = {k: a - b for k, (a, b, n) in months.items() if n >= 15 and k != current}
    stats = _month_stats(cells)
    if len(stats) < 12:
        return None
    # Shuffle month labels within each year: how often chance alone gives a
    # strongest month at least this strong.
    rng, years, peak, hits = random.Random(symbol), {}, _peak(stats), 0
    for (year, month), value in cells.items():
        years.setdefault(year, []).append((month, value))
    for _ in range(SHUFFLES):
        fake = {}
        for year, items in years.items():
            values = [v for _, v in items]
            rng.shuffle(values)
            fake.update({(year, m): v for (m, _), v in zip(items, values)})
        hits += _peak(_month_stats(fake)) >= peak
    return {"p_value": (hits + 1) / (SHUFFLES + 1),
            "months": [{"month": m, "mean_excess": mean, "standard_error": se, "years": n}
                       for m, (mean, se, n) in stats.items()]}


def patterns(symbol: str, own: Returns, market: Returns, cutoff: str) -> dict | None:
    similar, season = _analogs(own, market), _seasonality(symbol, own, market, cutoff)
    if similar is None or season is None:
        return None
    return {"start": similar[0], "seasonality": season, "analogs": similar[1]}
