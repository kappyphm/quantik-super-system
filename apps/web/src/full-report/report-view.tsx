"use client";

import { useEffect, useRef, useState, type ReactNode } from "react";
import { YAW } from "./surface";
import type { Block, Cell, Chart, Role, Section, Shape, Tone } from "./types";

const COLORS: Record<Role, string> = {
  ink: "var(--text)",
  muted: "var(--muted)",
  grid: "var(--hairline)",
  axis: "var(--border)",
  track: "var(--border)",
  surface: "var(--surface)",
  primary: "var(--cyan)",
  accent: "var(--accent)",
  positive: "var(--positive)",
  negative: "var(--negative)",
  neutral: "var(--neutral)",
};
const TONES: Record<Tone, string> = { positive: "text-[var(--positive)]", negative: "text-[var(--negative)]", neutral: "text-[var(--neutral)]" };
/** Chart units are 8-unit text; this scale shows them at 13px. */
const SCALE = 13 / 8;
/** Below this width charts shrink as a whole instead of running out of room for their labels. */
const MIN_UNITS = 170;

function shapeNode(s: Shape, key: number): ReactNode {
  switch (s.t) {
    case "line":
      return <line key={key} x1={s.x1} y1={s.y1} x2={s.x2} y2={s.y2} stroke={COLORS[s.c]} strokeWidth={s.w ?? 1} strokeDasharray={s.dash ? "4 3" : undefined} />;
    case "rect":
      return <rect key={key} x={s.x} y={s.y} width={s.w} height={s.h} rx={s.r} fill={COLORS[s.c]} fillOpacity={s.o ?? 1} />;
    case "poly":
      return <polyline key={key} points={s.pts.map((p) => p.join(",")).join(" ")} stroke={COLORS[s.c]} strokeWidth={s.w ?? 1.2} strokeLinejoin="round" fill="none" />;
    case "area":
      return <polygon key={key} points={s.pts.map((p) => p.join(",")).join(" ")} fill={COLORS[s.c]} fillOpacity={s.o} />;
    case "face":
      return <polygon key={key} points={s.pts.map((p) => p.join(",")).join(" ")} fill={s.fill} stroke={s.fill} strokeWidth={0.4} />;
    case "dot":
      return <circle key={key} cx={s.x} cy={s.y} r={s.r ?? 3.4} fill={COLORS[s.c]} stroke={COLORS.surface} strokeWidth={1.2} />;
    case "text":
      return <text key={key} x={s.x} y={s.y} fill={COLORS[s.c ?? "ink"]} textAnchor={s.a ?? "start"} fontSize={8} fontWeight={s.b ? 600 : 400}>{s.s}</text>;
  }
}

function ChartView({ chart }: { chart: Chart }) {
  const box = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(0);
  const [yaw, setYaw] = useState(YAW.start);
  const drag = useRef<{ x: number; yaw: number } | null>(null);
  useEffect(() => {
    const el = box.current;
    if (!el) return;
    const observer = new ResizeObserver(([entry]) => setWidth(entry.contentRect.width));
    observer.observe(el);
    return () => observer.disconnect();
  }, []);
  const units = Math.max(width / SCALE, MIN_UNITS);
  const height = chart.height(units) * SCALE;
  const turn = (value: number) => setYaw(Math.min(Math.max(value, YAW.min), YAW.max));
  const plot = (
    <div
      ref={box}
      className={`min-w-0 ${chart.orbit ? "cursor-grab touch-pan-y select-none active:cursor-grabbing" : ""}`}
      style={{ height }}
      onPointerDown={chart.orbit ? (e) => { drag.current = { x: e.clientX, yaw }; e.currentTarget.setPointerCapture(e.pointerId); } : undefined}
      onPointerMove={chart.orbit ? (e) => { if (drag.current) turn(drag.current.yaw - (e.clientX - drag.current.x) / 4); } : undefined}
      onPointerUp={chart.orbit ? () => { drag.current = null; } : undefined}
      onPointerCancel={chart.orbit ? () => { drag.current = null; } : undefined}
    >
      {width > 0 ? (
        <svg role="img" aria-label={chart.label} width={width} height={height} viewBox={`0 0 ${units} ${height / SCALE}`} className="block">
          {chart.draw(units, yaw).map(shapeNode)}
        </svg>
      ) : null}
    </div>
  );
  if (!chart.orbit) return plot;
  return (
    <>
      {plot}
      <label className="mt-2 flex items-center gap-3 text-[13px] text-[var(--muted)]">
        Xoay hình
        <input type="range" min={YAW.min} max={YAW.max} value={yaw} onChange={(e) => turn(Number(e.target.value))} className="h-6 w-40 accent-[var(--accent)]" />
      </label>
    </>
  );
}

function CellText({ cell }: { cell: Cell }) {
  if (typeof cell === "string") return cell;
  return <span className={`${cell.strong ? "font-semibold" : ""} ${cell.tone ? TONES[cell.tone] : ""}`}>{cell.text}</span>;
}

