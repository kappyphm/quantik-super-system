import type { Chart, Role, Shape } from "./types";
import type { ConeRow } from "@/design-quant/lib/widened-cone";
import { dayShort, num, pct, signedPct, vnd } from "./format";

const FONT = 8;
/** Rough text width in chart units, for placing labels without collisions. */
const textWidth = (s: string) => s.length * FONT * 0.54;

function niceStep(span: number, count: number): number {
  const raw = span / Math.max(count, 1);
  const mag = 10 ** Math.floor(Math.log10(raw));
  return [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => s >= raw) ?? raw;
}

/** Clean ticks that cover [lo, hi]. */
function ticks(lo: number, hi: number, count: number): number[] {
  const step = niceStep(hi - lo || 1, count);
  const out: number[] = [];
  for (let i = Math.floor(lo / step + 1e-9); i <= Math.ceil(hi / step - 1e-9); i += 1) out.push(i * step);
  return out;
}

const axisPct = (v: number, step: number) => pct(v, Math.abs(step * 100 - Math.round(step * 100)) > 1e-6 ? 1 : 0);

function frame(w: number, h: number, lo: number, hi: number, opts: { left?: number; right?: number; bottom?: number; top?: number; count?: number } = {}) {
  const { left = 34, right = 6, bottom = 16, top = 8, count = 4 } = opts;
  const at = ticks(lo, hi, count);
  const min = at[0], max = at[at.length - 1];
  const step = at[1] - at[0];
  const y = (v: number) => top + ((max - v) / (max - min || 1)) * (h - top - bottom);
  const shapes: Shape[] = at.flatMap((v): Shape[] => [
    { t: "line", x1: left, y1: y(v), x2: w - right, y2: y(v), c: Math.abs(v) < step / 1e6 ? "axis" : "grid", w: 0.6 },
    { t: "text", x: left - 5, y: y(v) + 2.8, s: axisPct(v, step), c: "muted", a: "end" },
  ]);
  return { left, right, bottom, y, x0: left, x1: w - right, base: h - bottom, shapes };
}

/** Evenly spaced date labels that never touch each other or the edges. */
function dateAxis(dates: string[], x: (i: number) => number, y: number, width: number): Shape[] {
  const n = Math.max(2, Math.min(7, Math.floor(width / 52)));
  return Array.from({ length: n }, (_, k) => Math.round((k * (dates.length - 1)) / (n - 1))).map(
    (i, k): Shape => ({ t: "text", x: x(i), y, s: dayShort(dates[i]), c: "muted", a: k === 0 ? "start" : k === n - 1 ? "end" : "middle" }),
  );
}

const STATE_ROLE: Record<string, Role> = { BULL: "positive", SIDEWAY: "neutral", BEAR: "negative" };

export type FactorBar = { label: string; got: number; max: number };

/** Points earned against the maximum each factor can give. */
export function factorBars(rows: FactorBar[]): Chart {
  const row = 15.5;
  return {
    height: () => rows.length * row + 2,
    label: rows.map((r) => `${r.label} ${num(r.got, 1)} trên ${num(r.max, 0)}`).join("; "),
    draw: (w) => {
      const left = Math.min(128, Math.max(w * 0.38, 98)), right = 28;
      const scale = (w - left - right) / Math.max(...rows.map((r) => r.max));
      return rows.flatMap((r, i): Shape[] => {
        const y = i * row + 3;
        return [
          { t: "text", x: 0, y: y + 7.6, s: r.label },
          { t: "rect", x: left, y, w: r.max * scale, h: 9, c: "track", r: 2 },
          { t: "rect", x: left, y, w: Math.max(r.got * scale, 0.5), h: 9, c: "primary", r: 2 },
          { t: "text", x: left + r.max * scale + 5, y: y + 7.6, s: num(r.got, 1), b: true },
        ];
      });
    },
  };
}

