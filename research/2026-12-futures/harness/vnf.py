"""Shared VN30F backtest harness.

Every strategy is a function ``positions(data: Data) -> pd.Series`` that returns, for every bar of
``data.bars`` (5-minute VN30F1M, continuous, back-adjusted), the TARGET position in contracts
decided at the CLOSE of that bar. The harness fills it at the OPEN of the next bar.
The strategy may only use the frames inside ``data`` (they are truncated together by
``Data.until`` so the look-ahead check can replay any cut-off).

Windows (fixed for all strategies):
  PRE   : start .. 2026-05-29   (design / parameter choice / training)
  OOS6  : 2026-06-01 .. last    (continuous 6-month simulation, the headline)
  OOS3  : 2026-09-01 .. last    (last 3 months)
"""
from __future__ import annotations
import json, os, math
import numpy as np, pandas as pd
from scipy import stats as st

DATA_DIR = os.environ.get("VN_DATA_DIR", "/tmp/claude-0/s/056851791734/scratchpad/data")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULTS = os.path.join(ROOT, "results")

OOS_START = pd.Timestamp("2026-06-01")
OOS3_START = pd.Timestamp("2026-09-01")
TICK = 0.1                 # index points
FEE_SIDE = 0.057           # 5,700 VND per side (broker 3,000 + exchange 2,700); 1 pt = 100,000 VND
NIGHT_FEE = 0.0255         # VSDC 2,550 VND per contract per calendar night held
MULT = 100_000             # VND per index point
MARGIN = 0.20              # margin as fraction of notional (approx.)
ATC_LABEL = "14:45"


# ----------------------------------------------------------------------------- loading
def _read(sym, res):
    d = pd.read_csv(f"{DATA_DIR}/{sym}_{res}.csv")
    d["dt"] = pd.to_datetime(d.t, unit="s") + pd.Timedelta(hours=7)
    return d.drop(columns="t").set_index("dt").sort_index()


def _third_thursday(y, m):
    d = pd.date_range(f"{y}-{m:02d}-01", periods=31, freq="D")
    d = d[d.month == m]
    return d[d.dayofweek == 3][2]


def _daily_frame(sym):
    d = _read(sym, "1D")
    d.index = d.index.normalize()
    return d[~d.index.duplicated(keep="last")]


def roll_days(sessions: pd.DatetimeIndex) -> pd.DatetimeIndex:
    """First session after each 3rd-Thursday expiry (F1M switches contract there)."""
    out = []
    for y in range(sessions[0].year, sessions[-1].year + 1):
        for m in range(1, 13):
            e = _third_thursday(y, m)
            nxt = sessions[sessions > e]
            if len(nxt) and sessions[0] <= e:
                out.append(nxt[0])
    return pd.DatetimeIndex(sorted(set(out)))


def build_futures(res="5"):
    """Continuous back-adjusted VN30F1M bars at resolution res (minutes as str).

    Columns: o,h,l,c,v (adjusted), raw_c (unadjusted close), date (session), atc (True for the
    14:45 closing-auction print, o=h=l=c=ATC price), roll (True on bars of a roll day).
    """
    b = _read("VN30F1M", res)
    lab = b.index.strftime("%H:%M")
    keep = (lab >= "09:00") & ((lab <= "14:25") | (lab == ATC_LABEL)) & ~np.isin(lab, ["11:30", "12:55"])
    b = b[keep].copy()
    b = b[b.c > 0]
    b["date"] = b.index.normalize()
    b["atc"] = b.index.strftime("%H:%M") == ATC_LABEL
    b.loc[b.atc, ["o", "h", "l"]] = np.c_[b.loc[b.atc, "c"], b.loc[b.atc, "c"], b.loc[b.atc, "c"]]
    sessions = pd.DatetimeIndex(sorted(b.date.unique()))
    f1d = _daily_frame("VN30F1M").c.reindex(sessions)
    f2d = _daily_frame("VN30F2M").c.reindex(sessions)
    rd = roll_days(sessions)
    adj = pd.Series(0.0, index=sessions)
    for r in rd:
        prev = sessions[sessions < r]
        if not len(prev):
            continue
        p = prev[-1]
        gap = f2d.get(p, np.nan) - f1d.get(p, np.nan)
        if np.isfinite(gap):
            adj[sessions < r] += gap
    b["raw_c"] = b.c
    a = adj.reindex(b.date).values
    for k in "ohlc":
        b[k] = b[k] + a
    b["roll"] = b.date.isin(rd)
    return b


