import type { Metadata } from "next";
import { Screener } from "@/components/screener/screener";

export const metadata: Metadata = { title: "Quét toàn sàn" };
export default function Page() { return <Screener />; }
