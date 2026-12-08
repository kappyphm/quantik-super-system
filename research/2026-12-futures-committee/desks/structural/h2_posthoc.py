"""H2 POST-HOC: follow (not fade) basis jumps, since DEV regression shows futures continuation. Data-snooped."""
from h2_leadlag import *
res = []
for k, zs, h in [(1, 3, 1), (3, 3, 1)]:
    t = backtest(k, zs, h); t["dir"] *= -1; t["gross"] *= -1; t["pnl_pts"] = t.gross - rt_cost(1.0)
    nm = f"LLfollow_k{k}_z{zs}_h{h}_POSTHOC"; ds = daily_series(t, DAYS)
    run("structural_H2", nm, ds, dict(k=k, z=zs, h=h, posthoc=True), t, res)
print(table(res).to_string())
