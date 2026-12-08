"""DEV-only diagnostics for nominees (reads registered series)."""
from common import *
T = trials_matrix()
cols = ["baseline__ORB15", "structural_H1__O4_long_trendup", "structural_H1__O9_long_intrapos_POSTHOC",
        "structural_H4__C2_long_tuewed", "structural_H1__O1_long_all", "structural_H3__carry_c1_th5_d"]
M = T[cols][T.index < DEV_END]
print(M.corr().round(3).to_string())
SUB = [("2018", "2021"), ("2021", "2023"), ("2023", "2024-07-01")]
for c in cols[1:4]:
    s = M[c]; print(c, "subSR", [round(sharpe(s[(s.index >= a) & (s.index < b)].values), 2) for a, b in SUB],
                     "yrs+", int((s.groupby(s.index.year).sum() > 0).sum()), "/", s.index.year.nunique())
o = M["baseline__ORB15"]
print("ORB15 DEV SR %.2f" % sharpe(o.values))
for c in cols[1:4]:
    k = o.std() / M[c].std()
    print(f"ORB15 + vol-matched {c.split('__')[1]}: SR {sharpe((o + k * M[c]).values):.2f}")
print("ORB15+O4+C2 (vol-matched): SR %.2f" % sharpe((o + o.std()/M[cols[1]].std()*M[cols[1]] + o.std()/M[cols[3]].std()*M[cols[3]]).values))
# 2-tick cost sensitivity for O4 (one RT per trade day) and C2 (approx: count position changes)
from h1_overnight import build, trades
df, ok = build(); t = trades(df, ok & (df.trend > 0), 1); t["pnl_pts"] -= rt_cost(2) - rt_cost(1)
print("O4 @2 ticks DEV SR %.2f" % sharpe(daily_series(t, DAYS)[DAYS < DEV_END].values))
from h3_carry import position_pnl
nd = pd.Series(DAYS, index=DAYS).shift(-1).dt.day_of_week
p = 1.0 * nd.isin([1, 2]); import core
old = core.TICK
pnl1, _ = position_pnl(p)
units = (p - p.shift(1).fillna(0)).abs(); units[EXPIRY] = (p.shift(1).fillna(0).abs() + p.abs())[EXPIRY]
pnl2 = pnl1 - (units * (rt_cost(2) - rt_cost(1)) / 2).shift(1).fillna(0)
print("C2 @2 ticks DEV SR %.2f" % sharpe(pnl2[DAYS < DEV_END].values))
