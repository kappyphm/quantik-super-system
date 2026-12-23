"""Ba phép đo bối cảnh của một mã: nhóm cổ phiếu cùng nhịp, giai đoạn quá khứ giống hiện tại, tính mùa vụ."""
import math
import os
import random
from pathlib import Path

from engine import deep, load

EXCHANGES = {"ACV": "UPCOM", "VGI": "UPCOM", "SHS": "HNX", "PVS": "HNX"}
PEER_WINDOW, PEERS, MIN_COMMON = 120, 5, 100
ANALOGS, GAP, HORIZON, MIN_HISTORY = 12, 20, 10, 500
SHUFFLES = 2000


def returns(symbol: str, cutoff: str) -> dict[str, float]:
    """Lợi suất ngày. Bỏ phiên vượt biên độ của sàn: đó là lỗi điều chỉnh giá hoặc phiên chào sàn."""
    bars = [b for b in load(symbol) if b["date"] <= cutoff]
    limit = 0.12 if symbol == "VNINDEX" else deep.PRICE_LIMITS[EXCHANGES.get(symbol, "HOSE")] + 0.005
    return {b["date"]: r for a, b in zip(bars, bars[1:]) if abs(r := b["close"] / a["close"] - 1) <= limit}


def corr(x: list[float], y: list[float]) -> float:
    mx, my = sum(x) / len(x), sum(y) / len(y)
    sx, sy = math.sqrt(sum((a - mx) ** 2 for a in x)), math.sqrt(sum((b - my) ** 2 for b in y))
    return sum((a - mx) * (b - my) for a, b in zip(x, y)) / (sx * sy) if sx and sy else 0.0


def residuals(own: dict, market: dict, days: list[str]) -> dict[str, float]:
    """Phần lợi suất còn lại sau khi trừ beta nhân VN-Index, ước lượng trong chính cửa sổ days."""
    d = [x for x in days if x in own and x in market]
    if len(d) < MIN_COMMON:
        return {}
    mo, mm = sum(own[x] for x in d) / len(d), sum(market[x] for x in d) / len(d)
    beta = sum((own[x] - mo) * (market[x] - mm) for x in d) / sum((market[x] - mm) ** 2 for x in d)
    return {x: own[x] - mo - beta * (market[x] - mm) for x in d}


def pair(a: dict, b: dict) -> float | None:
    d = [x for x in a if x in b]
    return corr([a[x] for x in d], [b[x] for x in d]) if len(d) >= MIN_COMMON - 10 else None


def peers(symbol: str, cutoff: str) -> dict:
    """Chọn nhóm bằng 120 phiên trước, đo lại trên 120 phiên gần nhất để không tự khớp."""
    market = returns("VNINDEX", cutoff)
    days = sorted(market)[-2 * PEER_WINDOW:]
    old, new = days[:PEER_WINDOW], days[PEER_WINDOW:]
    universe = sorted(p.stem for p in Path(os.environ["WEEKLY_DATA_DIR"]).glob("*.csv") if p.stem not in (symbol, "VNINDEX"))
    rets = {s: returns(s, cutoff) for s in [symbol, *universe]}
    e_old = {s: residuals(r, market, old) for s, r in rets.items()}
    e_new = {s: residuals(r, market, new) for s, r in rets.items()}
    rows = [(s, a, b) for s in universe if (a := pair(e_old[symbol], e_old[s])) is not None
            and (b := pair(e_new[symbol], e_new[s])) is not None]
    rows.sort(key=lambda r: -r[1])
    group = [r[0] for r in rows[:PEERS]]
    basket = {d: sum(v) / len(v) for d in new if (v := [e_new[s][d] for s in group if d in e_new[s]])}
    d = [x for x in new if x in rets[symbol]]
    market_share = corr([rets[symbol][x] for x in d], [market[x] for x in d]) ** 2
    link = pair(e_new[symbol], basket) or 0.0
    group_share = (1 - market_share) * max(link, 0.0) ** 2

    def path(series):
        total, out = 1.0, [(new[-61], 0.0)]
        for x in new[-60:]:
            total *= 1 + (series(x) or 0.0)
            out.append((x, total - 1))
        return out

    group_return = lambda x: (lambda v: sum(v) / len(v) if v else 0.0)([rets[s][x] for s in group if x in rets[s]])
    return {"universe": len(rows), "rows": rows[:10], "group": group, "link": link, "market_share": market_share,
            "group_share": group_share, "own_share": 1 - market_share - group_share,
            "own_path": path(rets[symbol].get), "group_path": path(group_return),
            "stability": corr([r[1] for r in rows], [r[2] for r in rows])}


