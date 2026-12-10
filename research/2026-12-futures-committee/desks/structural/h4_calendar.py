"""H4: calendar effects - DEV sub-period stability; rules registered for honesty."""
from h3_carry import position_pnl, expiries
from common import *
from scipy import stats as st

SUB = [("2018-10", "2021-01-01", "2018-20"), ("2021-01-01", "2023-01-01", "2021-22"), ("2023-01-01", "2024-07-01", "2023-24H1")]
pc = prev_close_adj()
R = pd.DataFrame(dict(cc=(day.close / pc - 1) * 1e4, on=(day.open / pc - 1) * 1e4, intra=(day.close / day.open - 1) * 1e4))
R = R[R.index < DEV_END].dropna()
E = expiries(); ds_ = pd.Series(DAYS, index=DAYS)
wk = ds_.dt.to_period("W")
exp_week = pd.Series(False, index=DAYS)
for e in E:
    exp_week |= (wk == pd.Timestamp(e).to_period("W")) & (DAYS <= e)
R["dow"] = R.index.dayofweek; R["expwk"] = exp_week.reindex(R.index)

def cell(s):
    if len(s) < 5: return "   n/a"
    t = s.mean() / s.std() * np.sqrt(len(s)); return f"{s.mean():6.1f}({t:4.1f})"

for col in ("cc", "on", "intra"):
    print(f"\n[{col}] mean bp (t) by weekday / expiry week, DEV sub-periods")
    print("period      " + "  ".join(f"{x:>11s}" for x in ["Mon", "Tue", "Wed", "Thu", "Fri", "Tue+Wed", "ExpWk", "NonExpWk"]))
    for a, b, nm in SUB + [("2018-10", "2024-07-01", "DEV all")]:
        z = R[(R.index >= a) & (R.index < b)]
        cells = [cell(z[col][z.dow == d]) for d in range(5)] + [cell(z[col][z.dow.isin([1, 2])]), cell(z[col][z.expwk]), cell(z[col][~z.expwk])]
        print(f"{nm:10s}  " + "  ".join(f"{c:>11s}" for c in cells))

# registered rules
nxt = ds_.shift(-1); nd = nxt.dt.dayofweek
rules = {
    "C1_short_monday": -1.0 * (nd == 0),
    "C2_long_tuewed": 1.0 * nd.isin([1, 2]),
    "C3_long_expweek": 1.0 * exp_week.shift(-1, fill_value=False),
}
res = []
for nm, p in rules.items():
    pnl, ntr = position_pnl(p.astype(float))
    r = run("structural_H4", nm, pnl, {}, None, res); r["n"] = ntr
    for a, b, sn in SUB:
        s = pnl[(pnl.index >= a) & (pnl.index < b)]; r["SR_" + sn] = sharpe(s.values)
print(); print(table(res).drop(columns=["exp", "win"]).to_string())
