import { currentLocale } from "@/lib/i18n";

export const TOKEN_KEY = "quantik_access_token";
export const REFRESH_KEY = "quantik_refresh_token";
export const ACCOUNT_ID_KEY = "quantik_account_id";
export const AUTH_CHANGED_EVENT = "quantik-auth-changed";

const IDENTITY_BASE = "/api/identity/api/v1";
const SCREENING_BASE = "/api/screening/api/v1";
const ANALYSIS_BASE = "/api/analysis/api/v1";

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly body: unknown;

  constructor(status: number, code: string, body: unknown) {
    super(code);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.body = body;
  }
}

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(TOKEN_KEY);
}

export function getAccountId(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(ACCOUNT_ID_KEY);
}

export function getRefreshToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(REFRESH_KEY);
}

export function setSession(
  token: string,
  accountId: string | null,
  refreshToken?: string | null,
): void {
  window.localStorage.setItem(TOKEN_KEY, token);
  if (accountId) {
    window.localStorage.setItem(ACCOUNT_ID_KEY, accountId);
  } else {
    window.localStorage.removeItem(ACCOUNT_ID_KEY);
  }
  if (refreshToken) {
    window.localStorage.setItem(REFRESH_KEY, refreshToken);
  }
  window.dispatchEvent(new Event(AUTH_CHANGED_EVENT));
}

export function clearSession(): void {
  window.localStorage.removeItem(TOKEN_KEY);
  window.localStorage.removeItem(ACCOUNT_ID_KEY);
  window.localStorage.removeItem(REFRESH_KEY);
  window.dispatchEvent(new Event(AUTH_CHANGED_EVENT));
}

function extractCode(body: unknown, status: number): string {
  if (body && typeof body === "object") {
    const record = body as Record<string, unknown>;
    if (typeof record.code === "string" && record.code) return record.code;
    const detail = record.detail;
    if (typeof detail === "string" && detail) return detail;
    if (detail && typeof detail === "object") {
      const detailCode = (detail as Record<string, unknown>).code;
      if (typeof detailCode === "string" && detailCode) return detailCode;
    }
  }
  return `HTTP_${status}`;
}

async function request<T>(
  base: string,
  path: string,
  init?: RequestInit,
  retried = false,
): Promise<T> {
  const headers = new Headers(init?.headers);
  if (init?.body != null && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  const token = getToken();
  if (token && !headers.has("Authorization")) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  const accountId = getAccountId();
  if (accountId && !headers.has("X-Account-Id")) {
    headers.set("X-Account-Id", accountId);
  }

  let response: Response;
  try {
    response = await fetch(`${base}${path}`, { ...init, headers });
  } catch {
    throw new ApiError(0, "NETWORK_ERROR", null);
  }

  const text = await response.text();
  let body: unknown = null;
  if (text) {
    try {
      body = JSON.parse(text);
    } catch {
      body = text;
    }
  }
  if (!response.ok) {
    const code = extractCode(body, response.status);
    if (
      !retried &&
      response.status === 401 &&
      (code === "TOKEN_INVALID" || code === "AUTH_REQUIRED") &&
      getRefreshToken()
    ) {
      const refreshed = await refreshSession();
      if (refreshed) return request<T>(base, path, init, true);
    }
    throw new ApiError(response.status, code, body);
  }
  return body as T;
}

export async function refreshSession(): Promise<boolean> {
  const refreshToken = getRefreshToken();
  if (!refreshToken) return false;
  try {
    const response = await fetch(`${IDENTITY_BASE}/auth/refresh`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh_token: refreshToken }),
    });
    if (!response.ok) {
      clearSession();
      return false;
    }
    const body = (await response.json()) as DemoExchangeResponse;
    setSession(body.access_token, body.account?.id ?? getAccountId(), body.refresh_token);
    return true;
  } catch {
    return false;
  }
}

export async function logoutSession(): Promise<void> {
  const refreshToken = getRefreshToken();
  try {
    if (refreshToken) {
      await fetch(`${IDENTITY_BASE}/auth/logout`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refresh_token: refreshToken }),
      });
    }
  } catch {
    // Phiên phía máy chủ sẽ tự hết hạn; vẫn xoá phiên trên thiết bị.
  } finally {
    clearSession();
  }
}

