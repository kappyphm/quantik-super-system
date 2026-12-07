import { Suspense } from "react";
import { LoadingText } from "@/components/loading-text";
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
          <LoadingText />
        </main>
      }
    >
      <OrderDetailSection params={params} />
    </Suspense>
  );
}
