// Trạng thái mô phỏng giữ trong bộ nhớ tiến trình (chế độ sample): tài khoản, quota, job phân tích,
// đơn PayOS. Mất khi khởi động lại server. Chỉ dùng cho chế độ sample.

import type {
  AnalysisJob,
  AnalysisReport,
  Me,
  Order,
  OrderStatus,
  Plan,
  QuotaInfo,
  Usage,
} from "../api/types";
import { ApiHttpError } from "./http";
import { loadAnalysis, loadPlans } from "./sample-data";

const TZ_OFFSET_MS = 7 * 3600_000; // Asia/Ho_Chi_Minh không có giờ mùa hè

/** Khoảng thời gian mô phỏng job (ms). */
export const JOB_QUEUED_MS = 1500;
export const JOB_RUNNING_MS = 4500;

const orderTtlMs = () => Math.max(5, Number(process.env.QUANTIK_SAMPLE_ORDER_TTL_SECONDS) || 15 * 60) * 1000;
const screeningLimit = (): number | null => {
  const n = Number(process.env.QUANTIK_SAMPLE_SCREENING_LIMIT);
  return Number.isFinite(n) && n > 0 ? Math.floor(n) : null;
};

type JobRec = {
  job: Omit<AnalysisJob, "status" | "progress" | "started_at" | "finished_at" | "report_id">;
  createdMs: number;
};

type State = {
  seq: number;
  startedMs: number;
  subscription: { plan_id: string; valid_until_ms: number } | null;
  day: string;
  createdToday: number;
  screeningViewed: Set<string>;
  jobs: Map<string, JobRec>;
  orders: Map<string, Order>;
  orderKeys: Map<string, { orderId: string; planId: string }>;
};

const g = globalThis as unknown as { __quantikSample?: State };

function state(): State {
  g.__quantikSample ??= {
    seq: 0,
    startedMs: Date.now(),
    subscription: null,
    day: ictDay(Date.now()),
    createdToday: 0,
    screeningViewed: new Set(),
    jobs: new Map(),
    orders: new Map(),
    orderKeys: new Map(),
  };
  const s = g.__quantikSample;
  const today = ictDay(Date.now());
  if (s.day !== today) {
    s.day = today;
    s.createdToday = 0;
    s.screeningViewed.clear();
  }
  return s;
}

const ictDay = (ms: number) => new Date(ms + TZ_OFFSET_MS).toISOString().slice(0, 10);
const nextResetIso = (ms: number) => new Date(Math.floor((ms + TZ_OFFSET_MS) / 86_400_000 + 1) * 86_400_000 - TZ_OFFSET_MS).toISOString();
const iso = (ms: number) => new Date(ms).toISOString();
const nextId = (prefix: string) => `${prefix}_${Date.now().toString(36)}${(++state().seq).toString(36).padStart(3, "0")}`;

// ---------------------------------------------------------------- tài khoản
export const SAMPLE_ME: Me = {
  id: "usr_sample_0001",
  role: "user",
  display_name: "Người dùng mẫu",
  email: "nguoidung.mau@example.com",
  profile_required: false,
};

export async function currentPlan(): Promise<{ plan: Plan; validUntilMs: number | null }> {
  const s = state();
  const plans = await loadPlans();
  if (s.subscription && s.subscription.valid_until_ms > Date.now()) {
    const paid = plans.find((p) => p.plan_id === s.subscription!.plan_id);
    if (paid) return { plan: paid, validUntilMs: s.subscription.valid_until_ms };
  }
  const free = plans.find((p) => p.price_vnd === 0)!;
  return { plan: free, validUntilMs: s.startedMs + free.duration_days * 86_400_000 };
}

function activeJobs(): number {
  const now = Date.now();
  let n = 0;
  for (const r of state().jobs.values()) if (now - r.createdMs < JOB_QUEUED_MS + JOB_RUNNING_MS) n++;
  return n;
}

export function screeningQuota(): QuotaInfo {
  const s = state();
  const limit = screeningLimit();
  const used = s.screeningViewed.size;
  return {
    limit,
    used,
    remaining: limit === null ? null : Math.max(0, limit - used),
    reset_at: limit === null ? null : nextResetIso(Date.now()),
  };
}

/** Mỗi run được tính một lượt đọc mỗi ngày; xem lại cùng run không trừ thêm. */
export function consumeScreeningView(runId: string): QuotaInfo {
  const s = state();
  const limit = screeningLimit();
  if (!s.screeningViewed.has(runId)) {
    if (limit !== null && s.screeningViewed.size >= limit) {
      throw new ApiHttpError(429, "SCREENING_QUOTA_EXCEEDED", "Đã hết lượt xem bảng quét lọc.", {
        ...screeningQuota(),
      });
    }
    s.screeningViewed.add(runId);
  }
  return screeningQuota();
}

