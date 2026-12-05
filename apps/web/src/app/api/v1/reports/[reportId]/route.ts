import { api } from "@/lib/server/http";
import { getReport } from "@/lib/server/sample-state";

export const GET = api(({ params }) => getReport(params.reportId));
