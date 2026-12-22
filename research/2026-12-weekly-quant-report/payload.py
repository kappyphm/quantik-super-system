"""Xuất một kỳ báo cáo tuần theo hợp đồng packages/contracts/analysis.openapi.json và kiểm tra khớp hợp đồng.

Dùng: python3 payload.py ACV UPCOM /tmp/acv.json    (cần gói jsonschema)
"""
import json
import math
import os
import sys
from datetime import date, datetime, timezone

import jsonschema

from context import HORIZON, PEER_WINDOW
from engine import LOOKBACK, ROOT
from model import RANK_CUTS, STOPS, TARGETS, TYPICAL_MOVE, build
from report import EXIT_SIZES, PARTICIPATION, book, plan_state

RANKS = dict(zip((name for _, name in RANK_CUTS), ("SWING BUY", "BUY & HOLD", "THEO DÕI", "YẾU", "TRÁNH")))


def tidy(x):
    if isinstance(x, float):
        if not math.isfinite(x):
            raise ValueError("số không hữu hạn")
        return round(x, 6)
    if isinstance(x, dict):
        return {k: tidy(v) for k, v in x.items()}
    return [tidy(v) for v in x] if isinstance(x, (list, tuple)) else x


def peers(g: dict) -> dict:
    noise = 2 / math.sqrt(PEER_WINDOW)
    return {"window_sessions": PEER_WINDOW, "universe_count": g["universe"], "noise_level": noise, "group_link": g["link"],
            "held": g["link"] > noise, "market_share": g["market_share"], "group_share": g["group_share"],
            "own_share": g["own_share"],
            "members": [{"symbol": s, "in_group": s in g["group"], "corr_previous": a, "corr_recent": b} for s, a, b in g["rows"]],
            "returns": [{"date": d, "own": a, "group": b} for (d, a), (_, b) in zip(g["own_path"], g["group_path"])]}


def patterns(season: dict, similar: dict) -> dict:
    return {"start": similar["start"],
            "seasonality": {"p_value": season["p"], "months": [
                {"month": k, "mean_excess": mean, "standard_error": abs(mean / t) if t else 0.0, "years": n}
                for k, (mean, t, n) in sorted(season["stats"].items())]},
            "analogs": {"horizon_sessions": HORIZON, "up_count": sum(x["path"][HORIZON] > 0 for x in similar["picked"]),
                        "base_up_rate": sum(x > 0 for x in similar["base"]) / len(similar["base"]),
                        "paths": [{"date": x["date"], "returns": x["path"]} for x in similar["picked"]]}}


