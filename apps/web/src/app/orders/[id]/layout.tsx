import type { Metadata } from "next";

export const metadata: Metadata = { title: "Chi tiết đơn hàng" };

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
