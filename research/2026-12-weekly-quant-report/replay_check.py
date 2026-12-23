"""Kiểm chứng phép phát lại: ở mỗi tuần cũ, so điểm thật tuần sau với phân bố điểm phát lại từ 5 phiên.

Dùng: python3 replay_check.py ACV:UPCOM FPT ...
"""
import sys
from concurrent.futures import ProcessPoolExecutor

from engine import LOOKBACK, load, run, week_ends
from model import rank, replay

BLOCK_STEP, WEEKS = 6, 24


def rows(spec: str) -> list[tuple]:
    symbol, _, exchange = spec.partition(":")
    exchange = exchange or "HOSE"
    bars, index = load(symbol), load("VNINDEX")
    ends = [e for e in week_ends(bars) if e + 1 >= LOOKBACK]
    pairs = list(zip(ends, ends[1:]))
    out = []
    for a, b in pairs[:: max(len(pairs) // WEEKS, 1)]:
        def score(e):
            return run(symbol, bars[: e + 1], index, exchange)["final_score"]["score"]
        idx = [x for x in index if x["date"] <= bars[a]["date"]]
        sim = sorted(x["score"] for x in replay(symbol, exchange, bars[a + 1 - LOOKBACK: a + 1], idx, BLOCK_STEP))
        now, nxt = score(a), score(b)
        out.append((sum(s < nxt for s in sim) / len(sim), sim[len(sim) // 2] - now, nxt - now,
                    sum(rank(s) == rank(now) for s in sim) / len(sim), rank(nxt) == rank(now)))
    return out


if __name__ == "__main__":
    with ProcessPoolExecutor() as pool:
        r = [x for part in pool.map(rows, sys.argv[1:]) for x in part]
    n = len(r)
    print(f"{n} tuần; điểm thật nằm trong dải 5-95% của phát lại: {sum(0.05 <= x[0] <= 0.95 for x in r) / n:.0%}")
    print(f"vị trí trung bình của điểm thật trong phân bố: {sum(x[0] for x in r) / n:.2f} (không lệch = 0,50)")
    print(f"trung bình đổi điểm: phát lại {sum(x[1] for x in r) / n:+.1f}, thật {sum(x[2] for x in r) / n:+.1f}")
    print(f"giữ hạng: phát lại {sum(x[3] for x in r) / n:.0%}, thật {sum(x[4] for x in r) / n:.0%}")
    big = [x for x in r if x[1] >= 5]
    if big:
        print(f"khi phát lại báo tăng từ 5 điểm ({len(big)} tuần): thật {sum(x[2] for x in big) / len(big):+.1f}")
