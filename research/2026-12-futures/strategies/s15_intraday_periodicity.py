"""S15: Intraday periodicity (Heston, Korajczyk & Sadka 2010) adapted to VN30F1M.

For every intraday slot (15 or 30 minutes, measured open-to-open on the 5-min grid; the last slot
ends at the ATC print), the signal for day d is the mean slot return over the previous N completed
sessions. Trade sign(mean) during that slot only if the look-back t-stat |mean / (sd/sqrt(N))| > THR,
flat otherwise. Every position is opened at the slot's first bar open and closed at the next slot's
open (no overnight; the 09:00 slot is entered at the 09:00 open via a target placed on the previous
ATC bar, the 14:00/14:15 slot exits at the ATC price). Returns are point moves divided by the raw
price (invariant to the back-adjustment).
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "harness"))
import numpy as np, pandas as pd
import vnf

LABELS = ['09:00', '09:05', '09:10', '09:15', '09:20', '09:25', '09:30', '09:35', '09:40', '09:45', '09:50',
          '09:55', '10:00', '10:05', '10:10', '10:15', '10:20', '10:25', '10:30', '10:35', '10:40', '10:45',
          '10:50', '10:55', '11:00', '11:05', '11:10', '11:15', '11:20', '11:25', '13:00', '13:05', '13:10',
          '13:15', '13:20', '13:25', '13:30', '13:35', '13:40', '13:45', '13:50', '13:55', '14:00', '14:05',
          '14:10', '14:15', '14:20', '14:25']          # 48 tradable 5-min segments; segment end = next open
ALL = LABELS + ['14:45']


def _held(b, m, N, thr, fixed=None):
    """Per-day held position for each of the 48 segments (rows = sessions + next session)."""
    lab = b.index.strftime("%H:%M")
    O = pd.DataFrame({"o": b.o.values, "lab": lab, "date": b.date.values}).pivot_table(
        index="date", columns="lab", values="o").reindex(columns=ALL).ffill(axis=1)
    R = pd.DataFrame({"r": b.raw_c.values, "date": b.date.values}).groupby("date").r.first().reindex(O.index)
    seg = O.diff(axis=1).shift(-1, axis=1).iloc[:, :-1].values          # pts per segment
    ns = len(LABELS) // m
    S = np.nansum(seg.reshape(len(O), ns, m), axis=2) / R.values[:, None] * 1e4   # bps per slot
    complete = O["14:45"].notna().values & np.isfinite(S).all(1)
    S[~complete] = np.nan
    S = pd.DataFrame(S, index=O.index)
    nxt = O.index[-1] + pd.Timedelta(days=1) if len(O) else pd.Timestamp("2000-01-01")
    S.loc[nxt] = np.nan                                                    # row for the next session
    if fixed is not None:
        sig = pd.DataFrame(0.0, index=S.index, columns=S.columns)
        for k, v in fixed.items():
            sig[k] = v
    else:
        mu = S.rolling(N, min_periods=N).mean().shift(1)
        sd = S.rolling(N, min_periods=N).std().shift(1)
        t = mu / sd * np.sqrt(N)
        sig = (np.sign(mu) * (t.abs() > thr)).fillna(0.0)
    held = np.repeat(sig.values, m, axis=1)                                # sessions x 48
    return pd.DataFrame(held, index=S.index, columns=LABELS)


def make(m=6, N=60, thr=3.0, fixed=None):
    def positions(data: vnf.Data) -> pd.Series:
        b = data.bars
        H = _held(b, m, N, thr, fixed)
        lab = b.index.strftime("%H:%M").values
        dates = b.date.values
        # held position during each bar
        h = np.zeros(len(b))
        st = H.stack()
        key = pd.MultiIndex.from_arrays([pd.DatetimeIndex(dates), lab])
        h = st.reindex(key).fillna(0.0).values                             # ATC label -> 0
        # target decided at close of bar j = position held during bar j+1
        tgt = np.r_[h[1:], 0.0]
        # last bar: if it is the ATC bar, target = next session's 09:00 position
        if len(b) and b.atc.values[-1]:
            tgt[-1] = H.iloc[-1]["09:00"]
        # a bar followed by a different session's non-09:00 bar (missing data): stay flat
        nd = np.r_[dates[1:] != dates[:-1], False]
        nl = np.append(lab[1:], "")
        tgt[nd & (nl != "09:00")] = 0.0
        return pd.Series(tgt, index=b.index)
    return positions


positions = make(6, 60, 3.0)

if __name__ == "__main__":
    variants = {
        "30m_N500_t3": make(6, 500, 3.0),
        "15m_N60_t3": make(3, 60, 3.0),
        "fixed_long_13:00-13:15": make(3, 0, 0, fixed={10: 1.0}),
        "30m_N60_t0_naiveHKS": make(6, 60, 0.0),
    }
    out = vnf.run("S15", "Intraday periodicity: 30m slots, 60d look-back, |t|>3", positions,
                  meta={"family": "intraday periodicity (Heston-Korajczyk-Sadka 2010)", "year": 2010,
                        "params": {"slot_min": 30, "N": 60, "t_thr": 3.0}, "trial_count": 81},
                  variants=variants)
    print(vnf.summary_line(out))
    for k, v in out["variants"].items():
        print(k, {w: (round(v[w]["sharpe"] or 0, 2), round(v[w]["pnl_pts"] or 0, 1), v[w]["trades"]) for w in v})
