"""Biểu đồ SVG và định dạng số tiếng Việt cho báo cáo tuần. Không phụ thuộc thư viện ngoài."""
from html import escape
from math import ceil, floor, log10

INK, MUTED, GRID, AXIS = "#1B2631", "#56616D", "#E4E8EB", "#9AA3AB"
NAVY, STEEL, MIST = "#0B3B5C", "#5B7897", "#9AADC0"
GREEN, RED, GOLD, GOLD_TEXT, STONE = "#13805C", "#A63228", "#D9A441", "#8A6414", "#DCD7D0"


def num(v: float, d: int = 0, sign: bool = False) -> str:
    v = round(v, d) + 0.0
    s = f"{abs(v):,.{d}f}".replace(",", "\0").replace(".", ",").replace("\0", ".")
    return ("−" if v < 0 else "+" if sign and v > 0 else "") + s


def pct(v: float, d: int = 1, sign: bool = False) -> str:
    return num(v * 100, d, sign) + "%"


def text(x, y, s, size=18, color=INK, weight=500, anchor="start", halo=False) -> str:
    extra = ' stroke="#fff" stroke-width="5" paint-order="stroke" stroke-linejoin="round"' if halo else ""
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" font-weight="{weight}" fill="{color}" '
            f'text-anchor="{anchor}"{extra}>{escape(str(s))}</text>')


def line(x0, y0, x1, y1, color=GRID, width=1.5, dash="") -> str:
    d = f' stroke-dasharray="{dash}"' if dash else ""
    return f'<line x1="{x0:.1f}" y1="{y0:.1f}" x2="{x1:.1f}" y2="{y1:.1f}" stroke="{color}" stroke-width="{width}"{d}/>'


def rect(x, y, w, h, fill, extra="") -> str:
    return f'<rect x="{x:.1f}" y="{y:.1f}" width="{max(w, 0):.1f}" height="{max(h, 0):.1f}" fill="{fill}" {extra}/>'


def poly(points, color, width=3, dash="") -> str:
    d = f' stroke-dasharray="{dash}"' if dash else ""
    p = " ".join(f"{x:.1f},{y:.1f}" for x, y in points)
    return f'<polyline points="{p}" fill="none" stroke="{color}" stroke-width="{width}" stroke-linejoin="round"{d}/>'


def area(upper, lower, fill, opacity=1.0) -> str:
    p = " ".join(f"{x:.1f},{y:.1f}" for x, y in [*upper, *reversed(lower)])
    return f'<polygon points="{p}" fill="{fill}" opacity="{opacity}"/>'


def dot(x, y, color, r=6) -> str:
    return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{color}" stroke="#fff" stroke-width="2"/>'


def svg(w, h, parts) -> str:
    hatch = "".join(
        f'<pattern id="h-{name}" width="9" height="9" patternUnits="userSpaceOnUse" patternTransform="rotate(-45)">'
        f'<rect width="9" height="9" fill="{color}" opacity=".28"/><rect width="4" height="9" fill="{color}" opacity=".75"/></pattern>'
        for name, color in (("navy", NAVY), ("red", RED), ("green", GREEN), ("gold", GOLD)))
    return f'<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}"><defs>{hatch}</defs>{"".join(parts)}</svg>'


def ticks(lo: float, hi: float, n: int = 5) -> list[float]:
    raw = (hi - lo) / max(n - 1, 1)
    mag = 10 ** floor(log10(raw))
    step = next(m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= raw * 0.999)
    a, b = floor(lo / step + 1e-9), ceil(hi / step - 1e-9)
    return [round(i * step, 10) for i in range(a, b + 1)]


