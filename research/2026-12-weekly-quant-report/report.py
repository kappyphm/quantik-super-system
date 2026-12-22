"""Dựng HTML 13 trang của báo cáo tuần. Chữ trên trang sinh bằng luật từ số liệu của model.build()."""
import math
import os
import re
import sys
from datetime import date
from html import escape, unescape

from charts import (AXIS, GOLD, GOLD_TEXT, GREEN, GRID, INK, MIST, MUTED, NAVY, RED, STEEL, STONE, Plot, area, dot,
                    hbars, heatmap, line, mix, num, pct, poly, rect, svg, text)
from model import RANK_CUTS, STOPS, TARGETS, TYPICAL_MOVE, build

NAMES = {
    "sharpe": "Sharpe", "forecast_ret": "Dự báo sau phí", "forecast_conf": "Độ tin cậy dự báo", "cmf": "Dòng tiền",
    "trend_quality": "Chất lượng xu hướng", "alpha_composite": "Alpha tổng hợp", "hmm_regime": "Trạng thái giá",
    "lock_safety": "An toàn T+2", "vol_regime": "Trạng thái biến động", "distribution_quality": "Chất lượng phân phối",
    "liquidity": "Thanh khoản", "data_quality": "Chất lượng dữ liệu"}
MEASURES = {
    "lock_safety": "Tỷ lệ đường mô phỏng lỗ quá 3% sau 10 phiên", "trend_quality": "Độ sạch và độ dốc của đường giá 20 phiên",
    "liquidity": "Giá trị giao dịch bình quân 20 phiên", "forecast_ret": "Lợi suất 10 phiên theo mô hình động lượng",
    "data_quality": "Độ đủ và độ mới của 252 phiên giá", "alpha_composite": "Lợi suất vượt VN-Index 10 và 20 phiên",
    "cmf": "Dòng tiền Chaikin 20 phiên", "hmm_regime": "Pha tăng, đi ngang hoặc giảm theo MA20 và MA50",
    "vol_regime": "Biến động 10 phiên so với 60 phiên", "sharpe": "Lợi suất trên biến động, 252 phiên",
    "forecast_conf": "Tỷ trọng mô hình cùng hướng", "distribution_quality": "Số kiểm định phân phối bị bác bỏ"}
# Rank IC 2023-2026 và t, theo docs/analysis/analysis-engine-validation.md.
IC = {"lock_safety": (0.044, 1.9), "trend_quality": (0.025, 1.7), "cmf": (0.014, 1.0), "alpha_composite": (0.005, 0.3),
      "forecast_ret": (0.002, 0.1), "hmm_regime": (0.0, 0.0), "forecast_conf": (-0.014, -1.6),
      "distribution_quality": (-0.022, -1.2)}
REGIMES = {"BULL": "tăng", "NEUTRAL": "trung tính", "WEAK": "yếu", "BEAR": "giảm", "CRISIS": "khủng hoảng", "UNKNOWN": "chưa xác định"}
PARTICIPATION, EXIT_SIZES = 0.05, (1e9, 5e9, 20e9, 100e9)
# context_check.py.
ANALOG_CHECK = "Thử trên 757 thời điểm của 6 mã, cách này đoán hướng kém hơn tỷ lệ nền, nên đừng dùng nó để đoán giá."
DISCLAIMER = ("Kết quả mô hình định lượng chạy trên dữ liệu lịch sử, chưa được kiểm chứng ngoài mẫu. Đây là thông tin tham "
              "khảo, không phải khuyến nghị đầu tư hay lời mời mua bán. Bạn tự chịu trách nhiệm với quyết định giao dịch của mình.")


def dmy(iso: str, year=True) -> str:
    y, m, d = iso.split("-")
    return f"{d}/{m}/{y}" if year else f"{d}/{m}"


def vnd(v: float) -> str:
    return num(v) + " đ"


def bn(v: float) -> str:
    v /= 1e9
    return num(v, 0 if v >= 100 else 1) + " tỷ"


def points(v: float, sign=False) -> str:
    return num(v, 1, sign)


def join(names: list[str]) -> str:
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " và " + names[-1]


def kpi(label, value, note="", color=NAVY, big=False) -> str:
    return (f'<div class="kpi"><i style="background:{color}"></i><p class="k-label">{escape(label)}</p>'
            f'<p class="k-value{" big" if big else ""}" style="color:{color}">{escape(value)}</p>'
            f'<p class="k-note">{escape(note)}</p></div>')


def fig(title, body, note="") -> str:
    extra = f'<p class="fig-note">{escape(note)}</p>' if note else ""
    return f'<figure><figcaption>{escape(title)}</figcaption>{body}{extra}</figure>'


def plain(s) -> str:
    return f'<div class="plain"><b>Nói đơn giản</b><p>{escape(s)}</p></div>'


def caution(s) -> str:
    return f'<p class="caution"><b>Dễ đọc nhầm:</b> {escape(s)}</p>'


def legend(*items) -> str:
    return '<p class="legend">' + "".join(
        f'<span><i style="background:{c}"></i>{escape(t)}</span>' for c, t in items) + "</p>"


class Book:
    def __init__(self, m, source):
        self.m, self.source, self.pages, self.notes = m, source, [], []

    def page(self, section, title, lead, body, basis):
        pick = lambda pattern: (lambda x: unescape(x.group(1)).strip() if x else None)(re.search(pattern, body))
        self.notes.append({"title": title, "lead": lead, "plain": pick(r'<div class="plain"><b>.*?</b><p>(.*?)</p>'),
                           "caution": pick(r'<p class="caution"><b>.*?</b>(.*?)</p>')})
        no = len(self.pages) + 1
        self.pages.append(
            f'<section class="page"><header><span>▶ {escape(section)}</span><span>{self.m["symbol"]} · {no:02d}</span></header>'
            f'<h1>{escape(title)}</h1><p class="lead">{escape(lead)}</p><main>{body}</main>'
            f'<footer>Nguồn: {escape(self.source)}; {escape(basis)}. Tính toán: Quantik.</footer></section>')


# ---------- Các trang ----------

def movement(m) -> str:
    d = m["score"] - m["prev_score"]
    if abs(d) < 5:
        return "chưa đổi đáng kể so với tuần trước"
    return ("tăng" if d > 0 else "giảm") + " rõ so với tuần trước"


def plan_state(m) -> str:
    """Kỳ vọng sau phí nhỏ hơn hai sai số chuẩn của mô phỏng thì không tách được khỏi 0."""
    if not m["plan"]["valid"]:
        return "none"
    return "positive" if m["plan"]["expectancy_net_atr"] > 2 * m["outcome"][4] else "flat"