export async function usage(): Promise<Usage> {
  const s = state();
  const { plan, validUntilMs } = await currentPlan();
  const now = Date.now();
  return {
    active: true,
    plan,
    subscription_valid_until: validUntilMs === null ? null : iso(validUntilMs),
    daily_limit: plan.daily_request_limit,
    created_today: s.createdToday,
    remaining: Math.max(0, plan.daily_request_limit - s.createdToday),
    daily_reset_at: nextResetIso(now),
    active_limit: plan.active_limit,
    active_jobs: activeJobs(),
    screening: screeningQuota(),
  };
}

// ---------------------------------------------------------------- job phân tích
function viewJob(r: JobRec): AnalysisJob {
  const age = Date.now() - r.createdMs;
  const startMs = r.createdMs + JOB_QUEUED_MS;
  const doneMs = startMs + JOB_RUNNING_MS;
  const status = age < JOB_QUEUED_MS ? "QUEUED" : age < JOB_QUEUED_MS + JOB_RUNNING_MS ? "RUNNING" : "DONE";
  return {
    ...r.job,
    status,
    progress: status === "QUEUED" ? 0 : status === "DONE" ? 1 : Math.min(0.95, (age - JOB_QUEUED_MS) / JOB_RUNNING_MS),
    started_at: status === "QUEUED" ? null : iso(startMs),
    finished_at: status === "DONE" ? iso(doneMs) : null,
    report_id: status === "DONE" ? `rpt_${r.job.job_id}` : null,
  };
}

export async function createJob(symbol: string, targetSession: string | null): Promise<AnalysisJob> {
  const s = state();
  const { plan } = await currentPlan();
  const { options } = await loadAnalysis();
  const opt = options.items.find((i) => i.symbol === symbol);
  if (!opt || !opt.eligible) {
    throw new ApiHttpError(422, "SYMBOL_SNAPSHOT_INELIGIBLE", `Mã ${symbol} chưa đủ điều kiện phân tích.`);
  }
  if (s.createdToday >= plan.daily_request_limit) {
    throw new ApiHttpError(429, "ANALYSIS_QUOTA_EXCEEDED", "Đã hết lượt phân tích trong ngày.", {
      daily_limit: plan.daily_request_limit,
      reset_at: nextResetIso(Date.now()),
    });
  }
  if (activeJobs() >= plan.active_limit) {
    throw new ApiHttpError(409, "ACTIVE_LIMIT_REACHED", "Đang có phân tích chạy; chờ hoàn tất rồi thử lại.", {
      active_limit: plan.active_limit,
    });
  }
  s.createdToday++;
  const job_id = nextId("job");
  const rec: JobRec = {
    createdMs: Date.now(),
    job: {
      job_id,
      symbol,
      target_session: targetSession ?? opt.session,
      created_at: iso(Date.now()),
      error: null,
    },
  };
  s.jobs.set(job_id, rec);
  return viewJob(rec);
}

export async function getJob(jobId: string): Promise<AnalysisJob> {
  const rec = state().jobs.get(jobId);
  if (!rec) throw new ApiHttpError(404, "JOB_NOT_FOUND", "Không tìm thấy phân tích.");
  const job = viewJob(rec);
  if (job.status === "DONE") job.report = await reportFor(rec.job.symbol);
  return job;
}

export function listJobs(cursor: string | null, limit = 20): { items: AnalysisJob[]; next_cursor: string | null } {
  const all = [...state().jobs.values()].sort((a, b) => b.createdMs - a.createdMs);
  const start = Math.max(0, Number(cursor) || 0);
  const items = all.slice(start, start + limit).map(viewJob);
  return { items, next_cursor: start + limit < all.length ? String(start + limit) : null };
}

async function reportFor(symbol: string): Promise<AnalysisReport> {
  const { reports } = await loadAnalysis();
  const r = reports[symbol];
  if (!r) throw new ApiHttpError(404, "REPORT_NOT_FOUND", "Không tìm thấy báo cáo.");
  return r;
}

export async function getReport(reportId: string): Promise<AnalysisReport> {
  const jobId = reportId.replace(/^rpt_/, "");
  const rec = state().jobs.get(jobId);
  if (!rec || viewJob(rec).status !== "DONE") throw new ApiHttpError(404, "REPORT_NOT_FOUND", "Không tìm thấy báo cáo.");
  return reportFor(rec.job.symbol);
}

// ---------------------------------------------------------------- đơn PayOS mô phỏng
function tlv(tag: string, value: string): string {
  return tag + String(value.length).padStart(2, "0") + value;
}

function crc16(s: string): string {
  let crc = 0xffff;
  for (let i = 0; i < s.length; i++) {
    crc ^= s.charCodeAt(i) << 8;
    for (let b = 0; b < 8; b++) crc = crc & 0x8000 ? ((crc << 1) ^ 0x1021) & 0xffff : (crc << 1) & 0xffff;
  }
  return crc.toString(16).toUpperCase().padStart(4, "0");
}

