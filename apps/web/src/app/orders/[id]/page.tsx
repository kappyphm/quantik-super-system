import { Suspense } from "react";
import OrderDetail from "./order-detail";

async function OrderDetailSection({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  return <OrderDetail id={id} />;
}

export default function Page({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  return (
    <Suspense
      fallback={
        <main className="mx-auto w-full max-w-5xl px-4 py-8">
          <p>Đang tải...</p>
        </main>
      }
    >
      <OrderDetailSection params={params} />
    </Suspense>
  );
}
