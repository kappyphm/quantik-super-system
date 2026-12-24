"use client";
import { useMemo } from "react";
import type { AnalysisReport } from "@/lib/api";
import { formatDate } from "@/lib/format";
import { buildFirstScreen, SCORE_HIGH, SCORE_LOW, type Tone } from "@/design-quant/lib/quant-first-screen";

const TONES: Record<Tone, string> = { positive: "text-[var(--positive)]", negative: "text-[var(--negative)]", neutral: "text-[var(--text)]" };
const row = "flex gap-3 border-t border-[var(--hairline)] py-2 text-sm leading-[1.5]";

function ScoreBar({ score }: { score: number }) {
  const zones: [number, number, string][] = [[0, SCORE_LOW, "var(--negative)"], [SCORE_LOW, SCORE_HIGH, "var(--neutral)"], [SCORE_HIGH, 100, "var(--positive)"]];
  return (
    <div className="relative mt-3 mb-7 h-2" role="img" aria-label={`Điểm ${score.toLocaleString("vi-VN")} trên thang 0 đến 100, mốc ${SCORE_LOW} và ${SCORE_HIGH}`}>
      {zones.map(([from, to, color], i) => (
        <span key={from} className={`absolute inset-y-0 opacity-45 ${i === 0 ? "rounded-l" : i === 2 ? "rounded-r" : ""}`} style={{ left: `${from}%`, width: `${to - from}%`, background: color }} />
      ))}
      <span className="absolute -top-1 h-4 w-1 -translate-x-1/2 rounded-sm bg-[var(--text)]" style={{ left: `${Math.min(100, Math.max(0, score))}%` }} />
      {[SCORE_LOW, SCORE_HIGH].map((mark) => (
        <span key={mark} aria-hidden="true" className="absolute top-3 -translate-x-1/2 text-[13px] text-[var(--muted)]" style={{ left: `${mark}%` }}>{mark}</span>
      ))}
    </div>
  );
}

/** Conclusion, risks to read first and what would change the conclusion, before any module. */
export function QuantFirstScreen({ report }: { report: AnalysisReport }) {
  const view = useMemo(() => buildFirstScreen(report, new Date()), [report]);
  return (
    <section aria-label="Kết luận của báo cáo" className="min-w-0 rounded-lg border border-[var(--border)] bg-[var(--surface)] px-5 py-4 max-[640px]:px-4">
      <p className="text-[13px] text-[var(--muted)]">
        {report.symbol} · Dữ liệu đến phiên {view.session ? formatDate(view.session) : "chưa rõ"}
      </p>
      {view.alerts.length ? (
        <ul className="notice my-2 grid gap-1 text-[13px] leading-[1.5]">
          {view.alerts.map((text) => <li key={text}>{text}</li>)}
        </ul>
      ) : null}
      <div className="mt-1 flex flex-wrap items-baseline justify-between gap-x-4">
        <h3 className={`text-[22px] leading-[1.35] font-semibold tracking-[-0.3px] ${TONES[view.tone]}`}>{view.title}</h3>
        {view.score == null ? (
          <p className="text-sm text-[var(--muted)]">Điểm: chưa có</p>
        ) : (
          <p className="text-3xl leading-tight font-semibold tabular-nums">
            {view.score.toLocaleString("vi-VN", { minimumFractionDigits: 1, maximumFractionDigits: 1 })}
            <span className="text-sm font-normal text-[var(--muted)]">/100</span>
          </p>
        )}
      </div>
      {view.score != null && view.marks ? <ScoreBar score={view.score} /> : null}
      {view.lines.length ? <p className="text-[13px] leading-[1.5]">{view.lines.join(" ")}</p> : null}

      <div className="mt-3 grid gap-x-10 gap-y-4 lg:grid-cols-2">
        <div>
          <h4 className="mb-1.5 text-[15px] font-semibold">Rủi ro cần xem trước</h4>
          <ul>
            {view.risks.map((risk) => (
              <li key={risk.text} className={row}>
                {risk.value ? <b className="w-[66px] shrink-0 text-[17px] leading-[1.35] font-semibold text-[var(--negative)] tabular-nums">{risk.value}</b> : null}
                <span>{risk.text}.</span>
              </li>
            ))}
          </ul>
        </div>
        {view.change ? (
          <div>
            <h4 className="mb-1.5 text-[15px] font-semibold">{view.change.title}</h4>
            {view.change.text ? <p className={row}>{view.change.text}</p> : null}
            <ul>
              {view.change.items.map((item) => (
                <li key={item.text} className={row}>
                  <b className={`w-[66px] shrink-0 font-semibold ${item.met ? "text-[var(--positive)]" : "text-[var(--accent)]"}`}>{item.met ? "Đạt" : "Chưa đạt"}</b>
                  <span>
                    {item.text}
                    {item.note ? <span className="block text-[13px] text-[var(--muted)]">{item.note}</span> : null}
                  </span>
                </li>
              ))}
            </ul>
          </div>
        ) : null}
        {view.why ? (
          <div className="lg:col-span-2">
            <h4 className="mb-1.5 text-[15px] font-semibold">{view.why.title}</h4>
            <ul className="grid gap-x-10 lg:grid-cols-2">
              {view.why.items.map((text) => <li key={text} className={row}>{text}</li>)}
            </ul>
          </div>
        ) : null}
      </div>
      <p className="mt-2 border-t border-[var(--hairline)] pt-2.5 text-[13px] leading-[1.6] text-[var(--muted)]">{view.footnotes.join(" ")}</p>
    </section>
  );
}
