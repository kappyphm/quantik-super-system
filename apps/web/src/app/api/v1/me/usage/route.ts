import { api } from "@/lib/server/http";
import { usage } from "@/lib/server/sample-state";

export const GET = api(() => usage());