const ERROR_MESSAGES_VI: Record<string, string> = {
  NETWORK_ERROR: "Không kết nối được tới máy chủ. Vui lòng thử lại.",
  AUTH_REQUIRED: "Bạn cần đăng nhập để tiếp tục.",
  TOKEN_INVALID: "Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.",
  ACCOUNT_NOT_FOUND: "Không tìm thấy tài khoản.",
  DEMO_CODE_INVALID: "Mã demo không đúng.",
  GOOGLE_NOT_CONFIGURED: "Đăng nhập Google chưa được cấu hình.",
  GOOGLE_CODE_MISSING: "Đăng nhập Google chưa hoàn tất. Vui lòng thử lại.",
  GOOGLE_EXCHANGE_FAILED: "Đăng nhập Google chưa hoàn tất hoặc đã hết hạn. Vui lòng thử lại.",
  GOOGLE_PROFILE_INVALID: "Không lấy được thông tin tài khoản Google. Vui lòng thử lại.",
  GOOGLE_EMAIL_UNVERIFIED: "Email Google chưa được xác minh.",
  GOOGLE_CALLBACK_INVALID: "Đăng nhập Google chưa hoàn tất. Vui lòng thử lại.",
  REFRESH_TOKEN_INVALID: "Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.",
  REFRESH_TOKEN_EXPIRED: "Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.",
  REFRESH_TOKEN_REUSED: "Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.",
  GOOGLE_EXCHANGE_NOT_IMPLEMENTED: "Đăng nhập Google chưa sẵn sàng.",
  PLAN_NOT_FOUND: "Không tìm thấy gói sử dụng.",
  ORDER_NOT_FOUND: "Không tìm thấy đơn hàng.",
  ORDER_NOT_PENDING: "Đơn hàng không còn ở trạng thái chờ thanh toán.",
  PAYOS_UNAVAILABLE: "Không kết nối được tới PayOS. Vui lòng thử lại sau.",
  PAYOS_LINK_FAILED: "Không tạo được liên kết thanh toán PayOS.",
  SCREENING_QUOTA_EXCEEDED: "Bạn đã dùng hết lượt quét lọc hôm nay.",
  IDENTITY_UNAVAILABLE: "Hệ thống tài khoản đang tạm gián đoạn, chưa kiểm tra được lượt của bạn. Vui lòng thử lại sau ít phút.",
  QUOTA_EXCEEDED: "Bạn đã dùng hết hạn mức hôm nay.",
  FEATURE_NOT_INCLUDED: "Gói hiện tại không bao gồm tính năng này.",
  JOB_STALE: "Yêu cầu không hoàn tất trong thời gian cho phép. Lượt đã được hoàn lại, bạn có thể gửi lại.",
  CONCURRENT_LIMIT_EXCEEDED:
    "Bạn đang có quá nhiều phân tích chạy cùng lúc. Hãy đợi một phân tích hoàn tất rồi thử lại.",
  RUN_NOT_FOUND: "Không tìm thấy phiên quét.",
  FREE_PLAN_MISSING: "Hệ thống chưa cấu hình gói miễn phí.",
  KIND_INVALID: "Loại hạn mức không hợp lệ.",
  VNSTOCK_AUTH_FAILED: "Nguồn dữ liệu thị trường từ chối xác thực. Vui lòng thử lại sau.",
  VNSTOCK_NOT_INSTALLED: "Nguồn dữ liệu thị trường chưa sẵn sàng trên hệ thống.",
  PROVIDER_ERROR: "Nguồn dữ liệu thị trường đang gặp lỗi. Vui lòng thử lại sau.",
  PROVIDER_COOLDOWN: "Nguồn dữ liệu thị trường đang tạm nghỉ. Vui lòng thử lại sau ít phút.",
  NO_DATA: "Nguồn dữ liệu không có giá của mã này. Kiểm tra lại mã chứng khoán.",
  RATE_LIMITED: "Bạn thao tác quá nhanh. Vui lòng đợi một phút rồi thử lại.",
  HTTP_429: "Bạn thao tác quá nhanh. Vui lòng đợi một phút rồi thử lại.",
};

