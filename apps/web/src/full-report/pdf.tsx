import { Document, Font, Image, Page, Rect, StyleSheet, Svg, Text, View, Circle, Line, Polygon, Polyline, pdf } from "@react-pdf/renderer";
import type { ReactNode } from "react";
import type { Block, Cell, Chart, FullReport, Role, Section, Shape, Tone } from "./types";

/* A4 rendering of the full report. Loaded only when the reader asks for the file. */

const PAGE_X = 42;
const CONTENT = 595.28 - PAGE_X * 2;
const GAP = 16;

const INK = "#0d1f2b", MUTED = "#43545f", LINE = "#bccad2", BAND = "#0b2f45", ON_BAND = "#ffffff", FILL = "#e6eff5", ACCENT = "#ffb15c";
const COLORS: Record<Role, string> = {
  ink: INK,
  muted: MUTED,
  grid: "#d5dfe5",
  axis: "#7b8f9b",
  track: "#d6e2ea",
  surface: "#ffffff",
  primary: "#0067b8",
  accent: "#ed5a00",
  positive: "#00914d",
  negative: "#d81b3c",
  neutral: "#f0a400",
};
const TONES: Record<Tone, string> = { positive: "#00703c", negative: "#c1122f", neutral: "#8f5600" };

const SANS = "IBM Plex Sans", SERIF = "Source Serif 4";
let fontsReady = false;
function registerFonts() {
  if (fontsReady) return;
  fontsReady = true;
  Font.register({
    family: SANS,
    fonts: [
      { src: new URL("@expo-google-fonts/ibm-plex-sans/400Regular/IBMPlexSans_400Regular.ttf", import.meta.url).href, fontWeight: 400 },
      { src: new URL("@expo-google-fonts/ibm-plex-sans/600SemiBold/IBMPlexSans_600SemiBold.ttf", import.meta.url).href, fontWeight: 600 },
    ],
  });
  Font.register({
    family: SERIF,
    fonts: [{ src: new URL("@expo-google-fonts/source-serif-4/600SemiBold/SourceSerif4_600SemiBold.ttf", import.meta.url).href, fontWeight: 600 }],
  });
  // Vietnamese syllables are never split across lines.
  Font.registerHyphenationCallback((word) => [word]);
}

const st = StyleSheet.create({
  page: { fontFamily: SANS, fontSize: 9, lineHeight: 1.45, color: INK, paddingTop: 50, paddingBottom: 46, paddingHorizontal: PAGE_X },
  running: { position: "absolute", top: 24, left: PAGE_X, right: PAGE_X, flexDirection: "row", justifyContent: "space-between", fontSize: 7.5, color: MUTED },
  footer: { position: "absolute", top: 806, left: PAGE_X, right: PAGE_X, borderTopWidth: 0.6, borderTopColor: LINE, paddingTop: 6, flexDirection: "row", justifyContent: "space-between", fontSize: 7.5, color: MUTED },
  masthead: { flexDirection: "row", alignItems: "center", justifyContent: "space-between", marginTop: -50, marginHorizontal: -PAGE_X, paddingHorizontal: PAGE_X, paddingVertical: 16, backgroundColor: BAND, color: ON_BAND },
  symbol: { fontFamily: SERIF, fontWeight: 600, fontSize: 38, lineHeight: 1.1, marginBottom: 6 },
  headline: { fontFamily: SERIF, fontWeight: 600, fontSize: 17, lineHeight: 1.3 },
  section: { fontFamily: SERIF, fontWeight: 600, fontSize: 14, lineHeight: 1.3, color: ON_BAND },
  heading: { fontWeight: 600, fontSize: 10, marginTop: 4, marginBottom: 6 },
  lead: { fontSize: 10.5, lineHeight: 1.5, marginBottom: 12 },
  text: { marginBottom: 10 },
  note: { fontSize: 8, color: MUTED, marginBottom: 10 },
  chartTitle: { fontWeight: 600, fontSize: 8.5, marginBottom: 5 },
  th: { fontSize: 7.5, fontWeight: 600, color: BAND, paddingVertical: 4, paddingLeft: 5, paddingRight: 6 },
  td: { fontSize: 8.5, lineHeight: 1.35, paddingVertical: 3.4, paddingLeft: 5, paddingRight: 6 },
});

