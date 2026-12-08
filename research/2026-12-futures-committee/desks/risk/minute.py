"""1-min panel helpers."""
from common import *
MIN = [f"{h:02d}:{m:02d}" for h in (9, 10, 11) for m in range(60) if (h, m) <= (11, 29)] + \
      [f"{h:02d}:{m:02d}" for h in (13, 14) for m in range(60) if (h, m) <= (14, 29)]
MIDX = {s: i for i, s in enumerate(MIN)}
def mpanel():
    f = load("f1", "1"); g = f[f.lab.isin(MIN)]
    piv = {k: g.pivot_table(index="date", columns="lab", values=k, aggfunc="last").reindex(columns=MIN) for k in "ohlc"}
    C = piv["c"].ffill(axis=1); O = piv["o"].fillna(C.shift(1, axis=1)).fillna(C)
    H = piv["h"].fillna(C); L = piv["l"].fillna(C)
    ok = piv["c"].notna().sum(axis=1) >= 200
    return dict(O=O, H=H, L=L, C=C, ok=ok)