const ERROR_MESSAGES_EN: Record<string, string> = {
  NETWORK_ERROR: "Could not reach the server. Please try again.",
  AUTH_REQUIRED: "Please sign in to continue.",
  TOKEN_INVALID: "Your session has expired. Please sign in again.",
  ACCOUNT_NOT_FOUND: "Account not found.",
  DEMO_CODE_INVALID: "Invalid demo code.",
  GOOGLE_NOT_CONFIGURED: "Google sign-in is not configured.",
  GOOGLE_CODE_MISSING: "Google sign-in was not completed. Please try again.",
  GOOGLE_EXCHANGE_FAILED: "Google sign-in was not completed or has expired. Please try again.",
  GOOGLE_PROFILE_INVALID: "Could not read your Google account details. Please try again.",
  GOOGLE_EMAIL_UNVERIFIED: "Your Google email is not verified.",
  GOOGLE_CALLBACK_INVALID: "Google sign-in was not completed. Please try again.",
  REFRESH_TOKEN_INVALID: "Your session has expired. Please sign in again.",
  REFRESH_TOKEN_EXPIRED: "Your session has expired. Please sign in again.",
  REFRESH_TOKEN_REUSED: "Your session has expired. Please sign in again.",
  GOOGLE_EXCHANGE_NOT_IMPLEMENTED: "Google sign-in is not available yet.",
  PLAN_NOT_FOUND: "Plan not found.",
  ORDER_NOT_FOUND: "Order not found.",
  ORDER_NOT_PENDING: "This order is no longer awaiting payment.",
  PAYOS_UNAVAILABLE: "Could not reach PayOS. Please try again later.",
  PAYOS_LINK_FAILED: "Could not create a PayOS payment link.",
  SCREENING_QUOTA_EXCEEDED: "You have used all of today's screener views.",
  IDENTITY_UNAVAILABLE: "The account service is briefly unavailable, so your credits could not be checked. Please try again in a few minutes.",
  QUOTA_EXCEEDED: "You have reached today's limit.",
  FEATURE_NOT_INCLUDED: "Your current plan does not include this feature.",
  JOB_STALE: "This request did not finish in time. Its credit has been returned; please try again.",
  CONCURRENT_LIMIT_EXCEEDED: "You have too many analyses running at once. Wait for one to finish, then try again.",
  RUN_NOT_FOUND: "Screening run not found.",
  FREE_PLAN_MISSING: "The free plan has not been configured.",
  KIND_INVALID: "Invalid quota type.",
  VNSTOCK_AUTH_FAILED: "The market data provider rejected authentication. Please try again later.",
  VNSTOCK_NOT_INSTALLED: "The market data provider is not available on the system.",
  PROVIDER_ERROR: "The market data provider is having problems. Please try again later.",
  PROVIDER_COOLDOWN: "The market data provider is paused. Please try again in a few minutes.",
  NO_DATA: "The data source has no prices for this symbol. Please check the ticker.",
  RATE_LIMITED: "Too many requests. Please wait a minute and try again.",
  HTTP_429: "Too many requests. Please wait a minute and try again.",
};

function errorMessages(): Record<string, string> {
  return currentLocale() === "en" ? ERROR_MESSAGES_EN : ERROR_MESSAGES_VI;
}

export function analysisJobErrorMessage(
  errorCode: string | null | undefined,
  errorDetail: string | null | undefined,
): string {
  const messages = errorMessages();
  if (errorCode && messages[errorCode]) return messages[errorCode];
  // Codes help support, not the reader: they go to the console only.
  if (errorCode || errorDetail) console.error("analysis failed", errorCode, errorDetail);
  return currentLocale() === "en" ? "The analysis did not finish. Please try again." : "Phân tích không hoàn tất. Vui lòng thử lại.";
}

