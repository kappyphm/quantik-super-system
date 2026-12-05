import { api, json } from "@/lib/server/http";
import { detail, parseSlot, quotaHeaders, resolveRun } from "@/lib/server/screening";

export const GET = api(async ({ url, params }) => {
  const run = await resolveRun(params.runId, parseSlot(url.searchParams.get("slot")));
  const body = detail(run, params.symbol);
  return json(body, { headers: quotaHeaders(run.run_id) });
});
