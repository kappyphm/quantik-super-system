import type { Chart, Shape } from "./types";

/* Height fields drawn in perspective from plain polygons, so the same figure works on screen and on paper. */

/** Low to high: deep blue, cyan, green, yellow, red. */
const RAMP = [[29, 45, 158], [0, 142, 201], [16, 172, 108], [247, 190, 22], [217, 38, 48]];
export function heat(v: number): string {
  const t = Math.min(Math.max(v, 0), 1) * (RAMP.length - 1), i = Math.min(Math.floor(t), RAMP.length - 2);
  return `#${RAMP[i].map((c, k) => Math.round(c + (RAMP[i + 1][k] - c) * (t - i)).toString(16).padStart(2, "0")).join("")}`;
}

export type Surface = {
  label: string;
  xs: number[];
  ys: number[];
  z: (x: number, y: number) => number;
  xName: string;
  yName: string;
  xText: (v: number) => string;
  yText: (v: number) => string;
  zText: (v: number) => string;
  mark?: { x: number; y: number; text: string };
};

export const YAW = { min: 15, max: 75, start: 38 };

export function surface(o: Surface): Chart {
  const values = o.xs.map((x) => o.ys.map((y) => o.z(x, y)));
  const lo = Math.min(...values.flat()), hi = Math.max(...values.flat());
  const unit = (v: number) => (v - lo) / (hi - lo || 1);
  const size = (w: number) => Math.min(w * 0.55, 270), tall = (w: number) => size(w) * 0.36, flat = 0.46;
  const height = (w: number) => size(w) * 1.42 * flat + tall(w) + 52;
  const at = (list: number[], v: number) => (v - list[0]) / (list[list.length - 1] - list[0] || 1) - 0.5;
  return {
    height,
    label: o.label,
    orbit: true,
    draw: (w, yaw = YAW.start) => {
      const S = size(w), H = tall(w), a = (yaw * Math.PI) / 180, cos = Math.cos(a), sin = Math.sin(a);
      const cx = w / 2, cy = 24 + H + (S * 1.42 * flat) / 2;
      const depth = (u: number, v: number) => u * sin + v * cos;
      const to = (u: number, v: number, z: number): [number, number] => [cx + (u * cos - v * sin) * S, cy + depth(u, v) * S * flat - z * H];
      const faces: { d: number; shape: Shape }[] = [];
      for (let i = 0; i < o.xs.length - 1; i += 1) {
        for (let j = 0; j < o.ys.length - 1; j += 1) {
          const corners = [[i, j], [i + 1, j], [i + 1, j + 1], [i, j + 1]];
          const z = corners.map(([p, q]) => unit(values[p][q]));
          const uv = corners.map(([p, q]) => [at(o.xs, o.xs[p]), at(o.ys, o.ys[q])]);
          faces.push({ d: uv.reduce((t, [u, v]) => t + depth(u, v), 0), shape: { t: "face", pts: uv.map(([u, v], k) => to(u, v, z[k])), fill: heat(z.reduce((t, v) => t + v, 0) / 4) } });
        }
      }
      const floor = [[-0.5, -0.5], [0.5, -0.5], [0.5, 0.5], [-0.5, 0.5], [-0.5, -0.5]].map(([u, v]) => to(u, v, 0));
      const out: Shape[] = [
        { t: "area", pts: floor, c: "track", o: 0.55 },
        { t: "poly", pts: floor, c: "axis", w: 0.7 },
        ...faces.sort((p, q) => p.d - q.d).map((f) => f.shape),
      ];
      const ticks = (list: number[]) => (list.length <= 5 ? list : [0, 0.25, 0.5, 0.75, 1].map((t) => list[Math.round(t * (list.length - 1))]));
      for (const v of ticks(o.xs)) { const [x, y] = to(at(o.xs, v), 0.5, 0); out.push({ t: "text", x: x - 3, y: y + 11, s: o.xText(v), c: "muted", a: "end" }); }
      for (const v of ticks(o.ys)) { const [x, y] = to(0.5, at(o.ys, v), 0); out.push({ t: "text", x: x + 4, y: y + 11, s: o.yText(v), c: "muted" }); }
      const bottom = height(w) - 4;
      out.push({ t: "text", x: 0, y: bottom, s: o.xName, b: true }, { t: "text", x: w, y: bottom, s: o.yName, a: "end", b: true });
      if (o.mark) {
        const u = at(o.xs, o.mark.x), v = at(o.ys, o.mark.y), [x, y] = to(u, v, unit(o.z(o.mark.x, o.mark.y)));
        out.push({ t: "line", x1: x, y1: y, x2: x, y2: y - 22, c: "ink", w: 1 }, { t: "dot", x, y, c: "ink" }, { t: "rect", x: x - o.mark.text.length * 2.4 - 3, y: y - 35, w: o.mark.text.length * 4.8 + 6, h: 13, c: "surface", r: 2 }, { t: "text", x, y: y - 26, s: o.mark.text, a: "middle", b: true });
      }
      // Colour scale with the lowest and the highest value.
      for (let k = 0; k < 24; k += 1) out.push({ t: "face", pts: [[k * 3, 2], [k * 3 + 3, 2], [k * 3 + 3, 8], [k * 3, 8]], fill: heat(k / 23) });
      out.push({ t: "text", x: 0, y: 18, s: o.zText(lo), c: "muted" }, { t: "text", x: 72, y: 18, s: o.zText(hi), c: "muted", a: "end" });
      return out;
    },
  };
}
