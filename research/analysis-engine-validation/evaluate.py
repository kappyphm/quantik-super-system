"""Score the engine's historical outputs: rank IC, buckets, calibration, band coverage, trade plans."""
import sys
import numpy as np, pandas as pd

P = sys.argv[1] if len(sys.argv) > 1 else "/tmp/analysis-validation-data/engine_rows.parquet"
SPLIT = pd.Timestamp("2023-01-01")
d = pd.read_parquet(P)
if "crash" in d:
    print("crashes", int(d.crash.notna().sum()))
    d = d[d.crash.isna()] if d.crash.notna().any() else d
d = d.dropna(subset=["score", "fwd_oc"])
d["ex"] = d.fwd_oc - d.groupby("t").fwd_oc.transform("mean")
print("rows", len(d), "dates", d.t.nunique(), "stocks/date", round(d.groupby("t").size().mean(), 1))


def nw_t(x, lag=2):
    x = np.asarray(x, float); x = x[np.isfinite(x)]; n = len(x)
    if n < 10: return np.nan
    e = x - x.mean(); v = e @ e / n
    for k in range(1, lag + 1): v += 2 * (1 - k / (lag + 1)) * (e[k:] @ e[:-k]) / n
    return x.mean() / np.sqrt(v / n)


def ic(col, df=d):
    s = df.groupby("t").apply(lambda g: g[col].rank().corr(g.fwd_oc.rank()) if g[col].notna().sum() > 20 and g[col].nunique() > 2 else np.nan, include_groups=False)
    s = s.dropna()
    a, b = s[s.index < SPLIT], s[s.index >= SPLIT]
    return dict(IC=s.mean(), t=nw_t(s), IC_IS=a.mean(), t_IS=nw_t(a), IC_OOS=b.mean(), t_OOS=nw_t(b), n=len(s))


d["neg_vol20"] = -d.vol20
cols = ["score", "overall_screen", "forecast", "mom", "prob_up", "arima_fc", "neg_vol20"] + [c for c in d.columns if c.startswith("f_")]
print("\n== rank IC vs 10-session forward return (entry next open) ==")
print(pd.DataFrame({c: ic(c) for c in cols}).T.round(3).to_string())

print("\n== score quintiles: mean excess 10d return vs date mean (bps) ==")
d["q"] = d.groupby("t").score.transform(lambda x: pd.qcut(x.rank(method="first"), 5, labels=False) + 1)
for per, m in (("ALL", d.t.notna()), ("IS<2023", d.t < SPLIT), ("OOS>=2023", d.t >= SPLIT)):
    print(per, (d[m].groupby("q").ex.mean() * 1e4).round(1).to_dict())

print("\n== action / rank / timing buckets (excess 10d bps, share of rows) ==")
for col in ("action", "rank", "timing", "assessment", "hmm"):
    g = d.groupby(col).agg(n=("ex", "size"), ex_bps=("ex", lambda x: x.mean() * 1e4), hit=("ex", lambda x: (x > 0).mean()))
    g["share"] = g.n / len(d)
    print(col); print(g.round(3).to_string())

print("\n== BUY_NOW by period ==")
b = d[d.action == "BUY_NOW"]
for per, m in (("IS", b.t < SPLIT), ("OOS", b.t >= SPLIT)):
    x = b[m]
    print(per, "n", len(x), "excess bps", round(x.ex.mean() * 1e4, 1) if len(x) else None, "t", round(nw_t(x.groupby("t").ex.mean()), 2) if len(x) > 10 else None)

print("\n== prob_up calibration (target: close t+10 > close t) ==")
y = (d.fwd_cc > 0).astype(float)
base = y.groupby(d.t).transform("mean")
brier = ((d.prob_up - y) ** 2).mean(); brier0 = ((y.mean() - y) ** 2).mean(); brier_d = ((base - y) ** 2).mean()
print("Brier", round(brier, 4), "base-rate Brier", round(brier0, 4), "BSS vs global base", round(1 - brier / brier0, 4), "| per-date oracle base", round(brier_d, 4))
d["pb"] = pd.qcut(d.prob_up, 10, duplicates="drop")
print(d.groupby("pb", observed=True).apply(lambda g: pd.Series({"pred": g.prob_up.mean(), "real": (g.fwd_cc > 0).mean(), "n": len(g)}), include_groups=False).round(3).to_string())
print("prob_up range", d.prob_up.quantile([.01, .5, .99]).round(3).to_dict())

print("\n== Monte Carlo 90% band coverage of 10-session close-to-close return ==")
inside = ((d.fwd_cc >= d.p05) & (d.fwd_cc <= d.p95)).mean()
print("coverage", round(inside, 4), "below p05", round((d.fwd_cc < d.p05).mean(), 4), "above p95", round((d.fwd_cc > d.p95).mean(), 4))
print("lock risk pred", round(d.lock.mean(), 4), "realised P(loss>3%)", round((d.fwd_cc < -0.03).mean(), 4))

print("\n== trade plans (R multiples over next 10 sessions, entry = close t, stop first if both hit) ==")
v = d[d.plan_valid & d.plan_r.notna()]
print("valid plans", len(v), "share", round(d.plan_valid.mean(), 4), "mean R", round(v.plan_r.mean(), 3), "hit>0", round((v.plan_r > 0).mean(), 3))
allp = d[d.plan_r.notna()]
print("all plans with levels", len(allp), "mean R", round(allp.plan_r.mean(), 3))
print("plan reasons", d.plan_reason.value_counts(normalize=True).round(3).to_dict())
print("\nregimes", d.regime.value_counts(normalize=True).round(3).to_dict())
print("score dist", d.score.describe().round(2).to_dict())
