"""Exit grid (pre-declared, GRID_PREDECLARED.txt). Registers b..f; prints DEV only."""
from common import *
import json, pickle
P = prep(); days = P["day"].index
tb, base = baseline_series(P)
grid = [("a", dict()), ("b", dict()), ("c10", dict(k=1.0)), ("c15", dict(k=1.5)), ("d", dict()),
        ("e6", dict(N=6)), ("e12", dict(N=12)), ("f1", dict(m=1.0)), ("f2", dict(m=2.0))]
rows = []; series = {}
for nm, kw in grid:
    t = run(P, nm[0], **kw); ds = daily_series(t, days); series[nm] = (t, ds)
    if nm != "a":
        register("risk_exit", nm, ds, dict(exit=nm, **kw), AGENT)
    r = stats(nm, ds, t, base); r["hold_bars"] = float((t.xk - t.k0)[t.date < DEV_END].mean()); rows.append(r)
print(fmt(rows))
pickle.dump(series, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "exits.pkl"), "wb"))
