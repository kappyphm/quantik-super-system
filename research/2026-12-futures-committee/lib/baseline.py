"""Baseline: in-house ORB15 (opposite-side close stop, flat 14:25). Must reproduce Sharpe ~1.7 (1 tick)."""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
import numpy as np, pandas as pd
from core import *

def orb(piv, day, nb=3, slip=1.0, last_entry="14:15"):
    O, H, L, C = (piv[k].ffill(axis=1) for k in "ohlc")
    O = piv["o"].fillna(C.shift(1, axis=1)).fillna(C)
    rows = []
    for d in day.index:
        if day.nbars[d] < 40: continue
        o, h, l, c = O.loc[d].values, H.loc[d].values, L.loc[d].values, C.loc[d].values
        if np.isnan(h[:nb]).any(): continue
        hi, lo = np.nanmax(h[:nb]), np.nanmin(l[:nb]); pos = 0; en = None
        for k in range(nb, len(LAB) - 1):
            if pos == 0:
                if LAB[k] > last_entry: break
                pos = 1 if c[k] > hi else -1 if c[k] < lo else 0
                if pos: en = o[k + 1]
            elif (pos == 1 and c[k] < lo) or (pos == -1 and c[k] > hi):
                rows.append((d, pos, en, o[k + 1])); pos = 9; break
        if pos in (1, -1): rows.append((d, pos, en, c[-1]))
    t = pd.DataFrame(rows, columns=["date", "dir", "entry", "exit"])
    t["pnl_pts"] = t.dir * (t.exit - t.entry) - rt_cost(slip)
    return t

if __name__ == "__main__":
    piv, day = panel("f1")
    for nb, nm in [(3, "ORB15"), (6, "ORB30")]:
        t = orb(piv, day, nb); ds = daily_series(t, day.index)
        register("baseline", nm, ds, {"nb": nb}, "orchestrator")
        r = report(nm, ds, t); print(json.dumps({k: (round(v, 3) if isinstance(v, float) else v) for k, v in r.items()}))
