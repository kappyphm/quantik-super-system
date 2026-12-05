import { api, json } from "@/lib/server/http";
import { board, parseSlot, quotaHeaders, resolveRun } from "@/lib/server/screening";

// Một lần gọi cho màn /screener. Mỗi run tính một lượt đọc mỗi ngày; hết lượt trả SCREENING_QUOTA_EXCEEDED (429).
export const GET = api(async ({ url, params }) => {
  const run = await resolveRun(params.runId, parseSlot(url.searchParams.get("slot")));
  const headers = quotaHeaders(run.run_id);
  return json(board(run), { headers });
});
