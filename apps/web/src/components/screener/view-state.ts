import type { SlotFilter } from "@/lib/api/types";

/** Trạng thái xem của màn quét, giữ qua điều hướng trong cùng tab (Back/Forward). */
const KEY = "quantik.screener.view";
const SLOTS: SlotFilter[] = ["ALL", "AM", "PM"];

export type Anchor = { group: string; symbol: string; top: number; scrollLeft: number; scrollTop: number };
type View = { shown: Record<string, number>; anchor?: Anchor };

function read(): View {
  try {
    const raw = sessionStorage.getItem(KEY);
    const v = raw ? JSON.parse(raw) : null;
    return v && typeof v === "object" && v.shown && typeof v.shown === "object" ? v : { shown: {} };
  } catch { return { shown: {} }; }
}
function write(v: View) {
  try { sessionStorage.setItem(KEY, JSON.stringify(v)); } catch { /* bộ nhớ phiên không khả dụng: bỏ qua */ }
}

export function slotFromUrl(): SlotFilter {
  if (typeof window === "undefined") return "ALL";
  const s = new URLSearchParams(window.location.search).get("slot")?.toUpperCase();
  return SLOTS.includes(s as SlotFilter) ? (s as SlotFilter) : "ALL";
}
/** Ghi ca vào URL hiện tại (không tạo mục lịch sử mới, giữ state của router). */
export function slotToUrl(slot: SlotFilter) {
  const url = new URL(window.location.href);
  if (slot === "ALL") url.searchParams.delete("slot"); else url.searchParams.set("slot", slot);
  window.history.replaceState(window.history.state, "", url);
}

const shownKey = (runId: string, group: string) => `${runId}:${group}`;
export function getShown(runId: string, group: string, fallback: number) {
  const n = read().shown[shownKey(runId, group)];
  return typeof n === "number" && n > 0 ? n : fallback;
}
export function setShown(runId: string, group: string, n: number) {
  const v = read(); v.shown[shownKey(runId, group)] = n; write(v);
}
export function saveAnchor(anchor: Anchor) {
  const v = read(); v.anchor = anchor; write(v);
}
/** Lấy và xoá mốc (chỉ khôi phục một lần). */
export function takeAnchor(): Anchor | undefined {
  const v = read(); const a = v.anchor;
  if (a) { delete v.anchor; write(v); }
  return a;
}
