"""S20: Donchian channel / Turtle Trading (Dennis & Eckhardt 1983; Faith 2007) adapted to VN30F1M.

Engine (decisions at bar close, fill at next bar open by the harness):
  N        = Wilder ATR(20) of the decision bars (daily or 1H).
  entry    = close > max(high of previous ENTRY bars) -> long; close < min(low ...) -> short.
  exit     = close < min(low of previous EXIT bars) for a long (mirror for short).
  stop     = 2N from the most recent unit's entry price (checked on the close).
  pyramid  = add one unit each +0.5N in favour of the last entry, up to MAX_UNITS units.
  System-1 filter = skip a breakout if the previous breakout (shadow 1-unit trade, any direction)
             was a winner, unless the FAILSAFE (55-bar) breakout also triggers.
  unit     = 1 contract ("fixed") or min(1, median_hist(N/P) / (N/P)) ("vol", causal Turtle sizing).
Total position is capped to [-2, 2] contracts.
Daily version: daily bars via data.daily, mapped with vnf.daily_to_bars (enter at next session open).
Hourly version: 1H bars aggregated from the 5-min bars, closed at 09:55, 10:55, 11:25, 13:55 and the
14:45 ATC print; positions held overnight.
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "harness"))
import numpy as np, pandas as pd
import vnf

HOUR_END = ("09:55", "10:55", "11:25", "13:55", "14:45")


def turtle_engine(o, h, l, c, p_raw, entry=20, exit_=10, filt=True, failsafe=55, max_units=2,
                  sizing="fixed", atr_n=20, stop_n=2.0, add_n=0.5):
    n = len(c)
    pos = np.zeros(n)
    if n <= max(entry, failsafe if filt else 0, atr_n) + 1:
        return pos
    tr = np.maximum(h[1:], c[:-1]) - np.minimum(l[1:], c[:-1])
    tr = np.r_[h[0] - l[0], tr]
    N = np.full(n, np.nan)
    N[atr_n - 1] = tr[:atr_n].mean()
    for i in range(atr_n, n):
        N[i] = (N[i - 1] * (atr_n - 1) + tr[i]) / atr_n
    hs, ls = pd.Series(h), pd.Series(l)
    hiE = hs.rolling(entry).max().shift(1).values
    loE = ls.rolling(entry).min().shift(1).values
    hiX = hs.rolling(exit_).max().shift(1).values
    loX = ls.rolling(exit_).min().shift(1).values
    hiF = hs.rolling(failsafe).max().shift(1).values
    loF = ls.rolling(failsafe).min().shift(1).values
    rel = N / p_raw
    med = pd.Series(rel).expanding(min_periods=atr_n).median().values

    side, units, last_px, stop = 0, 0, 0.0, 0.0           # actual trade
    s_side, s_px, s_stop = 0, 0.0, 0.0                     # shadow 1-unit trade (filter)
    last_win = False
    unit_sz = 1.0
    start = max(entry, atr_n) + 1
    for i in range(start, n):
        Ni = N[i]
        if not np.isfinite(Ni) or Ni <= 0:
            pos[i] = pos[i - 1]
            continue
        # ---- shadow trade bookkeeping (System-1 filter)
        if s_side != 0:
            out = (s_side > 0 and (c[i] <= s_stop or c[i] < loX[i])) or \
                  (s_side < 0 and (c[i] >= s_stop or c[i] > hiX[i]))
            if out:
                last_win = (c[i] - s_px) * s_side > 0
                s_side = 0
        brk = 1 if c[i] > hiE[i] else (-1 if c[i] < loE[i] else 0)
        prev_last_win = last_win
        if s_side == 0 and brk != 0:
            s_side, s_px, s_stop = brk, c[i], c[i] - brk * stop_n * Ni
        # ---- actual trade
        if side != 0:
            out = (side > 0 and (c[i] <= stop or c[i] < loX[i])) or \
                  (side < 0 and (c[i] >= stop or c[i] > hiX[i]))
            if out:
                side, units = 0, 0
            elif units < max_units and (c[i] - last_px) * side >= add_n * Ni:
                units += 1
                last_px = c[i]
                stop = last_px - side * stop_n * Ni
        if side == 0 and brk != 0:
            take = True
            if filt and prev_last_win:
                fs = (brk > 0 and c[i] > hiF[i]) or (brk < 0 and c[i] < loF[i])
                take = bool(fs) if np.isfinite(hiF[i]) else False
            if take:
                side, units, last_px = brk, 1, c[i]
                stop = last_px - side * stop_n * Ni
                if sizing == "vol" and np.isfinite(med[i]):
                    unit_sz = float(min(1.0, med[i] / rel[i]))
                else:
                    unit_sz = 1.0
        pos[i] = np.clip(side * units * unit_sz, -2, 2)
    return pos


def hourly_bars(b: pd.DataFrame):
    """Aggregate 5-min bars into decision groups closed at HOUR_END labels; drop an unfinished group."""
    lab = b.index.strftime("%H:%M").values
    end = np.isin(lab, HOUR_END)
    gid = np.r_[0, np.cumsum(end)[:-1]]              # group id: bars after the k-th end bar
    df = pd.DataFrame({"g": gid, "o": b.o.values, "h": b.h.values, "l": b.l.values, "c": b.c.values,
                       "raw": b.raw_c.values, "i": np.arange(len(b))})
    g = df.groupby("g")
    hb = pd.DataFrame({"o": g.o.first(), "h": g.h.max(), "l": g.l.min(), "c": g.c.last(),
                       "raw": g.raw.last(), "last_i": g.i.last()})
    complete = end[hb.last_i.values]
    return hb[complete]


def make_daily(**kw):
    def positions(data: vnf.Data) -> pd.Series:
        b, d = data.bars, data.daily
        p = turtle_engine(d.o.values, d.h.values, d.l.values, d.c.values, d.raw_c.values, **kw)
        return vnf.daily_to_bars(b, pd.Series(p, index=d.index))
    return positions


def make_hourly(**kw):
    def positions(data: vnf.Data) -> pd.Series:
        b = data.bars
        hb = hourly_bars(b)
        p = turtle_engine(hb.o.values, hb.h.values, hb.l.values, hb.c.values, hb.raw.values, **kw)
        tgt = np.full(len(b), np.nan)
        tgt[hb.last_i.values] = p
        return pd.Series(tgt, index=b.index).ffill().fillna(0.0)
    return positions


# Final configuration (chosen on PRE with vnf.dev_eval, see results/S20_research.md)
FINAL = dict(kind="hourly", entry=20, exit_=10, filt=False, max_units=2, sizing="vol")


def _build(cfg):
    cfg = dict(cfg)
    kind = cfg.pop("kind")
    return make_daily(**cfg) if kind == "daily" else make_hourly(**cfg)


positions = _build(FINAL)


if __name__ == "__main__":
    variants = {
        "D_S1_20_10_filter_fixed": _build(dict(kind="daily", entry=20, exit_=10, filt=True, max_units=2, sizing="fixed")),
        "D_S2_55_20_fixed": _build(dict(kind="daily", entry=55, exit_=20, filt=False, max_units=2, sizing="fixed")),
        "H_S1_20_10_filter_vol": _build(dict(kind="hourly", entry=20, exit_=10, filt=True, max_units=2, sizing="vol")),
        "H_S2_55_20_vol": _build(dict(kind="hourly", entry=55, exit_=20, filt=False, max_units=2, sizing="vol")),
    }
    out = vnf.run("S20", "Turtle/Donchian 1H 20/10 pyramid2 vol-sized", positions, variants=variants,
                  meta={"family": "Donchian channel / Turtle", "year": 1983, "final": FINAL, "trial_count": 24})
    print(vnf.summary_line(out))