def cover(b):
    m, w, h = b.m, 1920, 1080
    lo, hi = min(c[0] for c in m["cone"]) * 1.5, max(c[1] for c in m["cone"]) * 1.5
    x = lambda i: 1000 + i / 10 * 920
    y = lambda v: 540 - (v / max(abs(lo), abs(hi))) * 430
    parts = [poly([(x(i), y(math.expm1(v))) for i, v in enumerate(p)], "#7FA6C2", 1).replace("/>", ' opacity=".22"/>')
             for p in m["paths"][:260]]
    parts.append(poly([(x(i), y(c[3])) for i, c in enumerate(m["cone"])], GOLD, 4))
    parts.append(dot(x(0), y(0), GOLD, 10))
    iso = date.fromisoformat(m["date"]).isocalendar()
    plan = {"positive": "Kỳ vọng sau phí dương", "flat": "Gần hoà vốn sau phí", "none": "Không đạt điều kiện"}[plan_state(m)]
    stats = [("Giá đóng cửa", vnd(m["close"])), ("Điểm định lượng", points(m["score"]) + " / 100"),
             ("Dải 90% sau 10 phiên", f"{pct(m['cone'][-1][0], 1, True)} đến {pct(m['cone'][-1][1], 1, True)}"),
             ("Kế hoạch giao dịch", plan)]
    b.notes.append({"title": f"Xếp hạng {m['rank']}, {movement(m)}", "lead": None, "plain": None, "caution": None})
    b.pages.append(
        f'<section class="page cover">{svg(w, h, parts)}<div class="cover-in"><p class="brand">QUANTIK</p>'
        f'<p class="kicker">Báo cáo định lượng tuần · Tuần {iso.week}/{iso.year}</p><h1>{m["symbol"]}</h1>'
        f'<h2>Xếp hạng {m["rank"]}, {movement(m)}</h2>'
        f'<div class="cover-stats">{"".join(f"<div><p>{escape(a)}</p><b>{escape(v)}</b></div>" for a, v in stats)}</div>'
        f'<p class="cover-foot">Chốt phiên {dmy(m["date"])} · {m["exchange"]} · Các đường bên phải là đường giá mô phỏng cho 10 phiên tới</p>'
        f'</div></section>')


def summary(b):
    m = b.m
    w = m["weights"]
    order = sorted(w, key=lambda k: -w[k])
    lost = sorted(w, key=lambda k: -w[k] * (100 - m["factors"][k]))[:2]
    top = max((k for k in w if k != "data_quality"), key=lambda k: w[k] * m["factors"][k])
    p = Plot(720, 480, 0, 100, lambda t: num(t), left=52, right=128, at=[0, 35, 50, 65, 80, 100])
    cuts = [c for c, _ in RANK_CUTS] + [0]
    upper = 100
    for cut, name in RANK_CUTS:
        p.add(text(p.w - 116, p.y((cut + upper) / 2) + 6, name, 18, MUTED if name != m["rank"] else NAVY,
                   500 if name != m["rank"] else 700))
        upper = cut
    pts = [(p.x(i, len(m["weeks"])), p.y(x["score"])) for i, x in enumerate(m["weeks"])]
    p.add(poly(pts, NAVY, 4), dot(*pts[-1], GOLD, 9))
    p.date_axis([dmy(x["date"], False) for x in m["weeks"]], 5)
    bars = hbars(600, [(NAMES[k], w[k] * m["factors"][k], points(w[k] * m["factors"][k]) + " / " + num(w[k] * 100), NAVY, w[k] * 100)
                       for k in order], 215, 25, row_h=40, bar_h=20, value_w=100)
    right = (kpi("Điểm tuần này", points(m["score"]), f"Xếp hạng {m['rank']}", big=True)
             + kpi("So với tuần trước", points(m["score"] - m["prev_score"], True),
                   f"Mức đổi điển hình giữa hai tuần là {points(TYPICAL_MOVE)} điểm", GOLD_TEXT)
             + kpi("Hệ số thị trường", "× " + num(m["multiplier"], 2),
                   f"VN-Index đang ở trạng thái {REGIMES[m['now']['index_regime']['regime']]}", STEEL))
    b.page("I · Tóm tắt tuần",
           f"Điểm {points(m['score'])}, xếp hạng {m['rank']}: mất điểm nhiều nhất ở {join([NAMES[k] for k in lost])}",
           f"Mười hai thành phần cộng lại được {points(m['raw'])} điểm, nhân hệ số thị trường {num(m['multiplier'], 2)} còn "
           f"{points(m['score'])}. Ngoài chất lượng dữ liệu, {NAMES[top]} đóng góp nhiều nhất.",
           f'<div class="cols">{fig(f"Điểm cuối tuần, {len(m["weeks"])} tuần gần nhất", p.render())}'
           f'{fig("Điểm đạt được trên điểm tối đa", bars)}<aside>{right}</aside></div>'
           + plain(f"Điểm mô tả trạng thái hiện tại của cổ phiếu theo thang tuyệt đối 0 đến 100. Điểm {points(m['score'])} "
                   f"thuộc nhóm {m['rank']}; đây không phải xác suất tăng giá."),
           f"giá điều chỉnh 252 phiên đến {dmy(m['date'])}")


def change(b):
    m = b.m
    d = m["score"] - m["prev_score"]
    moves = sorted(((NAMES[k], v) for k, v in m["deltas"].items() if abs(v) >= 0.05), key=lambda x: -x[1])
    if abs(m["market_delta"]) >= 0.05:
        moves.append(("Hệ số thị trường", m["market_delta"]))
    rest = d - sum(v for _, v in moves)
    if abs(rest) >= 0.05:
        moves.append(("Khác", rest))
    levels = [m["prev_score"]]
    for _, v in moves:
        levels.append(levels[-1] + v)
    span = [*levels, m["score"]]
    n, w, row = len(moves) + 2, 820, 54
    lo, hi = min(span) - 1.5, max(span) + 1.5
    x = lambda v: 230 + (v - lo) / (hi - lo) * (w - 230 - 90)
    parts = [text(0, row * 0.5 + 6, "Tuần trước", 19, INK, 700), text(0, (n - 0.5) * row + 6, "Tuần này", 19, INK, 700)]
    for i, v in ((0, m["prev_score"]), (n - 1, m["score"])):
        parts += [line(x(v), i * row + 10, x(v), (i + 1) * row - 10, NAVY, 6), text(x(v) + 14, (i + 0.5) * row + 7, points(v), 21, NAVY, 700)]
    for i, (name, v) in enumerate(moves, 1):
        a, c = levels[i - 1], levels[i]
        y0 = i * row + 13
        parts += [text(0, y0 + 20, name, 19), rect(x(min(a, c)), y0, max(abs(x(c) - x(a)), 2), 28, GREEN if v > 0 else RED),
                  text(x(max(a, c)) + 12, y0 + 21, points(v, True), 19, GREEN if v > 0 else RED, 700)]
        parts.append(line(x(a), y0 - 26, x(a), y0, AXIS, 1.5))
    fall = svg(w, n * row, parts)

    shown = sorted((k for k in m["weights"] if k != "data_quality"), key=lambda k: -m["weights"][k])
    w2, row2 = 820, 42
    x2 = lambda v: 230 + v / 100 * (w2 - 230 - 30)
    parts = []
    for t in (0, 25, 50, 75, 100):
        parts += [line(x2(t), 0, x2(t), len(shown) * row2, GRID), text(x2(t), len(shown) * row2 + 26, num(t), 18, MUTED, 500, "middle")]
    for i, k in enumerate(shown):
        y, a, c = (i + 0.5) * row2, m["prev_factors"][k], m["factors"][k]
        color = GREEN if c - a >= 5 else RED if c - a <= -5 else STEEL
        parts += [text(0, y + 6, NAMES[k], 19), line(x2(a), y, x2(c), y, color, 5), dot(x2(a), y, MIST, 7), dot(x2(c), y, color, 9)]
    dumb = svg(w2, len(shown) * row2 + 34, parts)
    ups, downs = [n for n, v in moves if v >= 0.3 and n != "Khác"], [n for n, v in reversed(moves) if v <= -0.3 and n != "Khác"]
    why = "; ".join(([f"{join(ups[:2])} kéo lên"] if ups else []) + ([f"{join(downs[:2])} kéo xuống"] if downs else [])) or "không thành phần nào đổi đáng kể"
    noise = abs(d) < 5
    b.page("II · Thay đổi trong tuần", f"Điểm đổi {points(d, True)} trong tuần: {why}",
           (f"Mức đổi này nằm trong dao động thường gặp giữa hai tuần, nên chưa đủ để đổi cách đọc cổ phiếu."
            if noise else "Mức đổi vượt dao động thường gặp giữa hai tuần, nên cách đọc cổ phiếu tuần này khác tuần trước."),
           f'<div class="cols">{fig("Từ điểm tuần trước đến điểm tuần này", fall)}'
           f'{fig("Từng thành phần trên thang 0 đến 100", dumb + legend((MIST, "Tuần trước"), (STEEL, "Tuần này, đổi dưới 5 điểm"), (GREEN, "Tăng từ 5"), (RED, "Giảm từ 5")))}</div>'
           + plain("Hai tuần liền nhau thường lệch gần 5 điểm. Chỉ những thay đổi lớn hơn mức đó mới đáng để ý."),
           f"so phiên {dmy(m['weeks'][-2]['date'])} với phiên {dmy(m['date'])}")


