"""S12: cross-market lead-lag (US -> VN30F1M) via the overnight US risk signal.

External data: CBOE VIX daily close (ext_VIX_1D.csv, source github.com/datasets/finance-vix, CBOE data).
S&P 500 / Nikkei / KOSPI daily feeds are not reachable from this environment (proxy blocks Yahoo,
stooq, FRED, MSN), so the US overnight return is proxied by s = -dlog(VIX close).

Timing: VIX close for US date D (16:15 ET) is stamped available at D + 1 day 05:00 ICT (after the US
close in both DST regimes). Signal of VN session T = sum of s over VIX rows that became available after
the previous VN session's ATC and no later than 09:00 of T. The VN open already prices most of s, so the
rule trades the LAGGED diffusion: target decided at the ATC of T, held through session T+1.
External rows are truncated inside positions() at data.bars.index[-1] so check_lookahead is meaningful.
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "harness"))
import numpy as np, pandas as pd
import vnf

_EXT = {}


def _vix():
    if "vix" not in _EXT:
        v = pd.read_csv(os.path.join(vnf.DATA_DIR, "ext_VIX_1D.csv"), parse_dates=["DATE"]).set_index("DATE").CLOSE
        v = v[v > 0].sort_index()
        s = -np.log(v).diff().dropna()
        s.index = s.index + pd.Timedelta(days=1, hours=5)  # availability time in ICT
        _EXT["vix"] = s
    return _EXT["vix"]


def session_signal(data, sessions):
    s = _vix()
    s = s[s.index <= data.bars.index[-1]]          # never use external rows after the cut
    out = np.zeros(len(sessions))
    av = s.index.values
    for i, T in enumerate(sessions):
        lo = sessions[i - 1] + pd.Timedelta(hours=14, minutes=45) if i else T - pd.Timedelta(days=4)
        hi = T + pd.Timedelta(hours=9)
        a, b = np.searchsorted(av, np.datetime64(lo), "right"), np.searchsorted(av, np.datetime64(hi), "right")
        out[i] = s.values[a:b].sum()
    return pd.Series(out, index=sessions)


def make(mode="sign", k_ret=0.0, thr=0.0, cap=1.0, min_hist=120):
    def positions(data: vnf.Data) -> pd.Series:
        b = data.bars
        d = data.daily                                   # completed sessions only
        if len(d) < 5:
            return pd.Series(0.0, index=b.index)
        sess = d.index
        sig = session_signal(data, sess)
        ret = d.c.diff() / d.c.shift()
        zs = sig / sig.expanding(min_hist).std()
        zr = ret / ret.expanding(min_hist).std()
        z = (zs - k_ret * zr).fillna(0.0)
        if mode == "sign":
            p = np.sign(z) * (z.abs() > thr)
        else:  # linear, capped
            p = (z / 2.0).clip(-cap, cap) * (z.abs() > thr)
        p[zs.isna()] = 0.0
        return vnf.daily_to_bars(b, p.astype(float))
    return positions


CONFIG = dict(mode="sign", k_ret=0.5, thr=0.5)
positions = make(**CONFIG)

if __name__ == "__main__":
    out = vnf.run("S12", "US overnight (VIX) lead -> VN30F1M next-session", positions,
                  meta={"family": "cross-market lead-lag", "year": 2013, "config": CONFIG,
                        "ext_data": "CBOE VIX daily via github.com/datasets/finance-vix", "trials": 14},
                  variants={"sign_k0_thr0.5": make("sign", 0.0, 0.5), "lin_k0.5_thr0.5": make("lin", 0.5, 0.5),
                            "sign_k0.5_thr0": make("sign", 0.5, 0.0)})
    print(vnf.summary_line(out))
