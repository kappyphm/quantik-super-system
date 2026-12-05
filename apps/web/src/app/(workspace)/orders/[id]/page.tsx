import { Suspense } from "react";
import { OrderPage } from "@/components/account/customer";

async function Order({ params }: { params: Promise<{ id: string }> }) {
  return <OrderPage id={(await params).id}/>;
}
export default function Page({ params }: { params: Promise<{ id: string }> }) {
  return <Suspense fallback={<p role="status">Đang tải…</p>}><Order params={params}/></Suspense>;
}
