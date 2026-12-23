"""Vietnamese text of the weekly report, produced by fixed rules from its own
numbers (decision 0028). No language model, no number that is not in the report."""
from __future__ import annotations

import math
from typing import Any

FACTORS = {
    "sharpe": "Sharpe", "forecast_ret": "Dự báo sau phí", "forecast_conf": "Độ tin cậy dự báo", "cmf": "Dòng tiền",
    "trend_quality": "Chất lượng xu hướng", "alpha_composite": "Alpha tổng hợp", "hmm_regime": "Trạng thái giá",
    "lock_safety": "An toàn T+2", "vol_regime": "Trạng thái biến động", "distribution_quality": "Chất lượng phân phối",
    "liquidity": "Thanh khoản", "data_quality": "Chất lượng dữ liệu"}
RANK_NAMES = {"SWING BUY": "Rất tích cực", "BUY & HOLD": "Tích cực", "THEO DÕI": "Trung tính", "YẾU": "Yếu",
              "TRÁNH": "Tiêu cực"}
# Results of the checks in research/2026-12-weekly-quant-report.
ANALOG_CHECK = "Thử trên 757 thời điểm của 6 mã, cách này đoán hướng kém hơn tỷ lệ nền, nên đừng dùng nó để đoán giá."
REPLAY_CHECK = ("Thử trên 150 tuần cũ của 6 mã, điểm thật nằm trong dải 5–95% của phép phát lại ở 87% số lần, và phép "
                "này hơi lạc quan.")


def num(v: float, d: int = 0, sign: bool = False) -> str:
    v = round(v, d) + 0.0
    s = f"{abs(v):,.{d}f}".replace(",", "\0").replace(".", ",").replace("\0", ".")
    return ("−" if v < 0 else "+" if sign and v > 0 else "") + s


def pct(v: float, d: int = 1, sign: bool = False) -> str:
    return num(v * 100, d, sign) + "%"


def points(v: float, sign: bool = False) -> str:
    return num(v, 1, sign)


def vnd(v: float) -> str:
    return num(v) + " đ"


def billion(v: float) -> str:
    v /= 1e9
    return num(v, 0 if v >= 100 else 1) + " tỷ"


def dmy(iso: str) -> str:
    y, m, d = iso.split("-")
    return f"{d}/{m}/{y}"


def join(names: list[str]) -> str:
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " và " + names[-1]


def _note(title: str, lead: str | None = None, plain: str | None = None, caution: str | None = None) -> dict:
    return {"title": title, "lead": lead, "plain": plain, "caution": caution}


def _cover(symbol: str, deep: dict, w: dict) -> dict:
    change = w["change"]
    if change["notable"]:
        move = ("tăng" if change["score_delta"] > 0 else "giảm") + " rõ so với tuần trước"
    else:
        move = "chưa đổi đáng kể so với tuần trước"
    return _note(f"Xếp hạng {RANK_NAMES[deep['final_score']['rank']]}, {move}")


def _summary(symbol: str, deep: dict, w: dict) -> dict:
    final = deep["final_score"]
    weights, factors, rank = final["weights"], final["factors"], RANK_NAMES[final["rank"]]
    lost = sorted(weights, key=lambda k: -weights[k] * (100 - factors[k]))[:2]
    top = max((k for k in weights if k != "data_quality"), key=lambda k: weights[k] * factors[k])
    raw = sum(weights[k] * factors[k] for k in weights)
    return _note(
        f"Điểm {points(final['score'])}, xếp hạng {rank}: mất điểm nhiều nhất ở {join([FACTORS[k] for k in lost])}",
        f"Mười hai thành phần cộng lại được {points(raw)} điểm, nhân hệ số thị trường "
        f"{num(final['regime_multiplier'], 2)} còn {points(final['score'])}. Ngoài chất lượng dữ liệu, {FACTORS[top]} "
        "đóng góp nhiều nhất.",
        f"Điểm mô tả trạng thái hiện tại của cổ phiếu theo thang tuyệt đối 0 đến 100. Điểm {points(final['score'])} "
        f"thuộc nhóm {rank}; đây không phải xác suất tăng giá.")