function BlockView({ block }: { block: Block }): ReactNode {
  switch (block.kind) {
    case "lead":
      return <p className="text-base leading-[1.75]">{block.text}</p>;
    case "text":
      return <p className="max-w-[80ch] text-sm leading-[1.75]">{block.text}</p>;
    case "note":
      return <p className="max-w-[90ch] text-[13px] leading-[1.7] text-[var(--muted)]">{block.text}</p>;
    case "explain":
      return (
        <dl className="grid gap-3 rounded-md border-l-4 border-[var(--accent)] bg-[var(--raised)] p-4">
          {block.items.map(([label, text]) => (
            <div key={label} className="grid gap-x-4 gap-y-1 sm:grid-cols-[150px_minmax(0,1fr)]">
              <dt className="text-sm font-semibold text-[var(--accent)]">{label}</dt>
              <dd className="max-w-[80ch] text-sm leading-[1.75]">{text}</dd>
            </div>
          ))}
        </dl>
      );
    case "heading":
      return <h4 className="text-base font-semibold">{block.text}</h4>;
    case "bullets":
      return (
        <div>
          {block.title ? <h4 className={`mb-2 text-base font-semibold ${block.tone ? TONES[block.tone] : ""}`}>{block.title}</h4> : null}
          <ul className="grid list-disc gap-1.5 pl-5 text-sm leading-[1.7] marker:text-[var(--muted)]">
            {block.items.map((item, i) => <li key={i}>{item}</li>)}
          </ul>
        </div>
      );
    case "kpis":
      return (
        <dl className={`grid grid-cols-2 gap-x-5 gap-y-4 border-y border-[var(--border)] py-4 ${block.items.length === 4 ? "lg:grid-cols-4" : "lg:grid-cols-3"}`}>
          {block.items.map((k, i) => (
            <div key={i} className="min-w-0">
              <dt className="text-[13px] text-[var(--muted)]">{k.label}</dt>
              <dd className={`mt-1 text-xl leading-[1.35] font-semibold max-[640px]:text-lg ${k.tone ? TONES[k.tone] : ""}`}>{k.value}</dd>
              {k.note ? <dd className="mt-0.5 text-[13px] text-[var(--muted)]">{k.note}</dd> : null}
            </div>
          ))}
        </dl>
      );
    case "table":
      return (
        <div className="overflow-x-auto">
          <table className={`w-full text-sm ${block.columns.length > 4 ? "min-w-[560px]" : ""}`}>
            <thead>
              <tr className="border-b border-[var(--border)]">
                {block.columns.map((c, i) => (
                  <th key={i} scope="col" style={{ width: `${c.width}%` }} className={`py-2 pr-4 text-[13px] font-medium text-[var(--muted)] last:pr-0 ${c.align === "right" ? "text-right" : "text-left"}`}>{c.label}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {block.rows.map((row, r) => (
                <tr key={r} className="border-b border-[var(--hairline)]">
                  {row.map((c, i) => (
                    <td key={i} className={`py-2 pr-4 align-top leading-[1.55] last:pr-0 ${block.columns[i].align === "right" ? "text-right whitespace-nowrap" : ""}`}><CellText cell={c} /></td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      );
    case "chart":
      return (
        <figure className="min-w-0">
          <figcaption className="mb-3 text-sm font-semibold">{block.title}</figcaption>
          <ChartView chart={block.chart} />
          {block.legend ? (
            <ul className="mt-2 flex flex-wrap gap-x-5 gap-y-1 text-[13px] text-[var(--muted)]">
              {block.legend.map((l, i) => (
                <li key={i} className="flex items-center gap-2">
                  <span aria-hidden="true" className="h-2.5 w-2.5 rounded-[2px]" style={{ background: COLORS[l.c] }} />
                  {l.text}
                </li>
              ))}
            </ul>
          ) : null}
          {block.note ? <p className="mt-2 text-[13px] text-[var(--muted)]">{block.note}</p> : null}
        </figure>
      );
    case "columns":
      return (
        <div className={`grid gap-6 ${block.columns.length === 3 ? "lg:grid-cols-3" : "lg:grid-cols-2"}`}>
          {block.columns.map((blocks, i) => (
            <div key={i} className="grid min-w-0 content-start gap-5">
              {blocks.map((b, j) => <BlockView key={j} block={b} />)}
            </div>
          ))}
        </div>
      );
  }
}

function SectionView({ section }: { section: Section }) {
  return (
    <section aria-labelledby={`full-report-${section.id}`} className="grid gap-5">
      <h3 id={`full-report-${section.id}`} className="border-t border-[var(--border)] pt-5 text-xl font-semibold tracking-[-0.3px]">
        {section.no ? <span className="mr-2.5 text-[var(--accent)]">{section.no}</span> : null}
        {section.title}
      </h3>
      {section.blocks.map((block, i) => <BlockView key={i} block={block} />)}
    </section>
  );
}

export function FullReportView({ sections }: { sections: Section[] }) {
  return (
    <div className="grid gap-9">
      {sections.map((section) => (
        <SectionView key={section.id} section={section} />
      ))}
    </div>
  );
}
