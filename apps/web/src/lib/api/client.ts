// Client fetch có kiểu tới /api/v1/*. Dùng được ở trình duyệt (đường dẫn tương đối, cookie cùng
// origin) và ở server (truyền baseUrl tuyệt đối qua createApiClient).

import type {
  AnalysisJob,
  AnalysisOptions,
  AnalysisReport,
  AnalysisRequest,
  ApiErrorBody,
  CreateOrderRequest,
  CwScreen,
  FuturesBoard,
  Me,
  Order,
  OrderStatus,
  Page,
  Plan,
  ScreeningBoard,
  ScreeningDetail,
  ScreeningGroup,
  ScreeningPage,
  ScreeningRunHeader,
  SlotFilter,
  Usage,
  VolSmile,
} from "./types";
import { TERMINAL_ORDER_STATUSES } from "./types";

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details?: Record<string, unknown>;

  constructor(status: number, code: string, message: string, details?: Record<string, unknown>) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details;
  }

  is(...codes: string[]): boolean {
    return codes.includes(this.code);
  }
}

/** Mã lỗi hay gặp; FE dẫn tới /plans khi hết quota. */
export const ErrorCodes = {
  ScreeningQuotaExceeded: "SCREENING_QUOTA_EXCEEDED",
  AnalysisQuotaExceeded: "ANALYSIS_QUOTA_EXCEEDED",
  ActiveLimitReached: "ACTIVE_LIMIT_REACHED",
  SymbolIneligible: "SYMBOL_SNAPSHOT_INELIGIBLE",
  OrderNotFound: "ORDER_NOT_FOUND",
  OrderExpired: "ORDER_EXPIRED",
  PlanUnavailable: "PLAN_UNAVAILABLE",
  PaymentProviderUnavailable: "PAYMENT_PROVIDER_UNAVAILABLE",
  GatewayNotConfigured: "GATEWAY_NOT_CONFIGURED",
  Unauthenticated: "UNAUTHENTICATED",
} as const;

export const isQuotaError = (e: unknown): e is ApiError =>
  e instanceof ApiError && e.is(ErrorCodes.ScreeningQuotaExceeded, ErrorCodes.AnalysisQuotaExceeded);

export type ApiClientOptions = {
  baseUrl?: string;
  fetch?: typeof fetch;
  headers?: HeadersInit;
};

type RequestOptions = {
  method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  query?: Record<string, string | number | undefined | null>;
  body?: unknown;
  headers?: Record<string, string>;
  signal?: AbortSignal;
};

