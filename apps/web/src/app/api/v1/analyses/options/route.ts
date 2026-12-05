import { api } from "@/lib/server/http";
import { loadAnalysis } from "@/lib/server/sample-data";

export const GET = api(async () => (await loadAnalysis()).options);
