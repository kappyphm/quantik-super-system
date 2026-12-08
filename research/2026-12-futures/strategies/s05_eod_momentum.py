"""S05: market intraday momentum at the end of the session (Baltussen, Da, Lammers & Martens 2021 JFE;
Gao, Han, Li & Zhou 2018 JFE) adapted to VN30F1M.

Signal (Baltussen form): r_ROD = close of the 13:55 bar (price at 14:00) / previous session's ATC - 1.
Decided at the close of the 13:55 bar -> filled at the 14:00 open. Position = sign(r_ROD), only when
|r_ROD| >= K * trailing mean |r_ROD| (previous LOOKBACK sessions). Exit at ATC (target 0 at the 14:25 bar
-> filled at the ATC price) or, in the 14:25 variant, target 0 at the 14:20 bar -> filled at the 14:25 open.
Optional volume condition: volume 09:00-13:55 today >= VOLK * trailing mean of the same window.
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "harness"))
import numpy as np, pandas as pd
import vnf

ENTRY_BAR = "13:55"
K = 0.75
LOOKBACK = 20
EXIT = "ATC"      # "ATC" or "1425"
VOLK = 0.75
SIGNAL = "rod"    # "rod" (prev ATC -> 14:00) or "fh" (prev ATC -> 09:30, Gao form)


def make(k=K, lookback=LOOKBACK, exit_=EXIT, volk=VOLK, signal=SIGNAL, entry_bar=ENTRY_BAR):
    last_hold = "14:25" if exit_ == "ATC" else "14:15"

    def positions(data: vnf.Data) -> pd.Series:
        b = data.bars
        lab = b.index.strftime("%H:%M").values
        c, v, atc, dates = b.c.values, b.v.values, b.atc.values, b.date.values
        pos = np.zeros(len(b))
        starts = np.r_[0, np.where(dates[1:] != dates[:-1])[0] + 1, len(b)]
        prev_atc = np.nan
        hist_r, hist_v = [], []
        for s, e in zip(starts[:-1], starts[1:]):
            L = lab[s:e]
            ie = np.where(L == entry_bar)[0]
            sig_lab = entry_bar if signal == "rod" else "09:25"
            isg = np.where(L == sig_lab)[0]
            if len(ie) and len(isg) and np.isfinite(prev_atc):
                i0 = s + ie[0]
                r = c[s + isg[0]] / prev_atc - 1
                vol_today = v[s:i0 + 1].sum()
                ok = True
                if k > 0:
                    ok = len(hist_r) >= lookback and abs(r) >= k * np.mean(np.abs(hist_r[-lookback:]))
                if ok and volk > 0:
                    ok = len(hist_v) >= lookback and vol_today >= volk * np.mean(hist_v[-lookback:])
                if ok and r != 0:
                    j = s + np.where((L >= entry_bar) & (L <= last_hold))[0]
                    pos[j] = np.sign(r)
                hist_r.append(r)
                hist_v.append(vol_today)
            ia = np.where(atc[s:e])[0]
            if len(ia):
                prev_atc = c[s + ia[0]]
        return pd.Series(pos, index=b.index)
    return positions


positions = make()

if __name__ == "__main__":
    out = vnf.run("S05", "EOD market intraday momentum (Baltussen r_ROD -> ATC)", positions,
                  meta={"family": "market intraday momentum (Gao 2018, Baltussen 2021)", "year": 2021, "params": {"K": 0.75, "LOOKBACK": 20, "EXIT": "ATC", "entry": "13:55 close"}, "trial_count": 13},
                  variants={"uncond_ATC": make(k=0.0), "k075_exit1425": make(exit_="1425"),
                            "k1_ATC": make(k=1.0), "gao_fh_ATC": make(k=0.0, signal="fh")})
    print(vnf.summary_line(out))
