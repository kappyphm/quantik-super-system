import type { OrderStatus } from "@/lib/api/types";
import { ApiHttpError, api, readJson } from "@/lib/server/http";
import { simulateOrder } from "@/lib/server/sample-state";

const TARGETS = ["PAID", "CANCELLED", "EXPIRED", "MISMATCH"] as const;

// Chỉ chế độ sample: ép đơn PENDING sang trạng thái cuối để thử đủ 5 trạng thái trên FE.
export const POST = api(
  async ({ req, params }) => {
    const { status } = await readJson<{ status?: OrderStatus }>(req);
    if (!status || !(TARGETS as readonly string[]).includes(status)) {
      throw new ApiHttpError(422, "INVALID_STATUS", `status phải thuộc ${TARGETS.join(", ")}.`);
    }
    return simulateOrder(params.orderId, status as (typeof TARGETS)[number]);
  },
  { sampleOnly: true },
);
