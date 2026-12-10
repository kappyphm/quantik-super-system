"""Sizing / overlay grid (pre-declared). w_t uses information through t-1 (ORW uses 09:15 range of day t, known pre-entry)."""
from common import *
import pickle
P = prep(); day = P["day"]; days = day.index
series = pickle.load(open("exits.pkl", "rb"))

r = np.log(day.close / day.close.shift(1))
r[day.roll] = np.log(day.close / day.open)[day.roll]
r = r.fillna(0.0)

def ewma_vol(r, lam=0.94):
    v = np.empty(len(r)); v[0] = r.iloc[:20].var()
    for i in range(1, len(r)): v[i] = lam * v[i - 1] + (1 - lam) * r.iloc[i - 1] ** 2  # uses r through t-1
    return pd.Series(np.sqrt(v), r.index)

sig_ew = ewma_vol(r)                       # forecast for day t from r_{<=t-1}
sig_rv = r.rolling(20).std().shift(1)      # 20d realised through t-1

def vt_weight(sig):
    tgt = sig.expanding(60).mean().shift(1)
    return (tgt / sig).clip(upper=2.0).fillna(1.0)

def orw_weight():
    hi = P["piv"]["h"][LAB[:3]].max(axis=1); lo = P["piv"]["l"][LAB[:3]].min(axis=1); W = hi - lo
    med = W.rolling(60, min_periods=20).median().shift(1)
    return (med / W).clip(upper=2.0).fillna(1.0)

def kelly_weight(ds):
    x = ds / day.close.shift(1)            # per-unit-notional daily return of 1 contract
    mu = x.expanding(250).mean().shift(1); var = x.expanding(250).var().shift(1)
    L = (0.25 * mu / var).clip(0, 5.0)
    first = L.dropna().iloc[0]
    return L.fillna(first) * day.close.shift(1).fillna(day.open) / day.close.shift(1).fillna(day.open)  # w in leverage units

def kelly_apply(ds):
    L = kelly_weight(ds)
    # pnl = L * close_{t-1} * x_t = L * ds ; i.e. contracts proportional to L/notional*E with E fixed; express as w=L*E/notional
    # with E = constant, contracts = L*E/close_{t-1}: P&L in pts = L*E/close_{t-1}*ds. E cancels in Sharpe; set E=median close.
    E = day.close.median(); return (L * E / day.close.shift(1).fillna(day.open)), L

def ddc_weight(ds):
    S = ds.rolling(60).sum().shift(1); sd = ds.expanding(60).std().shift(1)
    return pd.Series(np.where(S < -sd * np.sqrt(60), 0.5, 1.0), days)

rv_pct = sig_rv.expanding(250).apply(lambda a: (a[:-1] < a[-1]).mean() if len(a) > 1 else np.nan, raw=True)
# rv_pct at t uses sig_rv through t (which itself is r through t-1) -> no look-ahead
shock = (r.abs().shift(1) > 0.05)
volhi = (rv_pct > 0.90)

def weights(ds):
    w = {"vt_ewma": vt_weight(sig_ew), "vt_rv20": vt_weight(sig_rv), "orw": orw_weight(),
         "kelly": kelly_apply(ds)[0], "ddc": ddc_weight(ds),
         "reg_shock": (~shock).astype(float), "reg_vol": (~volhi).astype(float), "reg": (~(shock | volhi)).astype(float)}
    return w

def evaluate(tag, ds, base, do_register=True, only=None):
    rows = [dict(stats(tag, ds, None, base), mean_w=1.0)]; out = {}
    for k, w in weights(ds).items():
        if only and k not in only: continue
        s = ds * w.reindex(days).fillna(1.0); out[k] = s
        if do_register: register("risk_size", f"{tag}_{k}", s, dict(exit=tag, overlay=k), AGENT)
        rows.append(dict(stats(f"{tag}_{k}", s, None, base), mean_w=float(dev(w).mean())))
    return rows, out

if __name__ == "__main__":
    base = series["a"][1]
    rows, out = evaluate("a", base, base)
    print(fmt(rows))
    print("DEV days skipped: shock", int(dev(shock).sum()), " volhi", int(dev(volhi).sum()))
    pickle.dump(out, open("size_a.pkl", "wb"))
