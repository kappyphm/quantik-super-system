"""DEV-only diagnostics on already-registered series (no new variants): per-year Sharpe, pairwise corr."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from engine import *
names = ["baseline__ORB15", "intraday_noisearea__NA_chk30_vwap1", "intraday_orbfilter__ORB15_NR4", "intraday_orbfilter__ORB15_NR7",
         "intraday_mim__MIM_pc1400_gtmed", "intraday_pmorb__PMORB_standalone", "intraday_noisearea__NA_chk15_vwap1"]
M = pd.DataFrame({n.split("__")[1]: pd.read_csv(os.path.join(OUT, "trials", n + ".csv"), index_col=0, parse_dates=True).pnl for n in names})
M = M[M.index < DEV_END]
print(M.groupby(M.index.year).apply(lambda g: g.apply(lambda s: sharpe(s.values))).round(2).to_string())
print(M.corr().round(2).to_string())
print("active-day share", (M != 0).mean().round(2).to_dict())
