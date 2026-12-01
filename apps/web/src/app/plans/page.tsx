"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { AppShell, ErrorNotice, redirectIfAuthError } from "@/components/app-shell";
import {
  createOrder,
  errorMessage,
  getToken,
  listPlans,
  type Plan,
} from "@/lib/api";
import { formatVnd } from "@/lib/format";

function featureEntries(plan: Plan): string[] {
  return Object.entries(plan.features ?? {}).map(([key, value]) => {
    if (
      value === null ||
      typeof value === "string" ||
      typeof value === "number" ||
      typeof value === "boolean"
    ) {
      return `${key}: ${String(value)}`;
    }
    return `${key}: ${JSON.stringify(value)}`;
  });
}

export default function PlansPage() {
  const router = useRouter();
  const [plans, setPlans] = useState<Plan[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [buyingCode, setBuyingCode] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    listPlans()
      .then((response) => {
        if (!cancelled) setPlans(response.plans);
      })
      .catch((err: unknown) => {
        if (!cancelled) setError(errorMessage(err));
      });
    return () => {
      cancelled = true;
    };
  }, []);

  async function onBuy(plan: Plan) {
    if (!getToken()) {
      router.push("/login");
      return;
    }
    setError(null);
    setBuyingCode(plan.code);
    try {
      const order = await createOrder(plan.code);
      router.push(`/orders/${order.id}`);
    } catch (err) {
      if (!redirectIfAuthError(err, router)) setError(errorMessage(err));
    } finally {
      setBuyingCode(null);
    }
  }

  return (
    <AppShell title="Bảng giá">
      <div className="flex flex-col gap-4">
        {error ? <ErrorNotice message={error} /> : null}
        {plans === null && !error ? <p>Đang tải...</p> : null}
        {plans !== null && plans.length === 0 ? (
          <p>Chưa có gói sử dụng nào.</p>
        ) : null}
        {plans !== null && plans.length > 0 ? (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {plans.map((plan) => (
              <section
                key={plan.id}
                className="flex flex-col gap-3 rounded border border-zinc-200 p-4 dark:border-zinc-800"
              >
                <h2 className="text-lg font-semibold">{plan.name}</h2>
                <p className="text-2xl font-semibold">
                  {plan.price_vnd === 0 ? "Miễn phí" : formatVnd(plan.price_vnd)}
                </p>
                <ul className="flex flex-col gap-1 text-sm">
                  <li>Thời hạn: {plan.duration_days} ngày</li>
                  <li>Phân tích: {plan.analysis_quota} lượt/ngày</li>
                  <li>Quét lọc: {plan.screening_quota} lượt/ngày</li>
                  {featureEntries(plan).map((entry) => (
                    <li key={entry}>{entry}</li>
                  ))}
                </ul>
                <button
                  type="button"
                  onClick={() => onBuy(plan)}
                  disabled={buyingCode !== null}
                  className="mt-auto rounded bg-zinc-900 px-4 py-2 text-sm font-medium text-white disabled:opacity-50 dark:bg-zinc-100 dark:text-zinc-900"
                >
                  {buyingCode === plan.code ? "Đang tạo đơn..." : "Chọn gói này"}
                </button>
              </section>
            ))}
          </div>
        ) : null}
      </div>
    </AppShell>
  );
}
