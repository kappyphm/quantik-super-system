"""Kill/pause rule: pause day t if trailing-250-session NW t (lag 5) < 1 AND trailing-250 expectancy/trade < 0.3 pts, both through t-1.
Monitoring uses the shadow (unpaused) P&L, so the strategy can resume."""
from sizing import *
base = series["a"][1]
size_c10 = pickle.load(open("size_c10.pkl", "rb"))

def pause_flags(ds, t):
    tr = t.set_index("date").pnl_pts.reindex(days)  # NaN on no-trade days
    v = ds.values; e = tr.values; f = np.zeros(len(v), bool); tt = np.full(len(v), np.nan); ee = np.full(len(v), np.nan)
    for i in range(250, len(v)):
        w = v[i - 250:i]; tt[i] = nw_t(w); ee[i] = np.nanmean(e[i - 250:i]); f[i] = tt[i] < 1 and ee[i] < 0.3
    return pd.Series(f, days), pd.Series(tt, days), pd.Series(ee, days)

rows = []
for nm, ds, t in (("a", base, series["a"][0]), ("c10", series["c10"][1], series["c10"][0]),
                  ("c10_orw", size_c10["orw"], series["c10"][0])):
    f, tt, ee = pause_flags(ds, t)
    s = ds.where(~f, 0.0)
    register("risk_decay", f"{nm}_pause250", s, dict(base=nm, rule="nwt250<1 & exp250<0.3"), AGENT)
    fd = dev(f); ep = (fd.astype(int).diff() == 1).sum() + int(fd.iloc[0])
    r = stats(f"{nm}_pause", s, None, base); r.update(paused_days=int(fd.sum()), episodes=int(ep),
        pnl_forgone=float(dev(ds)[fd].sum()), min_t250=float(dev(tt).min()), min_exp250=float(dev(ee).min()))
    rows.append(stats(nm, ds, None, base)); rows.append(r)
print(fmt(rows))
