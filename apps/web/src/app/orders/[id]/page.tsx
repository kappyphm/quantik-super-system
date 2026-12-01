import { Suspense } from "react";

async function OrderDetail({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <h1>Đơn {id}</h1>;
}

export default function Page({ params }: { params: Promise<{ id: string }> }) {
  return (
    <main>
      <Suspense fallback={<p>Đang tải</p>}>
        <OrderDetail params={params} />
      </Suspense>
    </main>
  );
}
