"""Đo mức thay đổi của báo cáo giữa hai lần chốt cách nhau 1, 2, 4 tuần.

Dùng: python3 cadence.py SYMBOL[:EXCHANGE] ...
"""
import statistics as st
import sys
from multiprocessing import Pool

from engine import LOOKBACK, load, run, week_ends


def rows(arg: str) -> list[dict]:
    symbol, _, exchange = arg.partition(":")
    bars, index = load(symbol), load("VNINDEX")
    out = []
    for i in (e for e in week_ends(bars) if e + 1 >= LOOKBACK):
        d = run(symbol, bars[: i + 1], index, exchange or "HOSE")
        sim = d["simulation_risk"]
        realized = bars[i + 10]["close"] / bars[i]["close"] - 1 if i + 10 < len(bars) else None
        out.append({"date": bars[i]["date"], "score": d["final_score"]["score"], "rank": d["final_score"]["rank"],
                    "action": d["action"]["action"], "lo": sim["return_p05"], "hi": sim["return_p95"],
                    "realized": realized})
    return out


def main() -> None:
    with Pool() as pool:
        data = dict(zip(sys.argv[1:], pool.map(rows, sys.argv[1:])))
    n = sum(map(len, data.values()))
    print(f"{len(data)} mã, {n} lần chốt tuần, {min(r[0]['date'] for r in data.values())} -> {max(r[-1]['date'] for r in data.values())}")
    for gap in (1, 2, 4):
        pairs = [(a, b) for r in data.values() for a, b in zip(r, r[gap:])]
        delta = [abs(b["score"] - a["score"]) for a, b in pairs]
        print(f"cách {gap} tuần: |Δđiểm| trung vị {st.median(delta):.1f}, "
              f"đổi hạng {sum(a['rank'] != b['rank'] for a, b in pairs) / len(pairs):.0%}, "
              f"đổi hành động {sum(a['action'] != b['action'] for a, b in pairs) / len(pairs):.0%}, "
              f"|Δđiểm|>=5: {sum(d >= 5 for d in delta) / len(delta):.0%}")
    done = [x for r in data.values() for x in r if x["realized"] is not None]
    hit = sum(x["lo"] <= x["realized"] <= x["hi"] for x in done)
    print(f"độ phủ dải 90% sau 10 phiên: {hit}/{len(done)} = {hit / len(done):.1%}")
    actions = [x["action"] for r in data.values() for x in r]
    print({a: f"{actions.count(a) / n:.0%}" for a in sorted(set(actions))})


if __name__ == "__main__":
    main()
