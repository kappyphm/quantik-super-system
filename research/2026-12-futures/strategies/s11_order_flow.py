"""S11: Order-flow imbalance (OHLCV proxies) intraday continuation, flat at end of session.

Proxies (no order book available):
  BVC  (Easley-Lopez de Prado-O'Hara 2012/2016): signed vol = (2*Phi(dp/sigma)-1)*V on 5-min bars,
       sigma = std of the past 1000 5-min price changes (causal).
  Tick rule on 1-min bars (data.bars1): sign(dc) (zero -> carry previous sign) * V.
Cumulative imbalance since the open, I = sum(signed)/sum(V), scaled to z = I*sqrt(n_bars).
Signal = mean of the BVC and tick-rule z (tick-rule part dropped on days lacking 1-min data).
Enter in the direction of z when |z| > THR_IN (between START and LAST_ENTRY), exit when z
crosses back through +/-THR_OUT or at 14:20 (flat by the close, no overnight).
1-min bars are only used up to the stamp of the decision bar (bars1 stamp <= 5-min label), which is
what Data.until keeps in the look-ahead replay.
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "harness"))
import numpy as np, pandas as pd
from scipy.stats import norm
import vnf

P = dict(sig="avg", thr_in=1.0, thr_out=0.5, start="09:30", last_entry="14:00", sigma_n=1000)


def features(data: vnf.Data, sigma_n=1000) -> pd.DataFrame:
    b = data.bars
    cont = ~b.atc.values
    dp = b.c.diff()
    nd = (b.date != b.date.shift()).values
    dp[nd] = (b.c - b.o)[nd]
    sig = dp.rolling(sigma_n, min_periods=200).std().shift(1)
    bvc = (2 * norm.cdf((dp / sig).values) - 1) * b.v.values
    bvc = np.where(cont & np.isfinite(bvc), bvc, 0.0)
    vol = np.where(cont, b.v.values, 0.0)
    f = pd.DataFrame({"bvc": bvc, "v": vol, "date": b.date.values}, index=b.index)
    g = f.groupby("date")
    n = g.cumcount() + 1
    f["z_bvc"] = (g.bvc.cumsum() / g.v.cumsum().replace(0, np.nan)) * np.sqrt(n)
    # tick rule on 1-min bars
    b1 = data.bars1
    b1 = b1[~b1.atc]
    dc = b1.c.diff()
    nd1 = (b1.date != b1.date.shift()).values
    dc[nd1] = (b1.c - b1.o)[nd1]
    s = np.sign(dc).replace(0, np.nan).groupby(b1.date).ffill().fillna(0.0)
    t1 = pd.DataFrame({"ctr": (s * b1.v).groupby(b1.date).cumsum(), "cv": b1.v.groupby(b1.date).cumsum(),
                       "d1": b1.date}, index=b1.index)
    m = pd.merge_asof(pd.DataFrame({"date": b.date.values, "dt": b.index}), t1.reset_index().rename(columns={"dt": "t1"}),
                      left_on="dt", right_on="t1", direction="backward")
    okd = (m.d1.values == m.date.values)
    ratio = np.where(okd, m.ctr.values / np.where(okd, m.cv.values, 1.0), np.nan)
    f["z_tr"] = ratio * np.sqrt(n.values)
    f.loc[b.atc.values, ["z_bvc", "z_tr"]] = np.nan
    return f


def positions(data: vnf.Data, sig=None, thr_in=None, thr_out=None, start=None, last_entry=None, sigma_n=None) -> pd.Series:
    sig = sig or P["sig"]; thr_in = P["thr_in"] if thr_in is None else thr_in
    thr_out = P["thr_out"] if thr_out is None else thr_out
    start = start or P["start"]; last_entry = last_entry or P["last_entry"]; sigma_n = sigma_n or P["sigma_n"]
    b = data.bars
    f = features(data, sigma_n)
    if sig == "bvc":
        z = f.z_bvc.values
    elif sig == "tr":
        z = f.z_tr.values
    else:
        z = np.where(np.isfinite(f.z_tr.values), 0.5 * (f.z_bvc.values + f.z_tr.values), f.z_bvc.values)
    lab = b.index.strftime("%H:%M").values
    dates = b.date.values
    pos = np.zeros(len(b))
    p = 0.0
    for i in range(len(b)):
        if i == 0 or dates[i] != dates[i - 1]:
            p = 0.0
        zi = z[i]
        if lab[i] >= "14:20":
            p = 0.0
        elif np.isfinite(zi):
            if p == 0 and start <= lab[i] <= last_entry:
                if zi > thr_in:
                    p = 1.0
                elif zi < -thr_in:
                    p = -1.0
            elif p > 0 and zi < thr_out:
                p = 0.0
            elif p < 0 and zi > -thr_out:
                p = 0.0
        pos[i] = p
    out = pd.Series(pos, index=b.index)
    return vnf.intraday_flat(b, out, "14:20")


def price_momentum_control(data: vnf.Data, thr_in=1.0) -> pd.Series:
    """Control: same rules on the price-only z = (c - open)/(sigma*sqrt(n)), no volume information."""
    b = data.bars
    dp = b.c.diff()
    nd = (b.date != b.date.shift()).values
    dp[nd] = (b.c - b.o)[nd]
    sig = dp.rolling(1000, min_periods=200).std().shift(1)
    g = b.groupby("date")
    n = g.cumcount() + 1
    z = ((b.c - g.o.transform("first")) / (sig * np.sqrt(n))).values.copy()
    z[b.atc.values] = np.nan
    lab = b.index.strftime("%H:%M").values
    dates = b.date.values
    pos = np.zeros(len(b))
    p = 0
    for i in range(len(b)):
        if i == 0 or dates[i] != dates[i - 1]:
            p = 0
        zi = z[i]
        if lab[i] >= "14:20":
            p = 0
        elif np.isfinite(zi):
            if p == 0 and "09:30" <= lab[i] <= "14:00":
                p = 1 if zi > thr_in else (-1 if zi < -thr_in else 0)
            elif (p > 0 and zi < 0) or (p < 0 and zi > 0):
                p = 0
        pos[i] = p
    return vnf.intraday_flat(b, pd.Series(pos, index=b.index), "14:20")


VARIANTS = {
    "tick_rule_only_thr0.75_out0": lambda d: positions(d, sig="tr", thr_in=0.75, thr_out=0.0),
    "bvc_only_thr1.0_out0": lambda d: positions(d, sig="bvc", thr_in=1.0, thr_out=0.0),
    "price_momentum_control_thr1.0": price_momentum_control,
}

if __name__ == "__main__":
    out = vnf.run("S11", "Order-flow imbalance (BVC + 1m tick rule) intraday continuation", positions,
                  meta={"family": "order flow imbalance (Cont-Kukanov-Stoikov 2014, ELO 2012 BVC)", "params": P,
                        "trial_count": 29, "selection": "dev_eval PRE grid: sig x thr_in x thr_out x start (26) + 1 initial + 2 price-momentum controls"},
                  variants=VARIANTS)
    print(vnf.summary_line(out))
