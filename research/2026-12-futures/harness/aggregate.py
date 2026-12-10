"""Aggregate results/S*.json into a leaderboard with Deflated Sharpe and OOS correlations."""
import glob, json, math, os, re, sys
import numpy as np, pandas as pd
from scipy import stats as st

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vnf

R = vnf.RESULTS
G = 0.5772156649


def dsr(r, n_trials, sr_var):
    """Deflated Sharpe (Bailey & Lopez de Prado 2014) on daily returns r, per-period SR units."""
    r = np.asarray(r, float)
    T = len(r)
    if T < 20 or r.std() == 0 or n_trials < 2:
        return float("nan")
    sr = r.mean() / r.std()
    sr0 = math.sqrt(sr_var) * ((1 - G) * st.norm.ppf(1 - 1 / n_trials) + G * st.norm.ppf(1 - 1 / (n_trials * math.e)))
    den = math.sqrt(max(1e-12, 1 - st.skew(r) * sr + (st.kurtosis(r, fisher=False) - 1) / 4 * sr ** 2))
    return float(st.norm.cdf((sr - sr0) * math.sqrt(T - 1) / den))


def trials_of(o, sid):
    t = o.get("meta", {}).get("trials") or o.get("meta", {}).get("trial_count")
    if t:
        return int(t)
    md = os.path.join(R, f"{sid}_research.md")
    if os.path.exists(md):
        m = re.search(r"trial[ _-]?count[^0-9]{0,40}(\d+)", open(md, encoding="utf-8").read(), re.I)
        if m:
            return int(m.group(1))
    return None


def main():
    rows, daily = [], {}
    for f in sorted(glob.glob(os.path.join(R, "S[0-9][0-9].json"))):
        o = json.load(open(f))
        sid = o["id"]
        m = o["main"]
        dfile = os.path.join(R, f"{sid}_daily.csv")
        if os.path.exists(dfile):
            daily[sid] = pd.read_csv(dfile, index_col=0, parse_dates=True).ret
        rows.append({
            "id": sid, "name": o["name"], "year": o.get("meta", {}).get("year"),
            "trials": trials_of(o, sid), "lookahead_ok": o["lookahead"]["ok"],
            **{f"{w}_{k}": m[w].get(k) for w in ("PRE", "OOS6", "OOS3") for k in ("sharpe", "nw_t", "pnl_pts", "trades", "maxdd_margin")},
            "OOS6_ci_lo": (m["OOS6"].get("sharpe_ci95") or [None, None])[0],
            "OOS6_2tick_sharpe": o["cost_sensitivity"]["2tick"]["OOS6"]["sharpe"],
            "PRE_2tick_sharpe": o["cost_sensitivity"]["2tick"]["PRE"]["sharpe"],
            "OOS_months_pos": sum(1 for v in m["OOS_monthly_pts"].values() if v > 0),
            "OOS_months": len(m["OOS_monthly_pts"]),
            "PRE_2025_26_sharpe": np.nanmean([m["PRE_yearly_sharpe"].get("2025", np.nan), m["PRE_yearly_sharpe"].get("2026", np.nan)]),
        })
    df = pd.DataFrame(rows).set_index("id")
    D = pd.DataFrame(daily)
    pre = D[D.index < vnf.OOS_START]
    oos = D[D.index >= vnf.OOS_START]
    # Deflated Sharpe on PRE (selection across strategies and their declared trials) and on OOS6
    n_total = int(np.nansum([t if t else 1 for t in df.trials.values]))
    for name, W in (("PRE", pre), ("OOS6", oos)):
        srs = (W.mean() / W.std()).replace([np.inf, -np.inf], np.nan).dropna()
        v = float(np.nanvar(srs.values)) if len(srs) > 1 else float("nan")
        df[f"{name}_DSR_N{len(srs)}"] = [dsr(W[s].dropna(), len(srs), v) if s in W else np.nan for s in df.index]
        df[f"{name}_DSR_Nall"] = [dsr(W[s].dropna(), max(2, n_total), v) if s in W else np.nan for s in df.index]
    df.to_csv(os.path.join(R, "leaderboard.csv"))
    oos.corr().round(2).to_csv(os.path.join(R, "oos6_corr.csv"))
    pre.corr().round(2).to_csv(os.path.join(R, "pre_corr.csv"))
    pd.set_option("display.width", 250)
    cols = ["name", "year", "trials", "lookahead_ok", "PRE_sharpe", "PRE_nw_t", "PRE_DSR_Nall", "OOS6_sharpe", "OOS6_nw_t",
            "OOS6_pnl_pts", "OOS6_trades", "OOS3_sharpe", "OOS_months_pos", "OOS6_2tick_sharpe"]
    print(df[cols].sort_values("OOS6_sharpe", ascending=False).round(2).to_string())
    print("total declared trials", n_total)


if __name__ == "__main__":
    main()
