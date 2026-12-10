"""H1: overnight drift capture (14:25 open -> next 09:00 open)."""
from common import *

def build():
    e = px("14:25", "o"); c20 = px("14:20", "c")
    nxt_open = day.open.shift(-1); nxt_date = pd.Series(DAYS, index=DAYS).shift(-1)
    intr = c20 / day.open - 1
    r = adj_ret(); pc = prev_close_adj()
    today_partial = c20 / pc - 1
    trend = r.shift(1).rolling(19).sum() + today_partial
    df = pd.DataFrame(dict(e=e, x=nxt_open, xd=nxt_date, intr=intr, trend=trend))
    df["nights"] = (df.xd - df.index.to_series()).dt.days
    ok = df.e.notna() & df.x.notna() & ~EXPIRY & (day.nbars >= 40)
    return df, ok

def trades(df, mask, side):
    t = df[mask].copy()
    t["date"] = t.xd  # attribute to exit session
    t["pnl_pts"] = side * (t.x - t.e) - rt_cost(1.0) - HOLD * t.nights
    return t

if __name__ == "__main__":
    df, ok = build(); res = []
    V = {
        "O1_long_all": (ok, 1),
        "O2_long_intraneg": (ok & (df.intr < 0), 1),
        "O3_short_intrapos": (ok & (df.intr > 0), -1),
        "O4_long_trendup": (ok & (df.trend > 0), 1),
        "O5_short_trenddn": (ok & (df.trend < 0), -1),
        "O6_long_skipholiday": (ok & (df.nights <= 3), 1),
        "O7_long_weeknights": (ok & (df.nights == 1), 1),
        "O8_long_intraneg_trendup": (ok & (df.intr < 0) & (df.trend > 0), 1),
    }
    out = {}
    for nm, (m, s) in V.items():
        t = trades(df, m, s); ds = daily_series(t, DAYS); out[nm] = ds
        run("structural_H1", nm, ds, {"side": s}, t, res)
    print(table(res).to_string())
    # gross diagnostics (DEV only): mean overnight bp, by condition
    d = df[ok & (df.index < DEV_END)]
    on = (d.x / d.e - 1) * 1e4
    print("DEV overnight (14:25o->09:00o) gross bp: mean %.2f sd %.1f n %d t %.2f" % (on.mean(), on.std(), len(on), on.mean()/on.std()*np.sqrt(len(on))))
    for lab, m in [("intra<0", d.intr < 0), ("intra>0", d.intr > 0), ("trend>0", d.trend > 0), ("trend<0", d.trend < 0), ("nights==1", d.nights == 1), ("nights>=3", d.nights >= 3)]:
        z = on[m]; print(f"  {lab:10s} mean {z.mean():6.2f} bp  t {z.mean()/z.std()*np.sqrt(len(z)):5.2f} n {len(z)}")
    for a, b in [("2018", "2021"), ("2021", "2023"), ("2023", "2024-07-01")]:
        z = on[(on.index >= a) & (on.index < b)]; print(f"  sub {a}-{b}: mean {z.mean():.2f} t {z.mean()/z.std()*np.sqrt(len(z)):.2f}")
    print("mean cost per trade pts %.3f, mean entry px %.0f" % (rt_cost(1)+HOLD*d.nights.mean(), d.e.mean()))
