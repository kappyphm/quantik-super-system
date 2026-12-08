"""Re-score finished strategies with the current harness metrics, WITHOUT changing their positions.

Used after the notional fix (returns are divided by the unadjusted contract price). For each
results/SNN.json, imports strategies/sNN_*.py, recomputes positions(data) once, re-runs evaluate for
the main config (1 tick + 0/2 tick sensitivity) and rewrites the metrics and daily file. The
look-ahead verdict and variants of the original run are kept. Does not append to run_log.jsonl.
"""
import glob, importlib.util, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vnf

ROOT = vnf.ROOT


def load_module(sid):
    f = glob.glob(os.path.join(ROOT, "strategies", f"s{sid[1:]}_*.py"))
    if not f:
        return None
    spec = importlib.util.spec_from_file_location(f"strat_{sid}", f[0])
    m = importlib.util.module_from_spec(spec)
    sys.path.insert(0, os.path.dirname(f[0]))
    spec.loader.exec_module(m)
    return m


def main(ids=None):
    data = vnf.Data.load()
    bars = data.bars
    for jf in sorted(glob.glob(os.path.join(vnf.RESULTS, "S[0-9][0-9].json"))):
        o = json.load(open(jf))
        sid = o["id"]
        if ids and sid not in ids:
            continue
        m = load_module(sid)
        if m is None or not hasattr(m, "positions"):
            print(sid, "no module/positions(); skipped")
            continue
        target = m.positions(data)
        main_, sim, d, tr = vnf.evaluate(bars, target, 1.0)
        o["main"] = main_
        o["cost_sensitivity"] = {}
        for t in (0.0, 2.0):
            r, *_ = vnf.evaluate(bars, target, t)
            o["cost_sensitivity"][f"{int(t)}tick"] = {w: {k: r[w].get(k) for k in ("sharpe", "pnl_pts", "nw_t")} for w in ("PRE", "OOS6", "OOS3")}
        o["rescored"] = "metrics recomputed with notional = unadjusted price; positions unchanged"
        json.dump(vnf._clean(o), open(jf, "w"), indent=1, default=str)
        d[["pnl", "ret", "rom", "expo"]].to_csv(os.path.join(vnf.RESULTS, f"{sid}_daily.csv"))
        print(vnf.summary_line(o), flush=True)


if __name__ == "__main__":
    main(sys.argv[1:] or None)
