export function formatVnd(amount: number | null | undefined): string {
  if (amount == null) return "-";
  return `${amount.toLocaleString("vi-VN")} ₫`;
}

export function formatDateTime(value: string | null | undefined): string {
  if (!value) return "-";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString("vi-VN", { timeZone: "Asia/Ho_Chi_Minh" });
}

export function formatDate(value: string | null | undefined): string {
  if (!value) return "-";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleDateString("vi-VN", { timeZone: "Asia/Ho_Chi_Minh" });
}

const ORDER_STATUS_LABELS: Record<string, string> = {
  pending: "Chờ thanh toán",
  paid: "Đã thanh toán",
  cancelled: "Đã huỷ",
};

export function orderStatusLabel(status: string): string {
  return ORDER_STATUS_LABELS[status] ?? status;
}

const ANALYSIS_STATUS_LABELS: Record<string, string> = {
  PENDING: "Đang chờ",
  RUNNING: "Đang xử lý",
  SUCCEEDED: "Hoàn thành",
  FAILED: "Thất bại",
  pending: "Đang chờ",
  running: "Đang xử lý",
  queued: "Đang chờ",
  accepted: "Đã tiếp nhận",
  cached: "Hoàn thành",
  succeeded: "Hoàn thành",
  completed: "Hoàn thành",
  done: "Hoàn thành",
  failed: "Thất bại",
  error: "Thất bại",
};

export function analysisStatusLabel(status: string): string {
  return ANALYSIS_STATUS_LABELS[status] ?? status;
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