function ShapeNode({ shape: s }: { shape: Shape }) {
  switch (s.t) {
    case "line":
      return <Line x1={s.x1} y1={s.y1} x2={s.x2} y2={s.y2} stroke={COLORS[s.c]} strokeWidth={s.w ?? 1} strokeDasharray={s.dash ? "4 3" : undefined} />;
    case "rect":
      return <Rect x={s.x} y={s.y} width={s.w} height={s.h} rx={s.r} ry={s.r} fill={COLORS[s.c]} fillOpacity={s.o ?? 1} />;
    case "poly":
      return <Polyline points={s.pts.map((p) => p.join(",")).join(" ")} stroke={COLORS[s.c]} strokeWidth={s.w ?? 1.2} fill="none" />;
    case "area":
      return <Polygon points={s.pts.map((p) => p.join(",")).join(" ")} fill={COLORS[s.c]} fillOpacity={s.o} />;
    case "face":
      return <Polygon points={s.pts.map((p) => p.join(",")).join(" ")} fill={s.fill} stroke={s.fill} strokeWidth={0.4} />;
    case "dot":
      return <Circle cx={s.x} cy={s.y} r={s.r ?? 3.4} fill={COLORS[s.c]} stroke={COLORS.surface} strokeWidth={1.2} />;
    case "text":
      return (
        <Text x={s.x} y={s.y} fill={COLORS[s.c ?? "ink"]} textAnchor={s.a ?? "start"} style={{ fontFamily: SANS, fontSize: 8, fontWeight: s.b ? 600 : 400 }}>
          {s.s}
        </Text>
      );
  }
}

function ChartView({ chart, width }: { chart: Chart; width: number }) {
  const height = chart.height(width);
  return (
    <Svg width={width} height={height} viewBox={`0 0 ${width} ${height}`}>
      {chart.draw(width).map((shape, i) => <ShapeNode key={i} shape={shape} />)}
    </Svg>
  );
}

function CellText({ cell, align }: { cell: Cell; align?: "left" | "right" }) {
  const c = typeof cell === "string" ? { text: cell } : cell;
  return (
    <Text style={{ textAlign: align ?? "left", fontWeight: c.strong ? 600 : 400, color: c.tone ? TONES[c.tone] : INK }}>{c.text}</Text>
  );
}

/** Short tables move to the next page whole instead of leaving one row behind. */
const isShortTable = (block: Block) => block.kind === "table" && block.rows.length <= 9;

