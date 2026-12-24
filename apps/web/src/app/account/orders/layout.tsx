import type { Metadata } from "next";

export const metadata: Metadata = { title: { absolute: "Lịch sử đơn hàng · QuanTik" } };

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
