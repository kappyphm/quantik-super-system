"use client";

import { useState } from "react";
import { Search } from "lucide-react";
import { EmptyState } from "@/components/dashboard/empty-state";
import { Panel } from "@/components/app-shell";
import { StockTable } from "@/components/dashboard/stock-table";
import { format, signed, tone } from "@/lib/board-format";
import { tw } from "@/lib/design/tailwind";
import { useT } from "@/lib/i18n";
import { useAgrPriceboard } from "@/lib/use-agr-priceboard";
import { useWatchlist } from "@/lib/watchlist";

export function Dashboard() {
  const t = useT();
  const { items: stocks, status, indices, indexStatus } = useAgrPriceboard();
  const { watchlist } = useWatchlist();
  const [tab, setTab] = useState("all");
  const [query, setQuery] = useState("");
  const [exchange, setExchange] = useState("all");
  const [depth, setDepth] = useState(true);
  const [statistics, setStatistics] = useState(false);
  const [foreign, setForeign] = useState(false);
  const items = stocks.filter(
    (stock) =>
      (tab !== "watch" || watchlist.includes(stock.symbol)) &&
      (exchange === "all" || stock.exchange === exchange) &&
      `${stock.symbol} ${stock.name}`.toUpperCase().includes(query.toUpperCase()),
  );
  return (
    <>
      <p aria-live="polite" className="mb-3 text-sm text-[var(--muted)]">{t(indexStatus)}</p>
      <div className="index-grid grid [grid-template-columns:repeat(4,_minmax(0,_1fr))] [gap:16px] [margin-bottom:26px] max-[900px]:[grid-template-columns:repeat(2,_minmax(0,_1fr))] max-[700px]:[gap:12px] max-[700px]:[margin-bottom:20px]">
        {indices.map((index) => (
          <article className="index-card [padding:20px_22px_13px] [border-width:1px] [border-style:solid] [border-color:var(--border)] [background:var(--surface)] [border-radius:4px] [&_>_div:first-child]:flex [&_>_div:first-child]:items-center [&_>_div:first-child]:justify-between [&_>_div:first-child]:[gap:8px] [&_>_div:first-child]:[font-size:14px] [&_>_div:first-child]:[font-weight:500] [&_strong]:block [&_strong]:[font-size:29px] [&_strong]:[font-weight:500] [&_strong]:[margin-top:11px] [&_strong]:[line-height:1.3] max-[1250px]:[padding:17px_16px_10px] max-[1250px]:[&_strong]:[font-size:25px] max-[900px]:[&_strong]:[font-size:29px] max-[700px]:[padding:16px_14px_10px] max-[700px]:[&_strong]:[font-size:26px] max-[700px]:[&_>_div:first-child]:flex-wrap max-[700px]:[&_>_div:first-child]:[gap:4px]" key={index.name}>
            <div><span>{index.name}</span><span className={tw(`number ${tone(index.change)}`)}>{signed(index.change)}</span></div>
            <strong className="number [font-family:var(--font-mono),_ui-monospace,_monospace] [font-variant-numeric:tabular-nums] [letter-spacing:-0.025em]">{format(index.value)}</strong>
          </article>
        ))}
      </div>
      <div className="dashboard-stack grid [gap:24px] min-w-0">
        <Panel title={t("bang_dien")} action={<span role="status" className="count-label [font-size:14px] [color:var(--muted)] text-right">{t("bd_trang_thai_so_ma", { status: t(status), n: items.length })}</span>}>
          <div className="table-toolbar flex justify-between items-center [gap:14px] [padding:16px_20px] flex-wrap max-[1250px]:[flex-wrap:nowrap] max-[900px]:flex-wrap max-[700px]:[padding:14px]">
            <div className="segmented inline-flex items-center [gap:4px] [flex-shrink:0] [&_button]:inline-flex [&_button]:items-center [&_button]:justify-center [&_button]:[gap:8px] [&_button]:[border-width:0] [&_button]:[border-radius:4px] [&_button]:[padding:8px_12px] [&_button]:[background:none] [&_button]:[color:var(--muted)] [&_button]:[font-size:14px] [&_button]:[font-weight:500] [&_button]:[min-height:38px] [&_button]:whitespace-nowrap [&_button:hover]:[background:var(--raised)] [&_span]:[font-size:13px] [&_span]:[opacity:0.9]" role="group" aria-label={t("danh_sach_co_phieu")}>
              <button className={tw(tab === "all" ? "active" : "")} aria-pressed={tab === "all"} onClick={() => setTab("all")}>{t("tat_ca")}</button>
              <button className={tw(tab === "watch" ? "active" : "")} aria-pressed={tab === "watch"} onClick={() => setTab("watch")}>{t("theo_doi")} <span>{watchlist.length}</span></button>
            </div>
            <div className="table-controls max-[900px]:flex-wrap min-w-0 flex [gap:10px] items-center max-[1250px]:[flex:1] max-[1250px]:justify-end max-[900px]:[flex-basis:100%] max-[900px]:justify-between max-[700px]:[gap:8px] max-[700px]:[&_select]:[max-width:155px] max-[700px]:[&_select]:[padding-left:8px]">
              <label className="inline-search max-[900px]:[.table-controls_&]:[flex-basis:100%] min-w-0 flex items-center [gap:8px] [border-width:1px] [border-style:solid] [border-color:var(--border)] [border-radius:4px] [background:var(--background)] [padding:8px_10px] [color:var(--muted)] [&_input]:[border-width:0] [&_input]:[outline:none] [&_input]:[background:none] [&_input]:[color:var(--text)] [&_input]:[width:135px] [&_input]:min-w-0 [&_input]:[font-size:14px] [&:focus-within]:[outline:2px_solid_var(--accent)] [&:focus-within]:[outline-offset:2px] max-[900px]:[flex:1] max-[900px]:[&_input]:w-full max-[700px]:[padding:9px_8px] max-[700px]:[&_input]:[font-size:14px]">
                <Search size={16} aria-hidden="true" />
                <span className="sr-only">{t("tim_trong_danh_sach_co_phieu")}</span>
                <input value={query} onChange={(event) => setQuery(event.target.value)} placeholder={t("tim_ma_hoac_ten")} />
              </label>
              <label>
                <span className="sr-only">{t("loc_san")}</span>
                <select value={exchange} onChange={(event) => setExchange(event.target.value)}>
                  <option value="all">{t("tat_ca_san")}</option>
                  {[...new Set(stocks.map((stock) => stock.exchange))].map((name) => <option key={name}>{name}</option>)}
                </select>
              </label>
            </div>
          </div>
          <div className="board-options flex flex-wrap [gap:20px] [padding:0_20px_16px] [color:var(--muted)] [font-size:14px] [&_label]:inline-flex [&_label]:items-center [&_label]:[gap:8px] [&_label]:cursor-pointer [&_input]:[accent-color:var(--accent)] [&_input]:[width:16px] [&_input]:[height:16px]" role="group" aria-label={t("cot_bang_dien")}>
            <label><input type="checkbox" checked={depth} onChange={(event) => setDepth(event.target.checked)} />{t("ba_muc_gia")}</label>
            <label><input type="checkbox" checked={statistics} onChange={(event) => setStatistics(event.target.checked)} />{t("bd_thong_ke")}</label>
            <label><input type="checkbox" checked={foreign} onChange={(event) => setForeign(event.target.checked)} />{t("bd_nuoc_ngoai")}</label>
          </div>
          <p className="px-5 pb-3 text-sm text-[var(--muted)]">
            {t("nguon")} <a href="https://trading.agr.vn/priceboard" target="_blank" rel="noreferrer" className="underline">AGR</a> · {t("bd_don_vi")}
          </p>
          {items.length ? (
            <StockTable items={items} depth={depth} statistics={statistics} foreign={foreign} />
          ) : (
            <EmptyState title={t(stocks.length ? "bd_chua_co_ma_phu_hop" : "dang_cho_du_lieu_bang_dien")} />
          )}
        </Panel>
      </div>
    </>
  );
}