/** The 0–100 scale with its rank bands and the current score. */
export function scoreScale(score: number, bands: { from: number; label: string }[]): Chart {
  const asc = [...bands].sort((a, b) => a.from - b.from);
  return {
    height: () => 50,
    label: `Điểm ${num(score, 1)} trên thang 0 đến 100`,
    draw: (w) => {
      const x = (v: number) => (v / 100) * w;
      const roles: Role[] = ["negative", "negative", "neutral", "positive", "positive"];
      const out: Shape[] = asc.flatMap((b, i): Shape[] => {
        const end = asc[i + 1]?.from ?? 100, now = score >= b.from && (score < end || end === 100);
        // Narrow screens have room for the current band's name only.
        const last = i === asc.length - 1;
        const name: Shape[] = now || w >= 360 ? [{ t: "text", x: last ? w : x(b.from) + 1, y: 37, s: b.label, c: now ? "ink" : "muted", b: now, a: last ? "end" : "start" }] : [];
        return [
          { t: "rect", x: x(b.from), y: 18, w: x(end - b.from) - 1.5, h: 9, c: roles[i], r: 1.5, o: now ? 1 : 0.5 },
          ...name,
          { t: "text", x: x(b.from) + 1, y: 47, s: String(b.from), c: "muted" },
        ];
      });
      const at = x(Math.min(Math.max(score, 0), 100)), label = num(score, 1), half = textWidth(label) / 2 + 2;
      out.push(
        { t: "text", x: Math.min(Math.max(at, half), w - half), y: 9, s: label, a: "middle", b: true },
        { t: "line", x1: at, y1: 12, x2: at, y2: 28, c: "ink", w: 1.6 },
        { t: "text", x: w, y: 47, s: "100", c: "muted", a: "end" },
      );
      return out;
    },
  };
}

/** Trend state per session as a strip. */
export function regimeStrip(days: { date: string; state: string }[]): Chart {
  return {
    height: () => 40,
    label: `Trạng thái xu hướng từ ${dayShort(days[0].date)} đến ${dayShort(days[days.length - 1].date)}`,
    draw: (w) => {
      const step = w / days.length;
      const runs: { from: number; to: number; state: string }[] = [];
      days.forEach((d, i) => {
        const last = runs[runs.length - 1];
        if (last && last.state === d.state) last.to = i + 1;
        else runs.push({ from: i, to: i + 1, state: d.state });
      });
      return [
        ...runs.map((r): Shape => ({ t: "rect", x: r.from * step, y: 4, w: Math.max((r.to - r.from) * step - 0.8, 0.4), h: 18, c: STATE_ROLE[r.state] ?? "axis" })),
        ...dateAxis(days.map((d) => d.date), (i) => (i / Math.max(days.length - 1, 1)) * w, 35, w),
      ];
    },
  };
}

export function drawdownArea(points: { date: string; value: number }[]): Chart {
  const low = points.reduce((a, b) => (b.value < a.value ? b : a));
  return {
    height: () => 130,
    label: `Mức giảm từ đỉnh, sâu nhất ${pct(low.value)}`,
    draw: (w) => {
      const f = frame(w, 130, low.value, 0);
      const x = (i: number) => f.x0 + (i / Math.max(points.length - 1, 1)) * (f.x1 - f.x0);
      const line = points.map((p, i): [number, number] => [x(i), f.y(p.value)]);
      const li = points.indexOf(low);
      const s = pct(low.value);
      const side = x(li) + textWidth(s) + 12 > f.x1 ? -1 : 1;
      return [
        ...f.shapes,
        { t: "area", pts: [[x(0), f.y(0)], ...line, [x(points.length - 1), f.y(0)]], c: "negative", o: 0.32 },
        { t: "poly", pts: line, c: "negative", w: 1.2 },
        { t: "dot", x: x(li), y: f.y(low.value), c: "negative" },
        { t: "text", x: x(li) + 7 * side, y: f.y(low.value) + 3, s, a: side < 0 ? "end" : "start", b: true },
        ...dateAxis(points.map((p) => p.date), x, 126, w),
      ];
    },
  };
}

export type Bin = { lower: number; upper: number; probability: number };

