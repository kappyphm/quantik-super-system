"""H3: basis / term-structure carry as a daily futures position (Koijen et al. 2018)."""
from common import *

def expiries():
    out = []
    for y in range(2018, 2028):
        for mo in range(1, 13):
            e = third_thu(y, mo); s = DAYS[DAYS <= e]
            if len(s): out.append(s[-1] if e <= DAYS[-1] else e)
    return pd.DatetimeIndex(sorted(set(out)))

def taus():
    E = expiries(); t1 = []; t2 = []
    for d in DAYS:
        nx = E[E >= d]
        t1.append((nx[0] - d).days); t2.append((nx[1] - d).days)
    return pd.Series(t1, index=DAYS), pd.Series(t2, index=DAYS)

pi, _ = panel("idx")
I20 = pi["c"].reindex(index=DAYS, columns=LAB)["14:20"]
F1_20 = piv["c"]["14:20"]; F2_20 = piv2["c"]["14:20"]
tau1, tau2 = taus()

def carry_signals():
    exp = EXPIRY
    c1 = (I20 - F1_20) / F1_20 * 365 / tau1.clip(lower=1)
    c1[exp] = ((I20 - F2_20) / F2_20 * 365 / tau2)[exp]
    c2 = (F1_20 - F2_20) / F2_20 * 365 / (tau2 - tau1)
    c2[exp] = np.nan
    return c1, c2.ffill(limit=1)

def marks():
    m = px("14:25", "o").fillna(px("14:20", "c"))
    start = m.copy(); start[EXPIRY] = f2_o1425()[EXPIRY]  # after roll on expiry day, hold F2
    return m, start

def position_pnl(pos):
    """pos_t decided at 14:20 close of t, filled 14:25 open t, held to 14:25 open t+1 (P&L on t+1)."""
    m, start = marks(); pos = pos.fillna(0.0)
    seg = (m.shift(-1) - start)  # t -> t+1
    nights = (pd.Series(DAYS, index=DAYS).shift(-1) - pd.Series(DAYS, index=DAYS)).dt.days
    prev = pos.shift(1).fillna(0.0)
    trade_units = (pos - prev).abs()
    trade_units[EXPIRY] = (prev.abs() + pos.abs())[EXPIRY]  # close old contract, open F2
    cost = trade_units * rt_cost(1.0) / 2 + pos.abs() * HOLD * nights
    pnl_entry = pos * seg - cost  # dated at decision session t
    pnl = pnl_entry.shift(1).fillna(0.0)  # attribute to exit session t+1
    n_tr = int((trade_units[DAYS < DEV_END] > 0).sum())
    return pnl.fillna(0.0), n_tr

def weekly(sig):
    first = pd.Series(DAYS, index=DAYS).dt.isocalendar().week.diff().ne(0)
    s = sig.where(first); return s.ffill()

if __name__ == "__main__":
    c1, c2 = carry_signals(); res = []; extra = []
    dev = DAYS < DEV_END
    for nm, c in [("c1", c1), ("c2", c2)]:
        z = c[dev].dropna(); print(f"{nm} DEV: n {len(z)} mean {z.mean():.3f} median {z.median():.3f} frac>0 {(z>0).mean():.2f} frac|c|>5% {(z.abs()>.05).mean():.2f}")
    for nm, c in [("c1", c1), ("c2", c2)]:
        for th in (0.0, 0.05):
            for hz in ("d", "w"):
                p = np.sign(c) * (c.abs() > th)
                p[c.isna()] = 0.0
                if hz == "w": p = weekly(p)
                pnl, ntr = position_pnl(p)
                if nm == "c1": pnl[DAYS < pd.Timestamp("2020-05-12")] = 0.0
                vn = f"carry_{nm}_th{int(th*100)}_{hz}"
                r = run("structural_H3", vn, pnl, dict(sig=nm, theta=th, horizon=hz), None, res)
                pd_ = p[dev]; r["n"] = ntr; r["frac_long"] = float((pd_ > 0).mean()); r["frac_short"] = float((pd_ < 0).mean())
    print(table(res).drop(columns=["exp", "win"]).to_string())
    # predictive diagnostic: next-day roll-adjusted 14:25o->14:25o return on c (DEV, 2020-05+)
    m, start = marks(); ret = (m.shift(-1) / start - 1) * 1e4
    import statsmodels.api as sm
    for nm, c in [("c1", c1), ("c2", c2)]:
        d = pd.DataFrame(dict(y=ret, x=c)).loc[dev].dropna()
        r = sm.OLS(d.y, sm.add_constant(d.x)).fit(cov_type="HAC", cov_kwds={"maxlags": 5})
        print(f"DEV next-day ret(bp) ~ {nm}: beta {r.params.x:.2f} t {r.tvalues.x:.2f} n {len(d)}")
        y5 = ret.rolling(5).sum().shift(-4); d = pd.DataFrame(dict(y=y5, x=c)).loc[dev].dropna()
        r = sm.OLS(d.y, sm.add_constant(d.x)).fit(cov_type="HAC", cov_kwds={"maxlags": 10})
        print(f"DEV next-5d ret(bp) ~ {nm}: beta {r.params.x:.2f} t {r.tvalues.x:.2f}")