def build_daily_from_bars(bars: pd.DataFrame) -> pd.DataFrame:
    g = bars.groupby("date")
    d = pd.DataFrame({"o": g.o.first(), "h": g.h.max(), "l": g.l.min(), "c": g.c.last(),
                      "v": g.v.sum(), "raw_c": g.raw_c.last(), "roll": g.roll.first()})
    return d


class Data:
    """Bundle of aligned frames. All frames are indexed by bar END-availability time (ICT).

    bars    : 5-min VN30F1M continuous (see build_futures)
    bars1   : 1-min VN30F1M continuous (lazy)
    bars15  : 15-min VN30F1M continuous (lazy)
    f2      : 5-min VN30F2M raw
    idx5    : 5-min VN30 index;   idx1: 1-min VN30 index (lazy)
    vni5    : 5-min VNINDEX
    daily   : daily VN30F1M built from bars (index = session date)
    idx_d   : daily VN30 index, vni_d: daily VNINDEX (index = date, available after 14:45 that day)
    idx_d_long / vni_d_long: same, with history back to 2020-05 (VN30) / 2000 (VNINDEX) (for training long-horizon rules)
    stocks_d: dict sym -> daily OHLCV of VN30 constituents; stocks5: dict sym -> 5-min (lazy)
    """

    def __init__(self, frames=None, cut=None):
        self._f = frames if frames is not None else {}
        self.cut = cut

    # lazily loaded raw frames
    @staticmethod
    def load() -> "Data":
        return Data({})

    def _raw(self, key):
        if key not in self._f:
            if key == "bars":
                self._f[key] = build_futures("5")
            elif key == "bars1":
                self._f[key] = build_futures("1")
            elif key == "bars15":
                self._f[key] = build_futures("15")
            elif key == "f2":
                self._f[key] = _read("VN30F2M", "5")
            elif key == "idx5":
                self._f[key] = _read("VN30", "5")
            elif key == "idx1":
                self._f[key] = _read("VN30", "1")
            elif key == "vni5":
                self._f[key] = _read("VNINDEX", "5")
            elif key == "idx_d":
                self._f[key] = _daily_frame("VN30")
            elif key == "vni_d":
                self._f[key] = _daily_frame("VNINDEX")
            elif key == "idx_d_long":
                self._f[key] = _daily_frame("VN30_long")
            elif key == "vni_d_long":
                self._f[key] = _daily_frame("VNINDEX_long")
            elif key == "stocks_d":
                from fetch import VN30
                self._f[key] = {s: _daily_frame(s) for s in VN30 if os.path.exists(f"{DATA_DIR}/{s}_1D.csv")}
            elif key == "stocks5":
                from fetch import VN30
                self._f[key] = {s: _read(s, "5") for s in VN30 if os.path.exists(f"{DATA_DIR}/{s}_5.csv")}
            else:
                raise KeyError(key)
        return self._f[key]

    def _trunc(self, df, daily=False):
        if self.cut is None:
            return df
        if daily:  # a daily row of date D is known only after the 14:45 ATC of D
            return df[df.index + pd.Timedelta(hours=14, minutes=45) <= self.cut]
        return df[df.index <= self.cut]  # intraday bars are stamped at bar open; bar must have closed

    def _get(self, key, daily=False):
        f = self._raw(key)
        if isinstance(f, dict):
            return {k: self._trunc(v, daily) for k, v in f.items()}
        return self._trunc(f, daily)

    bars = property(lambda s: s._get("bars"))
    bars1 = property(lambda s: s._get("bars1"))
    bars15 = property(lambda s: s._get("bars15"))
    f2 = property(lambda s: s._get("f2"))
    idx5 = property(lambda s: s._get("idx5"))
    idx1 = property(lambda s: s._get("idx1"))
    vni5 = property(lambda s: s._get("vni5"))
    idx_d = property(lambda s: s._get("idx_d", True))
    vni_d = property(lambda s: s._get("vni_d", True))
    idx_d_long = property(lambda s: s._get("idx_d_long", True))   # VN30 daily (DNSE history starts 2020-05)
    vni_d_long = property(lambda s: s._get("vni_d_long", True))   # VNINDEX daily since 2000
    stocks_d = property(lambda s: s._get("stocks_d", True))
    stocks5 = property(lambda s: s._get("stocks5"))

    @property
    def daily(self):
        """Daily VN30F1M from completed sessions only (a partial last session is dropped)."""
        b = self.bars
        d = build_daily_from_bars(b)
        if self.cut is not None and len(d):
            last = d.index[-1]
            if not b[b.date == last].atc.any():
                d = d.iloc[:-1]
        return d

    def until(self, cut) -> "Data":
        return Data(self._f, pd.Timestamp(cut))


