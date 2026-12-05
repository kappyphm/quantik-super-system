import { api, json } from "@/lib/server/http";
import { page, parseGroup, parseSlot, quotaHeaders, resolveRun } from "@/lib/server/screening";

export const GET = api(async ({ url, params }) => {
  const run = await resolveRun(params.runId, parseSlot(url.searchParams.get("slot")));
  const headers = quotaHeaders(run.run_id);
  const limit = Math.min(100, Math.max(1, Number(url.searchParams.get("limit")) || 50));
  return json(page(run, parseGroup(url.searchParams.get("group")), url.searchParams.get("cursor"), limit), { headers });
});
