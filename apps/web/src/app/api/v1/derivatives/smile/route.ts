import { ApiHttpError, api } from "@/lib/server/http";
import { loadDerivatives } from "@/lib/server/sample-data";

export const GET = api(async ({ url }) => {
  const smile = (await loadDerivatives()).smile;
  const u = (url.searchParams.get("underlying") ?? smile.underlying).toUpperCase();
  if (u !== smile.underlying) throw new ApiHttpError(404, "UNDERLYING_NOT_FOUND", `Chưa có mặt cong cho ${u}.`);
  return smile;
});