/** Histogram of returns; `mark` draws one named reference level. */
export function histogram(bins: Bin[], label: string, mark?: { value: number; name: string }, curve?: number[]): Chart {
  return {
    height: () => 128,
    label,
    draw: (w) => {
      // The reference label sits above the plot so that it never covers a bar.
      const f = frame(w, 128, 0, Math.max(...bins.map((b) => b.probability), ...(curve ?? [])), { left: 26, top: mark ? 18 : 8, count: 3 });
      const lo = bins[0].lower, hi = bins[bins.length - 1].upper;
      const x = (v: number) => f.x0 + ((v - lo) / (hi - lo || 1)) * (f.x1 - f.x0);
      const out: Shape[] = [...f.shapes];
      for (const b of bins) {
        if (b.probability <= 0) continue;
        out.push({
          t: "rect", x: x(b.lower) + 0.5, y: f.y(b.probability), w: Math.max(x(b.upper) - x(b.lower) - 1, 0.5), h: f.base - f.y(b.probability),
          c: (b.lower + b.upper) / 2 < 0 ? "negative" : "primary",
        });
      }
      if (curve) out.push({ t: "poly", pts: curve.map((v, i): [number, number] => [x((bins[i].lower + bins[i].upper) / 2), f.y(v)]), c: "accent", w: 2 });
      const at = ticks(lo, hi, 4).filter((v) => v >= lo && v <= hi);
      const step = at.length > 1 ? at[1] - at[0] : 0.01;
      out.push(...at.map((v): Shape => ({ t: "text", x: x(v), y: 124, s: axisPct(v, step), c: "muted", a: "middle" })));
      if (mark && mark.value > lo && mark.value < hi) {
        const s = `${mark.name} ${pct(mark.value)}`;
        const right = x(mark.value) - textWidth(s) - 4 < f.x0;
        out.push(
          { t: "line", x1: x(mark.value), y1: 2, x2: x(mark.value), y2: f.base, c: "muted", w: 1, dash: true },
          { t: "text", x: x(mark.value) + (right ? 4 : -4), y: 9, s, a: right ? "start" : "end", b: true },
        );
      }
      return out;
    },
  };
}

/** Horizontal bars of percentages sharing one baseline. */
export function pctBars(rows: { label: string; value: number; strong?: boolean }[], label: string, digits = 1): Chart {
  const row = 22;
  return {
    height: () => rows.length * row + 2,
    label,
    draw: (w) => {
      const left = Math.min(96, w * 0.42), right = 34;
      const max = Math.max(...rows.map((r) => r.value), 1e-9);
      return rows.flatMap((r, i): Shape[] => {
        const y = i * row + 5, len = (r.value / max) * (w - left - right);
        return [
          { t: "text", x: 0, y: y + 8.6, s: r.label },
          { t: "rect", x: left, y, w: Math.max(len, 0.5), h: 11, c: r.strong ? "accent" : "primary", r: 2 },
          { t: "text", x: left + len + 5, y: y + 8.6, s: pct(r.value, digits), b: true },
        ];
      });
    },
  };
}


export function cone(rows: ConeRow[]): Chart {
  const all: ConeRow[] = [{ session: 0, p05: 0, p25: 0, p50: 0, p75: 0, p95: 0 }, ...rows];
  const last = all[all.length - 1];
  return {
    height: () => 170,
    label: `Dải lợi suất mô phỏng sau ${last.session} phiên, từ ${signedPct(last.p05)} đến ${signedPct(last.p95)}`,
    draw: (w) => {
      const f = frame(w, 170, Math.min(...all.map((r) => r.p05)), Math.max(...all.map((r) => r.p95)), { right: 44, count: 5 });
      const x = (s: number) => f.x0 + (s / last.session) * (f.x1 - f.x0);
      const band = (lo: "p05" | "p25", hi: "p95" | "p75"): [number, number][] => [
        ...all.map((r): [number, number] => [x(r.session), f.y(r[hi])]),
        ...[...all].reverse().map((r): [number, number] => [x(r.session), f.y(r[lo])]),
      ];
      const out: Shape[] = [
        ...f.shapes,
        { t: "area", pts: band("p05", "p95"), c: "primary", o: 0.28 },
        { t: "area", pts: band("p25", "p75"), c: "primary", o: 0.45 },
        { t: "poly", pts: all.map((r) => [x(r.session), f.y(r.p50)]), c: "accent", w: 1.6 },
        { t: "dot", x: x(last.session), y: f.y(last.p50), c: "accent" },
      ];
      let floor = -Infinity;
      for (const key of ["p95", "p75", "p50", "p25", "p05"] as const) {
        const y = Math.max(f.y(last[key]) + 2.8, floor + 9);
        floor = y;
        out.push({ t: "text", x: f.x1 + 6, y, s: signedPct(last[key]), b: key === "p50" });
      }
      const every = last.session > 6 && w < 300 ? 2 : 1;
      for (let s = 0; s <= last.session; s += every) out.push({ t: "text", x: x(s), y: 166, s: s === 0 ? "Phiên 0" : String(s), c: "muted", a: "middle" });
      return out;
    },
  };
}