function BlockView({ block, width }: { block: Block; width: number }): ReactNode {
  switch (block.kind) {
    case "lead":
      return <Text style={st.lead}>{block.text}</Text>;
    case "text":
      return <Text style={st.text} orphans={2} widows={2}>{block.text}</Text>;
    case "note":
      return <Text style={st.note}>{block.text}</Text>;
    case "heading":
      return <Text style={st.heading} minPresenceAhead={70}>{block.text}</Text>;
    case "bullets":
      return (
        <View style={{ marginBottom: 12, borderLeftWidth: 3, borderLeftColor: block.tone ? TONES[block.tone] : COLORS.axis, paddingLeft: 9 }} wrap={false}>
          {block.title ? <Text style={{ fontWeight: 600, fontSize: 9.5, marginBottom: 4, color: block.tone ? TONES[block.tone] : INK }}>{block.title}</Text> : null}
          {block.items.map((item, i) => (
            <Text key={i} style={{ marginBottom: 3.5 }}>{item}</Text>
          ))}
        </View>
      );
    case "explain":
      return (
        <View style={{ marginBottom: 12, backgroundColor: "#fff3e2", borderLeftWidth: 3, borderLeftColor: COLORS.accent, paddingVertical: 7, paddingHorizontal: 9 }} wrap={false}>
          {block.items.map(([label, text], i) => (
            <View key={i} style={{ flexDirection: "row", marginTop: i ? 5 : 0 }}>
              <Text style={{ width: 88, fontWeight: 600, color: "#a63c00" }}>{label}</Text>
              <Text style={{ flex: 1 }}>{text}</Text>
            </View>
          ))}
        </View>
      );
    case "kpis": {
      const per = block.items.length === 4 ? 4 : 3;
      return (
        <View style={{ flexDirection: "row", flexWrap: "wrap", marginBottom: 12, }} wrap={false}>
          {block.items.map((k, i) => (
            <View key={i} style={{ width: width / per - 5, marginRight: 5, marginBottom: 5, padding: 7, backgroundColor: FILL, borderLeftWidth: 3, borderLeftColor: k.tone ? COLORS[k.tone] : COLORS.primary }}>
              <Text style={{ fontSize: 7.5, color: MUTED }}>{k.label}</Text>
              <Text style={{ fontSize: 13, fontWeight: 600, lineHeight: 1.35, color: k.tone ? TONES[k.tone] : INK }}>{k.value}</Text>
              {k.note ? <Text style={{ fontSize: 7.5, color: MUTED }}>{k.note}</Text> : null}
            </View>
          ))}
        </View>
      );
    }
    case "table":
      return (
        <View style={{ marginBottom: 12 }} wrap={!isShortTable(block)}>
          <View style={{ flexDirection: "row", backgroundColor: FILL, borderBottomWidth: 1.2, borderBottomColor: BAND }} wrap={false} minPresenceAhead={40}>
            {block.columns.map((c, i) => (
              <Text key={i} style={[st.th, { width: `${c.width}%`, textAlign: c.align ?? "left", paddingRight: i === block.columns.length - 1 ? 5 : c.align === "right" ? 12 : 6 }]}>{c.label}</Text>
            ))}
          </View>
          {block.rows.map((row, r) => (
            <View key={r} style={{ flexDirection: "row", borderBottomWidth: 0.5, borderBottomColor: LINE }} wrap={false}>
              {row.map((c, i) => (
                <View key={i} style={[st.td, { width: `${block.columns[i].width}%`, paddingRight: i === row.length - 1 ? 5 : block.columns[i].align === "right" ? 12 : 6 }]}>
                  <CellText cell={c} align={block.columns[i].align} />
                </View>
              ))}
            </View>
          ))}
        </View>
      );
    case "chart":
      return (
        <View style={{ marginBottom: 12 }} wrap={false}>
          <Text style={st.chartTitle}>{block.title}</Text>
          <ChartView chart={block.chart} width={width} />
          {block.legend ? (
            <View style={{ flexDirection: "row", flexWrap: "wrap", marginTop: 5 }}>
              {block.legend.map((l, i) => (
                <View key={i} style={{ flexDirection: "row", alignItems: "center", marginRight: 14 }}>
                  <View style={{ width: 7, height: 7, borderRadius: 1.5, backgroundColor: COLORS[l.c], marginRight: 4 }} />
                  <Text style={{ fontSize: 7.5, color: MUTED }}>{l.text}</Text>
                </View>
              ))}
            </View>
          ) : null}
          {block.note ? <Text style={[st.note, { marginTop: 4, marginBottom: 0 }]}>{block.note}</Text> : null}
        </View>
      );
    case "columns": {
      const each = (width - GAP * (block.columns.length - 1)) / block.columns.length;
      return (
        <View style={{ flexDirection: "row" }} wrap={false}>
          {block.columns.map((blocks, i) => (
            <View key={i} style={{ width: each, marginLeft: i ? GAP : 0 }}>
              {blocks.map((b, j) => <BlockView key={j} block={b} width={each} />)}
            </View>
          ))}
        </View>
      );
    }
  }
}

