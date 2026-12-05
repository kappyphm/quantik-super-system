import { api } from "@/lib/server/http";
import { SAMPLE_ME } from "@/lib/server/sample-state";

export const GET = api(() => SAMPLE_ME);
