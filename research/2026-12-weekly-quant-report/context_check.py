"""Kiểm chứng ngoài mẫu cho context.py. Dùng: python3 context_check.py SYMBOL [SYMBOL...] (cần lịch sử từ 2013)."""
import sys
from concurrent.futures import ProcessPoolExecutor

from context import ANALOGS, HORIZON, MIN_HISTORY, corr, monthly, nearest, peers, seasonality, t_stats, table
from model import spearman

CUTOFF, STEP = "2026-12-18", 20


def check(symbol: str) -> dict:
    days, level, rows = table(symbol, CUTOFF)
    out = []
    for at in range(252 + MIN_HISTORY, len(days) - HORIZON, STEP):
        picked = nearest(rows, at, at - HORIZON)
        after = sorted(level[i + HORIZON] / level[i] - 1 for i in picked)
        base = [level[i + HORIZON] / level[i] - 1 for i in range(252, at - HORIZON + 1)]
        spread = after[-3] - after[2]
        out.append((sum(after) / len(after), spread, rows[at][2], sum(x > 0 for x in base) / len(base),
                    sum(x > 0 for x in after) / len(after), level[at + HORIZON] / level[at] - 1, after[0], after[-1]))
    cells = monthly(symbol, CUTOFF)
    years = sorted({y for y, _ in cells})
    mid = years[len(years) // 2]
    a, b = (t_stats({k: v for k, v in cells.items() if (k[0] < mid) == early}) for early in (True, False))
    both = [m for m in a if m in b]
    half = spearman([a[m][0] for m in both], [b[m][0] for m in both]) if len(both) > 5 else None
    s, p = seasonality(symbol, CUTOFF), peers(symbol, CUTOFF)
    return {"symbol": symbol, "rows": out, "half": half, "p": s and s["p"], "stability": p["stability"], "group": p["group"],
            "link": p["link"], "shares": (p["market_share"], p["group_share"], p["own_share"]), "universe": p["universe"]}


if __name__ == "__main__":
    with ProcessPoolExecutor() as pool:
        res = list(pool.map(check, sys.argv[1:]))
    pooled = []
    for r in res:
        x = r["rows"]
        real = [v[5] for v in x]
        pooled += x
        print(f"{r['symbol']}: n={len(x)} tương tự-hướng rho={spearman([v[0] for v in x], real):+.2f}  tương tự-độ rộng rho="
              f"{spearman([v[1] for v in x], [abs(v) for v in real]):+.2f} (biến động 20 phiên {spearman([v[2] for v in x], [abs(v) for v in real]):+.2f})  "
              f"mùa vụ p={r['p']:.2f} nửa đầu/sau rho={r['half'] if r['half'] is None else round(r['half'], 2)}  "
              f"nhóm {r['group']} link={r['link']:.2f} ổn định={r['stability']:.2f} tỷ trọng={[round(v, 2) for v in r['shares']]} ({r['universe']} mã)")
    n = len(pooled)
    brier = lambda k: sum((v[k] - (v[5] > 0)) ** 2 for v in pooled) / n
    print(f"gộp n={n}: Brier tương tự {brier(4):.4f}, tỷ lệ nền {brier(3):.4f}; trong khoảng min-max của {ANALOGS} lần: "
          f"{sum(v[6] <= v[5] <= v[7] for v in pooled) / n:.0%} (kỳ vọng {(ANALOGS - 1) / (ANALOGS + 1):.0%})")
