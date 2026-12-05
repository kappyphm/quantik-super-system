import { api } from "@/lib/server/http";
import { loadPlans } from "@/lib/server/sample-data";

export const GET = api(async () => ({ items: await loadPlans(), next_cursor: null }));