# Note on bar timestamps: DNSE stamps a bar at its OPEN time. A 5-min bar stamped 10:00 closes at
# 10:05. The truncation in Data.until(cut) keeps bars with stamp <= cut, i.e. the bar that OPENED at
# cut is included as the last known (closed) bar. The look-ahead check compares targets for all bars
# up to and including the cut bar: a decision at the close of bar i may use bar i but nothing later.


# ----------------------------------------------------------------------------- helpers for strategies
def daily_to_bars(bars: pd.DataFrame, daily_pos: pd.Series) -> pd.Series:
    """Map a daily target (decided with info through close/ATC of day d) to bar targets.

    The target for day d is placed on the ATC bar of day d, so it is filled at the OPEN of the
    first bar of day d+1, and held through day d+1 (until the next ATC decision).
    """
    dp = daily_pos.reindex(bars.date.unique()).ffill().fillna(0.0)
    prev = dp.shift(1).fillna(0.0)
    tgt = pd.Series(prev.reindex(bars.date).values, index=bars.index)
    atc = bars.atc.values
    tgt[atc] = dp.reindex(bars.date[atc]).values
    return tgt


def intraday_flat(bars: pd.DataFrame, pos: pd.Series, flat_from="14:20") -> pd.Series:
    """Force target 0 from bar label flat_from (decided at that bar's close -> filled next bar)."""
    lab = bars.index.strftime("%H:%M")
    p = pos.copy()
    p[(lab >= flat_from) | bars.atc.values] = 0.0
    return p


# ----------------------------------------------------------------------------- simulation
def simulate(bars: pd.DataFrame, target: pd.Series, slip_ticks: float = 1.0):
    """Fill target (decided at bar close) at next bar open. Returns per-bar DataFrame and trades."""
    tgt = target.reindex(bars.index).fillna(0.0).astype(float).values
    o, c = bars.o.values, bars.c.values
    q = np.r_[0.0, tgt[:-1]]                 # position held during bar j (set at open of j)
    qprev = np.r_[0.0, q[:-1]]
    cprev = np.r_[c[0], c[:-1]]
    pnl = qprev * (o - cprev) + q * (c - o)
    side = FEE_SIDE + slip_ticks * TICK
    cost = np.abs(q - qprev) * side
    # extra round trip when a position is carried into a roll day (contract switch)
    date = bars.date.values
    first_bar = np.r_[True, date[1:] != date[:-1]]
    roll = bars.roll.values & first_bar
    cost += roll * np.abs(qprev) * 2 * side
    # overnight fee: position held at the last bar of a session, charged per calendar night
    last_bar = np.r_[date[1:] != date[:-1], True]
    nights = np.zeros(len(bars))
    sess = pd.DatetimeIndex(date[last_bar])
    gaps = np.r_[(sess[1:] - sess[:-1]).days, 1]
    nights[last_bar] = gaps
    cost += np.abs(q) * last_bar * nights * NIGHT_FEE
    out = pd.DataFrame({"q": q, "pnl_gross": pnl, "cost": cost, "pnl": pnl - cost, "c": c,
                        "raw_c": bars.raw_c.values, "date": bars.date.values}, index=bars.index)
    trades = _trades(out, o)
    return out, trades