def weekly(m: dict) -> dict:
    iso, vol, s = date.fromisoformat(m["date"]).isocalendar(), [v for _, v in m["vol20"]], m["scenarios"]
    previous = m["weeks"][-2]
    stop, target, neither, _, error = m["outcome"]
    scores = sorted(x["score"] for x in s)
    return {
        "schema_version": 1, "week": f"{iso.year}-W{iso.week:02d}", "exchange": m["exchange"],
        "previous": {"last_session": previous["date"], "score": m["prev_score"],
                     "rank": previous["report"]["final_score"]["rank"], "regime_multiplier": m["prev_multiplier"],
                     "factors": m["prev_factors"]},
        "change": {"score_delta": m["score"] - m["prev_score"], "typical_abs_delta": TYPICAL_MOVE,
                   "notable": abs(m["score"] - m["prev_score"]) >= 5, "factor_points": m["deltas"],
                   "market_points": m["market_delta"]},
        "history": [{"last_session": x["date"], "score": x["score"], "band_p05": x["lo"], "band_p95": x["hi"],
                     "realized_return": x["realized"]} for x in m["all_weeks"]],
        "band_check": {"graded": len(m["graded"]), "covered": m["covered"],
                       "score_return_rank_corr": m["rho"] if len(m["graded"]) > 3 else None},
        "relative": {"start": m["relative"][0][0], "series": [{"date": d, "own": a, "index": b} for d, a, b in m["relative"]],
                     "weeks": [{"last_session": x["date"], "own": x["own"], "index": x["market"],
                                "traded_value_ratio": x["value"] / m["adv"]} for x in m["weekly"]]},
        "volatility": {"series": [{"date": d, "value": v} for d, v in m["vol20"]], "median": sorted(vol)[len(vol) // 2],
                       "percentile": sum(v <= vol[-1] for v in vol) / len(vol)},
        "exit": {"participation": PARTICIPATION,
                 "positions": [{"value_vnd": v, "sessions": v / (PARTICIPATION * m["adv"])} for v in EXIT_SIZES]},
        "cone": [{"session": i, "p05": lo, "p25": a, "p50": b, "p75": c, "p95": hi}
                 for i, (lo, hi, a, b, c) in enumerate(m["cone"]) if i],
        "scenarios": {"method": "replay-5-session-blocks-1",
                      "points": [{"own": x["own"], "index": x["market"], "score": x["score"],
                                  "regime_multiplier": x["multiplier"]} for x in s],
                      "median_score": scores[len(scores) // 2],
                      "rank_shares": [{"rank": RANKS[name], "share": v} for name, v in m["rank_probs"]],
                      "regime_change_share": sum(x["multiplier"] != m["multiplier"] for x in s) / len(s)},
        "plan_grid": {"stop_atr": STOPS, "target_atr": TARGETS, "net_expectancy_atr": m["expectancy"],
                      "best": {"stop_index": m["best"][0], "target_index": m["best"][1], "stop_first": stop,
                               "target_first": target, "neither": neither, "standard_error_atr": error},
                      "state": plan_state(m).upper()},
        "peers": peers(m["peers"]) if m["peers"] else None,
        "patterns": patterns(m["season"], m["analogs"]) if m["season"] and m["analogs"] else None,
        "narrative": book(m, os.environ["WEEKLY_SOURCE"]).notes}


def report(m: dict) -> dict:
    deep = m["now"]
    return tidy({"symbol": m["symbol"], "report_type": "weekly", "generated_at": datetime.now(timezone.utc).isoformat(),
                 "bars_count": LOOKBACK, "last_session": m["date"], "index_available": True, "deep": deep,
                 "final_score": m["score"], "rank": deep["final_score"]["rank"], "action": deep["action"]["action"],
                 "forecast_ret": deep["agreement"]["forecast_ret"], "net_forecast_ret": deep["agreement"]["net_forecast_ret"],
                 "trade_plan": deep["trade_plan"], "radar": deep["radar"], "weekly": weekly(m)})


def undeclared(value, schema: dict, defs: dict, path: str) -> list[str]:
    """Trường có trong dữ liệu nhưng không có trong hợp đồng."""
    if "$ref" in schema:
        return undeclared(value, defs[schema["$ref"].rsplit("/", 1)[1]], defs, path)
    if "oneOf" in schema:
        return [] if value is None else undeclared(value, schema["oneOf"][0], defs, path)
    if isinstance(value, list):
        return [e for v in value for e in undeclared(v, schema.get("items", {}), defs, path + "[]")]
    if isinstance(value, dict) and "properties" in schema:
        return [f"{path}.{k}" for k in value if k not in schema["properties"]] + [
            e for k, v in value.items() if k in schema["properties"] for e in undeclared(v, schema["properties"][k], defs, f"{path}.{k}")]
    return []


def validate(doc: dict) -> None:
    contract = json.loads((ROOT / "packages/contracts/analysis.openapi.json").read_text())
    defs, w = contract["components"]["schemas"], doc["weekly"]
    schema = {"$ref": "#/components/schemas/AnalysisReport", "components": contract["components"]}
    errors = [f"{e.json_path}: {e.message}" for e in jsonschema.Draft202012Validator(schema).iter_errors(doc)]
    errors += [f"không khai báo: {p}" for p in sorted(set(undeclared(w, defs["WeeklyReport"], defs, "weekly")))]
    if errors:
        raise SystemExit("\n".join(errors[:40]))
    sim, change = doc["deep"]["simulation_risk"], w["change"]
    rules = {
        "tổng đóng góp bằng score_delta": abs(sum(change["factor_points"].values()) + change["market_points"] - change["score_delta"]) < 0.05,
        "tuần cuối của history là kỳ này": w["history"][-1]["last_session"] == doc["last_session"] and w["history"][-1]["score"] == doc["final_score"],
        "nón khớp simulation_risk": abs(w["cone"][-1]["p05"] - sim["return_p05"]) < 2e-4 and abs(w["cone"][-1]["p95"] - sim["return_p95"]) < 2e-4,
        "rank_shares cộng bằng 1": abs(sum(x["share"] for x in w["scenarios"]["rank_shares"]) - 1) < 1e-4,
        "ô tốt nhất khớp trade_plan": abs(w["plan_grid"]["net_expectancy_atr"][w["plan_grid"]["best"]["stop_index"]][w["plan_grid"]["best"]["target_index"]]
                                          - doc["trade_plan"]["expectancy_net_atr"]) < 2e-3,
        "ba phần biến động cộng bằng 1": w["peers"] is None or abs(sum(w["peers"][k] for k in ("market_share", "group_share", "own_share")) - 1) < 1e-4,
        "mục lời khớp khối dữ liệu": {x["section"] for x in w["narrative"]} >= {"cover", "method"}
                                       and ("patterns" in {x["section"] for x in w["narrative"]}) == (w["patterns"] is not None)}
    errors = [f"sai quy tắc: {name}" for name, ok in rules.items() if not ok]
    if errors:
        raise SystemExit("\n".join(errors))


if __name__ == "__main__":
    symbol, exchange, out = sys.argv[1:4]
    doc = report(build(symbol, exchange))
    validate(doc)
    with open(out, "w") as f:
        json.dump(doc, f, ensure_ascii=False)
    print(f"khớp hợp đồng: {out} ({os.path.getsize(out) / 1024:.0f} KB, khối weekly {len(json.dumps(doc['weekly'])) / 1024:.0f} KB)")