export type Level = { label: string; price: number; role: Role };

/** Label rows as offsets from the scale: near and far, above and below. */
const LADDER_SLOTS = [-18, 17, -41, 40];

/** Gives each level the first label row where it touches no other label. */
function ladderLayout(sorted: Level[], w: number) {
  const pad = 34, lo = sorted[0].price, hi = sorted[sorted.length - 1].price;
  const used = LADDER_SLOTS.map(() => [] as [number, number][]);
  const placed = sorted.map((l) => {
    const x = pad + ((l.price - lo) / (hi - lo || 1)) * (w - pad * 2);
    const half = Math.max(textWidth(l.label), textWidth(vnd(l.price))) / 2 + 3;
    const cx = Math.min(Math.max(x, half), w - half);
    const free = used.findIndex((u) => u.every(([a, b]) => cx + half <= a || cx - half >= b));
    const slot = free < 0 ? LADDER_SLOTS.length - 1 : free;
    used[slot].push([cx - half, cx + half]);
    return { ...l, x, cx, slot };
  });
  const mid = used[2].length ? 56 : 33;
  return { placed, mid, h: mid + (used[3].length ? 56 : used[1].length ? 33 : 8) };
}

/** Price levels on one horizontal scale. */
export function priceLadder(levels: Level[]): Chart {
  const sorted = [...levels].sort((a, b) => a.price - b.price);
  return {
    height: (w) => ladderLayout(sorted, w).h,
    label: sorted.map((l) => `${l.label} ${vnd(l.price)}`).join("; "),
    draw: (w) => {
      const { placed, mid } = ladderLayout(sorted, w);
      const out: Shape[] = [{ t: "line", x1: 0, y1: mid, x2: w, y2: mid, c: "axis", w: 1.2 }];
      const stop = placed.find((l) => l.role === "negative"), now = placed.find((l) => l.role === "ink");
      const top = [...placed].reverse().find((l) => l.role === "positive");
      if (stop && now) out.push({ t: "rect", x: stop.x, y: mid - 3, w: Math.max(now.x - stop.x, 0), h: 6, c: "negative", o: 0.25 });
      if (top && now) out.push({ t: "rect", x: now.x, y: mid - 3, w: Math.max(top.x - now.x, 0), h: 6, c: "positive", o: 0.25 });
      for (const l of placed) {
        const y = mid + LADDER_SLOTS[l.slot], above = y < mid;
        out.push({ t: "line", x1: l.x, y1: above ? y + 7 : y - 7, x2: l.x, y2: mid, c: "axis", w: 0.6 });
        out.push({ t: "text", x: l.cx, y: above ? y - 6 : y + 2, s: l.label, c: "muted", a: "middle" });
        out.push({ t: "text", x: l.cx, y: above ? y + 4 : y + 12, s: vnd(l.price), a: "middle", b: true });
      }
      out.push(...placed.map((l): Shape => ({ t: "dot", x: l.x, y: mid, c: l.role })));
      return out;
    },
  };
}