export function errorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    const known = errorMessages()[error.code];
    if (known) return known;
    console.error("api error", error.status, error.code);
    return currentLocale() === "en"
      ? "Could not load the data. Please try again in a few minutes."
      : "Chưa tải được dữ liệu. Vui lòng thử lại sau ít phút.";
  }
  return currentLocale() === "en" ? "An unknown error occurred." : "Đã xảy ra lỗi không xác định.";
}

export function isAuthError(error: unknown): boolean {
  return error instanceof ApiError && error.status === 401;
}

// ---- Identity ----

export interface Account {
  id: string;
  email: string | null;
  display_name: string | null;
  is_demo: boolean;
}

export interface Plan {
  id: string;
  code: string;
  name: string;
  price_vnd: number;
  currency: string;
  duration_days: number;
  analysis_quota: number;
  daily_request_limit: number;
  screening_quota: number;
  active_limit: number;
  features: Record<string, unknown>;
  available: boolean;
  replaces_plan_id: string | null;
  renewal: string;
  quota_period: string;
  quota_timezone: string;
}

export interface UsageEntry {
  used: number;
  limit: number;
  remaining: number;
  date: string;
}

export interface Subscription {
  id: string;
  plan_code: string;
  valid_from: string;
  valid_until: string;
}

export interface MeResponse {
  account: Account;
  plan: Plan;
  subscription: Subscription | null;
  usage: Record<string, UsageEntry>;
}

export interface Order {
  id: string;
  account_id: string;
  plan_code: string;
  amount_vnd: number;
  currency: string;
  status: string;
  reference_code: string;
  payos_order_code: number | null;
  created_at: string | null;
  paid_at: string | null;
}

export interface DemoExchangeResponse {
  access_token: string;
  refresh_token?: string;
  token_type: string;
  expires_in: number;
  refresh_expires_in?: number;
  account: Account;
}

export interface GoogleStartResponse {
  authorization_url: string | null;
  code?: string;
}

export interface PayosLinkResponse {
  checkout_url: string | null;
  status: string;
  order_code?: number;
}

export function demoExchange(code: string): Promise<DemoExchangeResponse> {
  return request<DemoExchangeResponse>(IDENTITY_BASE, "/auth/demo/exchange", {
    method: "POST",
    body: JSON.stringify({ code }),
  });
}

export function googleStart(): Promise<GoogleStartResponse> {
  return request<GoogleStartResponse>(IDENTITY_BASE, "/auth/google/start");
}

export function getMe(): Promise<MeResponse> {
  return request<MeResponse>(IDENTITY_BASE, "/me");
}

export function listPlans(): Promise<{ plans: Plan[] }> {
  return request<{ plans: Plan[] }>(IDENTITY_BASE, "/plans");
}

export function createOrder(planCode: string): Promise<Order> {
  return request<Order>(IDENTITY_BASE, "/orders", {
    method: "POST",
    body: JSON.stringify({ plan_code: planCode }),
  });
}

export interface PortfolioPosition {
  id: string;
  symbol: string;
  quantity: number;
  avg_cost_vnd: number;
  cost_basis_vnd: number;
  note: string | null;
  updated_at: string | null;
}

export interface PortfolioResponse {
  positions: PortfolioPosition[];
  total_cost_basis_vnd: number;
}

export interface PortfolioPositionInput {
  symbol: string;
  quantity: number;
  avg_cost_vnd: number;
  note?: string | null;
}

export function getPortfolio(): Promise<PortfolioResponse> {
  return request<PortfolioResponse>(IDENTITY_BASE, "/portfolio");
}

export function putPortfolio(positions: PortfolioPositionInput[]): Promise<PortfolioResponse> {
  return request<PortfolioResponse>(IDENTITY_BASE, "/portfolio", {
    method: "PUT",
    body: JSON.stringify({ positions }),
  });
}

export function deletePortfolioPosition(symbol: string): Promise<PortfolioResponse> {
  return request<PortfolioResponse>(IDENTITY_BASE, `/portfolio/${encodeURIComponent(symbol)}`, {
    method: "DELETE",
  });
}