def _trades(sim, o):
    """A trade is a run of bars with the same non-zero held position q. Its P&L is the intrabar move
    of its bars, the gap move into each following bar while still held (including the exit bar's
    open gap), minus entry/exit/overnight/roll costs."""
    q = sim.q.values
    c = sim.c.values
    n = len(q)
    qprev = np.r_[0.0, q[:-1]]
    cprev = np.r_[c[0], c[:-1]]
    intra = q * (c - o)
    gap = qprev * (o - cprev)
    cost = sim.cost.values
    rows = []
    j = 0
    while j < n:
        if q[j] == 0:
            j += 1
            continue
        k = j
        while k + 1 < n and q[k + 1] == q[j]:
            k += 1
        p = intra[j:k + 1].sum() + gap[j + 1:k + 2].sum() if k + 1 < n else intra[j:k + 1].sum() + gap[j + 1:k + 1].sum()
        # entry cost share at j, exit cost share at k+1 (half of the change if it flips)
        side_cost = cost[j:k + 1].sum()
        if k + 1 < n:
            ch_exit = abs(q[k + 1] - q[k])
            share = abs(q[k]) / ch_exit if ch_exit > 0 else 0.0
            side_cost += cost[k + 1] * min(1.0, share)
        if j > 0 and q[j - 1] != 0:  # flip: entry bar cost shared with previous trade
            ch = abs(q[j] - q[j - 1])
            side_cost -= cost[j] * (abs(q[j - 1]) / ch)
        rows.append((sim.index[j], sim.index[min(k + 1, n - 1)], q[j], p - side_cost))
        j = k + 1
    return pd.DataFrame(rows, columns=["entry", "exit", "pos", "pnl_pts"])


# ----------------------------------------------------------------------------- statistics
def nw_t(x, lag=5):
    x = np.asarray(x, float)
    n = len(x)
    if n < 10 or x.std() == 0:
        return float("nan")
    e = x - x.mean()
    v = e @ e / n
    for k in range(1, lag + 1):
        v += 2 * (1 - k / (lag + 1)) * (e[k:] @ e[:-k]) / n
    return float(x.mean() / math.sqrt(v / n))


def block_boot_sharpe(x, reps=2000, bl=10, seed=1):
    x = np.asarray(x, float)
    n = len(x)
    if n < 20 or x.std() == 0:
        return [float("nan"), float("nan")]
    rng = np.random.default_rng(seed)
    out = np.empty(reps)
    for r in range(reps):
        idx = np.empty(n, int)
        idx[0] = rng.integers(n)
        jump = rng.random(n) < 1 / bl
        nxt = rng.integers(n, size=n)
        for i in range(1, n):
            idx[i] = nxt[i] if jump[i] else (idx[i - 1] + 1) % n
        s = x[idx]
        out[r] = s.mean() / s.std() * math.sqrt(250) if s.std() > 0 else 0
    return [float(np.percentile(out, 2.5)), float(np.percentile(out, 97.5))]


def daily_returns(sim: pd.DataFrame) -> pd.DataFrame:
    g = sim.groupby("date")
    d = pd.DataFrame({"pnl": g.pnl.sum(), "gross": g.pnl_gross.sum(), "cost": g.cost.sum(),
                      "c": g.c.last(), "raw_c": g.raw_c.last(), "expo": g.q.apply(lambda x: float((x != 0).mean()))})
    # notional uses the UNADJUSTED price of the contract (the back-adjusted level drifts from it)
    d["px"] = d.raw_c.shift(1).fillna(d.raw_c)
    d["ret"] = d.pnl / d.px                  # return on notional of 1 contract
    d["rom"] = d.pnl / (MARGIN * d.px)       # return on margin
    return d


