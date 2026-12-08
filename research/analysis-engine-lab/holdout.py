"""Coordinator only: evaluate engine candidates once on IS and on the locked 2023-2026 holdout.

Usage: LAB_HOLDOUT_UNLOCK=<key> python3 holdout.py R01/candidate R05/candidate ...
Writes results/holdout_<round>.json and appends every evaluation to results/holdout_log.jsonl so
each candidate's holdout use is on record.
"""
import json
import os
import sys
from datetime import datetime
from pathlib import Path

import lab

HERE = Path(__file__).resolve().parent
OUT = HERE / "results"


def summarize(m):
    keep = ("rows", "score_ic", "score_ic_t", "band_coverage", "lock_pred", "lock_real", "prob_up_bss",
            "plan_valid_share", "plan_valid_mean_r")
    s = {k: m[k] for k in keep}
    s["quintiles_bps"] = m["score_quintiles_bps"]
    s["buy_now"] = m["actions"].get("BUY_NOW", {})
    s["avoid"] = m["actions"].get("AVOID", {})
    return s


def main(cands, round_name="round1", pass_exchange=False):
    OUT.mkdir(exist_ok=True)
    targets = [("baseline", None)] + [(c, str(HERE / c)) for c in cands]
    res = {}
    for name, path in targets:
        res[name] = {}
        for split in ("IS", "OOS"):
            df = lab.engine_panel(path, split, pass_exchange=pass_exchange, workers=4)
            res[name][split] = summarize(lab.engine_metrics(df))
            with open(OUT / "holdout_log.jsonl", "a") as f:
                f.write(json.dumps({"time": datetime.now().isoformat(), "round": round_name, "candidate": name,
                                    "split": split, "score_ic": res[name][split]["score_ic"]}) + "\n")
            print(name, split, {k: (round(v, 4) if isinstance(v, float) else v) for k, v in res[name][split].items()}, flush=True)
    json.dump(res, open(OUT / f"holdout_{round_name}.json", "w"), indent=1, default=float)


if __name__ == "__main__":
    args = sys.argv[1:]
    rn = os.environ.get("ROUND", "round1")
    main(args, rn, pass_exchange=bool(os.environ.get("PASS_EXCHANGE")))
