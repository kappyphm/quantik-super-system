import { api } from "@/lib/server/http";
import { simulateOrder } from "@/lib/server/sample-state";

// Chỉ chế độ sample: thay cho webhook PayOS để thử luồng PAID.
export const POST = api(({ params }) => simulateOrder(params.orderId, "PAID"), { sampleOnly: true });