def relative(b):
    m, r = b.m, b.m["relative"]
    lo, hi = min(min(a, c) for _, a, c in r), max(max(a, c) for _, a, c in r)
    p = Plot(1260, 340, lo, hi, lambda t: pct(t, 0), right=150)
    own, mkt = r[-1][1], r[-1][2]
    p.add(poly([(p.x(i, len(r)), p.y(c)) for i, (_, _, c) in enumerate(r)], MIST, 3),
          poly([(p.x(i, len(r)), p.y(a)) for i, (_, a, _) in enumerate(r)], NAVY, 4))
    ya, yc = p.y(own), p.y(mkt)
    if abs(ya - yc) < 26:
        mid, s = (ya + yc) / 2, 1 if ya > yc else -1
        ya, yc = mid + 13 * s, mid - 13 * s
    p.add(text(p.w - 140, ya + 6, f"{m['symbol']} {pct(own, 1, True)}", 18, NAVY, 700),
          text(p.w - 140, yc + 6, f"VNI {pct(mkt, 1, True)}", 18, MUTED, 600))
    p.date_axis([dmy(d, False) for d, _, _ in r], 6)
    wk = m["weekly"]
    ex = [x["excess"] for x in wk]
    q = Plot(1260, 240, min(ex + [0]), max(ex + [0]), lambda t: pct(t, 0), right=150, n=4)
    for i, v in enumerate(ex):
        x0, step = q.band(i, len(ex))
        q.add(rect(x0 + step * 0.18, min(q.y(v), q.y(0)), step * 0.64, abs(q.y(v) - q.y(0)), GREEN if v > 0 else RED))
    q.date_axis([dmy(x["date"], False) for x in wk], 6, True)
    wins, gap, a = sum(v > 0 for v in ex), own - mkt, m["now"]["modules"]["alpha"]
    right = (kpi("Chênh lệch 20 phiên", pct(a["rs_20d"], 1, True), "Lợi suất trừ VN-Index", RED if a["rs_20d"] < 0 else GREEN, True)
             + kpi("Chênh lệch 10 phiên", pct(a["rs_10d"], 1, True), "Lợi suất trừ VN-Index", STEEL)
             + kpi("Beta", num(a["beta"], 2), f"VN-Index đổi 1% thì mã đổi khoảng {num(abs(a['beta']), 2)}% {'cùng' if a['beta'] >= 0 else 'ngược'} chiều", STEEL)
             + plain(f"Trong {len(ex)} tuần gần nhất, {m['symbol']} hơn VN-Index {wins} tuần và kém {len(ex) - wins} tuần."))
    b.page("III · Sức mạnh tương đối",
           f"{m['symbol']} {'hơn' if gap > 0 else 'kém'} VN-Index {num(abs(gap) * 100, 1)} điểm phần trăm sau {len(r) - 1} phiên",
           f"Cổ phiếu {pct(own, 1, True)}, VN-Index {pct(mkt, 1, True)} từ {dmy(r[0][0])}. Tuần gần nhất chênh {pct(ex[-1], 1, True)}.",
           f'<div class="side"><div>{fig("Lợi suất tích luỹ", p.render())}{fig("Lợi suất tuần của mã trừ VN-Index", q.render())}</div><aside>{right}</aside></div>',
           f"giá điều chỉnh và VN-Index đến {dmy(m['date'])}")


