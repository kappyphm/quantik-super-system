"""H1 diagnostic (DEV only): split 14:25o->next open into 14:25o->ATC and ATC->next open, by intraday sign."""
from h1_overnight import *
df, ok = build()
df["atc"] = day.close
d = df[ok & (df.index < DEV_END)].copy()
d["a"] = (d.atc / d.e - 1) * 1e4; d["b"] = (d.x / d.atc - 1) * 1e4
for lab, m in [("all", d.intr == d.intr), ("intra>0", d.intr > 0), ("intra<0", d.intr < 0)]:
    z = d[m]; f = lambda s: f"{s.mean():6.2f} (t {s.mean()/s.std()*np.sqrt(len(s)):5.2f})"
    print(f"{lab:8s} 14:25o->ATC {f(z.a)}  ATC->open {f(z.b)}  n {len(z)}")
# by sub-period, intra>0
for a, b in [("2018", "2021"), ("2021", "2023"), ("2023", "2024-07-01")]:
    z = d[(d.index >= a) & (d.index < b)]
    for lab, m in [("intra>0", z.intr > 0), ("intra<0", z.intr < 0)]:
        s = ((z.x / z.e - 1) * 1e4)[m]; print(f"  {a}-{b} {lab}: {s.mean():6.2f} bp t {s.mean()/s.std()*np.sqrt(len(s)):5.2f}")
