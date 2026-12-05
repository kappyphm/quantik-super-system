import type { CreateOrderRequest } from "@/lib/api/types";
import { ApiHttpError, api, json, readJson } from "@/lib/server/http";
import { createOrder, listOrders } from "@/lib/server/sample-state";

export const GET = api(({ url }) => listOrders(url.searchParams.get("cursor")));

// Tạo đơn mô phỏng PayOS; Idempotency-Key bắt buộc, gửi lại cùng khoá trả đơn cũ (200).
export const POST = api(async ({ req }) => {
  const body = await readJson<CreateOrderRequest>(req);
  if (typeof body.plan_id !== "string" || !body.plan_id) throw new ApiHttpError(422, "INVALID_PLAN", "Thiếu plan_id.");
  const { order, replay } = await createOrder(body.plan_id, req.headers.get("idempotency-key"));
  return json(order, { status: replay ? 200 : 201, headers: { location: `/api/v1/orders/${order.order_id}` } });
});
