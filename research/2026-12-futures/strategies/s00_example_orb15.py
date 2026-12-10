"""S00 reference: ORB15 opposite-side stop (prior research baseline). Pattern for every strategy file."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "harness"))
import numpy as np, pandas as pd
import vnf

RANGE_END = "09:15"


def positions(data: vnf.Data) -> pd.Series:
    b = data.bars
    lab = b.index.strftime("%H:%M").values
    h, l, c, atc, dates = b.h.values, b.l.values, b.c.values, b.atc.values, b.date.values
    pos = np.zeros(len(b))
    starts = np.r_[0, np.where(dates[1:] != dates[:-1])[0] + 1, len(b)]
    for s, e in zip(starts[:-1], starts[1:]):
        rng = np.where(lab[s:e] < RANGE_END)[0]
        if len(rng) < 3:
            continue
        hi, lo = h[s:s + len(rng)].max(), l[s:s + len(rng)].min()
        p, done = 0, False
        for i in range(s + len(rng), e):
            if lab[i] >= "14:20" or atc[i]:
                pos[i] = 0
                continue
            if p == 0 and not done and lab[i] <= "14:15":
                p = 1 if c[i] > hi else (-1 if c[i] < lo else 0)
            elif (p == 1 and c[i] < lo) or (p == -1 and c[i] > hi):
                p, done = 0, True
            pos[i] = p
    return pd.Series(pos, index=b.index)


if __name__ == "__main__":
    out = vnf.run("S00", "ORB15 opposite-side stop (baseline)", positions,
                  meta={"family": "opening range breakout", "year": 2023, "params_from": "prior research 2026-11, fixed"})
    print(vnf.summary_line(out))