/** Chuỗi VietQR (EMVCo) mẫu, tài khoản nhận giả; quét không chuyển tiền đi đâu. */
export function sampleVietQr(amount: number, orderCode: number): string {
  const body =
    tlv("00", "01") +
    tlv("01", "12") +
    tlv("38", tlv("00", "A000000727") + tlv("01", tlv("00", "000000") + tlv("01", "0000000000")) + tlv("02", "QRIBFTTA")) +
    tlv("53", "704") +
    tlv("54", String(amount)) +
    tlv("58", "VN") +
    tlv("62", tlv("08", `QTK${orderCode}`)) +
    "6304";
  return body + crc16(body);
}

/** Đơn quá hạn chuyển EXPIRED khi đọc (PENDING là trạng thái duy nhất có thể hết hạn). */
function refreshOrder(o: Order): Order {
  if (o.status === "PENDING" && Date.now() >= Date.parse(o.expires_at)) o.status = "EXPIRED";
  o.server_now = iso(Date.now());
  return o;
}

export async function createOrder(planId: string, idempotencyKey: string | null): Promise<{ order: Order; replay: boolean }> {
  const s = state();
  if (!idempotencyKey) throw new ApiHttpError(400, "IDEMPOTENCY_KEY_REQUIRED", "Thiếu header Idempotency-Key.");
  const prior = s.orderKeys.get(idempotencyKey);
  if (prior) {
    if (prior.planId !== planId) {
      throw new ApiHttpError(409, "IDEMPOTENCY_KEY_REUSED", "Idempotency-Key đã dùng cho yêu cầu khác.");
    }
    return { order: refreshOrder(s.orders.get(prior.orderId)!), replay: true };
  }
  const plan = (await loadPlans()).find((p) => p.plan_id === planId);
  if (!plan || !plan.available || !plan.purchasable) {
    throw new ApiHttpError(422, "PLAN_UNAVAILABLE", "Gói không mở bán.");
  }
  const now = Date.now();
  const order_id = nextId("ord");
  const order_code = Number(`${Math.floor(now / 1000)}${String(s.seq % 1000).padStart(3, "0")}`);
  const order: Order = {
    order_id,
    plan_id: plan.plan_id,
    status: "PENDING",
    amount: plan.price_vnd,
    currency: "VND",
    order_code,
    checkout_url: `/orders/${order_id}`,
    qr_code: sampleVietQr(plan.price_vnd, order_code),
    created_at: iso(now),
    expires_at: iso(now + orderTtlMs()),
    paid_at: null,
    cancelled_at: null,
    failure_reason: null,
    server_now: iso(now),
  };
  s.orders.set(order_id, order);
  s.orderKeys.set(idempotencyKey, { orderId: order_id, planId });
  return { order: { ...order }, replay: false };
}

export function getOrder(orderId: string): Order {
  const o = state().orders.get(orderId);
  if (!o) throw new ApiHttpError(404, "ORDER_NOT_FOUND", "Không tìm thấy đơn.");
  return { ...refreshOrder(o) };
}

export function listOrders(cursor: string | null, limit = 20): { items: Order[]; next_cursor: string | null } {
  const all = [...state().orders.values()].sort((a, b) => Date.parse(b.created_at) - Date.parse(a.created_at));
  const start = Math.max(0, Number(cursor) || 0);
  const items = all.slice(start, start + limit).map((o) => ({ ...refreshOrder(o) }));
  return { items, next_cursor: start + limit < all.length ? String(start + limit) : null };
}

/** Mô phỏng webhook PayOS: PAID cấp gói và nối tiếp kỳ hiện có nếu cùng gói. */
export async function simulateOrder(orderId: string, to: Exclude<OrderStatus, "PENDING">): Promise<Order> {
  const s = state();
  const o = s.orders.get(orderId);
  if (!o) throw new ApiHttpError(404, "ORDER_NOT_FOUND", "Không tìm thấy đơn.");
  refreshOrder(o);
  if (o.status === to) return { ...o };
  if (o.status !== "PENDING") {
    throw new ApiHttpError(o.status === "EXPIRED" ? 410 : 409, o.status === "EXPIRED" ? "ORDER_EXPIRED" : "ORDER_NOT_PENDING",
      "Đơn không còn ở trạng thái chờ thanh toán.");
  }
  const now = Date.now();
  if (to === "PAID") {
    const plan = (await loadPlans()).find((p) => p.plan_id === o.plan_id)!;
    const base = s.subscription && s.subscription.plan_id === plan.plan_id && s.subscription.valid_until_ms > now ? s.subscription.valid_until_ms : now;
    s.subscription = { plan_id: plan.plan_id, valid_until_ms: base + plan.duration_days * 86_400_000 };
    o.paid_at = iso(now);
  } else if (to === "CANCELLED") {
    o.cancelled_at = iso(now);
  } else if (to === "MISMATCH") {
    o.failure_reason = "AMOUNT_MISMATCH";
  } else if (to === "EXPIRED") {
    o.expires_at = iso(now);
  }
  o.status = to;
  return { ...refreshOrder(o) };
}
