"""S17: short-term mean reversion on VN30F1M.

Main: daily Internal Bar Strength (IBS = (C-L)/(H-L)) reversal, traded on the next session's
regular hours only (enter at the 09:00 open of day d+1, exit at the ATC of day d+1).
Variants: Connors RSI(2) daily (via vnf.daily_to_bars) and intraday VWAP z-score reversal.
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "harness"))
import numpy as np, pandas as pd
import vnf


def _ibs_signal(dd, lo, hi, mode):
    rng = (dd.h - dd.l)
    ibs = ((dd.c - dd.l) / rng.where(rng > 0)).fillna(0.5)
    if mode == "thr":
        s = np.where(ibs < lo, 1.0, np.where(ibs > hi, -1.0, 0.0))
    else:  # linear: +1 at ibs=0, -1 at ibs=1, dead zone inside [lo,hi]
        x = 0.5 - ibs
        s = np.where((ibs >= lo) & (ibs <= hi), 0.0, np.clip(2 * x, -1, 1))
    return pd.Series(s, index=dd.index), ibs


def next_session_hold(bars, sig, exit_label="ATC"):
    """Signal decided at day d ATC -> held on day d+1 from the 09:00 open until the exit.
    exit_label='ATC': last decision at the 14:25 bar is 0 -> filled at the ATC price of d+1.
    Otherwise flat from that label (decided at its close)."""
    dates = bars.date
    sess = pd.DatetimeIndex(dates.unique())
    s = sig.reindex(sess).fillna(0.0)
    prev = s.shift(1).fillna(0.0)                       # signal from previous session's close
    tgt = pd.Series(prev.reindex(dates).values, index=bars.index)
    lab = bars.index.strftime("%H:%M")
    atc = bars.atc.values
    if exit_label == "ATC":
        # bar before ATC of each day -> 0 (fill at ATC price); ATC bar carries the new signal
        nxt_atc = np.r_[atc[1:], False]
        tgt[nxt_atc] = 0.0
    else:
        tgt[(lab >= exit_label) & ~atc] = 0.0
    tgt[atc] = s.reindex(dates[atc]).values            # fill at 09:00 open of next session
    return tgt


def make_ibs(lo=0.2, hi=0.8, mode="thr", exit_label="ATC", size=1.0, voladj=None, filt=None):
    def fn(data):
        b = data.bars
        dd = data.daily
        sig, ibs = _ibs_signal(dd, lo, hi, mode)
        if filt == "range":  # only trade when today's range is above its 20d median (active days)
            r = (dd.h - dd.l)
            sig = sig.where(r > r.rolling(20, min_periods=10).median(), 0.0)
        if filt == "volume":  # only trade when today's volume is above its 20d median
            sig = sig.where(dd.v > dd.v.rolling(20, min_periods=10).median(), 0.0)
        if voladj:  # scale so that 20d avg range ~ voladj points per contract, cap 2
            r = (dd.h - dd.l).rolling(20, min_periods=10).mean()
            sig = sig * (voladj / r).clip(upper=2.0 / size).fillna(0.0)
        sig = (sig * size).clip(-2, 2)
        # signal for day d is only known if day d's daily row exists (complete session)
        return next_session_hold(b, sig, exit_label)
    return fn


def make_rsi2(lo=10, hi=90, trend=None):
    def fn(data):
        dd = data.daily
        c = dd.c
        dl = c.diff()
        up, dn = dl.clip(lower=0), -dl.clip(upper=0)
        rs = up.ewm(alpha=0.5, adjust=False).mean() / dn.ewm(alpha=0.5, adjust=False).mean()
        rsi = 100 - 100 / (1 + rs)
        s = pd.Series(np.where(rsi < lo, 1.0, np.where(rsi > hi, -1.0, 0.0)), index=dd.index)
        if trend:
            ma = c.rolling(trend).mean()
            s = s.where(((s > 0) & (c > ma)) | ((s < 0) & (c < ma)), 0.0)
        return vnf.daily_to_bars(data.bars, s)
    return fn


def make_vwap(z_in=2.0, z_out=0.0, win=12, start="09:30", last_entry="14:00", flat="14:20",
              volfilt=None, zmode="vwap"):
    """Intraday: z = (close - session VWAP) / rolling std of (close - VWAP) over the session so far
    (5-min bars); fade |z| > z_in, exit when z crosses z_out or at `flat`."""
    def fn(data):
        b = data.bars
        lab = b.index.strftime("%H:%M").values
        tp = (b.h + b.l + b.c) / 3
        v = b.v.replace(0, np.nan).fillna(1.0)
        g = b.date
        vwap = (tp * v).groupby(g).cumsum() / v.groupby(g).cumsum()
        dev = b.c - vwap
        # scale: rolling std of 5-min returns over past `win` days * sqrt(bars since open)
        r = b.c.diff().where(g == g.shift(1))
        sd = r.rolling(win * 54, min_periods=win * 20).std().values
        n = b.groupby(g).cumcount().values + 1
        if zmode == "vwap":      # deviation from VWAP over its own trailing std (past `win` sessions)
            dsd = dev.rolling(win * 54, min_periods=win * 20).std().values
            z = dev.values / dsd
        elif zmode == "boll":    # Bollinger z on 5-min closes, 20 bars, within session
            ma = b.c.groupby(g).transform(lambda x: x.rolling(20, min_periods=12).mean())
            s20 = b.c.groupby(g).transform(lambda x: x.rolling(20, min_periods=12).std())
            z = ((b.c - ma) / s20).values
        else:
            z = dev.values / (sd * np.sqrt(n))
        atc = b.atc.values
        dates = g.values
        pos = np.zeros(len(b))
        okvol = np.ones(len(b), bool)
        if volfilt is not None:
            dd = data.daily
            rv = (dd.h - dd.l) / dd.c
            q = rv.rolling(60, min_periods=20).rank(pct=True).shift(0)
            mp = q.reindex(pd.DatetimeIndex(dates).unique())
            # use yesterday's percentile (known)
            prevq = mp.shift(1).reindex(pd.DatetimeIndex(dates)).values
            okvol = prevq <= volfilt if volfilt > 0 else prevq >= -volfilt
            okvol = np.where(np.isnan(prevq), False, okvol)
        p = 0.0
        for i in range(len(b)):
            if i == 0 or dates[i] != dates[i - 1]:
                p = 0.0
            if atc[i] or lab[i] >= flat or not np.isfinite(z[i]):
                p = 0.0
            elif p == 0.0:
                if start <= lab[i] <= last_entry and okvol[i]:
                    if z[i] > z_in:
                        p = -1.0
                    elif z[i] < -z_in:
                        p = 1.0
            elif (p > 0 and z[i] >= z_out) or (p < 0 and z[i] <= -z_out):
                p = 0.0
            pos[i] = p
        return pd.Series(pos, index=b.index)
    return fn


# Final configuration (chosen on PRE with vnf.dev_eval only)
positions = make_ibs(0.2, 0.8, mode="thr", exit_label="ATC", filt="range")

VARIANTS = {
    "ibs_plain_0.2_0.8": make_ibs(0.2, 0.8),
    "ibs_volume_filter": make_ibs(0.2, 0.8, filt="volume"),
    "rsi2_10_90_daily": make_rsi2(10, 90),
    "vwap_z2_intraday": make_vwap(2.0, 0.0, zmode="vwap"),
}

if __name__ == "__main__":
    out = vnf.run("S17", "IBS next-session reversal, active-day filter", positions,
                  meta={"family": "short-term mean reversion (IBS / RSI2 / VWAP z)", "year": 2008,
                        "params_from": "dev_eval PRE grid, 23 configs", "trial_count": 23},
                  variants=VARIANTS)
    print(vnf.summary_line(out))
