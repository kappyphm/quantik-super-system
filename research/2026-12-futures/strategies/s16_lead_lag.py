"""S16: Lead-lag futures vs VN30 cash index (Stoll-Whaley 1990, Hasbrouck 1995).

Signal: intraday basis deviation. basis = F1M raw close - VN30 index close on the same 5-min bar
(both stamped at bar open). bdev = basis - intraday EWM(basis). A futures premium that widens
relative to its recent level (futures moving ahead of the cash index) tends to persist for the
next few minutes in the futures. z = bdev / rolling std of bdev (past bars only).
Enter long if z > K, short if z < -K, hold H bars (refreshed by new triggers), flat from 14:20.
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "harness"))
import numpy as np, pandas as pd
import vnf

P = dict(span=6, K=2.5, H=1, win=2000, start="09:20", last="14:10")  # chosen on PRE, 35 trials


def signal(data, span, win):
    b = data.bars
    i5 = data.idx5
    j = b[["raw_c", "date", "atc"]].join(i5[["c"]].rename(columns={"c": "ic"}), how="left")
    j.loc[j.atc, "ic"] = np.nan
    j["basis"] = j.raw_c - j.ic
    g = j.groupby("date").basis
    ew = g.transform(lambda s: s.ewm(span=span, min_periods=3).mean())
    bdev = j.basis - ew
    sd = bdev.rolling(win, min_periods=win // 2).std()
    return (bdev / sd).reindex(b.index)


def signal_breadth(data, span, win):
    """Breadth lead: VNINDEX 5-min return minus VN30 5-min return (bp), summed over `span` bars
    within the day, standardized by its rolling std (past bars only)."""
    b = data.bars
    j = b[["date", "atc"]].join(data.idx5[["c"]].rename(columns={"c": "ic"}), how="left") \
        .join(data.vni5[["c"]].rename(columns={"c": "vc"}), how="left")
    j.loc[j.atc, ["ic", "vc"]] = np.nan
    g = j.groupby("date")
    dv = (g.vc.pct_change(fill_method=None) - g.ic.pct_change(fill_method=None)) * 1e4
    dv = dv.groupby(j.date).transform(lambda s: s.rolling(span, min_periods=1).sum())
    sd = dv.rolling(win, min_periods=win // 2).std()
    return (dv / sd).reindex(b.index)


def make(span=12, K=2.0, H=3, win=2000, start="09:20", last="14:10", sign=1.0, size=1.0, kind="basis"):
    def positions(data):
        b = data.bars
        z = (signal(data, span, win) if kind == "basis" else signal_breadth(data, span, win)).values
        lab = b.index.strftime("%H:%M").values
        dates = b.date.values
        pos = np.zeros(len(b))
        p, left, prevd = 0.0, 0, None
        for i in range(len(b)):
            if dates[i] != prevd:
                p, left, prevd = 0.0, 0, dates[i]
            zi = z[i]
            if start <= lab[i] <= last and np.isfinite(zi) and abs(zi) > K:
                p, left = sign * np.sign(zi) * size, H
            elif left > 0:
                left -= 1
                if left == 0:
                    p = 0.0
            pos[i] = p
        return vnf.intraday_flat(b, pd.Series(pos, index=b.index), "14:20")
    return positions


positions = make(**P)

if __name__ == "__main__":
    out = vnf.run("S16", "Lead-lag basis deviation F1M vs VN30 (5m)", positions,
                  meta={"family": "lead-lag futures/index", "year": 1990, "params": P, "trials": 35},
                  variants={"basis_K3": make(span=6, K=3.0, H=1),
                            "breadth_vni_vn30_K3H6": make(span=1, K=3.0, H=6, kind="breadth")})
    print(vnf.summary_line(out))