export interface MarketQuote {
  symbol: string;
  date: string;
  close: number;
  prev_close: number;
  change_pct: number;
  volume: number;
}

export interface MarketLatestResponse {
  quotes: MarketQuote[];
  errors: { symbol: string; code: string }[];
}

export interface MarketCandle {
  date: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
}

export function getMarketLatest(symbols: string[]): Promise<MarketLatestResponse> {
  return request<MarketLatestResponse>(
    ANALYSIS_BASE,
    `/market/latest?symbols=${encodeURIComponent(symbols.join(","))}`,
  );
}

export function getMarketCandles(
  symbol: string,
  limit = 252,
): Promise<{ symbol: string; candles: MarketCandle[] }> {
  return request<{ symbol: string; candles: MarketCandle[] }>(
    ANALYSIS_BASE,
    `/market/candles?symbol=${encodeURIComponent(symbol)}&limit=${limit}`,
  );
}

export function listOrders(): Promise<{ orders: Order[] }> {
  return request<{ orders: Order[] }>(IDENTITY_BASE, "/orders");
}

export function getOrder(orderId: string): Promise<Order> {
  return request<Order>(IDENTITY_BASE, `/orders/${encodeURIComponent(orderId)}`);
}

export function cancelOrder(orderId: string): Promise<Order> {
  return request<Order>(IDENTITY_BASE, `/orders/${encodeURIComponent(orderId)}/cancel`, {
    method: "POST",
  });
}

export function createPayosLink(orderId: string): Promise<PayosLinkResponse> {
  return request<PayosLinkResponse>(
    IDENTITY_BASE,
    `/orders/${encodeURIComponent(orderId)}/payos-link`,
    { method: "POST" },
  );
}

// ---- Screening ----

export interface ScreeningRunHeader {
  run_id: string;
  target_session: string | null;
  slot: string;
  status: string;
  data_session: string | null;
  stale_sessions: number;
  stale_reasons: unknown[];
  expected_session: string | null;
  latest_attempt: string | null;
  symbol_count: number;
  eligible_count: number;
  unlocked?: boolean;
}

export interface ScreeningRow {
  symbol: string;
  groups: Record<string, unknown>;
  assessment: string;
  price_summary: Record<string, unknown>;
  overall_score: number;
  rejection_reasons: unknown[];
  volume_context: Record<string, unknown>;
  units: Record<string, string>;
  rank_overall: number | null;
  rank_distribution: number | null;
  hard_pass: boolean;
  ranking_eligible: boolean;
}

export interface ScreeningLatestResponse {
  slot: string;
  run: ScreeningRunHeader | null;
  unlocked?: boolean;
}

export interface ScreeningBoardResponse {
  header: ScreeningRunHeader;
  rows: ScreeningRow[];
}

export interface ScreeningResultsResponse {
  header: ScreeningRunHeader;
  group: string;
  rows: ScreeningRow[];
}

export function getLatestScreening(slot: string = "ALL"): Promise<ScreeningLatestResponse> {
  return request<ScreeningLatestResponse>(
    SCREENING_BASE,
    `/screenings/latest?slot=${encodeURIComponent(slot)}`,
  );
}

export function getScreeningBoard(runId: string): Promise<ScreeningBoardResponse> {
  return request<ScreeningBoardResponse>(
    SCREENING_BASE,
    `/screenings/${encodeURIComponent(runId)}/board`,
  );
}

export function getScreeningResults(
  runId: string,
  group: string,
): Promise<ScreeningResultsResponse> {
  return request<ScreeningResultsResponse>(
    SCREENING_BASE,
    `/screenings/${encodeURIComponent(runId)}/results?group=${encodeURIComponent(group)}`,
  );
}

// ---- Analysis ----

export interface DeepModule {
  available?: boolean;
  reason?: string;
  method?: string;
  [key: string]: unknown;
}

export interface TradePlan {
  valid?: boolean;
  reason?: string | null;
  entry?: number | null;
  stop_loss?: number | null;
  take_profit?: number | null;
  stop_pct?: number | null;
  target_pct?: number | null;
  reward_risk?: number | null;
  atr14?: number | null;
  quantity_shares?: number | null;
  position_value_vnd?: number | null;
  risk_vnd?: number | null;
  [key: string]: unknown;
}

