"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { AppShell, ErrorNotice, redirectIfAuthError, useLoggedIn } from "@/components/app-shell";
import {
  createOrder,
  errorMessage,
  getMe,
  listPlans,
  type Plan,
} from "@/lib/api";
import { formatVnd } from "@/lib/format";
import { useT } from "@/lib/i18n";


function PlanCard({
  plan,
  currentPlanCode,
  loggedIn,
  buyingCode,
  onBuy,
}: {
  plan: Plan;
  currentPlanCode: string | null;
  loggedIn: boolean;
  buyingCode: string | null;
  onBuy: (plan: Plan) => void;
}) {
  const paid = plan.price_vnd > 0;
  const isCurrent = currentPlanCode === plan.code;
  const t = useT();
  const features = [
    t("Quét toàn sàn: 5 mã tốt nhất, 5 mã nên tránh", "Market screener: top 5 picks and 5 to avoid"),
    t("Báo cáo Quant: kết luận, vùng giá, rủi ro", "Quant report: verdict, price zones, risks"),
    t("Hạn mức lượt phân tích đặt lại lúc 00:00 giờ Việt Nam", "Analysis limits reset at 00:00 Vietnam time"),
  ];
  return (
    <article
      className={`panel relative p-6 ${
        paid ? "border-2 !border-[var(--accent)] shadow-[0_0_60px_color-mix(in_srgb,var(--accent)_10%,transparent)]" : ""
      }`}
    >
      {paid ? (
        <span className="absolute -top-px right-6 rounded-b-md bg-[var(--accent)] px-3 py-1 text-xs font-semibold text-[#172016]">
          {t("Đề xuất", "Recommended")}
        </span>
      ) : null}
      {isCurrent ? (
        <span className="absolute -top-px left-6 rounded-b-md bg-[var(--raised)] px-3 py-1 text-xs font-semibold text-[var(--positive)]">
          {t("Gói hiện tại", "Current plan")}
        </span>
      ) : null}
      <span className="eyebrow">{plan.duration_days} {t("NGÀY", "DAYS")}</span>
      <h2 className="my-2.5 text-[19px] font-semibold">{plan.name}</h2>
      <strong
        className={`mt-5 mb-1 block text-[clamp(32px,4vw,44px)] font-semibold tracking-[-0.02em] ${
          paid ? "text-[var(--accent)]" : "text-[var(--text)]"
        }`}
      >
        {paid ? formatVnd(plan.price_vnd) : t("Miễn phí", "Free")}
      </strong>
      {paid ? (
        <p className="text-sm text-[var(--muted)]">
          ≈ {formatVnd(Math.round(plan.price_vnd / Math.max(1, plan.duration_days) / 100) * 100)}/{t("ngày", "day")}
        </p>
      ) : null}
      <dl className="facts">
        <div>
          <dt>{t("Lượt phân tích mỗi ngày", "Analyses per day")}</dt>
          <dd>{plan.analysis_quota}</dd>
        </div>
        <div>
          <dt>{t("Lượt quét lọc mỗi ngày", "Screener views per day")}</dt>
          <dd>{plan.screening_quota}</dd>
        </div>
        <div>
          <dt>{t("Phân tích chạy cùng lúc", "Concurrent analyses")}</dt>
          <dd>{plan.active_limit}</dd>
        </div>
      </dl>
      <ul className="my-4 list-none space-y-2 p-0 text-sm leading-6">
        {features.map((feature) => (
          <li key={feature} className="flex gap-2">
            <span aria-hidden="true" className="text-[var(--positive)]">
              ✓
            </span>
            {feature}
          </li>
        ))}
      </ul>
      {!paid ? (
        <>
          <p className="my-3 leading-7">{t("Cấp tự động cho tài khoản mới, không cần thanh toán.", "Granted automatically to new accounts, no payment needed.")}</p>
          <Link href={loggedIn ? "/account" : "/login"} className="btn-secondary">
            {loggedIn ? t("Xem quyền sử dụng của tôi", "View my entitlements") : t("Đăng nhập để bắt đầu", "Sign in to start")}
          </Link>
        </>
      ) : loggedIn ? (
        <button
          type="button"
          className="btn-primary w-full"
          disabled={buyingCode !== null}
          onClick={() => onBuy(plan)}
        >
          {buyingCode === plan.code ? t("Đang tạo đơn…", "Creating order…") : t("Tiếp tục thanh toán", "Continue to payment")}
        </button>
      ) : (
        <Link href="/login" className="btn-primary w-full">
          {t("Đăng nhập để mua", "Sign in to buy")}
        </Link>
      )}
    </article>
  );
}

export default function PlansPage() {
  const router = useRouter();
  const loggedIn = useLoggedIn();
  const t = useT();
  const [plans, setPlans] = useState<Plan[] | null>(null);
  const [fetchedPlanCode, setCurrentPlanCode] = useState<string | null>(null);
  const currentPlanCode = loggedIn ? fetchedPlanCode : null;
  const [error, setError] = useState<string | null>(null);
  const [buyingCode, setBuyingCode] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    listPlans()
      .then((response) => {
        if (!cancelled) setPlans(response.plans.filter((plan) => plan.available));
      })
      .catch((err: unknown) => {
        if (!cancelled) setError(errorMessage(err));
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (!loggedIn) return;
    let cancelled = false;
    getMe()
      .then((response) => {
        if (!cancelled) setCurrentPlanCode(response.plan.code);
      })
      .catch((err: unknown) => {
        if (!cancelled) redirectIfAuthError(err, router);
      });
    return () => {
      cancelled = true;
    };
  }, [loggedIn, router]);

  async function onBuy(plan: Plan) {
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
    <AppShell
      title={t("Gói phân tích", "Analysis plans")}
      description={t("Gói có hiệu lực theo thời hạn, giới hạn số yêu cầu mỗi ngày. Mua tiếp sẽ nối sau các kỳ đã mua.", "Plans last for a fixed term with a daily request limit. A new purchase starts after the terms you already own.")}
    >
      <div className="flex flex-col gap-4">
        {error ? <ErrorNotice message={error} /> : null}
        {plans === null && !error ? <p role="status">{t("Đang tải…", "Loading…")}</p> : null}
        {plans !== null && plans.length === 0 ? (
          <section className="panel p-6">
            <h2 className="mb-3 text-lg font-semibold">{t("Gói dịch vụ đang được cập nhật", "Plans are being updated")}</h2>
            <p className="leading-7">{t("Hiện chưa có gói được công bố. Danh sách sẽ xuất hiện tại đây khi gói được mở bán.", "No plans are published yet. They will appear here once they go on sale.")}</p>
            <p className="leading-7">{t("Các gói bạn đã mua vẫn được quản lý trong tài khoản.", "Plans you already bought are still managed in your account.")}</p>
            <Link href="/account" className="text-link">
              {t("Xem tài khoản và các kỳ gói →", "View account and plan terms →")}
            </Link>
          </section>
        ) : null}
        {plans !== null && plans.length > 0 ? (
          <div className="grid gap-5 [grid-template-columns:repeat(auto-fit,minmax(min(100%,320px),1fr))]">
            {plans.map((plan) => (
              <PlanCard
                key={plan.id}
                plan={plan}
                currentPlanCode={currentPlanCode}
                loggedIn={loggedIn}
                buyingCode={buyingCode}
                onBuy={onBuy}
              />
            ))}
          </div>
        ) : null}
      </div>
    </AppShell>
  );
}
