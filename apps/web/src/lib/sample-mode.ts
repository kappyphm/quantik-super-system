import { connection } from "next/server";
import { dataMode } from "./server/http";

/** true khi gateway chạy bằng dữ liệu mẫu (QUANTIK_DATA_MODE=sample hoặc chưa có GATEWAY_URL). Đọc lúc chạy. */
export async function sampleMode(): Promise<boolean> {
  await connection();
  return dataMode() === "sample";
}
