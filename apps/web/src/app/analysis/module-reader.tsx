"use client";

import { ChevronLeft, ChevronRight } from "lucide-react";
import { useRef, useState, type KeyboardEvent } from "react";
import type { AnalysisReport, DeepReport } from "@/lib/api";
import { useT } from "@/lib/i18n";
import { buildModules } from "./modules";

export { DATA_ISSUES } from "./modules";

/** Numbered module navigation with one module shown at a time. */
export function ModuleReader({ report, deep }: { report: AnalysisReport; deep: DeepReport }) {
  const t = useT();
  const modules = buildModules(report, deep, t);
  const [index, setIndex] = useState(0);
  const [direction, setDirection] = useState<1 | -1>(1);
  const tabs = useRef<(HTMLButtonElement | null)[]>([]);
  const current = modules[index];

  function select(next: number, focus = false) {
    const wrapped = (next + modules.length) % modules.length;
    setDirection(wrapped >= index ? 1 : -1);
    setIndex(wrapped);
    if (focus) tabs.current[wrapped]?.focus();
  }

  function onKey(event: KeyboardEvent<HTMLDivElement>) {
    if (event.key === "ArrowRight" || event.key === "ArrowDown") {
      event.preventDefault();
      select(index + 1, true);
    } else if (event.key === "ArrowLeft" || event.key === "ArrowUp") {
      event.preventDefault();
      select(index - 1, true);
    } else if (event.key === "Home") {
      event.preventDefault();
      select(0, true);
    } else if (event.key === "End") {
      event.preventDefault();
      select(modules.length - 1, true);
    }
  }

  return (
    <section className="panel p-5 max-[640px]:p-4">
      <h3 className="mb-1 text-base font-semibold">{t("qm_title")}</h3>
      <p className="mb-4 text-sm text-[var(--muted)]">{t("qm_subtitle", { n: modules.length })}</p>
      <div
        role="tablist"
        aria-label={t("qm_title")}
        onKeyDown={onKey}
        className="grid grid-cols-2 gap-2 sm:grid-cols-4 lg:grid-cols-5"
      >
        {modules.map((mod, i) => {
          const active = i === index;
          return (
            <button
              key={mod.id}
              ref={(el) => {
                tabs.current[i] = el;
              }}
              type="button"
              role="tab"
              id={`qm-tab-${mod.id}`}
              aria-selected={active}
              aria-controls="qm-panel"
              tabIndex={active ? 0 : -1}
              onClick={() => select(i)}
              className={`flex items-center gap-2 rounded border px-2.5 py-2 text-left text-[13px] transition-all duration-200 hover:-translate-y-px hover:border-[var(--accent)] ${
                active ? "border-[var(--accent)] bg-[color-mix(in_srgb,var(--accent)_12%,transparent)] text-[var(--text)]" : "border-[var(--border)] text-[var(--muted)]"
              }`}
            >
              <span
                className={`font-mono text-xs ${active ? "text-[var(--accent)]" : ""}`}
              >
                {String(i + 1).padStart(2, "0")}
              </span>
              <span className="min-w-0 flex-1 truncate">{t(mod.title)}</span>
              <span
                aria-hidden="true"
                className="h-2 w-2 shrink-0 rounded-full"
                style={{ background: mod.available ? "var(--positive)" : "var(--muted)" }}
              />
            </button>
          );
        })}
      </div>

      <div
        key={current.id}
        id="qm-panel"
        role="tabpanel"
        aria-labelledby={`qm-tab-${current.id}`}
        className="mt-5 border-t border-[var(--border)] pt-5"
        style={{ animation: `${direction > 0 ? "q-slide-left" : "q-slide-right"} var(--dur-slow) var(--ease-out) both` }}
      >
        <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0 flex-1 basis-[260px]">
            <p className="font-mono text-xs text-[var(--accent)]">
              {String(index + 1).padStart(2, "0")} / {String(modules.length).padStart(2, "0")}
            </p>
            <h4 className="mt-1 text-lg font-semibold">{t(current.title)}</h4>
            <p className="mt-1 max-w-[760px] text-sm leading-[1.7] text-[var(--muted)]">{t(current.about)}</p>
          </div>
          <div className="flex gap-2">
            <button type="button" className="btn-secondary !px-2" aria-label={t("qm_prev")} onClick={() => select(index - 1)}>
              <ChevronLeft size={16} aria-hidden="true" />
            </button>
            <button type="button" className="btn-secondary !px-2" aria-label={t("qm_next")} onClick={() => select(index + 1)}>
              <ChevronRight size={16} aria-hidden="true" />
            </button>
          </div>
        </div>
        {current.available ? current.body() : <p className="notice">{t("qm_module_unavailable")}</p>}
      </div>
    </section>
  );
}