def _change(symbol: str, deep: dict, w: dict) -> dict:
    change = w["change"]
    moves = [(FACTORS[k], v) for k, v in change["factor_points"].items()] + [("Hệ số thị trường", change["market_points"])]
    ups = [n for n, v in sorted(moves[:-1], key=lambda x: -x[1]) + moves[-1:] if v >= 0.3]
    downs = [n for n, v in moves[-1:] + sorted(moves[:-1], key=lambda x: x[1]) if v <= -0.3]
    parts = ([f"{join(ups[:2])} kéo lên"] if ups else []) + ([f"{join(downs[:2])} kéo xuống"] if downs else [])
    return _note(
        f"Điểm đổi {points(change['score_delta'], True)} trong tuần: "
        f"{'; '.join(parts) or 'không thành phần nào đổi đáng kể'}",
        "Mức đổi vượt dao động thường gặp giữa hai tuần, nên cách đọc cổ phiếu tuần này khác tuần trước."
        if change["notable"] else
        "Mức đổi này nằm trong dao động thường gặp giữa hai tuần, nên chưa đủ để đổi cách đọc cổ phiếu.",
        "Hai tuần liền nhau thường lệch gần 5 điểm. Chỉ những thay đổi lớn hơn mức đó mới đáng để ý.")


def _relative(symbol: str, deep: dict, w: dict) -> dict:
    rel = w["relative"]
    last, excess = rel["series"][-1], [x["own"] - x["index"] for x in rel["weeks"]]
    gap, wins = last["own"] - last["index"], sum(v > 0 for v in excess)
    return _note(
        f"{symbol} {'hơn' if gap > 0 else 'kém'} VN-Index {num(abs(gap) * 100, 1)} điểm phần trăm sau "
        f"{len(rel['series']) - 1} phiên",
        f"Cổ phiếu {pct(last['own'], 1, True)}, VN-Index {pct(last['index'], 1, True)} từ {dmy(rel['start'])}. "
        f"Tuần gần nhất chênh {pct(excess[-1], 1, True)}.",
        f"Trong {len(excess)} tuần gần nhất, {symbol} hơn VN-Index {wins} tuần và kém {len(excess) - wins} tuần.")


def _peers(symbol: str, deep: dict, w: dict) -> dict | None:
    g = w["peers"]
    if g is None:
        return None
    strong = [x["symbol"] for x in g["members"] if x["in_group"] and x["corr_recent"] > g["noise_level"]]
    share, last = num(g["own_share"] * 100), g["returns"][-1]
    gap = last["own"] - last["group"]
    return _note(
        f"{symbol} đi cùng nhịp với {join(strong[:3])}; {share}% biến động là của riêng mã" if g["held"] and strong
        else f"Chưa có nhóm cùng nhịp ổn định: {share}% biến động là của riêng {symbol}",
        f"Nhóm do thuật toán chọn từ {g['universe_count']} mã thanh khoản cao, chỉ theo lợi suất ngày sau khi trừ ảnh "
        "hưởng của VN-Index, không dùng phân ngành.",
        f"{symbol} {'hơn' if gap >= 0 else 'kém'} nhóm {num(abs(gap) * 100, 1)} điểm phần trăm sau 60 phiên."
        if g["held"] else "Diễn biến của các mã khác giúp ít cho việc đọc mã này.")


def _volatility(symbol: str, deep: dict, w: dict) -> dict:
    v = w["volatility"]
    level = "thấp" if v["percentile"] < 1 / 3 else "cao" if v["percentile"] > 2 / 3 else "trung bình"
    below = abs(deep["research"]["drawdown"][-1]["value"])
    lead = f"Biến động 20 phiên là {pct(v['series'][-1]['value'])} mỗi năm, trung vị 12 tháng là {pct(v['median'])}."
    half_life = deep["modules"]["garch"].get("half_life")
    if half_life:
        lead += f" Cú sốc biến động giảm một nửa sau khoảng {num(half_life)} phiên."
    return _note(f"Biến động ở mức {level} so với 12 tháng, "
                 + (f"giá còn cách đỉnh {pct(below, 0)}" if below >= 0.005 else "giá đang ở vùng đỉnh"), lead)


