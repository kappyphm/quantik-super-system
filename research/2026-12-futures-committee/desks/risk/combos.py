"""Best exit (c10) x top-2 overlays on baseline (orw, vt_ewma) — pre-declared rule."""
from sizing import *
base = series["a"][1]; t10, c10 = series["c10"]
rows, out = evaluate("c10", c10, base, only=["orw", "vt_ewma"])
print(fmt(rows))
L = kelly_apply(base)[1]; print("kelly L (DEV) describe:", dev(L).describe().round(2).to_dict())
pickle.dump(out, open("size_c10.pkl", "wb"))