export interface DeepReport {
  policy?: string;
  data_quality?: {
    score?: number | null;
    status?: string;
    sessions?: number | null;
    deductions?: { code?: string; points?: number; detail?: string }[];
    [key: string]: unknown;
  };
  liquidity?: {
    adv20_vnd?: number | null;
    tier?: string;
    slippage_bps_per_side?: number | null;
    meets_min_adv20?: boolean;
    [key: string]: unknown;
  };
  modules?: Record<string, DeepModule>;
  simulation_risk?: {
    available?: boolean;
    prob_up?: number | null;
    lock_risk_prob_loss_gt_3pct?: number | null;
    return_p05?: number | null;
    return_p50?: number | null;
    return_p95?: number | null;
    [key: string]: unknown;
  };
  index_regime?: { regime?: string; [key: string]: unknown };
  agreement?: {
    direction?: number | null;
    forecast_ret?: number | null;
    net_forecast_ret?: number | null;
    timing?: string;
    signal_strong?: boolean;
    [key: string]: unknown;
  };
  cost?: { roundtrip_bps?: number | null; [key: string]: unknown };
  trade_plan?: TradePlan;
  final_score?: {
    score?: number | null;
    rank?: string;
    factors?: Record<string, number>;
    [key: string]: unknown;
  };
  action?: { action?: string; reason_codes?: string[]; [key: string]: unknown };
  radar?: Record<string, number | string | undefined>;
  component_errors?: Record<string, string>;
  [key: string]: unknown;
}

export interface AnalysisReport {
  symbol?: string;
  generated_at?: string;
  bars_count?: number;
  last_session?: string;
  index_available?: boolean;
  scoring?: {
    overall_score?: number | null;
    assessment?: string;
    groups?: Record<
      string,
      { score?: number | null; true_count?: number; coverage_ratio?: number | null }
    >;
    [key: string]: unknown;
  };
  deep?: DeepReport;
  final_score?: number | null;
  rank?: string;
  action?: string;
  forecast_ret?: number | null;
  net_forecast_ret?: number | null;
  trade_plan?: TradePlan;
  radar?: Record<string, number | string | undefined>;
  [key: string]: unknown;
}

export interface AnalysisJob {
  job_id?: string;
  symbol?: string;
  status: string;
  report?: AnalysisReport | null;
  report_id?: string | null;
  error_code?: string | null;
  error_detail?: string | null;
  created_at?: string | null;
  updated_at?: string | null;
}

export function createAnalysis(symbol: string): Promise<AnalysisJob> {
  return request<AnalysisJob>(ANALYSIS_BASE, "/analyses", {
    method: "POST",
    body: JSON.stringify({ symbol }),
  });
}

export function getAnalysis(jobId: string): Promise<AnalysisJob> {
  return request<AnalysisJob>(ANALYSIS_BASE, `/analyses/${encodeURIComponent(jobId)}`);
}

export interface AnalysisListResponse {
  jobs: AnalysisJob[];
  next_cursor: string | null;
}

export interface LatestReportResponse {
  report_id: string;
  job_id: string;
  symbol: string;
  created_at: string | null;
  report: AnalysisReport;
}

/** The caller's most recent report for a symbol; read-only, does not use quota. Null when none exists. */
export async function getLatestReportBySymbol(symbol: string): Promise<LatestReportResponse | null> {
  try {
    return await request<LatestReportResponse>(
      ANALYSIS_BASE,
      `/analyses/by-symbol/${encodeURIComponent(symbol)}`,
    );
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) return null;
    throw error;
  }
}

export function listAnalyses(limit = 20, cursor?: string | null): Promise<AnalysisListResponse> {
  const after = cursor ? `&cursor=${encodeURIComponent(cursor)}` : "";
  return request<AnalysisListResponse>(ANALYSIS_BASE, `/analyses?limit=${limit}${after}`);
}
