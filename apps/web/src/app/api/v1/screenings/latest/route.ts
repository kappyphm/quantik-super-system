import { api } from "@/lib/server/http";
import { header, latestRun, parseSlot } from "@/lib/server/screening";

export const GET = api(async ({ url }) => header(await latestRun(parseSlot(url.searchParams.get("slot")))));