/** Autocorrelation columns with the 95% noise band. */
export function autocorrelation(lags: { lag: number; value: number }[], band: number | null): Chart {
  return {
    height: () => 120,
    label: lags.map((l) => `trễ ${l.lag}: ${num(l.value)}`).join("; "),
    draw: (w) => {
      const reach = Math.max(...lags.map((l) => Math.abs(l.value)), band ?? 0) * 1.1;
      const at = ticks(-reach, reach, 4);
      const min = at[0], max = at[at.length - 1], left = 28, base = 104;
      const y = (v: number) => 8 + ((max - v) / (max - min)) * (base - 8);
      const step = (w - left) / lags.length;
      const out: Shape[] = at.flatMap((v): Shape[] => [
        { t: "line", x1: left, y1: y(v), x2: w, y2: y(v), c: Math.abs(v) < 1e-9 ? "axis" : "grid", w: 0.6 },
        { t: "text", x: left - 5, y: y(v) + 2.8, s: num(v, 2), c: "muted", a: "end" },
      ]);
      lags.forEach((l, i) => {
        const bw = Math.min(step * 0.5, 16), cx = left + (i + 0.5) * step;
        out.push(
          { t: "rect", x: cx - bw / 2, y: Math.min(y(l.value), y(0)), w: bw, h: Math.max(Math.abs(y(l.value) - y(0)), 0.5), c: band != null && Math.abs(l.value) > band ? "accent" : "primary", r: 1.5 },
          { t: "text", x: cx, y: 116, s: String(l.lag), c: "muted", a: "middle" },
        );
      });
      if (band != null) for (const v of [band, -band]) out.push({ t: "line", x1: left, y1: y(v), x2: w, y2: y(v), c: "muted", w: 1, dash: true });
      return out;
    },
  };
}

export type RadarAxis = { label: string; name: string; value: number | null };

/** Radius that leaves room for the labels on both sides. */
const radarRadius = (w: number) => Math.min(96, Math.max(w / 2 - 54, 34));

/** Scores from 0 to 100 on equal axes. A missing score leaves its axis open instead of taking a middle value. */
export function radar(axes: RadarAxis[]): Chart {
  return {
    height: (w) => radarRadius(w) * 2 + 60,
    label: axes.map((a) => `${a.name} ${a.value == null ? "thiếu dữ liệu" : num(a.value, 0)}`).join("; "),
    draw: (w) => {
      const R = radarRadius(w), cx = w / 2, cy = R + 30;
      const at = (i: number, r: number): [number, number] => {
        const angle = -Math.PI / 2 + (Math.PI * 2 * i) / axes.length;
        return [cx + Math.cos(angle) * r, cy + Math.sin(angle) * r];
      };
      const ring = (r: number) => [...axes.map((_, i) => at(i, r)), at(0, r)];
      const out: Shape[] = [
        ...axes.map((_, i): Shape => ({ t: "line", x1: cx, y1: cy, x2: at(i, R)[0], y2: at(i, R)[1], c: "grid", w: 0.7 })),
        { t: "poly", pts: ring(R * 0.25), c: "grid", w: 0.7 },
        { t: "poly", pts: ring(R * 0.5), c: "neutral", w: 0.9 },
        { t: "poly", pts: ring(R * 0.75), c: "grid", w: 0.7 },
        { t: "poly", pts: ring(R), c: "axis", w: 0.9 },
      ];
      const point = (i: number) => at(i, (R * Math.min(Math.max(axes[i].value ?? 0, 0), 100)) / 100);
      if (axes.every((a) => a.value != null)) {
        const shape = axes.map((_, i) => point(i));
        out.push({ t: "area", pts: shape, c: "primary", o: 0.38 }, { t: "poly", pts: [...shape, shape[0]], c: "primary", w: 1.6 });
      } else {
        axes.forEach((a, i) => {
          const next = (i + 1) % axes.length;
          if (a.value != null && axes[next].value != null) out.push({ t: "poly", pts: [point(i), point(next)], c: "primary", w: 1.6 });
        });
      }
      axes.forEach((a, i) => {
        if (a.value != null) out.push({ t: "dot", x: point(i)[0], y: point(i)[1], r: 2.6, c: "primary" });
        const [x, y] = at(i, R + 9);
        const side = Math.abs(x - cx) < 4 ? "middle" : x > cx ? "start" : "end";
        // Two text rows: moved up above the circle, down below it, centred at the sides.
        const top = y - 6 + ((y - cy) / (R + 9)) * 8;
        out.push(
          { t: "text", x, y: top + 3, s: a.label, c: "muted", a: side },
          { t: "text", x, y: top + 12.5, s: a.value == null ? "thiếu" : num(a.value, 0), c: a.value == null ? "muted" : "ink", a: side, b: a.value != null },
        );
      });
      return out;
    },
  };
}

