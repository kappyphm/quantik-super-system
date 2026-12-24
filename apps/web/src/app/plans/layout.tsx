import type { Metadata } from "next";

export const metadata: Metadata = { title: "Gói phân tích" };

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
