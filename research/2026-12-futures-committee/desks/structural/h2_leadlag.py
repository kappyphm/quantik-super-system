"""H2: futures-index lead-lag at 5-min; fade basis jumps (futures-only trades)."""
from common import *
import statsmodels.api as sm

LL = [l for l in LAB if l >= "09:15"]
pi, _ = panel("idx")
IC = pi["c"].reindex(index=DAYS, columns=LAB)[LL]
FC = piv["c"][LL]; FO = piv["o"][LL]
valid = IC.notna().sum(axis=1) >= 40
rF = np.log(FC).diff(axis=1); rI = np.log(IC).diff(axis=1)

def signals(k):
    dB = (rF - rI).T.rolling(k).sum().T  # basis change over last k bars
    sd = dB.stack().groupby(level=0).std()  # per-session sd
    sd20 = sd.rolling(20, min_periods=15).mean().shift(1)  # prior 20 sessions only
    return dB.div(sd20, axis=0)

def backtest(k, zs, h):
    Z = signals(k); rows = []
    FOv, FCv, Zv = FO.values, FC.values, Z.values
    for i, d in enumerate(DAYS):
        if not valid[d] or np.isnan(Zv[i]).all(): continue
        j = k  # first bar with full k-bar window
        last_sig = LL.index("14:15")
        while j <= last_sig:
            z = Zv[i, j]
            if np.isfinite(z) and abs(z) > zs:
                side = -np.sign(z); en = FOv[i, j + 1]
                xj = j + 1 + h
                ex = FOv[i, xj] if xj < len(LL) else FCv[i, -1]
                if np.isfinite(en) and np.isfinite(ex):
                    rows.append((d, side, en, ex))
                j = xj; continue
            j += 1
    t = pd.DataFrame(rows, columns=["date", "dir", "entry", "exit"])
    t["pnl_pts"] = t.dir * (t.exit - t.entry) - rt_cost(1.0)
    t["gross"] = t.dir * (t.exit - t.entry)
    return t

if __name__ == "__main__":
    dev = (DAYS < DEV_END) & valid.values
    # diagnostics: next-bar futures / index returns on current-bar basis change (DEV)
    dB1 = (rF - rI)
    X = dB1.iloc[:, :-1].values[dev].ravel(); yF = rF.shift(-1, axis=1).iloc[:, :-1].values[dev].ravel()
    yI = rI.shift(-1, axis=1).iloc[:, :-1].values[dev].ravel(); xF = rF.iloc[:, :-1].values[dev].ravel()
    m = np.isfinite(X) & np.isfinite(yF) & np.isfinite(yI)
    for nm, y in [("next rF", yF), ("next rI", yI)]:
        r = sm.OLS(y[m], sm.add_constant(np.c_[X[m]])).fit(cov_type="HC1")
        print(f"DEV {nm} ~ dB(t): beta {r.params[1]:.4f} t {r.tvalues[1]:.2f}  n {m.sum()}")
    r = sm.OLS(yI[m], sm.add_constant(np.c_[xF[m], rI.iloc[:, :-1].values[dev].ravel()[m]])).fit(cov_type="HC1")
    print(f"DEV next rI ~ rF(t) + rI(t): betas {r.params[1:].round(4)} t {r.tvalues[1:].round(2)}")
    r = sm.OLS(yF[m], sm.add_constant(np.c_[xF[m], rI.iloc[:, :-1].values[dev].ravel()[m]])).fit(cov_type="HC1")
    print(f"DEV next rF ~ rF(t) + rI(t): betas {r.params[1:].round(4)} t {r.tvalues[1:].round(2)}")
    res = []
    for k in (1, 3):
        for zs in (2, 3):
            for h in (1, 3):
                nm = f"LL_k{k}_z{zs}_h{h}"; t = backtest(k, zs, h); ds = daily_series(t, DAYS)
                r = run("structural_H2", nm, ds, dict(k=k, z=zs, h=h), t, res)
                td = t[t.date < DEV_END]; r["gross_exp"] = td.gross.mean()
    print(table(res).to_string())
