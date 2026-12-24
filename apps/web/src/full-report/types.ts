/** Colour roles; each renderer maps them to its own palette. */
export type Role =
  | "ink"
  | "muted"
  | "grid"
  | "axis"
  | "track"
  | "surface"
  | "primary"
  | "accent"
  | "positive"
  | "negative"
  | "neutral";

export type Tone = "positive" | "negative" | "neutral";

export type Shape =
  | { t: "line"; x1: number; y1: number; x2: number; y2: number; c: Role; w?: number; dash?: boolean }
  | { t: "rect"; x: number; y: number; w: number; h: number; c: Role; r?: number; o?: number }
  | { t: "poly"; pts: [number, number][]; c: Role; w?: number }
  | { t: "area"; pts: [number, number][]; c: Role; o: number }
  /** A filled facet of a surface; its colour comes from the heat scale, not from a role. */
  | { t: "face"; pts: [number, number][]; fill: string }
  | { t: "dot"; x: number; y: number; c: Role; r?: number }
  | { t: "text"; x: number; y: number; s: string; c?: Role; a?: "start" | "middle" | "end"; b?: boolean };

/** Drawn at the width the renderer has, so text keeps its size on every screen and on paper. */
export type Chart = { height: (width: number) => number; label: string; draw: (width: number, yaw?: number) => Shape[]; orbit?: boolean };

export type Cell = string | { text: string; tone?: Tone; strong?: boolean };
export type Column = { label: string; align?: "left" | "right"; width: number };

export type Block =
  | { kind: "lead"; text: string }
  | { kind: "text"; text: string }
  | { kind: "note"; text: string }
  | { kind: "heading"; text: string }
  | { kind: "bullets"; title?: string; tone?: Tone; items: string[] }
  | { kind: "kpis"; items: { label: string; value: string; note?: string; tone?: Tone }[] }
  | { kind: "table"; columns: Column[]; rows: Cell[][] }
  | { kind: "chart"; title: string; chart: Chart; legend?: { c: Role; text: string }[]; note?: string }
  | { kind: "explain"; items: [label: string, text: string][] }
  | { kind: "columns"; columns: Block[][] };

/** `no` is the module number ("01"–"16"); the overview and the appendices have none. */
export type Section = { id: string; title: string; blocks: Block[]; no?: string };

export type FullReport = {
  symbol: string;
  session: string;
  createdAt: string;
  headline: string;
  fileName: string;
  sections: Section[];
  disclaimer: string;
};
