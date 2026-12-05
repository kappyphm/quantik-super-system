import type { AnalysisRequest } from "@/lib/api/types";
import { ApiHttpError, api, json, readJson } from "@/lib/server/http";
import { createJob, listJobs } from "@/lib/server/sample-state";

const SYMBOL = /^[A-Z0-9]{2,16}$/;

export const GET = api(({ url }) => listJobs(url.searchParams.get("cursor")));

// 202: tạo job, trả job id; theo dõi qua GET /analyses/{job_id}.
export const POST = api(async ({ req }) => {
  const body = await readJson<AnalysisRequest>(req);
  const symbol = typeof body.symbol === "string" ? body.symbol.trim().toUpperCase() : "";
  if (!SYMBOL.test(symbol)) throw new ApiHttpError(422, "INVALID_SYMBOL", "Mã không hợp lệ.");
  const job = await createJob(symbol, typeof body.target_session === "string" ? body.target_session : null);
  return json(job, { status: 202, headers: { location: `/api/v1/analyses/${job.job_id}` } });
});
