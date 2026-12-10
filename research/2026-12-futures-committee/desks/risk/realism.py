"""Intrabar realism check for best exit (c10, ATR trail k=1.0) on 1-min bars. R1: 1-min close trigger, next 1-min open fill.
R2: resting stop-market at level, fill min(open, level) - 1 tick (long). Days without 1-min data fall back to 5-min result."""
from common import *
from minute import *
import pickle
P = prep(); days = P["day"].index; M = mpanel()
series = pickle.load(open("exits.pkl", "rb")); t5, ds5 = series["c10"]; base = series["a"][1]
out = {"R1": [], "R2": []}; have = []
for _, r in t5.iterrows():
    d = r.date
    if d not in M["ok"].index or not M["ok"][d]:
        out["R1"].append(r.pnl_pts); out["R2"].append(r.pnl_pts); have.append(False); continue
    have.append(True)
    o, h, l, c = (M[k].loc[d].values for k in "OHLC")
    D = 1.0 * P["atr"][d] * np.sqrt(12); s = MIDX[LAB[r.k0]]; pos = r.dir; en = r.entry
    for mode in ("R1", "R2"):
        ext = None; ex = None
        for j in range(s, len(MIN)):
            if mode == "R2" and ext is not None:
                lvl = ext - pos * D
                if (pos == 1 and l[j] <= lvl) or (pos == -1 and h[j] >= lvl):
                    ex = (min(o[j], lvl) - TICK) if pos == 1 else (max(o[j], lvl) + TICK); break
            ext = h[j] if ext is None and pos == 1 else l[j] if ext is None else (max(ext, h[j]) if pos == 1 else min(ext, l[j]))
            if mode == "R1" and j < len(MIN) - 1 and ((pos == 1 and c[j] < ext - D) or (pos == -1 and c[j] > ext + D)):
                ex = o[j + 1]; break
        if ex is None: ex = c[-1]
        out[mode].append(pos * (ex - en) - rt_cost(1.0))
t5 = t5.assign(R1=out["R1"], R2=out["R2"], have=have)
rows = []
for col in ("pnl_pts", "R1", "R2"):
    tt = t5.assign(pnl_pts=t5[col]); ds = daily_series(tt, days)
    if col != "pnl_pts": register("risk_exit", f"c10_{col}_1min", ds, dict(exit="c10", realism=col), AGENT)
    rows.append(stats(f"c10_{col}", ds, tt, base))
print(fmt(rows))
dv = t5[(t5.date < DEV_END) & t5.have]
print("DEV trades with 1-min data:", len(dv), "of", (t5.date < DEV_END).sum())
print("mean pts on those days: 5min %.3f  R1 %.3f  R2 %.3f" % (dv.pnl_pts.mean(), dv.R1.mean(), dv.R2.mean()))
pickle.dump(t5, open("c10_realism.pkl", "wb"))