def peer_group(b):
    m, g = b.m, b.m["peers"]
    rows, name = g["rows"], m["symbol"]
    noise = 2 / math.sqrt(120)
    w, row = 800, 48
    lo = min(-0.2, min(min(r[1:]) for r in rows) - 0.05)
    hi = max(0.6, max(max(r[1:]) for r in rows) + 0.05)
    X = lambda v: 90 + (v - lo) / (hi - lo) * (w - 90 - 40)
    h = len(rows) * row
    parts = [rect(X(-noise), 0, X(noise) - X(-noise), h, "#EEF1F3")]
    for t in [x / 10 for x in range(math.ceil(lo * 10 / 2) * 2, int(hi * 10) + 1, 2)]:
        parts += [line(X(t), 0, X(t), h, AXIS if t == 0 else GRID), text(X(t), h + 26, num(t, 1), 18, MUTED, 500, "middle")]
    for i, (sym, old, new) in enumerate(rows):
        y, color = (i + 0.5) * row, NAVY if new > noise else RED
        parts += [text(0, y + 7, sym, 20, INK, 700 if sym in g["group"] else 500), line(X(old), y, X(new), y, color, 4),
                  dot(X(old), y, MIST, 7), dot(X(new), y, color, 9)]
    dumb = svg(w, h + 34, parts)
    own, grp = g["own_path"], g["group_path"]
    v = [x for _, x in own + grp]
    p = Plot(516, h + 34, min(v), max(v), lambda t: pct(t, 0), right=24)
    p.add(poly([(p.x(i, len(grp)), p.y(x)) for i, (_, x) in enumerate(grp)], MIST, 3),
          poly([(p.x(i, len(own)), p.y(x)) for i, (_, x) in enumerate(own)], NAVY, 4))
    p.date_axis([dmy(d, False) for d, _ in own], 4)
    held, gap = g["link"] > noise, own[-1][1] - grp[-1][1]
    strong = [r[0] for r in rows if r[0] in g["group"] and r[2] > noise]
    title = (f"{name} đi cùng nhịp với {join(strong[:3])}; {num(g['own_share'] * 100)}% biến động là của riêng mã" if held and strong
             else f"Chưa có nhóm cùng nhịp ổn định: {num(g['own_share'] * 100)}% biến động là của riêng {name}")
    right = (kpi("Biến động của riêng mã", pct(g["own_share"], 0), "Sau khi trừ VN-Index và nhóm cùng nhịp", big=True)
             + kpi("Do VN-Index", pct(g["market_share"], 0), "Trong 120 phiên gần nhất", STEEL)
             + kpi("Do nhóm cùng nhịp", pct(g["group_share"], 0), "Phần thêm sau VN-Index", STEEL)
             + plain(f"{name} {'hơn' if gap >= 0 else 'kém'} nhóm {num(abs(gap) * 100, 1)} điểm phần trăm sau 60 phiên."
                     if held else "Diễn biến của các mã khác giúp ít cho việc đọc mã này."))
    b.page("III · Cổ phiếu cùng nhịp", title,
           f"Nhóm do thuật toán chọn từ {g['universe']} mã thanh khoản cao, chỉ theo lợi suất ngày sau khi trừ ảnh hưởng của VN-Index, không dùng phân ngành.",
           f'<div class="cols">{fig("Tương quan phần riêng với từng mã", dumb + legend((MIST, "120 phiên trước đó"), (NAVY, "120 phiên gần nhất"), (RED, "Đã mất liên hệ")), "Chữ đậm: 5 mã trong nhóm. Vùng xám: mức có thể do ngẫu nhiên.")}'
           f'{fig("Lợi suất tích luỹ 60 phiên", p.render() + legend((NAVY, name), (MIST, "Bình quân nhóm")))}<aside>{right}</aside></div>',
           f"nhóm chọn bằng 120 phiên trước, đo lại trên 120 phiên đến {dmy(m['date'])}")


