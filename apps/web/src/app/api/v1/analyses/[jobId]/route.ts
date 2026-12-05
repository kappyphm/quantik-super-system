import { api } from "@/lib/server/http";
import { getJob } from "@/lib/server/sample-state";

export const GET = api(({ params }) => getJob(params.jobId));