def _liquidity(symbol: str, deep: dict, w: dict) -> dict:
    flow = deep["modules"]["flow"].get("cmf_20")
    out, cap = w["exit"], w["exit"]["participation"] * deep["liquidity"]["adv20_vnd"]
    size = out["positions"][1]
    days = "dưới 1 phiên" if size["sessions"] < 1 else f"{num(math.ceil(size['sessions'] - 1e-9))} phiên"
    title = f"Khoản {num(size['value_vnd'] / 1e9)} tỷ đồng cần {days} để thoát"
    if flow is not None:
        title += ", dòng tiền " + ("nghiêng về bên mua" if flow > 0.05 else "nghiêng về bên bán" if flow < -0.05 else "cân bằng")
    return _note(title, f"Tính với giả định chỉ bán tối đa {num(out['participation'] * 100)}% giá trị giao dịch bình quân "
                        f"mỗi phiên, tức {billion(cap)} đồng.")


def _forecast(symbol: str, deep: dict, w: dict) -> dict:
    last, price = w["cone"][-1], deep["trade_plan"]["entry"]
    return _note(
        f"Sau 10 phiên, dải 90% trải từ {pct(last['p05'], 1, True)} đến {pct(last['p95'], 1, True)}, trung vị "
        f"{pct(last['p50'], 1, True)}",
        "Dải rộng hơn nhiều so với trung vị: mô hình đo được mức rủi ro, còn hướng giá thì gần như không đo được.",
        f"Mô hình cho rằng 10 phiên nữa giá có khoảng 90% khả năng nằm trong {vnd(price * (1 + last['p05']))} đến "
        f"{vnd(price * (1 + last['p95']))}.",
        "trung vị âm hay dương không phải tín hiệu bán hay mua. Kiểm định lịch sử cho thấy xác suất tăng của mô hình "
        "không tốt hơn tỷ lệ nền.")


def _check(symbol: str, deep: dict, w: dict) -> dict:
    n, covered, rho = (w["band_check"][k] for k in ("graded", "covered", "score_return_rank_corr"))
    if not n:
        return _note(f"Chưa có dự báo cũ nào của {symbol} đủ 10 phiên để kiểm chứng",
                     "Kết quả sẽ có khi các tuần đã chấm đủ 10 phiên.")
    # 10-session windows overlap by half, so only about n/2 are independent.
    clear = rho is not None and abs(rho) > 2 / math.sqrt(n / 2)
    if clear:
        verdict = "điểm cao đi cùng lợi suất " + ("cao hơn" if rho > 0 else "thấp hơn")
    else:
        verdict = "điểm số chưa cho thấy khả năng dự báo lợi suất"
    return _note(
        f"Dải dự báo đúng {covered}/{n} lần; {verdict} của {symbol}",
        "Mỗi tuần mô hình được chấm lại trên dữ liệu đến đúng tuần đó, rồi so với giá thật 10 phiên sau. Mục tiêu của "
        f"dải là 90%, thực tế đạt {num(covered / n * 100)}%.",
        "Quan hệ này đo trên một mã trong hơn một năm, chưa đủ để coi là quy luật." if clear else
        "Nên dùng dải để định cỡ rủi ro. Điểm số có ích khi so nhiều cổ phiếu trong thời gian dài, chưa đủ để đoán "
        "riêng một mã.")


def _patterns(symbol: str, deep: dict, w: dict) -> dict | None:
    p = w["patterns"]
    if p is None:
        return None
    season, similar = p["seasonality"], p["analogs"]
    peak = max(season["months"], key=lambda m: abs(m["mean_excess"] / m["standard_error"]) if m["standard_error"] else 0.0)
    clear = season["p_value"] < 0.05
    return _note(
        f"Tháng {peak['month']} khác thường hơn ngẫu nhiên, còn các giai đoạn giống hiện tại không chỉ ra hướng" if clear
        else f"Mùa vụ và các giai đoạn giống hiện tại đều chưa cho {symbol} một hướng đáng tin",
        "Hai cách đọc phổ biến được đưa qua kiểm định trước khi dùng. Kết quả trang này không tham gia vào điểm số hay "
        "dự báo.",
        f"Kiểm định cho p = {num(season['p_value'], 2)}. Cứ 20 mã không có mùa vụ thì khoảng một mã vẫn đạt mức này nhờ "
        "may rủi." if clear else
        f"Xáo ngẫu nhiên thứ tự các tháng, {num(season['p_value'] * 100)}% số lần vẫn có một tháng nổi bật ngang hoặc hơn "
        "dữ liệu thật.",
        f"sau {similar['horizon_sessions']} phiên có {similar['up_count']}/{len(similar['paths'])} giai đoạn tăng, tỷ lệ "
        f"nền của mã là {num(similar['base_up_rate'] * 100)}%. {ANALOG_CHECK}")


