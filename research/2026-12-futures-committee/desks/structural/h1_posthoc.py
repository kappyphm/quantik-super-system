"""H1 POST-HOC variants (added after seeing O2/O3 diagnostics: overnight continues intraday sign). Flagged as data-snooped."""
from h1_overnight import *
df, ok = build(); res = []
t9 = trades(df, ok & (df.intr > 0), 1)
t10 = pd.concat([t9, trades(df, ok & (df.intr < 0), -1)])
for nm, t in [("O9_long_intrapos_POSTHOC", t9), ("O10_intrasign_ls_POSTHOC", t10)]:
    ds = daily_series(t, DAYS); run("structural_H1", nm, ds, {"posthoc": True}, t, res)
print(table(res).to_string())
# corr with ORB15 when attributed to entry session instead of exit
t = t9.copy(); t["date"] = t.index; ds = daily_series(t, DAYS); d = ds[ds.index < DEV_END]
print("O9 corr with same-entry-day ORB15: %.3f" % np.corrcoef(d, orb15().reindex(d.index))[0, 1])
d9 = daily_series(t9, DAYS); m = d9.index < DEV_END
for a, b in [("2018", "2021"), ("2021", "2023"), ("2023", "2024-07-01")]:
    s = d9[(d9.index >= a) & (d9.index < b)]; print(f" O9 SR {a}-{b}: {sharpe(s.values):.2f}")
print("O9 cost sens (2 ticks): SR %.2f" % sharpe((d9 - (d9 != 0) * (rt_cost(2) - rt_cost(1)))[m].values))
