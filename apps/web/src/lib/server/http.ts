// Khung chung cho route handler /api/v1: chọn chế độ dữ liệu, proxy gateway, chuẩn hoá lỗi.

import type { ApiErrorBody } from "../api/types";

export class ApiHttpError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
    readonly details?: Record<string, unknown>,
    readonly headers?: Record<string, string>,
  ) {
    super(message);
  }
}

export type DataMode = "sample" | "gateway";

/** QUANTIK_DATA_MODE=sample|gateway; không đặt thì sample khi chưa có GATEWAY_URL, gateway khi đã có. */
export function dataMode(): DataMode {
  const explicit = process.env.QUANTIK_DATA_MODE?.trim().toLowerCase();
  if (explicit === "sample") return "sample";
  if (explicit) return "gateway";
  return process.env.GATEWAY_URL?.trim() ? "gateway" : "sample";
}

export function errorResponse(e: ApiHttpError): Response {
  const body: ApiErrorBody = { error: { code: e.code, message: e.message, ...(e.details ? { details: e.details } : {}) } };
  return Response.json(body, { status: e.status, headers: { "cache-control": "no-store", ...e.headers } });
}

export function json(data: unknown, init: { status?: number; headers?: Record<string, string> } = {}): Response {
  return Response.json(data, { status: init.status ?? 200, headers: { "cache-control": "no-store", ...init.headers } });
}

const HOP_BY_HOP = new Set(["connection", "keep-alive", "transfer-encoding", "te", "upgrade", "host", "content-length"]);

/** Chuyển tiếp nguyên yêu cầu tới GATEWAY_URL (cùng đường dẫn /api/v1/...). */
export async function proxyToGateway(req: Request, url: URL): Promise<Response> {
  const base = process.env.GATEWAY_URL?.trim();
  if (!base) {
    return errorResponse(
      new ApiHttpError(503, "GATEWAY_NOT_CONFIGURED", "Chưa cấu hình GATEWAY_URL cho chế độ gateway."),
    );
  }
  const target = new URL(url.pathname + url.search, base.endsWith("/") ? base : base + "/");
  const headers = new Headers();
  req.headers.forEach((v, k) => {
    if (!HOP_BY_HOP.has(k.toLowerCase())) headers.set(k, v);
  });
  const hasBody = req.method !== "GET" && req.method !== "HEAD";
  try {
    const upstream = await fetch(target, {
      method: req.method,
      headers,
      body: hasBody ? await req.arrayBuffer() : undefined,
      redirect: "manual",
      cache: "no-store",
    });
    const out = new Headers(upstream.headers);
    out.delete("content-encoding");
    out.delete("content-length");
    out.set("cache-control", "no-store");
    return new Response(upstream.body, { status: upstream.status, statusText: upstream.statusText, headers: out });
  } catch {
    return errorResponse(new ApiHttpError(502, "GATEWAY_UNREACHABLE", "Không kết nối được gateway."));
  }
}

export type SampleArgs = { req: Request; url: URL; params: Record<string, string> };
type RouteContext = { params: Promise<Record<string, string>> };

/**
 * Bọc handler. `sample` chạy ở chế độ sample; chế độ gateway thì proxy. Với `sampleOnly`,
 * chế độ gateway trả 404 (endpoint mô phỏng không tồn tại ở production).
 */
export function api(
  sample: (a: SampleArgs) => Promise<Response | unknown> | Response | unknown,
  opts: { sampleOnly?: boolean } = {},
) {
  return async (req: Request, ctx?: RouteContext): Promise<Response> => {
    const url = new URL(req.url); // đọc request => route chạy ở thời điểm request, không prerender
    try {
      if (dataMode() === "gateway") {
        if (opts.sampleOnly) throw new ApiHttpError(404, "NOT_FOUND", "Không tìm thấy.");
        return await proxyToGateway(req, url);
      }
      const params = ctx ? await ctx.params : {};
      const out = await sample({ req, url, params });
      return out instanceof Response ? out : json(out);
    } catch (e) {
      if (e instanceof ApiHttpError) return errorResponse(e);
      console.error(e);
      return errorResponse(new ApiHttpError(500, "INTERNAL_ERROR", "Máy chủ gặp lỗi."));
    }
  };
}

export async function readJson<T extends object>(req: Request): Promise<T> {
  try {
    const v = await req.json();
    if (v && typeof v === "object" && !Array.isArray(v)) return v as T;
  } catch {
    // rơi xuống lỗi bên dưới
  }
  throw new ApiHttpError(400, "INVALID_BODY", "Nội dung yêu cầu không hợp lệ.");
}
