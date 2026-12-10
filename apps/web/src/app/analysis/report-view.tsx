"use client";

import { ShieldAlert } from "lucide-react";
import type { AnalysisReport, DeepReport } from "@/lib/api";
import { DATA_ISSUES, ModuleReader } from "./module-reader";
import { formatVnd } from "@/lib/format";
import { useT, type DictionaryKey, type Translate } from "@/lib/i18n";
import { FactorRadar, type RadarAxis } from "@/components/quant/factor-radar";
import { formatNumber, formatPct, formatPrice, formatSignedPct } from "@/components/quant/format";
import { PriceLadder, type LadderLevel } from "@/components/quant/price-ladder";
import { ScenarioRange } from "@/components/quant/scenario-range";
import { FACTOR_LABELS, scoreDrivers } from "./drivers";
import { ScoreRing } from "@/components/quant/score-ring";
import { TermHint } from "@/components/quant/term-hint";

type Tone = "positive" | "neutral" | "negative";

const VERDICTS: Record<string, { tone: Tone; title: DictionaryKey; body: DictionaryKey }> = {
  BUY_NOW: { tone: "positive", title: "verdict_buy_title", body: "verdict_buy_body" },
  WATCH: { tone: "neutral", title: "verdict_watch_title", body: "verdict_watch_body" },
  AVOID: { tone: "negative", title: "verdict_avoid_title", body: "verdict_avoid_body" },
};

const RANKS: Record<string, { tone: Tone; label: DictionaryKey }> = {
  "SWING BUY": { tone: "positive", label: "rank_rat_tich_cuc" },
  "BUY & HOLD": { tone: "positive", label: "rank_tich_cuc" },
  "THEO DÕI": { tone: "neutral", label: "rank_trung_tinh" },
  "YẾU": { tone: "negative", label: "rank_yeu" },
  "TRÁNH": { tone: "negative", label: "rank_tieu_cuc" },
};

const REASONS: Record<string, DictionaryKey> = {
  SCORE_REGIME_PLAN_OK: "reason_score_regime_plan_ok",
  SCORE_BELOW_80: "reason_score_below_80",
  SCORE_BELOW_35: "reason_score_below_35",
  TIMING_BLOCKED_LOW_SCORE: "reason_timing_blocked_low_score",
  REGIME_BEAR: "reason_regime_bear",
  REGIME_CRISIS: "reason_regime_crisis",
  REGIME_UNKNOWN: "reason_regime_unknown",
  PLAN_NON_POSITIVE_NET_EXPECTANCY: "reason_plan_non_positive",
  PLAN_ATR_UNAVAILABLE: "reason_plan_unavailable",
  PLAN_SIMULATION_UNAVAILABLE: "reason_plan_unavailable",
  PLAN_GRID_FAILED: "reason_plan_unavailable",
  PLAN_SIZE_BELOW_BOARD_LOT: "reason_plan_size_below_lot",
  PLAN_INVALID: "reason_plan_unavailable",
};

const PLAN_REASONS: Record<string, DictionaryKey> = {
  NON_POSITIVE_NET_EXPECTANCY: "reason_plan_non_positive",
  SIZE_BELOW_BOARD_LOT: "reason_plan_size_below_lot",
};

const REGIMES: Record<string, DictionaryKey> = {
  BULL: "regime_bull",
  BEAR: "regime_bear",
  SIDEWAY: "regime_sideway",
  CRISIS: "regime_crisis",
  UNKNOWN: "regime_unknown",
  NEUTRAL: "qm_regime_neutral",
  WEAK: "qm_regime_weak",
};

const RADAR_AXES: [string, DictionaryKey, DictionaryKey][] = [
  ["context", "radar_context", "radar_context_hint"],
  ["directional_alpha", "radar_alpha", "radar_alpha_hint"],
  ["arima", "radar_arima", "radar_arima_hint"],
  ["garch", "radar_garch", "radar_garch_hint"],
  ["distribution", "radar_distribution", "radar_distribution_hint"],
  ["simulation_risk", "radar_simulation", "radar_simulation_hint"],
  ["trade_plan", "radar_plan", "radar_plan_hint"],
];

function num(value: unknown): number | null {
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}

function translate(map: Record<string, DictionaryKey>, code: string | undefined, t: Translate): string {
  if (!code) return "-";
  const key = map[code];
  return key ? t(key) : code;
}