/** Blocks that open a section: its text and the first figure stay on the page of the title. */
function openingCount(blocks: Block[]): number {
  const first = blocks.findIndex((b) => b.kind !== "lead" && b.kind !== "text" && b.kind !== "note");
  if (first < 0) return blocks.length;
  return ["chart", "columns", "kpis", "bullets"].includes(blocks[first].kind) || isShortTable(blocks[first]) ? first + 1 : first;
}

function SectionView({ section, first = false }: { section: Section; first?: boolean }) {
  const opening = openingCount(section.blocks);
  const rule = !first;
  return (
    <View style={{ marginTop: rule ? 10 : 0 }}>
      <View wrap={false} minPresenceAhead={60}>
        <View style={{ flexDirection: "row", backgroundColor: BAND, borderRadius: 2, paddingVertical: 4, paddingHorizontal: 9, marginBottom: 8 }}>
          {section.no ? <Text style={[st.section, { color: ACCENT, marginRight: 8 }]}>{section.no}</Text> : null}
          <Text style={st.section}>{section.title}</Text>
        </View>
        {section.blocks.slice(0, opening).map((block, i) => <BlockView key={i} block={block} width={CONTENT} />)}
      </View>
      {section.blocks.slice(opening).map((block, i) => <BlockView key={i} block={block} width={CONTENT} />)}
    </View>
  );
}

function ReportDocument({ report, logo }: { report: FullReport; logo: string }) {
  const name = "Báo cáo phân tích định lượng";
  return (
    <Document title={`${name} ${report.symbol}, phiên ${report.session}`} author="QuanTik" subject={report.headline} language="vi">
      <Page size="A4" style={st.page}>
        <View style={st.running} fixed render={({ pageNumber }) => (pageNumber > 1 ? <><Text>QuanTik</Text><Text>{`${name} · ${report.symbol}`}</Text></> : null)} />
        <View style={st.footer} fixed>
          <Text>{`Phiên ${report.session}. Thông tin tham khảo, không phải khuyến nghị đầu tư.`}</Text>
          <Text render={({ pageNumber, totalPages }) => `${pageNumber}/${totalPages}`} />
        </View>

        <View style={st.masthead}>
          <View style={{ flexDirection: "row", alignItems: "center" }}>
            {/* eslint-disable-next-line jsx-a11y/alt-text -- PDF image, not an HTML element */}
            <Image src={logo} style={{ width: 34, height: 34, borderRadius: 4, marginRight: 9 }} />
            <Text style={{ fontSize: 13, fontWeight: 600 }}>QuanTik</Text>
          </View>
          <Text style={{ fontSize: 9 }}>{name}</Text>
        </View>
        <View style={{ flexDirection: "row", alignItems: "flex-end", justifyContent: "space-between", marginTop: 14, marginBottom: 14 }}>
          <View>
            <Text style={st.symbol}>{report.symbol}</Text>
            <Text style={st.headline}>{report.headline}</Text>
          </View>
          <View style={{ alignItems: "flex-end", fontSize: 8, color: MUTED }}>
            <Text>{`Phiên phân tích ${report.session}`}</Text>
            <Text>{`Lập lúc ${report.createdAt}`}</Text>
          </View>
        </View>

        <SectionView section={report.sections[0]} first />
        <Text style={st.note} wrap={false}>{report.disclaimer}</Text>
        {report.sections.slice(1).map((section) => <SectionView key={section.id} section={section} />)}
      </Page>
    </Document>
  );
}

/** Builds the PDF in the browser; nothing is uploaded or stored. */
export async function renderReportPdf(report: FullReport): Promise<Blob> {
  registerFonts();
  return pdf(<ReportDocument report={report} logo={`${window.location.origin}/quantik-logo.jpg`} />).toBlob();
}