/** One forecast path over the coming sessions, first point at session 1. */
export function pathLine(values: number[], name: string, digits: number): Chart {
  const last = values[values.length - 1];
  return {
    height: () => 104,
    label: `${name}: phiên 1 ${pct(values[0], digits)}, phiên ${values.length} ${pct(last, digits)}`,
    draw: (w) => {
      const lo = Math.min(...values), hi = Math.max(...values), pad = (hi - lo || Math.abs(hi) || 0.001) * 0.25;
      const left = 38, right = 38, top = 10, base = 86;
      const y = (v: number) => top + ((hi + pad - v) / (hi - lo + pad * 2)) * (base - top);
      const x = (i: number) => left + (i / Math.max(values.length - 1, 1)) * (w - left - right);
      const pts = values.map((v, i): [number, number] => [x(i), y(v)]);
      return [
        { t: "line", x1: left, y1: base, x2: w - right, y2: base, c: "axis", w: 0.6 },
        ...(lo - pad < 0 && hi + pad > 0 ? [{ t: "line", x1: left, y1: y(0), x2: w - right, y2: y(0), c: "grid", w: 0.6 } as Shape] : []),
        { t: "poly", pts, c: "accent", w: 1.6 },
        { t: "dot", x: pts[0][0], y: pts[0][1], r: 2.6, c: "accent" },
        { t: "dot", x: pts[pts.length - 1][0], y: pts[pts.length - 1][1], r: 2.6, c: "accent" },
        { t: "text", x: left - 6, y: pts[0][1] + 2.8, s: pct(values[0], digits), a: "end", b: true },
        { t: "text", x: w - right + 6, y: pts[pts.length - 1][1] + 2.8, s: pct(last, digits), b: true },
        { t: "text", x: left, y: 99, s: "Phiên 1", c: "muted" },
        { t: "text", x: w - right, y: 99, s: `Phiên ${values.length}`, c: "muted", a: "end" },
      ];
    },
  };
}

/** Signed percentages around one zero line. */
export function signedBars(rows: { label: string; value: number; strong?: boolean }[], label: string, digits = 1): Chart {
  const row = 20;
  return {
    height: () => rows.length * row + 4,
    label: `${label}: ${rows.map((r) => `${r.label} ${signedPct(r.value, digits)}`).join("; ")}`,
    draw: (w) => {
      const left = Math.min(150, w * 0.42), room = 38;
      const lo = Math.min(0, ...rows.map((r) => r.value)), hi = Math.max(0, ...rows.map((r) => r.value));
      const x0 = left + (lo < 0 ? room : 0), x1 = w - room;
      const x = (v: number) => x0 + ((v - lo) / (hi - lo || 1)) * (x1 - x0);
      return [
        { t: "line", x1: x(0), y1: 0, x2: x(0), y2: rows.length * row + 2, c: "axis", w: 0.9 },
        ...rows.flatMap((r, i): Shape[] => {
          const y = i * row + 4, neg = r.value < 0;
          return [
            { t: "text", x: 0, y: y + 8.8, s: r.label, b: r.strong },
            { t: "rect", x: Math.min(x(0), x(r.value)), y, w: Math.max(Math.abs(x(r.value) - x(0)), 0.8), h: 12, c: neg ? "negative" : "positive", r: 1.5 },
            { t: "text", x: x(r.value) + (neg ? -4 : 4), y: y + 8.8, s: signedPct(r.value, digits), a: neg ? "end" : "start", b: true },
          ];
        }),
      ];
    },
  };
}

