"""Latency (1/5/10 min on 1-min bars) and cost sensitivity (0-3 ticks), break-even slippage. DEV only printed."""
from sizing import *
from minute import *
M = mpanel(); base = series["a"][1]
W = {"orw": orw_weight(), "vt_ewma": vt_weight(sig_ew)}

def latency(t, Lm):
    out = []
    for _, r in t.iterrows():
        d = r.date
        if d not in M["ok"].index or not M["ok"][d]: out.append(r.gross); continue
        o, c = M["O"].loc[d].values, M["C"].loc[d].values
        ie = MIDX[LAB[int(r.k0)]] + Lm
        en = o[ie] if ie < len(MIN) else c[-1]
        if r.xk >= len(LAB): ex = r.exit   # scheduled 14:25 close exit: unchanged
        else:
            ix = MIDX[LAB[int(r.xk)]] + Lm; ex = o[ix] if ix < len(MIN) else c[-1]
        out.append(r.dir * (ex - en))
    return np.array(out)

rows = []; be = []
for nm in ("a", "c10"):
    t, ds = series[nm]
    for Lm in (1, 5, 10):
        g = latency(t, Lm); tt = t.assign(gross=g, pnl_pts=g - rt_cost(1.0)); s = daily_series(tt, days)
        register("risk_exec", f"{nm}_lat{Lm}", s, dict(exit=nm, latency_min=Lm), AGENT)
        rows.append(stats(f"{nm}_lat{Lm}", s, tt, base))
print("LATENCY (1-tick cost; days without 1-min data use 5-min fill):"); print(fmt(rows))

rows = []
for nm, ov in (("a", None), ("c10", None), ("c10", "orw"), ("c10", "vt_ewma"), ("a", "orw")):
    t, _ = series[nm]
    w = W[ov].reindex(t.date).values if ov else np.ones(len(t))
    dvm = (t.date < DEV_END).values
    # break-even slippage per side (ticks): sum w*gross = sum w*(2COMM + 2 s TICK)
    s_be = ((w[dvm] * t.gross.values[dvm]).sum() / w[dvm].sum() - 2 * COMM) / (2 * TICK)
    for sl in (0, 1, 2, 3):
        tt = t.assign(pnl_pts=w * (t.gross - rt_cost(sl))); s = daily_series(tt, days)
        tag = f"{nm}{'_' + ov if ov else ''}_cost{sl}"
        if sl != 1 and not (nm == "a" and ov is None): register("risk_exec", tag, s, dict(exit=nm, overlay=ov, slip=sl), AGENT)
        r = stats(tag, s, None, base); r["be_slip_ticks"] = s_be; rows.append(r)
print("COSTS:"); print(fmt(rows)[:100000])
