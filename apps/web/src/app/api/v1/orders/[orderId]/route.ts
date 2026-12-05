import { api } from "@/lib/server/http";
import { getOrder } from "@/lib/server/sample-state";

export const GET = api(({ params }) => getOrder(params.orderId));
