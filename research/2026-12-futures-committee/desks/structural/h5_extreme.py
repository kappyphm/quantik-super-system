"""H5: behaviour after extreme / limit moves (signal at 14:20 close vs prev ATC close)."""
from common import *
pc = prev_close_adj(); c20 = px("14:20", "c"); e = px("14:25", "o")
mv = c20 / pc - 1
nxt_d = pd.Series(DAYS, index=DAYS).shift(-1)
x1 = day.open.shift(-1); x2 = day.c1425.shift(-1)
nights = (nxt_d - pd.Series(DAYS, index=DAYS)).dt.days
ok = e.notna() & ~EXPIRY
dev = DAYS < DEV_END
for X in (0.03, 0.05, 0.068):
    m = ok & (mv.abs() >= X) & dev
    print(f"DEV events |mv|>={X:.3f}: {int(m.sum())} (up {int((m & (mv>0)).sum())}, down {int((m & (mv<0)).sum())})")
res = []
for X in (0.03, 0.05):
    for wn, xx in (("W1", x1), ("W2", x2)):
        for dn, sgn in (("rev", -1), ("cont", 1)):
            m = ok & (mv.abs() >= X) & xx.notna()
            t = pd.DataFrame(dict(date=nxt_d[m], pnl_pts=(sgn * np.sign(mv) * (xx - e) - rt_cost(1.0) - HOLD * nights)[m]))
            ds = daily_series(t, DAYS); nm = f"EX_{int(X*100)}pct_{wn}_{dn}"
            run("structural_H5", nm, ds, dict(X=X, window=wn, dir=dn), t, res)
print(table(res).to_string())
m = ok & (mv.abs() >= 0.03) & dev
d = pd.DataFrame(dict(mv=mv, on=(x1 / e - 1), nd=(x2 / e - 1)))[m]
print((d * 1e2).round(2).assign(date=d.index.date).to_string())
