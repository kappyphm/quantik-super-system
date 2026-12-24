import type { Metadata } from "next";

export const metadata: Metadata = { title: "Phòng phái sinh" };

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
