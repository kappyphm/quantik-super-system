import type { Metadata } from "next";
import { Suspense } from "react";
import { Analysis } from "@/components/analysis/workbench";

export const metadata: Metadata = { title: "Phân tích Quant" };
export default function Page() { return <Suspense fallback={<p role="status">Đang tải…</p>}><Analysis /></Suspense>; }
