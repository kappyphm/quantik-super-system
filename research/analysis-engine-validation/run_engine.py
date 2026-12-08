"""Walk the analysis engine (services/analysis, unmodified) through history.

For every evaluation date t (every 10 sessions) and every stock with >=252 sessions and
ADV20 >= MIN_ADV20 at t, call score_symbol + build_deep_report on the last 252 bars up to t
(and VNINDEX bars up to t), exactly as the pipeline does. The only patch: data_quality uses the
date of bar t as "today" (otherwise every historical run is penalised as stale data).
Outputs one row per (t, symbol) with the engine outputs and realised forward outcomes.
"""
import os, sys, time
from pathlib import Path
from datetime import date
from multiprocessing import Pool
import numpy as np, pandas as pd

ENG = os.environ.get("ENG", str(Path(__file__).resolve().parents[2] / "services" / "analysis"))
DATA = Path(os.environ.get("VALIDATION_DATA_DIR", "/tmp/analysis-validation-data"))
EQ = str(DATA / "eq")
IDX = str(DATA / "VNINDEX.csv")
OUT = os.environ.get("OUT", str(DATA / "engine_rows.parquet"))
H = 10
STEP = 10
MIN_ADV = 5e9
START = "2019-03-01"

sys.path.insert(0, ENG)
from app import deep, scoring  # noqa: E402

_orig_dq = deep.data_quality
deep.data_quality = lambda bars, today=None: _orig_dq(bars, today=date.fromisoformat(str(bars[-1]["date"])[:10]))


def load():
    idx = pd.read_csv(IDX)
    idx["d"] = (pd.to_datetime(idx.t, unit="s") + pd.Timedelta(hours=7)).dt.normalize()
    idx = idx.drop_duplicates("d").set_index("d").sort_index()
    data = {}
    for f in os.listdir(EQ):
        if not f.endswith(".csv"):
            continue
        d = pd.read_csv(os.path.join(EQ, f))
        if len(d) < 300:
            continue
        d["d"] = (pd.to_datetime(d.t, unit="s") + pd.Timedelta(hours=7)).dt.normalize()
        d = d.drop_duplicates("d").set_index("d").sort_index()
        d = d[(d.c > 0) & (d.o > 0) & (d.h > 0) & (d.l > 0)]
        data[f[:-4]] = d
    return idx, data


def bars_of(df):
    return [{"date": i.strftime("%Y-%m-%d"), "open": float(r.o), "high": float(r.h), "low": float(r.l),
             "close": float(r.c), "volume": float(r.v)} for i, r in zip(df.index, df.itertuples())]


IDXF, DATA = None, None


def init():
    global IDXF, DATA
    IDXF, DATA = load()


def work(t):
    t = pd.Timestamp(t)
    ib = bars_of(IDXF[IDXF.index <= t].iloc[-252:])
    rows = []
    for s, df in DATA.items():
        pos = df.index.searchsorted(t, side="right")
        if pos < 252 or df.index[pos - 1] != t or pos + H > len(df):
            continue
        hist = df.iloc[pos - 252:pos]
        adv = float((hist.c.iloc[-20:] * 1000 * hist.v.iloc[-20:]).mean())
        if adv < MIN_ADV:
            continue
        bars = bars_of(hist)
        if scoring.validate_bars(bars) is not None:
            continue
        try:
            sc = scoring.score_symbol(s, bars, ib)
            dp = deep.build_deep_report(s, bars, ib, sc)
        except Exception as exc:  # engine crash on real data is itself a finding
            rows.append({"t": t, "sym": s, "crash": repr(exc)[:200]})
            continue
        fut = df.iloc[pos:pos + H]
        c0 = float(hist.c.iloc[-1])
        o1 = float(fut.o.iloc[0])
        cH = float(fut.c.iloc[-1])
        m = dp["modules"]
        sim = dp["simulation_risk"]
        plan = dp["trade_plan"]
        ag = dp["agreement"]
        # realised trade plan outcome over the next H sessions (entry = close t, as the engine assumes)
        plan_r = None
        if plan.get("valid") or plan.get("stop_loss"):
            sl, tp, en = plan.get("stop_loss"), plan.get("take_profit"), plan.get("entry")
            if sl and tp and en and en > sl:
                sc_ = dp["price_scale_applied"]
                out = (cH * sc_ - en) / (en - sl)
                for hh, ll in zip(fut.h.values * sc_, fut.l.values * sc_):
                    if ll <= sl:
                        out = -1.0
                        break
                    if hh >= tp:
                        out = (tp - en) / (en - sl)
                        break
                plan_r = out
        rows.append({
            "t": t, "sym": s, "adv20": adv,
            "score": dp["final_score"]["score"], "rank": dp["final_score"]["rank"],
            **{f"f_{k}": v for k, v in dp["final_score"]["factors"].items()},
            "action": dp["action"]["action"], "timing": ag["timing"], "direction": ag["direction"],
            "forecast": ag["forecast_ret"], "net_forecast": ag["net_forecast_ret"], "signal_strong": ag["signal_strong"],
            "plan_valid": bool(plan.get("valid")), "plan_reason": plan.get("reason"), "plan_r": plan_r,
            "prob_up": sim.get("prob_up"), "p05": sim.get("return_p05"), "p95": sim.get("return_p95"),
            "lock": sim.get("lock_risk_prob_loss_gt_3pct"),
            "mom": m.get("momentum_alpha", {}).get("score"), "hmm": m.get("hmm", {}).get("state"),
            "hurst": m.get("hurst", {}).get("hurst"), "arima_fc": m.get("arima", {}).get("next_return_forecast"),
            "garch_vol": m.get("garch", {}).get("conditional_vol_annualized"),
            "overall_screen": sc["overall_score"], "assessment": sc["assessment"],
            "regime": dp["index_regime"]["regime"], "dq": dp["data_quality"]["score"],
            "n_err": len(dp["component_errors"]),
            "vol20": float(np.std(np.diff(np.log(hist.c.values[-21:])), ddof=1)),
            "fwd_cc": cH / c0 - 1, "fwd_oc": cH / o1 - 1,
        })
    return rows


if __name__ == "__main__":
    idx, data = load()
    dates = [d for d in idx.index if d >= pd.Timestamp(START)]
    dates = dates[:-H - 1][::STEP]
    print("stocks", len(data), "dates", len(dates), dates[0].date(), dates[-1].date(), flush=True)
    t0 = time.time()
    rows = []
    with Pool(4, initializer=init) as p:
        for i, r in enumerate(p.imap_unordered(work, dates)):
            rows.extend(r)
            if i % 20 == 0:
                print(i, len(rows), f"{time.time() - t0:.0f}s", flush=True)
    pd.DataFrame(rows).to_parquet(OUT)
    print("rows", len(rows), f"{time.time() - t0:.0f}s")