/** Each value on its own fixed scale. */
export function gauges(rows: { label: string; value: number; min: number; max: number }[]): Chart {
  const row = 26;
  return {
    height: () => rows.length * row,
    label: rows.map((r) => `${r.label} ${num(r.value)} trên thang ${num(r.min, 1)} đến ${num(r.max, 1)}`).join("; "),
    draw: (w) => {
      const left = Math.min(150, w * 0.42), right = 34;
      return rows.flatMap((r, i): Shape[] => {
        const y = i * row + 4, x = (v: number) => left + ((Math.min(Math.max(v, r.min), r.max) - r.min) / (r.max - r.min)) * (w - left - right);
        const from = r.min < 0 ? x(0) : left;
        return [
          { t: "text", x: 0, y: y + 7, s: r.label },
          { t: "rect", x: left, y, w: w - left - right, h: 8, c: "track", r: 2 },
          { t: "rect", x: Math.min(from, x(r.value)), y, w: Math.max(Math.abs(x(r.value) - from), 0.8), h: 8, c: r.value < 0 ? "negative" : "primary", r: 1 },
          { t: "text", x: left, y: y + 17, s: num(r.min, 1), c: "muted" },
          { t: "text", x: w - right, y: y + 17, s: num(r.max, 1), c: "muted", a: "end" },
          { t: "text", x: w, y: y + 7, s: num(r.value), a: "end", b: true },
        ];
      });
    },
  };
}

/** A central path inside its noise band, starting at zero. */
export function fan(rows: { mid: number; half: number }[], label: string): Chart {
  const all = [{ mid: 0, half: 0 }, ...rows];
  return {
    height: () => 128,
    label,
    draw: (w) => {
      const f = frame(w, 128, Math.min(...all.map((r) => r.mid - r.half)), Math.max(...all.map((r) => r.mid + r.half)), { right: 8 });
      const x = (i: number) => f.x0 + (i / (all.length - 1)) * (f.x1 - f.x0);
      return [
        ...f.shapes,
        { t: "area", pts: [...all.map((r, i): [number, number] => [x(i), f.y(r.mid + r.half)]), ...all.map((r, i): [number, number] => [x(i), f.y(r.mid - r.half)]).reverse()], c: "primary", o: 0.3 },
        { t: "poly", pts: all.map((r, i) => [x(i), f.y(r.mid)]), c: "accent", w: 2 },
        ...[0, Math.round((all.length - 1) / 2), all.length - 1].map((i): Shape => ({ t: "text", x: x(i), y: 124, s: i ? String(i) : "Phiên 0", c: "muted", a: i === all.length - 1 ? "end" : i ? "middle" : "start" })),
      ];
    },
  };
}

/** Row-to-column shares; the darker the cell, the larger the share. */
export function matrix(names: string[], shares: (number | null)[][], label: string): Chart {
  const row = 27;
  return {
    height: () => 18 + names.length * row,
    label,
    draw: (w) => {
      const left = 58, cw = (w - left) / names.length;
      return [
        ...names.map((s, j): Shape => ({ t: "text", x: left + cw * (j + 0.5), y: 10, s, c: "muted", a: "middle" })),
        ...shares.flatMap((line, i) => [
          { t: "text", x: 0, y: 18 + row * i + 16, s: names[i] } as Shape,
          ...line.flatMap((v, j): Shape[] => [
            { t: "rect", x: left + cw * j + 1, y: 17 + row * i, w: cw - 2, h: row - 2, c: "track", r: 2 },
            ...(v ? [{ t: "rect", x: left + cw * j + 1, y: 17 + row * i, w: cw - 2, h: row - 2, c: "primary", r: 2, o: v * 0.6 } as Shape] : []),
            { t: "text", x: left + cw * (j + 0.5), y: 18 + row * i + 15.5, s: v == null ? "–" : pct(v, 0), a: "middle", b: true },
          ]),
        ]),
      ];
    },
  };
}