FEATURES = ("Lợi suất 20 phiên", "Lợi suất 60 phiên", "Biến động 20 phiên", "Cách đỉnh 12 tháng", "Chênh VN-Index 20 phiên",
            "VN-Index 20 phiên")


def table(symbol: str, cutoff: str) -> tuple[list[str], list[float], list[tuple]]:
    """(ngày, giá đóng cửa quy về chuỗi lợi suất sạch, đặc trưng) cho mọi phiên đủ 252 phiên trước đó."""
    own, market = returns(symbol, cutoff), returns("VNINDEX", cutoff)
    days = sorted(set(own) & set(market))
    level, idx = [1.0], [1.0]
    for d in days:
        level.append(level[-1] * (1 + own[d]))
        idx.append(idx[-1] * (1 + market[d]))
    level, idx, rows = level[1:], idx[1:], []
    r = [own[d] for d in days]
    for i in range(len(days)):
        if i < 252:
            rows.append(None)
            continue
        r20, m20 = level[i] / level[i - 20] - 1, idx[i] / idx[i - 20] - 1
        rows.append((r20, level[i] / level[i - 60] - 1, deep._std(r[i - 19: i + 1]) * math.sqrt(252),
                     level[i] / max(level[i - 251: i + 1]) - 1, r20 - m20, m20))
    return days, level, rows


def nearest(rows: list, at: int, last: int) -> list[int]:
    """Các phiên giống phiên at nhất trong [252, last], cách nhau ít nhất GAP phiên."""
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


def analogs(symbol: str, cutoff: str) -> dict | None:
    days, level, rows = table(symbol, cutoff)
    at = len(days) - 1
    if at - 2 * HORIZON - 252 < MIN_HISTORY:
        return None
    picked = nearest(rows, at, at - 2 * HORIZON)
    base = [level[i + HORIZON] / level[i] - 1 for i in range(252, at - HORIZON + 1)]
    return {"start": days[252], "now": rows[at], "picked": [
        {"date": days[i], "features": rows[i], "path": [level[i + k] / level[i] - 1 for k in range(2 * HORIZON + 1)]} for i in picked],
        "base": sorted(base)}


def monthly(symbol: str, cutoff: str) -> dict[tuple[int, int], float]:
    """Lợi suất tháng của mã trừ VN-Index, chỉ gồm tháng đã kết thúc và đủ từ 15 phiên."""
    own, market = returns(symbol, cutoff), returns("VNINDEX", cutoff)
    out: dict[tuple[int, int], list] = {}
    for d in sorted(set(own) & set(market)):
        a = out.setdefault((int(d[:4]), int(d[5:7])), [1.0, 1.0, 0])
        a[0] *= 1 + own[d]
        a[1] *= 1 + market[d]
        a[2] += 1
    current = (int(cutoff[:4]), int(cutoff[5:7]))
    return {k: a - b for k, (a, b, n) in out.items() if n >= 15 and k != current}


def t_stats(cells: dict[tuple[int, int], float]) -> dict[int, tuple[float, float, int]]:
    """Mỗi tháng: (trung bình, t, số năm)."""
    out = {}
    for m in range(1, 13):
        v = [x for (_, k), x in cells.items() if k == m]
        if len(v) >= 4:
            mean = sum(v) / len(v)
            out[m] = (mean, mean / (math.sqrt(sum((x - mean) ** 2 for x in v) / (len(v) - 1)) / math.sqrt(len(v)) or 1.0), len(v))
    return out


def seasonality(symbol: str, cutoff: str) -> dict | None:
    cells = monthly(symbol, cutoff)
    stats = t_stats(cells)
    if len(stats) < 12:
        return None
    # Xáo nhãn tháng trong từng năm: tần suất tháng mạnh nhất do ngẫu nhiên ít nhất cũng mạnh như thật.
    rng, years, peak, hits = random.Random(symbol), {}, max(abs(s[1]) for s in stats.values()), 0
    for (y, m), v in cells.items():
        years.setdefault(y, []).append((m, v))
    for _ in range(SHUFFLES):
        fake = {}
        for y, items in years.items():
            values = [v for _, v in items]
            rng.shuffle(values)
            fake.update({(y, m): v for (m, _), v in zip(items, values)})
        hits += max(abs(s[1]) for s in t_stats(fake).values()) >= peak
    return {"cells": cells, "stats": stats, "p": (hits + 1) / (SHUFFLES + 1)}