function newKey(): string {
  return globalThis.crypto?.randomUUID?.() ?? `${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

export function createApiClient(options: ApiClientOptions = {}) {
  const base = (options.baseUrl ?? "").replace(/\/$/, "") + "/api/v1";
  const doFetch = options.fetch ?? ((...a: Parameters<typeof fetch>) => fetch(...a));

  async function request<T>(path: string, opts: RequestOptions = {}): Promise<T> {
    const url = new URL(base + path, "http://relative.invalid");
    for (const [k, v] of Object.entries(opts.query ?? {})) {
      if (v !== undefined && v !== null) url.searchParams.set(k, String(v));
    }
    const target = (options.baseUrl ? url.toString() : url.pathname + url.search);
    const headers = new Headers(options.headers);
    headers.set("accept", "application/json");
    for (const [k, v] of Object.entries(opts.headers ?? {})) headers.set(k, v);
    if (opts.body !== undefined) headers.set("content-type", "application/json");

    let res: Response;
    try {
      res = await doFetch(target, {
        method: opts.method ?? "GET",
        headers,
        body: opts.body === undefined ? undefined : JSON.stringify(opts.body),
        signal: opts.signal,
        cache: "no-store",
      });
    } catch (e) {
      if (e instanceof DOMException && e.name === "AbortError") throw e;
      throw new ApiError(0, "NETWORK_ERROR", "Không kết nối được tới máy chủ.");
    }

    const text = await res.text();
    let data: unknown = undefined;
    if (text) {
      try {
        data = JSON.parse(text);
      } catch {
        if (res.ok) throw new ApiError(res.status, "INVALID_RESPONSE", "Phản hồi không hợp lệ.");
      }
    }
    if (!res.ok) {
      const err = (data as Partial<ApiErrorBody> | undefined)?.error;
      throw new ApiError(
        res.status,
        err?.code ?? `HTTP_${res.status}`,
        err?.message ?? (res.status >= 500 ? "Máy chủ gặp lỗi." : "Yêu cầu không hợp lệ."),
        err?.details,
      );
    }
    return data as T;
  }

  return {
    request,

    // screening
    screeningLatest: (slot: SlotFilter = "ALL", signal?: AbortSignal) =>
      request<ScreeningRunHeader>("/screenings/latest", { query: { slot }, signal }),
    screeningBoard: (runId: string, slot?: SlotFilter, signal?: AbortSignal) =>
      request<ScreeningBoard>(`/screenings/${encodeURIComponent(runId)}/board`, { query: { slot }, signal }),
    screeningResults: (runId: string, group: ScreeningGroup = "OVERALL", cursor?: string, signal?: AbortSignal) =>
      request<ScreeningPage>(`/screenings/${encodeURIComponent(runId)}/results`, { query: { group, cursor }, signal }),
    screeningSymbol: (runId: string, symbol: string, signal?: AbortSignal) =>
      request<ScreeningDetail>(`/screenings/${encodeURIComponent(runId)}/symbols/${encodeURIComponent(symbol)}`, { signal }),

    // analysis
    analysisOptions: (targetSession?: string, signal?: AbortSignal) =>
      request<AnalysisOptions>("/analyses/options", { query: { target_session: targetSession }, signal }),
    createAnalysis: (body: AnalysisRequest, signal?: AbortSignal) =>
      request<AnalysisJob>("/analyses", { method: "POST", body, signal }),
    analysisJob: (jobId: string, signal?: AbortSignal) =>
      request<AnalysisJob>(`/analyses/${encodeURIComponent(jobId)}`, { signal }),
    listAnalyses: (cursor?: string, signal?: AbortSignal) =>
      request<Page<AnalysisJob>>("/analyses", { query: { cursor }, signal }),
    report: (reportId: string, signal?: AbortSignal) =>
      request<AnalysisReport>(`/reports/${encodeURIComponent(reportId)}`, { signal }),

    // gói và đơn
    plans: (signal?: AbortSignal) => request<Page<Plan>>("/plans", { signal }),
    createOrder: (body: CreateOrderRequest, idempotencyKey: string = newKey(), signal?: AbortSignal) =>
      request<Order>("/orders", { method: "POST", body, headers: { "idempotency-key": idempotencyKey }, signal }),
    order: (orderId: string, signal?: AbortSignal) =>
      request<Order>(`/orders/${encodeURIComponent(orderId)}`, { signal }),
    listOrders: (cursor?: string, signal?: AbortSignal) =>
      request<Page<Order>>("/orders", { query: { cursor }, signal }),
    /** Chỉ có ở chế độ sample. */
    simulatePaid: (orderId: string, signal?: AbortSignal) =>
      request<Order>(`/orders/${encodeURIComponent(orderId)}/simulate-paid`, { method: "POST", signal }),
    simulateStatus: (orderId: string, status: Exclude<OrderStatus, "PENDING">, signal?: AbortSignal) =>
      request<Order>(`/orders/${encodeURIComponent(orderId)}/simulate-status`, { method: "POST", body: { status }, signal }),

    // tài khoản
    me: (signal?: AbortSignal) => request<Me>("/me", { signal }),
    usage: (signal?: AbortSignal) => request<Usage>("/me/usage", { signal }),

    // phái sinh
    futures: (signal?: AbortSignal) => request<FuturesBoard>("/derivatives/futures", { signal }),
    cwScreen: (signal?: AbortSignal) => request<CwScreen>("/derivatives/cw", { signal }),
    smile: (underlying = "FPT", signal?: AbortSignal) =>
      request<VolSmile>("/derivatives/smile", { query: { underlying }, signal }),
  };
}

export type ApiClient = ReturnType<typeof createApiClient>;

/** Client mặc định cho trình duyệt. */
export const api: ApiClient = createApiClient();

// ---------------------------------------------------------------- polling
export type PollOptions<T> = {
  /** Dừng khi trả true. */
  until: (value: T) => boolean;
  /** Khoảng chờ đầu (ms). Mặc định 1000. */
  intervalMs?: number;
  /** Trần của khoảng chờ khi backoff (ms). Mặc định 8000. */
  maxIntervalMs?: number;
  /** Hệ số nhân sau mỗi lần chưa xong. Mặc định 1,5. */
  backoff?: number;
  /** Tổng thời gian tối đa (ms). Mặc định 5 phút. */
  timeoutMs?: number;
  /** Số lần lỗi mạng/5xx liên tiếp tối đa trước khi bỏ cuộc. Mặc định 3. */
  maxConsecutiveErrors?: number;
  signal?: AbortSignal;
  onUpdate?: (value: T) => void;
};

export class PollTimeoutError extends Error {
  constructor() {
    super("Hết thời gian chờ kết quả.");
    this.name = "PollTimeoutError";
  }
}

function sleep(ms: number, signal?: AbortSignal): Promise<void> {
  return new Promise((resolve, reject) => {
    if (signal?.aborted) return reject(new DOMException("Aborted", "AbortError"));
    const t = setTimeout(() => {
      signal?.removeEventListener("abort", onAbort);
      resolve();
    }, ms);
    const onAbort = () => {
      clearTimeout(t);
      reject(new DOMException("Aborted", "AbortError"));
    };
    signal?.addEventListener("abort", onAbort, { once: true });
  });
}

/** Helper polling chung: backoff, dừng ở trạng thái cuối, chịu lỗi tạm thời, huỷ được bằng AbortSignal. */
export async function poll<T>(fn: (signal?: AbortSignal) => Promise<T>, opts: PollOptions<T>): Promise<T> {
  const { until, signal, onUpdate } = opts;
  const maxInterval = opts.maxIntervalMs ?? 8000;
  const factor = opts.backoff ?? 1.5;
  const deadline = Date.now() + (opts.timeoutMs ?? 5 * 60_000);
  const maxErrors = opts.maxConsecutiveErrors ?? 3;
  let interval = opts.intervalMs ?? 1000;
  let errors = 0;
  for (;;) {
    try {
      const value = await fn(signal);
      errors = 0;
      onUpdate?.(value);
      if (until(value)) return value;
    } catch (e) {
      const transient = e instanceof ApiError && (e.status === 0 || e.status >= 500);
      if (!transient || ++errors >= maxErrors) throw e;
    }
    if (Date.now() + interval > deadline) throw new PollTimeoutError();
    await sleep(interval, signal);
    interval = Math.min(maxInterval, Math.round(interval * factor));
  }
}

export const pollJob = (client: ApiClient, jobId: string, o: Partial<PollOptions<AnalysisJob>> = {}) =>
  poll((s) => client.analysisJob(jobId, s), { until: (j) => j.status === "DONE" || j.status === "FAILED", ...o });

export const isTerminalOrder = (o: Pick<Order, "status">) => TERMINAL_ORDER_STATUSES.includes(o.status);

export const pollOrder = (client: ApiClient, orderId: string, o: Partial<PollOptions<Order>> = {}) =>
  poll((s) => client.order(orderId, s), { until: isTerminalOrder, intervalMs: 2000, maxIntervalMs: 10_000, ...o });