def metrics(d: pd.DataFrame, trades: pd.DataFrame, boot=True) -> dict:
    if len(d) < 5:
        return {"days": len(d)}
    r = d.ret.values
    sd = r.std()
    cum = np.cumsum(d.rom.values)
    dd = float((cum - np.maximum.accumulate(np.r_[0, cum])[1:]).min())
    m = {
        "days": int(len(d)),
        "pnl_pts": float(d.pnl.sum()),
        "pnl_vnd_per_contract": float(d.pnl.sum() * MULT),
        "gross_pts": float(d.gross.sum()),
        "cost_pts": float(d.cost.sum()),
        "sharpe": float(r.mean() / sd * math.sqrt(250)) if sd > 0 else 0.0,
        "nw_t": nw_t(r),
        "ann_ret_on_margin": float(d.rom.mean() * 250),
        "total_ret_on_margin": float(d.rom.sum()),
        "maxdd_margin": dd,
        "exposure": float(d.expo.mean()),
        "hit_days": float((d.pnl > 0).sum() / max(1, (d.pnl != 0).sum())),
        "skew": float(st.skew(r)) if sd > 0 else 0.0,
    }
    if trades is not None and len(trades):
        p = trades.pnl_pts.values
        w, l = p[p > 0], p[p <= 0]
        m.update(trades=int(len(p)), win_rate=float(len(w) / len(p)), avg_trade_pts=float(p.mean()),
                 avg_win=float(w.mean()) if len(w) else 0.0, avg_loss=float(l.mean()) if len(l) else 0.0,
                 profit_factor=float(w.sum() / -l.sum()) if l.sum() < 0 else float("inf"))
    else:
        m.update(trades=0)
    if boot:
        m["sharpe_ci95"] = block_boot_sharpe(r)
    return m


def window(df, a=None, b=None, col=None):
    idx = df.index if col is None else df[col]
    msk = np.ones(len(df), bool)
    if a is not None:
        msk &= idx >= a
    if b is not None:
        msk &= idx < b
    return df[msk]


def evaluate(bars, target, slip_ticks=1.0):
    sim, tr = simulate(bars, target, slip_ticks)
    d = daily_returns(sim)
    res = {}
    for name, a, b in (("PRE", None, OOS_START), ("OOS6", OOS_START, None), ("OOS3", OOS3_START, None), ("ALL", None, None)):
        dw = window(d, a, b)
        tw = window(tr, a, b, col="entry") if len(tr) else tr
        res[name] = metrics(dw, tw, boot=name in ("PRE", "OOS6"))
    oos = window(d, OOS_START)
    res["OOS_monthly_pts"] = {str(k): float(v) for k, v in oos.pnl.groupby(oos.index.to_period("M")).sum().items()}
    res["PRE_yearly_sharpe"] = {}
    pre = window(d, None, OOS_START)
    for y, g in pre.groupby(pre.index.year):
        s = g.ret.std()
        res["PRE_yearly_sharpe"][str(y)] = float(g.ret.mean() / s * math.sqrt(250)) if s > 0 else 0.0
    return res, sim, d, tr


