import { api } from "@/lib/server/http";
import { loadDerivatives } from "@/lib/server/sample-data";

export const GET = api(async () => (await loadDerivatives()).cw_screen);