function Metric({
  label,
  hint,
  value,
  tone,
  note,
}: {
  label: string;
  hint: string;
  value: string;
  tone?: Tone;
  note?: string;
}) {
  return (
    <div className="panel p-4">
      <div className="flex items-center gap-1 text-[13px] text-[var(--muted)]">
        <span>{label}</span>
        <TermHint label={label}>{hint}</TermHint>
      </div>
      <p
        className="mt-2 font-mono text-[22px] leading-tight font-semibold"
        style={tone ? { color: `var(--${tone})` } : undefined}
      >
        {value}
      </p>
      {note ? <p className="mt-1 text-xs text-[var(--muted)]">{note}</p> : null}
    </div>
  );
}

function Section({ title, hint, children }: { title: string; hint?: string; children: React.ReactNode }) {
  const t = useT();
  return (
    <section className="panel p-5 max-[640px]:p-4">
      <h3 className="mb-4 flex items-center gap-1.5 text-base font-semibold">
        {title}
        {hint ? <TermHint label={t("giai_thich")}>{hint}</TermHint> : null}
      </h3>
      {children}
    </section>
  );
}

function ladderLevels(deep: DeepReport, t: Translate): { levels: LadderLevel[]; reference: number } | null {
  const plan = deep.trade_plan;
  const sr = deep.modules?.sr;
  const reference = num(plan?.entry);
  if (reference == null) return null;
  const levels: LadderLevel[] = [{ key: "current", label: t("gia_hien_tai"), price: reference, tone: "accent" }];
  const support = num(sr?.support);
  const resistance = num(sr?.resistance);
  if (support != null) levels.push({ key: "support", label: t("lbl_ho_tro"), price: support, tone: "muted" });
  if (resistance != null) levels.push({ key: "resistance", label: t("lbl_khang_cu"), price: resistance, tone: "muted" });
  if (plan?.valid) {
    const stop = num(plan.stop_loss);
    const target = num(plan.take_profit);
    if (stop != null) levels.push({ key: "stop", label: t("dung_lo"), price: stop, tone: "negative" });
    if (target != null) levels.push({ key: "target", label: t("chot_loi"), price: target, tone: "positive" });
  }
  return { levels, reference };
}

