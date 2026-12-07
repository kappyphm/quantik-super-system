import { currentLocale, numberLocale } from "@/lib/i18n";

export function formatVnd(amount: number | null | undefined): string {
  if (amount == null) return "-";
  return `${amount.toLocaleString("vi-VN")} ₫`;
}

export function formatDateTime(value: string | null | undefined): string {
  if (!value) return "-";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString(numberLocale(currentLocale()), { timeZone: "Asia/Ho_Chi_Minh" });
}

export function formatDate(value: string | null | undefined): string {
  if (!value) return "-";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleDateString(numberLocale(currentLocale()), { timeZone: "Asia/Ho_Chi_Minh" });
}

const ORDER_STATUS_LABELS: Record<string, [string, string]> = {
  pending: ["Chờ thanh toán", "Awaiting payment"],
  paid: ["Đã thanh toán", "Paid"],
  cancelled: ["Đã huỷ", "Cancelled"],
};

function pickLabel(labels: Record<string, [string, string]>, status: string): string {
  const pair = labels[status];
  if (!pair) return status;
  return currentLocale() === "en" ? pair[1] : pair[0];
}

export function orderStatusLabel(status: string): string {
  return pickLabel(ORDER_STATUS_LABELS, status);
}

const ANALYSIS_STATUS_LABELS: Record<string, [string, string]> = {
  PENDING: ["Đang chờ", "Queued"],
  RUNNING: ["Đang xử lý", "Processing"],
  SUCCEEDED: ["Hoàn thành", "Completed"],
  FAILED: ["Thất bại", "Failed"],
  pending: ["Đang chờ", "Queued"],
  running: ["Đang xử lý", "Processing"],
  queued: ["Đang chờ", "Queued"],
  accepted: ["Đã tiếp nhận", "Accepted"],
  cached: ["Hoàn thành", "Completed"],
  succeeded: ["Hoàn thành", "Completed"],
  completed: ["Hoàn thành", "Completed"],
  done: ["Hoàn thành", "Completed"],
  failed: ["Thất bại", "Failed"],
  error: ["Thất bại", "Failed"],
};

export function analysisStatusLabel(status: string): string {
  return pickLabel(ANALYSIS_STATUS_LABELS, status);
}

const TERMINAL_ANALYSIS_STATUSES = new Set([
  "succeeded",
  "completed",
  "done",
  "failed",
  "error",
  "cached",
]);

export function isTerminalAnalysisStatus(status: string): boolean {
  return TERMINAL_ANALYSIS_STATUSES.has(status.toLowerCase());
}

export function isFailedAnalysisStatus(status: string): boolean {
  const normalized = status.toLowerCase();
  return normalized === "failed" || normalized === "error";
}

export function summarizeRecord(record: Record<string, unknown> | null | undefined): string {
  if (!record) return "-";
  const parts: string[] = [];
  for (const [key, value] of Object.entries(record)) {
    if (value === null || value === undefined) continue;
    if (typeof value === "string" || typeof value === "number" || typeof value === "boolean") {
      parts.push(`${key}: ${String(value)}`);
    }
  }
  return parts.length > 0 ? parts.join(" · ") : "-";
}

export function joinReasons(reasons: unknown[] | null | undefined): string {
  if (!reasons || reasons.length === 0) return "-";
  return reasons.map((reason) => String(reason)).join(", ");
}
