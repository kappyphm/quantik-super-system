"""S10: Multi-speed EWMAC trend following with vol targeting and buffering (Carver 2015/2023).

Daily signal on the continuous back-adjusted VN30F1M close (decided at ATC, filled next open).
  raw_k   = (EMA_f(c) - EMA_4f(c)) / sigma_pts        sigma_pts = EWMA std of daily point changes
  fc_k    = clip(raw_k * scalar_k, -20, 20)           scalar_k calibrated so mean|fc_k| = 10 on
                                                      VNINDEX daily history BEFORE 2018-10 (past only)
  F       = clip(FDM * mean_k(fc_k), -20, 20)         FDM from forecast correlations on the same
                                                      pre-2018 VNINDEX window
  N*      = (F / 10) * TAU / sigma_ann_pct            contracts; sigma in % of raw (unadjusted) price
  N*      = clip(N*, -2, 2); buffer: trade to the edge of [N* - B, N* + B] only when outside,
            B = BUF * TAU / sigma_ann_pct
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "harness"))
import numpy as np, pandas as pd
import vnf

CALIB_END = pd.Timestamp("2018-10-01")   # calibration window on VNINDEX ends before futures data start

CFG = dict(speeds=(2, 4, 8, 16, 32, 64), vol_span=25, tau=0.20, buf=0.10, cap=2.0, long_only=False,
           res="D")


def _ewmac_raw(c: pd.Series, f: int, vol_span: int) -> pd.Series:
    sig = c.diff().ewm(span=vol_span, min_periods=10).std()
    return (c.ewm(span=f, min_periods=1).mean() - c.ewm(span=4 * f, min_periods=1).mean()) / sig


_CAL = {}


def calibrate(data: vnf.Data, speeds, vol_span):
    """Forecast scalars and FDM from VNINDEX daily closes strictly before CALIB_END."""
    key = (tuple(speeds), vol_span)
    if key in _CAL:
        return _CAL[key]
    v = data.vni_d_long.c
    v = v[v.index < CALIB_END]
    raws = pd.DataFrame({f: _ewmac_raw(v, f, vol_span) for f in speeds}).iloc[300:]
    scal = {f: 10.0 / raws[f].abs().mean() for f in speeds}
    fc = pd.DataFrame({f: (raws[f] * scal[f]).clip(-20, 20) for f in speeds})
    corr = fc.corr().clip(lower=0).values
    w = np.full(len(speeds), 1.0 / len(speeds))
    fdm = float(min(2.5, 1.0 / np.sqrt(w @ corr @ w)))
    _CAL[key] = (scal, fdm)
    return scal, fdm


def _buffered(opt: np.ndarray, band: np.ndarray) -> np.ndarray:
    out = np.zeros(len(opt))
    cur = 0.0
    for i in range(len(opt)):
        if not np.isfinite(opt[i]):
            out[i] = cur
            continue
        lo, hi = opt[i] - band[i], opt[i] + band[i]
        if cur < lo:
            cur = lo
        elif cur > hi:
            cur = hi
        out[i] = cur
    return out


def combined_forecast(c: pd.Series, data, speeds, vol_span, bars_per_day=1):
    scal, fdm = calibrate(data, speeds, vol_span)
    fcs = []
    for f in speeds:
        r = _ewmac_raw(c, f * bars_per_day, vol_span * bars_per_day)
        fcs.append((r * scal[f]).clip(-20, 20))
    return (fdm * pd.concat(fcs, axis=1).mean(axis=1)).clip(-20, 20)


def make(speeds=CFG["speeds"], vol_span=CFG["vol_span"], tau=CFG["tau"], buf=CFG["buf"], cap=CFG["cap"],
         long_only=CFG["long_only"], res=CFG["res"]):
    def positions(data: vnf.Data) -> pd.Series:
        b = data.bars
        if res == "D":
            d = data.daily
            c = d.c
            F = combined_forecast(c, data, speeds, vol_span)
            sig_pct = (c.diff().ewm(span=vol_span, min_periods=10).std() / d.raw_c) * np.sqrt(250)
            opt = (F / 10.0) * tau / sig_pct
            if long_only:
                opt = opt.clip(lower=0)
            opt = opt.clip(-cap, cap)
            band = buf * tau / sig_pct
            pos = pd.Series(_buffered(opt.values, band.values), index=d.index)
            return vnf.daily_to_bars(b, pos)
        # intraday variant: same rule on hourly bars (resampled from 5-min, ATC bar kept), speeds
        # expressed in DAYS and converted with bars_per_day; decision at the close of each hour block
        g = b.groupby([b.date, b.index.hour]).c.last()
        idx = b.groupby([b.date, b.index.hour]).apply(lambda x: x.index[-1])
        rawc = b.groupby([b.date, b.index.hour]).raw_c.last()
        c = pd.Series(g.values, index=pd.DatetimeIndex(idx.values))
        rc = pd.Series(rawc.values, index=c.index)
        bpd = 6
        F = combined_forecast(c, data, speeds, vol_span, bars_per_day=bpd)
        sig_pct = (c.diff().ewm(span=vol_span * bpd, min_periods=30).std() / rc) * np.sqrt(250 * bpd)
        opt = ((F / 10.0) * tau / sig_pct)
        if long_only:
            opt = opt.clip(lower=0)
        opt = opt.clip(-cap, cap)
        band = buf * tau / sig_pct
        pos = pd.Series(_buffered(opt.values, band.values), index=c.index)
        return pos.reindex(b.index).ffill().fillna(0.0)
    return positions


positions = make()

VARIANTS = {
    "fast_2_4_8": make(speeds=(2, 4, 8)),
    "slow_16_32_64": make(speeds=(16, 32, 64)),
    "hourly_all_speeds": make(res="H"),
    "long_only": make(long_only=True),
}

if __name__ == "__main__":
    out = vnf.run("S10", "EWMAC multi-speed trend, vol-target, buffered (daily)", positions,
                  meta={"family": "trend following / EWMAC (Carver 2015, 2023; Hurst-Ooi-Pedersen 2017)",
                        "cfg": {k: (list(v) if isinstance(v, tuple) else v) for k, v in CFG.items()},
                        "params_from": "dev_eval on PRE, see S10_research.md"},
                  variants=VARIANTS)
    print(vnf.summary_line(out))
    print(out["variants"])