class Plot:
    """Vùng vẽ có trục tung; mọi toạ độ dữ liệu đi qua x() và y()."""

    def __init__(self, w, h, lo, hi, fmt, left=78, right=24, top=18, bottom=44, n=5, at=None):
        self.w, self.h, self.left, self.right, self.top, self.bottom = w, h, left, right, top, bottom
        self.ticks = at or ticks(lo, hi, n)
        self.lo, self.hi = self.ticks[0], self.ticks[-1]
        self.parts = []
        for t in self.ticks:
            zero = abs(t) < 1e-12
            self.add(line(left, self.y(t), w - right, self.y(t), AXIS if zero else GRID, 2 if zero else 1.5))
            self.add(text(left - 12, self.y(t) + 6, fmt(t), 18, MUTED, 500, "end"))

    def add(self, *parts):
        self.parts.extend(parts)

    def y(self, v):
        return self.top + (self.hi - v) / (self.hi - self.lo) * (self.h - self.top - self.bottom)

    def x(self, i, n):
        """Tâm của điểm thứ i trong n điểm nối mép tới mép."""
        return self.left + i / max(n - 1, 1) * (self.w - self.left - self.right)

    def band(self, i, n):
        step = (self.w - self.left - self.right) / n
        return self.left + i * step, step

    def xlabel(self, x, s, anchor="middle"):
        self.add(text(x, self.h - 12, s, 18, MUTED, 500, anchor))

    def date_axis(self, labels, k=6, banded=False):
        n = len(labels)
        for j in range(k):
            i = round(j * (n - 1) / (k - 1))
            x = sum(self.band(i, n)) - self.band(i, n)[1] / 2 if banded else self.x(i, n)
            anchor = "middle" if banded or 0 < j < k - 1 else ("start" if j == 0 else "end")
            self.xlabel(x, labels[i], anchor)

    def render(self):
        return svg(self.w, self.h, self.parts)


def hbars(w, rows, label_w, vmax, row_h=48, bar_h=24, value_w=150, track=None) -> str:
    """rows: (nhãn, giá trị, chữ giá trị, màu[, mức tối đa để vẽ nền])."""
    parts, plot_w = [], w - label_w - value_w
    for i, (label, value, shown, color, *full) in enumerate(rows):
        y = i * row_h + (row_h - bar_h) / 2
        parts.append(text(0, y + bar_h / 2 + 6, label, 19, INK, 500))
        if full:
            parts.append(rect(label_w, y, plot_w * full[0] / vmax, bar_h, track or STONE))
        parts.append(rect(label_w, y, plot_w * value / vmax, bar_h, color))
        end = max(value, full[0] if full else 0)
        parts.append(text(label_w + plot_w * end / vmax + 12, y + bar_h / 2 + 7, shown, 19, INK, 700))
    parts.append(line(label_w, 0, label_w, len(rows) * row_h, AXIS, 1.5))
    return svg(w, len(rows) * row_h, parts)


def mix(a: str, b: str, t: float) -> str:
    ca, cb = (tuple(int(c[i:i + 2], 16) for i in (1, 3, 5)) for c in (a, b))
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(ca, cb))


def on(color: str) -> str:
    """Chọn màu chữ có độ tương phản cao hơn trên nền color."""
    def lum(c):
        v = [int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        v = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in v]
        return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]
    bg = lum(color)
    return max((INK, "#FFFFFF"), key=lambda c: (max(lum(c), bg) + 0.05) / (min(lum(c), bg) + 0.05))


def heatmap(w, h, cols, rows, values, fmt, color, mark=None, label_w=150, head=40) -> str:
    parts, cw, ch = [], (w - label_w) / len(cols), (h - head) / len(rows)
    for j, c in enumerate(cols):
        parts.append(text(label_w + (j + 0.5) * cw, head - 14, c, 18, MUTED, 600, "middle"))
    for i, r in enumerate(rows):
        parts.append(text(label_w - 16, head + (i + 0.5) * ch + 6, r, 18, INK, 600, "end"))
        for j in range(len(cols)):
            fill = color(values[i][j])
            parts.append(rect(label_w + j * cw, head + i * ch, cw, ch, fill, 'stroke="#fff" stroke-width="3"'))
            parts.append(text(label_w + (j + 0.5) * cw, head + (i + 0.5) * ch + 7, fmt(values[i][j]), 20,
                              on(fill), 600, "middle"))
    if mark:
        i, j = mark
        parts.append(rect(label_w + j * cw + 2, head + i * ch + 2, cw - 4, ch - 4, "none",
                          f'stroke="{GOLD}" stroke-width="5"'))
    return svg(w, h, parts)