# ----------------------------------------------------------------------------- look-ahead check
def check_lookahead(fn, data: Data, n_cuts=6, seed=7, min_bars=2000, atol=1e-9):
    """Replay the strategy on data truncated at random cut-offs (half of them in OOS) and require
    identical targets for every bar up to and including the cut bar. Returns dict(ok, mismatches)."""
    full = fn(data).reindex(data.bars.index).fillna(0.0)
    idx = data.bars.index
    rng = np.random.default_rng(seed)
    oos_pos = np.where(idx >= OOS_START)[0]
    cands = list(rng.choice(np.arange(min_bars, len(idx) - 1), size=max(1, n_cuts // 2), replace=False))
    if len(oos_pos) > 10:
        cands += list(rng.choice(oos_pos[:-1], size=n_cuts - len(cands), replace=False))
    bad = []
    for k in sorted(cands):
        cut = idx[k]
        part = fn(data.until(cut)).reindex(idx[idx <= cut]).fillna(0.0)
        a = full[idx <= cut].values      # includes the cut bar: its decision uses only data <= cut
        b = part.values
        diff = np.where(np.abs(a - b) > atol)[0]
        if len(diff):
            bad.append({"cut": str(cut), "n_diff": int(len(diff)), "first": str(idx[diff[0]])})
    return {"ok": not bad, "cuts": [str(idx[k]) for k in sorted(cands)], "mismatches": bad}


# ----------------------------------------------------------------------------- reporting
def _clean(o):
    if isinstance(o, dict):
        return {k: _clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_clean(v) for v in o]
    if isinstance(o, float) and not math.isfinite(o):
        return None
    if isinstance(o, (np.floating, np.integer)):
        return _clean(o.item())
    return o


def dev_eval(fn, data: Data | None = None, slip_ticks=1.0, end=OOS_START) -> dict:
    """Design-phase evaluation: metrics on PRE only (bars before 2026-06-01). OOS stays hidden.
    The strategy is run on data truncated at the last PRE bar, so it cannot even see OOS bars."""
    data = data or Data.load()
    pre_cut = data.bars.index[data.bars.index < end][-1]
    dp = data.until(pre_cut)
    sim, tr = simulate(dp.bars, fn(dp), slip_ticks)
    d = daily_returns(sim)
    m = metrics(d, tr, boot=False)
    m["yearly_sharpe"] = {str(y): (float(g.ret.mean() / g.ret.std() * math.sqrt(250)) if g.ret.std() > 0 else 0.0)
                          for y, g in d.groupby(d.index.year)}
    return m


def run(sid: str, name: str, fn, data: Data | None = None, meta: dict | None = None,
        variants: dict | None = None, n_cuts=6, save_daily=True):
    """Evaluate the main strategy fn (+ optional named variants, each a positions function chosen
    BEFORE looking at OOS), run cost sensitivity and the look-ahead check, write results/<sid>.json.
    """
    data = data or Data.load()
    bars = data.bars
    os.makedirs(RESULTS, exist_ok=True)
    target = fn(data)
    out = {"id": sid, "name": name, "meta": meta or {}}
    main, sim, d, tr = evaluate(bars, target, 1.0)
    out["main"] = main
    out["cost_sensitivity"] = {}
    for t in (0.0, 2.0):
        r, *_ = evaluate(bars, target, t)
        out["cost_sensitivity"][f"{int(t)}tick"] = {w: {k: r[w].get(k) for k in ("sharpe", "pnl_pts", "nw_t")} for w in ("PRE", "OOS6", "OOS3")}
    out["variants"] = {}
    for vn, vf in (variants or {}).items():
        r, *_ = evaluate(bars, vf(data), 1.0)
        out["variants"][vn] = {w: {k: r[w].get(k) for k in ("sharpe", "pnl_pts", "nw_t", "trades", "maxdd_margin")} for w in ("PRE", "OOS6", "OOS3")}
    out["lookahead"] = check_lookahead(fn, data, n_cuts=n_cuts)
    with open(os.path.join(RESULTS, "run_log.jsonl"), "a") as f:
        f.write(json.dumps({"id": sid, "time": pd.Timestamp.now().isoformat(), "name": name,
                            "oos6_sharpe": _clean(main["OOS6"].get("sharpe"))}) + "\n")
    with open(os.path.join(RESULTS, f"{sid}.json"), "w") as f:
        json.dump(_clean(out), f, indent=1, default=str)
    if save_daily:
        d[["pnl", "ret", "rom", "expo"]].to_csv(os.path.join(RESULTS, f"{sid}_daily.csv"))
    return out


def summary_line(out):
    m = out["main"]
    return (f"{out['id']} {out['name']}: PRE SR {m['PRE'].get('sharpe', float('nan')):.2f} | "
            f"OOS6 SR {m['OOS6'].get('sharpe', float('nan')):.2f} pts {m['OOS6'].get('pnl_pts', float('nan')):.1f} | "
            f"OOS3 SR {m['OOS3'].get('sharpe', float('nan')):.2f} | lookahead {'OK' if out['lookahead']['ok'] else 'FAIL'}")