export function QuantReport({ report }: { report: AnalysisReport }) {
  const t = useT();
  const deep = report.deep;
  if (!deep) {
    return <p className="notice">{t("bao_cao_dinh_dang_cu")}</p>;
  }

  const actionCode = deep.action?.action ?? report.action ?? "WATCH";
  const verdict = VERDICTS[actionCode] ?? VERDICTS.WATCH;
  const score = num(deep.final_score?.score) ?? num(report.final_score);
  const rank = RANKS[deep.final_score?.rank ?? report.rank ?? ""];
  const reasons = (deep.action?.reason_codes ?? []).map((code) => REASONS[code]).filter(Boolean);
  const plan = deep.trade_plan;
  const sim = deep.simulation_risk;
  const horizon = num(sim?.horizon_sessions) ?? 10;
  const netForecast = num(deep.agreement?.net_forecast_ret) ?? num(report.net_forecast_ret);
  const lossRisk = num(sim?.lock_risk_prob_loss_gt_3pct);
  const regime = deep.index_regime?.regime;
  const issues = (deep.data_quality?.deductions ?? [])
    .map((item) => (item.code ? DATA_ISSUES[item.code] : undefined))
    .filter((key): key is DictionaryKey => Boolean(key));
  const ladder = ladderLevels(deep, t);
  const radar: RadarAxis[] = RADAR_AXES.flatMap(([key, label, hint]) => {
    const value = num(deep.radar?.[key]);
    return value == null ? [] : [{ key, label: t(label), hint: t(hint), value }];
  });
  const price = num(plan?.entry);
  const drivers = scoreDrivers(deep);

  return (
    <div className="motion-stagger flex flex-col gap-5">
      <section
        className="panel relative p-6 max-[640px]:p-4"
        style={{ borderLeft: `3px solid var(--${verdict.tone})` }}
      >
        <div className="flex flex-wrap items-center gap-6">
          <ScoreRing value={score} label={t("diem_quant")} tone={verdict.tone} />
          <div className="min-w-0 flex-1 basis-[280px]">
            <p className="text-sm text-[var(--muted)]">
              <b className="font-mono font-semibold text-[var(--accent)]">{report.symbol ?? ""}</b> ·{" "}
              {t("phien_du_lieu")} {report.last_session ?? "-"}
              {price != null ? ` · ${t("gia_tham_chieu")} ${formatPrice(price)}` : ""}
            </p>
            <h3 className="mt-1 text-[26px] leading-tight font-semibold" style={{ color: `var(--${verdict.tone})` }}>
              {t(verdict.title)}
            </h3>
            <p className="mt-2 max-w-[640px] leading-[1.7] text-[var(--muted)]">{t(verdict.body)}</p>
            <div className="mt-3 flex flex-wrap gap-2">
              {rank ? (
                <span
                  className="rounded-full border px-3 py-1 text-xs font-medium"
                  style={{ borderColor: `var(--${rank.tone})`, color: `var(--${rank.tone})` }}
                >
                  {t(rank.label)}
                </span>
              ) : null}
            </div>
          </div>
        </div>
        <p className="mt-5 flex items-start gap-2 rounded border border-[var(--border)] bg-[var(--background)] p-3 text-xs leading-[1.6] text-[var(--muted)]">
          <ShieldAlert size={16} className="mt-px shrink-0 text-[var(--neutral)]" aria-hidden="true" />
          {t("canh_bao_rui_ro_bao_cao")}
        </p>
      </section>

      {issues.length > 0 ? (
        <p role="status" className="notice">
          {t("luu_y_du_lieu")}: {[...new Set(issues)].map((key) => t(key)).join(" · ")}
        </p>
      ) : null}

      <Section title={t("vi_sao_mo_hinh_ket_luan")} hint={t("vi_sao_mo_hinh_ket_luan_hint")}>
        <ul className="grid gap-2.5 text-sm leading-[1.6]">
          {[...new Set(reasons)].slice(0, 1).map((key) => (
            <li key={key} className="flex gap-2">
              <span aria-hidden="true" className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full" style={{ background: `var(--${verdict.tone})` }} />
              <span>{t("dieu_kien_quyet_dinh", { reason: t(key) })}</span>
            </li>
          ))}
          {drivers.supports.slice(0, 2).map((d) => (
            <li key={d.key} className="flex gap-2">
              <span aria-hidden="true" className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-[var(--positive)]" />
              <span>
                {t("yeu_to_nang_diem", {
                  factor: t(FACTOR_LABELS[d.key]),
                  value: formatNumber(d.value, 0),
                  weight: formatPct(d.weight, 0),
                  pull: formatNumber(d.pull, 1),
                })}
              </span>
            </li>
          ))}
          {drivers.drags.slice(0, 1).map((d) => (
            <li key={d.key} className="flex gap-2">
              <span aria-hidden="true" className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-[var(--negative)]" />
              <span>
                {t("yeu_to_keo_diem", {
                  factor: t(FACTOR_LABELS[d.key]),
                  value: formatNumber(d.value, 0),
                  weight: formatPct(d.weight, 0),
                  pull: formatNumber(Math.abs(d.pull), 1),
                })}
              </span>
            </li>
          ))}
        </ul>
        <p className="mt-4 rounded bg-[var(--background)] p-3 font-mono text-xs leading-[1.7] text-[var(--muted)]">
          {t("cong_thuc_diem", {
            raw: formatNumber(drivers.raw, 1),
            m: drivers.multiplier == null ? "-" : formatNumber(drivers.multiplier, 2),
            regime: translate(REGIMES, regime, t),
            score: formatNumber(drivers.score, 1),
          })}
          {drivers.missing.length > 0
            ? ` ${t("dau_vao_thieu", { list: drivers.missing.map((d) => t(FACTOR_LABELS[d.key])).join(", ") })}`
            : ""}
        </p>
      </Section>

      <Section title={t("kich_ban_rui_ro")} hint={t("kich_ban_hint")}>
        <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_minmax(0,300px)]">
          {sim?.available !== false && price != null && num(sim?.return_p05) != null ? (
            <ScenarioRange
              price={price}
              low={num(sim?.return_p05) as number}
              mid={num(sim?.return_p50) ?? 0}
              high={num(sim?.return_p95) ?? 0}
              horizon={horizon}
            />
          ) : (
            <p className="notice">{t("chua_co_mo_phong")}</p>
          )}
          <div className="grid content-start gap-3">
            <Metric
              label={t("ky_vong_n_phien", { n: horizon })}
              hint={t("ky_vong_n_phien_hint")}
              value={formatSignedPct(netForecast)}
              tone={netForecast == null ? undefined : netForecast > 0 ? "positive" : "negative"}
            />
            <Metric
              label={t("rui_ro_lo_tren_3")}
              hint={t("rui_ro_lo_tren_3_hint", { n: horizon })}
              value={formatPct(lossRisk)}
              tone={lossRisk == null ? undefined : lossRisk >= 0.35 ? "negative" : lossRisk >= 0.2 ? "neutral" : "positive"}
              note={t("rui_ro_lo_tren_3_note", { n: horizon })}
            />
          </div>
        </div>
      </Section>

      {ladder ? (
        <Section title={t("dieu_can_theo_doi")} hint={t("vung_gia_hint")}>
          <p className="mb-2 text-sm text-[var(--muted)]">
            {t("gia_tham_chieu_phien", { price: formatPrice(ladder.reference), session: report.last_session ?? "-" })}
          </p>
          {!plan?.valid ? (
            <p className="mb-2 text-sm text-[var(--muted)]">
              {t("chua_co_ke_hoach_dat_chuan")}
              {plan?.reason && PLAN_REASONS[plan.reason] ? `: ${t(PLAN_REASONS[plan.reason])}` : "."}
            </p>
          ) : null}
          <PriceLadder levels={ladder.levels} reference={ladder.reference} />
          {plan?.valid ? (
            <dl className="mt-4 grid gap-3 text-sm sm:grid-cols-2 lg:grid-cols-4">
              <div className="rounded bg-[var(--background)] p-3">
                <dt className="text-xs text-[var(--muted)]">{t("ty_le_lai_lo")}</dt>
                <dd className="mt-1 font-mono">1 : {formatNumber(num(plan.reward_risk), 1)}</dd>
              </div>
              <div className="rounded bg-[var(--background)] p-3 sm:col-span-2">
                <dt className="text-xs text-[var(--muted)]">{t("khoi_luong_minh_hoa")}</dt>
                <dd className="mt-1 font-mono">
                  {formatPrice(num(plan.quantity_shares))} {t("co_phieu")}
                </dd>
                <dd className="mt-1 text-xs text-[var(--muted)]">
                  {t("gia_dinh_tai_khoan", {
                    account: formatVnd(num(plan.account_size_vnd)),
                    risk: formatPct(num(plan.max_position_risk_pct), 0),
                  })}
                </dd>
              </div>
              <div className="rounded bg-[var(--background)] p-3">
                <dt className="text-xs text-[var(--muted)]">{t("rui_ro_toi_da")}</dt>
                <dd className="mt-1 font-mono">{formatVnd(num(plan.risk_vnd))}</dd>
              </div>
            </dl>
          ) : null}
        </Section>
      ) : null}

      <h3 className="mt-4 text-sm font-semibold tracking-wide text-[var(--muted)] uppercase">{t("phan_mo_rong")}</h3>

      <div className="grid gap-3 sm:grid-cols-2">
        <Metric
          label={t("thanh_khoan")}
          hint={t("thanh_khoan_hint")}
          value={deep.liquidity?.tier ? t("hang_x", { tier: deep.liquidity.tier }) : "-"}
          note={
            num(deep.liquidity?.adv20_vnd) != null
              ? t("gtgd_tb_20_phien", { value: formatNumber((deep.liquidity!.adv20_vnd as number) / 1e9, 1) })
              : undefined
          }
        />
        <Metric
          label={t("boi_canh_vnindex")}
          hint={t("boi_canh_vnindex_hint")}
          value={translate(REGIMES, regime, t)}
          tone={regime === "BULL" ? "positive" : regime === "BEAR" || regime === "CRISIS" ? "negative" : "neutral"}
        />
      </div>

      {radar.length >= 3 ? (
        <details className="panel group">
          <summary className="flex cursor-pointer list-none items-center justify-between px-5 py-4 text-base font-semibold">
            {t("ho_so_7_yeu_to")}
            <span aria-hidden="true" className="text-[var(--muted)] transition-transform group-open:rotate-90">›</span>
          </summary>
          <div className="border-t border-[var(--border)] p-5">
            <p className="mb-4 text-sm text-[var(--muted)]">{t("ho_so_7_yeu_to_hint")}</p>
            <FactorRadar axes={radar} title={t("ho_so_7_yeu_to")} />
          </div>
        </details>
      ) : null}

      <ModuleReader report={report} deep={deep} />
    </div>
  );
}