def patterns(b):
    m, s, a = b.m, b.m["season"], b.m["analogs"]
    if not s or not a:
        return
    st, name = s["stats"], m["symbol"]
    reach = max(abs(v[0]) + 2 * abs(v[0] / v[1]) if v[1] else abs(v[0]) for v in st.values())
    p = Plot(840, 500, -reach, reach, lambda t: pct(t, 0))
    y, mo, _ = map(int, m["date"].split("-"))
    coming = mo % 12 + 1
    for i in range(12):
        mean, t, _ = st[i + 1]
        x0, step = p.band(i, 12)
        se = abs(mean / t) if t else 0.0
        p.add(rect(x0 + step * 0.2, min(p.y(mean), p.y(0)), step * 0.6, abs(p.y(mean) - p.y(0)), GOLD if i + 1 == coming else STEEL),
              line(x0 + step / 2, p.y(mean - 2 * se), x0 + step / 2, p.y(mean + 2 * se), INK, 2))
        p.xlabel(x0 + step / 2, f"T{i + 1}")
    paths = [x["path"] for x in a["picked"]]
    n, k = len(paths), len(paths[0])
    lows, highs = [min(x) for x in paths], [max(x) for x in paths]
    q = Plot(840, 500, min(lows), max(highs), lambda t: pct(t, 0))
    for path in paths:
        q.add(poly([(q.x(i, k), q.y(v)) for i, v in enumerate(path)], MIST, 2))
    mid = [sorted(x[i] for x in paths)[n // 2] / 2 + sorted(x[i] for x in paths)[(n - 1) // 2] / 2 for i in range(k)]
    q.add(poly([(q.x(i, k), q.y(v)) for i, v in enumerate(mid)], NAVY, 5))
    for i in range(0, k, 5):
        q.xlabel(q.x(i, k), "Hôm đó" if i == 0 else f"{i} phiên", "start" if i == 0 else "end" if i == k - 1 else "middle")
    ups = sum(x[10] > 0 for x in paths)
    base = sum(x > 0 for x in a["base"]) / len(a["base"])
    peak = max(st, key=lambda i: abs(st[i][1]))
    clear = s["p"] < 0.05
    title = (f"Tháng {peak} khác thường hơn ngẫu nhiên, còn các giai đoạn giống hiện tại không chỉ ra hướng" if clear
             else f"Mùa vụ và các giai đoạn giống hiện tại đều chưa cho {name} một hướng đáng tin")
    say = (f"Kiểm định cho p = {num(s['p'], 2)}. Cứ 20 mã không có mùa vụ thì khoảng một mã vẫn đạt mức này nhờ may rủi." if clear
           else f"Xáo ngẫu nhiên thứ tự các tháng, {num(s['p'] * 100)}% số lần vẫn có một tháng nổi bật ngang hoặc hơn dữ liệu thật.")
    years = sorted({v[2] for v in st.values()})
    dates = ", ".join(dmy(x["date"]) for x in a["picked"][:3])
    b.page("IV · Phép thử quy luật lặp lại", title,
           "Hai cách đọc phổ biến được đưa qua kiểm định trước khi dùng. Kết quả trang này không tham gia vào điểm số hay dự báo.",
           f'<div class="cols">{fig("Lợi suất tháng của mã trừ VN-Index, bình quân nhiều năm", p.render(), f"Mỗi tháng có {years[0]}–{years[-1]} năm. Vạch đen: khoảng tin cậy. Cột vàng: tháng tới.")}'
           f'{fig(f"Diễn biến sau {n} giai đoạn giống hiện tại nhất", q.render(), f"Giống nhất: {dates}. Đường đậm: trung vị.")}</div>'
           + plain(say)
           + caution(f"sau 10 phiên có {ups}/{n} giai đoạn tăng, tỷ lệ nền của mã là {num(base * 100)}%. {ANALOG_CHECK}"),
           f"lợi suất ngày từ {dmy(a['start'])} đến {dmy(m['date'])}; giống theo 6 chỉ số lợi suất, biến động và mức giảm từ đỉnh")


def volatility(b):
    m = b.m
    v = [x for _, x in m["vol20"]]
    share = sum(x <= v[-1] for x in v) / len(v)
    level = "thấp" if share < 1 / 3 else "cao" if share > 2 / 3 else "trung bình"
    dd, g, s = m["drawdown"], m["now"]["modules"]["garch"], m["now"]["modules"]["stats"]
    p = Plot(820, 470, 0, max(v), lambda t: pct(t, 0))
    med = sorted(v)[len(v) // 2]
    p.add(poly([(p.x(i, len(v)), p.y(x)) for i, x in enumerate(v)], NAVY, 4),
          line(p.left, p.y(med), p.w - p.right, p.y(med), GOLD, 3, "10 7"), dot(p.x(len(v) - 1, len(v)), p.y(v[-1]), GOLD, 9))
    p.date_axis([dmy(d, False) for d, _ in m["vol20"]], 5)
    q = Plot(820, 470, min(x for _, x in dd), 0, lambda t: pct(t, 0))
    top = [(q.x(i, len(dd)), q.y(x)) for i, (_, x) in enumerate(dd)]
    q.add(area(top, [(x, q.y(0)) for x, _ in top], RED, 0.22), poly(top, RED, 3))
    q.date_axis([dmy(d, False) for d, _ in dd], 5)
    strip = (kpi("Biến động 20 phiên", pct(v[-1]), f"Cao hơn {num(share * 100)}% số phiên trong 12 tháng")
             + kpi("Dự báo phiên tới, quy năm", pct(g["conditional_vol_annualized"]), "Mô hình GARCH(1,1)", STEEL)
             + kpi("Cách đỉnh 12 tháng", pct(dd[-1][1]), f"Mức sâu nhất trong kỳ {pct(s['max_drawdown'])}", RED)
             + kpi("Phiên giảm mạnh nhất", pct(s["min_daily"]), "Trong 252 phiên", RED))
    b.page("III · Biến động và sụt giảm",
           f"Biến động ở mức {level} so với 12 tháng, giá còn cách đỉnh {pct(abs(dd[-1][1]), 0)}",
           f"Biến động 20 phiên là {pct(v[-1])} mỗi năm, trung vị 12 tháng là {pct(med)}. Cú sốc biến động giảm một nửa sau khoảng {num(g['half_life'])} phiên.",
           f'<div class="cols">{fig("Biến động 20 phiên, quy năm", p.render(), "Đường gạch: trung vị 12 tháng.")}'
           f'{fig("Mức giảm so với đỉnh 12 tháng", q.render(), "0% nghĩa là giá đang ở đỉnh của kỳ.")}</div><div class="strip">{strip}</div>',
           f"giá điều chỉnh 252 phiên đến {dmy(m['date'])}")


def liquidity(b):
    m, wk = b.m, b.m["weekly"]
    cap = PARTICIPATION * m["adv"]
    vals = [x["value"] / m["adv"] for x in wk]
    p = Plot(820, 500, 0, max(vals), lambda t: pct(t, 0))
    for i, v in enumerate(vals):
        x0, step = p.band(i, len(vals))
        p.add(rect(x0 + step * 0.16, p.y(v), step * 0.68, p.y(0) - p.y(v), GOLD if i == len(vals) - 1 else STEEL))
    p.date_axis([dmy(x["date"], False) for x in wk], 5, True)
    sizes, days = EXIT_SIZES, [s / cap for s in EXIT_SIZES]
    say = lambda d: "dưới 1 phiên" if d < 1 else f"{num(math.ceil(d - 1e-9))} phiên"
    ex = hbars(820, [(f"{num(s / 1e9)} tỷ đồng", d, say(d), NAVY if d <= 10 else RED) for s, d in zip(sizes, days)], 170, max(days), 100, 46, 160)
    flow, cost = m["now"]["modules"]["flow"]["cmf_20"], m["now"]["cost"]["roundtrip_bps"]
    side = "nghiêng về bên mua" if flow > 0.05 else "nghiêng về bên bán" if flow < -0.05 else "cân bằng"
    ratio = vals[-1]
    strip = (kpi("Giao dịch bình quân 20 phiên", bn(m["adv"]), f"Tuần này bằng {num(ratio * 100)}% mức đó")
             + kpi("Dòng tiền Chaikin 20 phiên", num(flow, 2, True), f"Thang −1 đến +1: {side}", STEEL)
             + kpi("Chi phí một vòng mua bán", pct(cost / 1e4, 2), "Phí, thuế bán và trượt giá ước tính", GOLD_TEXT))
    b.page("III · Dòng tiền và thanh khoản", f"Khoản 5 tỷ đồng cần {say(days[1])} để thoát, dòng tiền {side}",
           f"Tính với giả định chỉ bán tối đa 5% giá trị giao dịch bình quân mỗi phiên, tức {bn(cap)} đồng.",
           f'<div class="cols">{fig("Giá trị giao dịch mỗi phiên theo tuần, so với bình quân 20 phiên", p.render(), "100% bằng bình quân 20 phiên gần nhất. Cột vàng: tuần báo cáo.")}'
           f'{fig("Số phiên cần để thoát theo quy mô vị thế", ex, "Đỏ: cần hơn 10 phiên, dài hơn tầm dự báo của mô hình." if days[-1] > 10 else "Mọi quy mô đều thoát được trong 10 phiên.")}</div><div class="strip">{strip}</div>',
           f"giá và khối lượng khớp lệnh đến {dmy(m['date'])}; giao dịch ước tính bằng giá đóng cửa nhân khối lượng")


def forecast(b):
    m, c = b.m, b.m["cone"]
    p = Plot(760, 560, min(x[0] for x in c), max(x[1] for x in c), lambda t: pct(t, 0), right=112)
    P = lambda k: [(p.x(i, 11), p.y(x[k])) for i, x in enumerate(c)]
    p.add(area(P(1), P(0), "url(#h-navy)", 0.45), area(P(4), P(2), STEEL, 0.55), poly(P(3), NAVY, 4, "12 7"))
    for k, name in ((1, ""), (3, ""), (0, "")):
        p.add(text(p.w - 104, p.y(c[-1][k]) + 6, pct(c[-1][k], 1, True), 19, NAVY, 700))
    for i in (0, 2, 4, 6, 8, 10):
        p.xlabel(p.x(i, 11), "Hôm nay" if i == 0 else f"{i} phiên", "start" if i == 0 else "middle")
    t = m["terminal"]
    q = Plot(520, 560, 0, max(x["probability"] for x in t), lambda v: pct(v, 0), left=64)
    lo, hi = t[0]["lower"], t[-1]["upper"]
    X = lambda v: q.left + (v - lo) / (hi - lo) * (q.w - q.left - q.right)
    for x in t:
        mid = (x["lower"] + x["upper"]) / 2
        q.add(rect(X(x["lower"]) + 1.5, q.y(x["probability"]), X(x["upper"]) - X(x["lower"]) - 3, q.y(0) - q.y(x["probability"]),
                   RED if mid < -0.03 else STEEL))
    for v in [x for x in (-0.3, -0.2, -0.1, 0, 0.1, 0.2, 0.3) if lo <= x <= hi]:
        q.xlabel(X(v), pct(v, 0, True))
    s, k = m["now"]["simulation_risk"], m["tail"]
    right = (kpi("Lỗ quá 3% sau 10 phiên", pct(s["lock_risk_prob_loss_gt_3pct"], 0), "Tỷ lệ trên 1.000 đường mô phỏng", RED, True)
             + kpi("Mức lỗ ở 5% xấu nhất", pct(k["var_95"]), f"Bình quân trong nhóm đó {pct(k['cvar_95'])}", RED)
             + plain(f"Mô hình cho rằng 10 phiên nữa giá có khoảng 90% khả năng nằm trong {vnd(m['close'] * (1 + c[-1][0]))} đến {vnd(m['close'] * (1 + c[-1][1]))}."))
    b.page("IV · Dự báo 10 phiên",
           f"Sau 10 phiên, dải 90% trải từ {pct(c[-1][0], 1, True)} đến {pct(c[-1][1], 1, True)}, trung vị {pct(c[-1][3], 1, True)}",
           "Dải rộng hơn nhiều so với trung vị: mô hình đo được mức rủi ro, còn hướng giá thì gần như không đo được.",
           f'<div class="cols">{fig("Dải lợi suất mô phỏng theo số phiên", p.render() + legend((STEEL, "50% ở giữa"), (MIST, "Dải 90%"), (NAVY, "Trung vị")))}'
           f'{fig("Phân bố lợi suất sau 10 phiên", q.render(), "Đỏ: lỗ quá 3%.")}<aside>{right}</aside></div>'
           + caution("trung vị âm hay dương không phải tín hiệu bán hay mua. Kiểm định lịch sử cho thấy xác suất tăng của mô hình không tốt hơn tỷ lệ nền."),
           f"1.000 đường mô phỏng từ 252 phiên đến {dmy(m['date'])}; dải 90% đã giãn 1,28 lần theo kiểm định 2019–2022")


def check(b):
    m, g = b.m, b.m["graded"]
    n = len(g)
    p = Plot(1000, 520, min(min(x["lo"], x["realized"]) for x in g), max(max(x["hi"], x["realized"]) for x in g), lambda t: pct(t, 0))
    for i, x in enumerate(g):
        x0, step = p.band(i, n)
        hit = x["lo"] <= x["realized"] <= x["hi"]
        p.add(rect(x0 + step * 0.2, p.y(x["hi"]), step * 0.6, p.y(x["lo"]) - p.y(x["hi"]), "#CBD6E0"),
              dot(x0 + step / 2, p.y(x["realized"]), NAVY if hit else RED, 5 if hit else 8))
    p.date_axis([dmy(x["date"], False) if i % 1 == 0 else "" for i, x in enumerate(g)], 6, True)
    ys = [x["realized"] for x in g]
    q = Plot(660, 520, min(ys), max(ys), lambda t: pct(t, 0))
    left, right_ = min(20, min(x["score"] for x in g) - 3), max(85, max(x["score"] for x in g) + 3)
    X = lambda v: q.left + (v - left) / (right_ - left) * (q.w - q.left - q.right)
    for x in g:
        q.add(dot(X(x["score"]), q.y(x["realized"]), STEEL, 7))
    for v in (20, 35, 50, 65, 80):
        q.xlabel(X(v), num(v))
    cover_, rho = m["covered"] / n, m["rho"]
    # Các cửa sổ 10 phiên chồng nhau một nửa nên số quan sát độc lập chỉ khoảng n/2.
    clear = abs(rho) > 2 / math.sqrt(n / 2)
    verdict = ("điểm cao đi cùng lợi suất cao hơn" if rho > 0 else "điểm cao đi cùng lợi suất thấp hơn") if clear else "điểm số chưa cho thấy khả năng dự báo lợi suất"
    b.page("IV · Kiểm chứng dự báo cũ", f"Dải dự báo đúng {m['covered']}/{n} lần; {verdict} của {m['symbol']}",
           f"Mỗi tuần mô hình được chấm lại trên dữ liệu đến đúng tuần đó, rồi so với giá thật 10 phiên sau. Mục tiêu của dải là 90%, thực tế đạt {num(cover_ * 100)}%.",
           f'<div class="cols">{fig("Dải dự báo và lợi suất thật sau 10 phiên, theo tuần dự báo", p.render(), "Chấm đỏ: kết quả nằm ngoài dải.")}'
           f'{fig("Điểm lúc dự báo và lợi suất 10 phiên sau", q.render(), f"Trục ngang: điểm. Tương quan hạng {num(rho, 2, True)}.")}</div>'
           + plain("Nên dùng dải để định cỡ rủi ro. Điểm số có ích khi so nhiều cổ phiếu trong thời gian dài, chưa đủ để đoán riêng một mã."
                   if not clear else "Quan hệ này đo trên một mã trong hơn một năm, chưa đủ để coi là quy luật."),
           f"{n} tuần từ {dmy(g[0]['date'])} đến {dmy(g[-1]['date'])}, các cửa sổ 10 phiên chồng nhau")


def scenarios(b):
    m, s = b.m, b.m["scenarios"]
    n = len(s)
    sc = sorted(x["score"] for x in s)
    med, stay = sc[n // 2], dict(m["rank_probs"])[m["rank"]]
    p = Plot(1000, 540, 0, 100, lambda t: num(t), at=[0, 35, 50, 65, 80, 100], right=130)
    lim = max(0.05, math.ceil(max(abs(x["own"]) for x in s) * 20) / 20)
    X = lambda v: p.left + (v + lim) / (2 * lim) * (p.w - p.left - p.right)
    upper = 100
    for cut, name in RANK_CUTS:
        p.add(text(p.w - 118, p.y((cut + upper) / 2) + 6, name, 18, NAVY if name == m["rank"] else MUTED, 700 if name == m["rank"] else 500))
        upper = cut
    for x in s:
        p.add(dot(X(x["own"]), p.y(x["score"]), GREEN if x["market"] > 0 else RED, 6).replace('stroke-width="2"', 'stroke-width="1" fill-opacity=".7"'))
    p.add(line(p.left, p.y(m["score"]), p.w - p.right, p.y(m["score"]), GOLD, 3, "10 7"))
    for v in (-lim, -lim / 2, 0, lim / 2, lim):
        p.xlabel(X(v), pct(v, 1 if lim * 50 % 1 else 0, True))
    bars = hbars(660, [(name, v, num(v * 100) + "%", GOLD if name == m["rank"] else NAVY) for name, v in m["rank_probs"]], 150, max(v for _, v in m["rank_probs"]), 72, 38, 80)
    switched = sum(x["multiplier"] != m["multiplier"] for x in s) / n
    gap = med - m["score"]
    lead = f"Trung vị điểm của các tuần phát lại là {points(med)}, so với {points(m['score'])} hiện tại. Ở {num(switched * 100)}% trường hợp, trạng thái VN-Index đổi và kéo hệ số thị trường đổi theo."
    say = ("Điểm hiện tại chịu ảnh hưởng nhiều từ trạng thái thị trường. Một tuần bình thường của VN-Index đã đủ làm điểm đổi đáng kể." if abs(gap) >= 5 and switched >= 0.5
           else "Trung vị phát lại lệch xa điểm hiện tại, nên điểm tuần này khó giữ nguyên nếu tuần tới giống các tuần đã qua." if abs(gap) >= 5
           else f"Trung vị phát lại gần điểm hiện tại, nhưng xếp hạng vẫn đổi ở {num((1 - stay) * 100)}% trường hợp. Đừng coi xếp hạng tuần này là cố định." if stay < 0.75
           else "Một tuần bình thường ít làm điểm đổi nhiều; cần giá hoặc thị trường chuyển động mạnh thì xếp hạng mới đổi.")
    b.page("V · Kịch bản tuần tới", f"Phát lại {n} tuần đã qua: {num((1 - stay) * 100)}% trường hợp xếp hạng rời nhóm {m['rank']}",
           lead,
           f'<div class="cols">{fig("Điểm sau 5 phiên theo lợi suất của mã", p.render() + legend((GREEN, "VN-Index tăng"), (RED, "VN-Index giảm"), (GOLD, "Điểm hiện tại")))}'
           f'<div>{fig("Tỷ lệ rơi vào từng xếp hạng", bars, "Cột vàng: xếp hạng hiện tại.")}{plain(say)}</div></div>'
           + caution("đây là độ nhạy của điểm nếu lặp lại các tuần đã có trong 12 tháng, không phải xác suất của tuần tới. Thử trên 150 tuần cũ của 6 mã, điểm thật nằm trong dải 5–95% của phép phát lại ở 87% số lần, và phép này hơi lạc quan."),
           f"{n} khối 5 phiên chồng nhau của {m['symbol']} và VN-Index, nối vào phiên {dmy(m['date'])}")


def levels(b):
    m, plan, sr, c = b.m, b.m["plan"], b.m["now"]["modules"]["sr"], b.m["cone"][-1]
    px = m["close"]
    rows = [("Cận trên dải 90%", px * (1 + c[1]), STEEL), ("Kháng cự gần nhất", sr["resistance"], NAVY), ("Mục tiêu của mô hình", plan["take_profit"], GREEN),
            ("Hỗ trợ gần nhất", sr["support"], NAVY), ("Dừng lỗ của mô hình", plan["stop_loss"], RED), ("Cận dưới dải 90%", px * (1 + c[0]), STEEL)]
    rows = sorted((r for r in rows if r[1]), key=lambda r: -r[1])
    w, row = 860, 74
    far = max(abs(v / px - 1) for _, v, _ in rows)
    X = lambda v: 610 + v / far * 165
    parts = [line(X(0), 0, X(0), len(rows) * row, INK, 3)]
    for i, (name, v, color) in enumerate(rows):
        y, d = i * row + 20, v / px - 1
        parts += [text(0, y + 24, name, 19), text(335, y + 24, vnd(v), 20, INK, 700, "end"),
                  rect(min(X(0), X(d)), y, abs(X(d) - X(0)), 34, color),
                  text(X(d) + (12 if d >= 0 else -12), y + 24, pct(d, 1, True), 19, color, 700, "start" if d >= 0 else "end")]
    ladder = svg(w, len(rows) * row, parts)
    grid = m["expectancy"]
    peak = max(abs(v) for r in grid for v in r)
    heat = heatmap(780, 440, [f"+{num(t, 1)}" for t in TARGETS], [f"Dừng lỗ −{num(s, 1)}" for s in STOPS], grid,
                   lambda v: num(v, 2, True), lambda v: mix("#FFFFFF", GREEN if v > 0 else RED, 0.06 + 0.42 * abs(v) / peak), m["best"], 170)
    stop, target, none, _, error = m["outcome"]
    ok, state = plan["valid"], plan_state(m)
    nxt = next(((c_, n_) for c_, n_ in reversed(RANK_CUTS) if c_ > m["score"]), None)
    low = next(c_ for c_, _ in RANK_CUTS if m["score"] >= c_)
    tests = []
    if nxt:
        tests.append(f"Điểm lên {nxt[0]} (nhóm {nxt[1]})" + (f" hoặc xuống dưới {low}" if low else ""))
    tests += [f"Giá đóng cửa ra khỏi {vnd(px * (1 + c[0]))} – {vnd(px * (1 + c[1]))} trong 10 phiên",
              f"VN-Index rời trạng thái {REGIMES[m['now']['index_regime']['regime']]}, hệ số thị trường khác {num(m['multiplier'], 2)}",
              "Kỳ vọng sau phí của kế hoạch chuyển sang " + ("âm" if ok else "dương")]
    b.page("V · Mức giá và điều kiện đọc lại",
           (f"Kế hoạch có kỳ vọng {num(plan['expectancy_net_atr'], 2, True)} ATR sau phí" if state == "positive"
            else f"Kế hoạch gần hoà vốn: kỳ vọng {num(plan['expectancy_net_atr'], 2, True)} ATR, nằm trong sai số mô phỏng" if ok
            else "Không cặp dừng lỗ và mục tiêu nào có kỳ vọng dương sau phí" if max(v for r in grid for v in r) <= 0
            else "Kế hoạch giao dịch chưa đạt điều kiện của mô hình"),
           f"Với cặp tốt nhất, {pct(stop)} đường mô phỏng chạm dừng lỗ trước, {pct(target)} chạm mục tiêu trước, {pct(none)} không chạm mức nào trong 10 phiên. Sai số chuẩn của kỳ vọng là {num(error, 2)} ATR.",
           f'<div class="cols">{fig(f"Các mức giá so với giá đóng cửa {vnd(px)}", ladder)}'
           f'{fig("Kỳ vọng sau phí theo dừng lỗ và mục tiêu, đơn vị ATR", heat, f"1 ATR = {vnd(m["atr"])}. Cột: mục tiêu. Viền vàng: cặp tốt nhất.")}</div>'
           f'<div class="tests"><b>Đọc lại báo cáo khi có một trong các điều kiện</b><ol>{"".join(f"<li>{escape(t)}</li>" for t in tests)}</ol></div>',
           f"1.000 đường mô phỏng 10 phiên và vùng giá 120 phiên đến {dmy(m['date'])}")


def method(b):
    m, w = b.m, b.m["weights"]
    rows = "".join(
        f'<tr><td>{NAMES[k]}</td><td>{MEASURES[k]}</td><td class="n">{num(w[k] * 100)}%</td>'
        f'<td class="n">{num(IC[k][0], 3, True) if k in IC else "–"}</td><td class="n">{num(IC[k][1], 1) if k in IC else "–"}</td></tr>'
        for k in sorted(w, key=lambda k: -w[k]))
    limits = [
        "Điểm cuối có tương quan hạng 0,029 với lợi suất 10 phiên trong 2023–2026 (t 1,8): có tín hiệu nhưng yếu.",
        "Trọng số được chọn khi đã biết kết quả 2023–2026, nên giai đoạn này không phải kiểm định độc lập.",
        "Mẫu kiểm định chỉ gồm mã HOSE và HNX còn niêm yết, thiếu các mã đã huỷ." + (f" {m['symbol']} giao dịch ở {m['exchange']} nên không nằm trong mẫu này." if m["exchange"] not in ("HOSE", "HNX") else ""),
        "Mô hình chỉ đọc giá và khối lượng. Tin doanh nghiệp, kết quả kinh doanh và sự kiện chưa phản ánh vào giá nằm ngoài phạm vi.",
        "Xác suất chạm dừng lỗ và mục tiêu lấy từ giá đóng cửa mô phỏng, chưa tính biến động trong phiên."]
    b.page("VI · Phương pháp và giới hạn", "Điểm số đo trạng thái giá, bằng chứng dự báo còn yếu",
           "Điểm là tổng có trọng số của 12 thành phần, nhân hệ số trạng thái VN-Index. Mọi con số trong báo cáo tính lại từ đầu tại phiên chốt.",
           f'<div class="side"><div><table><thead><tr><th>Thành phần</th><th>Đo gì</th><th class="n">Trọng số</th><th class="n">IC</th><th class="n">t</th></tr></thead><tbody>{rows}</tbody></table>'
           f'<p class="fig-note">IC: tương quan hạng với lợi suất 10 phiên, 2023–2026. |t| dưới 2 là chưa đủ chắc. Dấu –: chưa có số kiểm định riêng.</p></div>'
           f'<aside class="limits"><b>Giới hạn cần biết</b><ul>{"".join(f"<li>{escape(x)}</li>" for x in limits)}</ul><p>{DISCLAIMER}</p></aside></div>',
           "kiểm định 28.894 lần chấm, mã HOSE và HNX, 2019–2026")


CSS = """
@page{size:1920px 1080px;margin:0}*{box-sizing:border-box;margin:0;padding:0}
body{font-family:"IBM Plex Sans",sans-serif;color:#1B2631;-webkit-print-color-adjust:exact;font-variant-numeric:tabular-nums}
.page{position:relative;width:1920px;height:1080px;padding:40px 92px 0;background:#fff;overflow:hidden;break-after:page}
header{display:flex;justify-content:space-between;font-size:18px;font-weight:600;color:#56616D;padding-bottom:14px;border-bottom:1.5px solid #C9D0D6}
h1{font:700 46px/1.2 "Source Serif 4",serif;color:#0B3B5C;margin-top:26px;text-wrap:balance;max-width:1700px}
.lead{font-size:23px;line-height:1.45;color:#3B4753;margin-top:12px;max-width:1560px}
main{margin-top:26px}footer{position:absolute;left:92px;right:92px;bottom:26px;font-size:16px;color:#56616D}
.cols{display:flex;gap:56px;align-items:flex-start;justify-content:space-between}.side{display:grid;grid-template-columns:1260px 1fr;gap:56px}
aside{flex:0 0 auto;width:300px}.side aside{width:auto}
figure{margin-bottom:16px}figcaption{font-size:21px;font-weight:600;margin-bottom:14px}svg{display:block;font-family:"IBM Plex Sans",sans-serif;overflow:visible}
.fig-note{font-size:18px;color:#56616D;margin-top:8px}
.legend{display:flex;gap:26px;font-size:18px;color:#3B4753;margin-top:8px}.legend i{display:inline-block;width:16px;height:16px;margin-right:8px;vertical-align:-2px}
.kpi{margin-bottom:26px}.kpi i{display:block;width:44px;height:4px;margin-bottom:10px}.k-label{font-size:19px;font-weight:600}
.k-value{font:700 46px/1.15 "Source Serif 4",serif;white-space:nowrap}.k-value.big{font-size:76px}.k-note{font-size:18px;line-height:1.35;color:#56616D;margin-top:4px}
.strip{display:flex;gap:56px;margin-top:14px}.strip .kpi{flex:1;margin:0}
.plain{border-left:5px solid #D9A441;padding:2px 0 2px 20px;margin-top:14px;max-width:1400px}.plain b{font-size:19px;color:#8A6414}.plain p{font-size:21px;line-height:1.42}
.caution{font-size:20px;line-height:1.4;margin-top:12px}.caution b{color:#A63228}
.tests{margin-top:22px;border-top:1.5px solid #C9D0D6;padding-top:16px;font-size:20px;line-height:1.5}.tests b{color:#0B3B5C;font-size:21px}
.tests ol{columns:2;column-gap:56px;padding-left:24px;margin-top:8px}.tests li{break-inside:avoid;margin-bottom:6px}
table{border-collapse:collapse;width:100%;font-size:19px}th{text-align:left;color:#56616D;font-weight:600;border-bottom:2px solid #0B3B5C}th,td{padding:12px 14px 12px 0}
td{border-bottom:1px solid #E4E8EB}td:first-child{font-weight:600}.n{text-align:right}
.limits b{font-size:21px;color:#0B3B5C}.limits ul{padding-left:20px;margin:12px 0 22px}.limits li{font-size:19px;line-height:1.45;margin-bottom:14px}.limits p{font-size:17px;line-height:1.45;color:#56616D;border-top:1.5px solid #C9D0D6;padding-top:14px}
.cover{background:#0B3B5C;color:#fff;padding:0}.cover svg{position:absolute;inset:0}.cover-in{position:absolute;left:120px;top:96px;width:1240px;height:900px}
.brand{font-size:22px;font-weight:700;letter-spacing:.18em}.kicker{font-size:26px;margin-top:150px;color:#D5E0E8}.cover h1{font-size:180px;line-height:1.05;color:#fff;margin-top:10px}
.cover h2{font:600 50px/1.25 "Source Serif 4",serif;max-width:820px;margin-top:6px}
.cover-stats{display:grid;grid-template-columns:360px 420px;gap:34px 50px;margin-top:64px}.cover-stats p{font-size:20px;color:#C3D2DD}.cover-stats b{font-size:31px;font-weight:600;white-space:nowrap}
.cover-foot{position:absolute;bottom:0;font-size:19px;color:#C3D2DD}
"""


def fonts(folder: str) -> str:
    out = []
    for slug, family, weights in (("ibm-plex-sans", "IBM Plex Sans", (400, 500, 600, 700)), ("source-serif-4", "Source Serif 4", (600, 700))):
        for w in weights:
            for subset, span in (("vietnamese", "U+0102-0103,U+0110-0111,U+0128-0129,U+0168-0169,U+01A0-01A1,U+01AF-01B0,U+0300-0301,U+0303-0304,U+0308-0309,U+0323,U+0329,U+1EA0-1EF9,U+20AB"),
                                 ("latin-ext", "U+0100-0101,U+0104-010F,U+2C60-2C7F"), ("latin", "U+0000-00FF,U+2000-206F,U+2212,U+2215")):
                src = f"{folder}/@fontsource/{slug}/files/{slug}-{subset}-{w}-normal.woff2"
                out.append(f'@font-face{{font-family:"{family}";font-weight:{w};src:url("file://{src}") format("woff2");unicode-range:{span}}}')
    return "".join(out)


SECTIONS = {"cover": cover, "summary": summary, "change": change, "relative": relative, "peers": peer_group,
            "volatility": volatility, "liquidity": liquidity, "forecast": forecast, "check": check, "patterns": patterns,
            "scenarios": scenarios, "levels": levels, "method": method}


def book(m: dict, source: str) -> Book:
    b = Book(m, source)
    for name, make in SECTIONS.items():
        done = len(b.notes)
        make(b)
        for note in b.notes[done:]:
            note["section"] = name
    return b


def html(m: dict, source: str, font_dir: str) -> str:
    b = book(m, source)
    title = f"{m['symbol']} · Báo cáo định lượng tuần · {dmy(m['date'])}"
    return f'<!DOCTYPE html><html lang="vi"><head><meta charset="utf-8"><title>{title}</title><style>{fonts(font_dir)}{CSS}</style></head><body>{"".join(b.pages)}</body></html>'


if __name__ == "__main__":
    symbol, exchange, out = sys.argv[1:4]
    with open(out, "w") as f:
        f.write(html(build(symbol, exchange), os.environ["WEEKLY_SOURCE"], os.environ["WEEKLY_FONT_DIR"]))
