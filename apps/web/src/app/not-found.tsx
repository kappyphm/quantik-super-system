import type { Metadata } from "next";
import { NotFoundView } from "@/components/page-problem";

export const metadata: Metadata = { title: "Không tìm thấy trang" };

export default function NotFound() {
  return <NotFoundView />;
}