def _scenarios(symbol: str, deep: dict, w: dict) -> dict:
    s, final = w["scenarios"], deep["final_score"]
    stay = next(x["share"] for x in s["rank_shares"] if x["rank"] == final["rank"])
    gap, moved = abs(s["median_score"] - final["score"]), num((1 - stay) * 100)
    if gap >= 5 and s["regime_change_share"] >= 0.5:
        plain = ("Điểm hiện tại chịu ảnh hưởng nhiều từ trạng thái thị trường. Một tuần bình thường của VN-Index đã đủ "
                 "làm điểm đổi đáng kể.")
    elif gap >= 5:
        plain = ("Trung vị phát lại lệch xa điểm hiện tại, nên điểm tuần này khó giữ nguyên nếu tuần tới giống các tuần "
                 "đã qua.")
    elif stay < 0.75:
        plain = (f"Trung vị phát lại gần điểm hiện tại, nhưng xếp hạng vẫn đổi ở {moved}% trường hợp. Đừng coi xếp hạng "
                 "tuần này là cố định.")
    else:
        plain = ("Một tuần bình thường ít làm điểm đổi nhiều; cần giá hoặc thị trường chuyển động mạnh thì xếp hạng mới "
                 "đổi.")
    return _note(
        f"Phát lại {len(s['points'])} tuần đã qua: {moved}% trường hợp xếp hạng rời nhóm {RANK_NAMES[final['rank']]}",
        f"Trung vị điểm của các tuần phát lại là {points(s['median_score'])}, so với {points(final['score'])} hiện tại. "
        f"Ở {num(s['regime_change_share'] * 100)}% trường hợp, trạng thái VN-Index đổi và kéo hệ số thị trường đổi theo.",
        plain,
        "đây là độ nhạy của điểm nếu lặp lại các tuần đã có trong 12 tháng, không phải xác suất của tuần tới. "
        + REPLAY_CHECK)


def _levels(symbol: str, deep: dict, w: dict) -> dict:
    grid, plan = w["plan_grid"], deep["trade_plan"]
    best, net = grid["best"], plan["expectancy_net_atr"]
    if grid["state"] == "POSITIVE":
        title = f"Kế hoạch có kỳ vọng {num(net, 2, True)} ATR sau phí"
    elif grid["state"] == "FLAT":
        title = f"Kế hoạch gần hoà vốn: kỳ vọng {num(net, 2, True)} ATR, nằm trong sai số mô phỏng"
    elif max(v for row in grid["net_expectancy_atr"] for v in row) <= 0:
        title = "Không cặp dừng lỗ và mục tiêu nào có kỳ vọng dương sau phí"
    else:
        title = "Kế hoạch giao dịch chưa đạt điều kiện của mô hình"
    return _note(
        title,
        f"Với cặp tốt nhất, {pct(best['stop_first'])} đường mô phỏng chạm dừng lỗ trước, {pct(best['target_first'])} chạm "
        f"mục tiêu trước, {pct(best['neither'])} không chạm mức nào trong 10 phiên. Sai số chuẩn của kỳ vọng là "
        f"{num(best['standard_error_atr'], 2)} ATR.")


def _method(symbol: str, deep: dict, w: dict) -> dict:
    return _note("Điểm số đo trạng thái giá, bằng chứng dự báo còn yếu",
                 "Điểm là tổng có trọng số của 12 thành phần, nhân hệ số trạng thái VN-Index. Mọi con số trong báo cáo "
                 "tính lại từ đầu tại phiên chốt.")


SECTIONS = {"cover": _cover, "summary": _summary, "change": _change, "relative": _relative, "peers": _peers,
            "volatility": _volatility, "liquidity": _liquidity, "forecast": _forecast, "check": _check,
            "patterns": _patterns, "scenarios": _scenarios, "levels": _levels, "method": _method}


def narrate(symbol: str, deep: dict[str, Any], weekly: dict[str, Any]) -> list[dict]:
    out = []
    for section, write in SECTIONS.items():
        note = write(symbol, deep, weekly)
        if note is not None:
            out.append({"section": section, **note})
    return out
