"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import {
  AppShell,
  ErrorNotice,
  LoginRequired,
  Panel,
  redirectIfAuthError,
  useRequireAuth,
} from "@/components/app-shell";
import { errorMessage, getMe, type MeResponse } from "@/lib/api";
import { useT } from "@/lib/i18n";
import { formatDate, formatVnd } from "@/lib/format";


export default function AccountPage() {
  const router = useRouter();
  const ready = useRequireAuth();
  const t = useT();
  const usageLabels: Record<string, string> = {
    analysis: t("Phân tích", "Analyses"),
    screening: t("Quét lọc", "Screener views"),
  };
  const [me, setMe] = useState<MeResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!ready) return;
    let cancelled = false;
    getMe()
      .then((response) => {
        if (!cancelled) setMe(response);
      })
      .catch((err: unknown) => {
        if (!cancelled && !redirectIfAuthError(err, router)) {
          setError(errorMessage(err));
        }
      });
    return () => {
      cancelled = true;
    };
  }, [ready, router]);

  if (!ready) {
    return (
      <AppShell title={t("Tài khoản", "Account")}>
        <LoginRequired />
      </AppShell>
    );
  }

  return (
    <AppShell
      title={t("Tài khoản", "Account")}
      actions={
        <Link href="/plans" className="btn-primary">
          {t("Xem các gói", "View plans")}
        </Link>
      }
    >
      <div className="flex flex-col gap-5">
        {error ? <ErrorNotice message={error} /> : null}
        {me === null && !error ? <p role="status">{t("Đang tải…", "Loading…")}</p> : null}

        {me ? (
          <>
            <div className="grid gap-5 [grid-template-columns:repeat(auto-fit,minmax(min(100%,320px),1fr))]">
              <Panel title={t("Thông tin tài khoản", "Account details")}>
                <div className="p-6">
                  <h2 className="my-2.5 text-[19px] font-semibold">
                    {me.account.display_name || t("Tài khoản của bạn", "Your account")}
                  </h2>
                  <dl className="facts">
                    <div>
                      <dt>Email</dt>
                      <dd>{me.account.email ?? t("Chưa có email được xác minh", "No verified email yet")}</dd>
                    </div>
                    <div>
                      <dt>{t("Tên hiển thị", "Display name")}</dt>
                      <dd>{me.account.display_name ?? t("Chưa bổ sung", "Not set")}</dd>
                    </div>
                    <div>
                      <dt>{t("Phương thức đăng nhập", "Sign-in method")}</dt>
                      <dd>{me.account.is_demo ? t("Mã demo", "Demo code") : "Google"}</dd>
                    </div>
                  </dl>
                  <details>
                    <summary className="cursor-pointer text-sm">{t("Mã tài khoản", "Account ID")}</summary>
                    <code className="text-xs break-all">{me.account.id}</code>
                  </details>
                </div>
              </Panel>

              <Panel title={t("Quyền sử dụng", "Entitlements")}>
                <div className="p-6">
                  <h2 className="my-2.5 text-[19px] font-semibold">{me.plan.name}</h2>
                  <dl className="facts">
                    <div>
                      <dt>{t("Giá gói", "Plan price")}</dt>
                      <dd>
                        {me.plan.price_vnd === 0 ? t("Miễn phí", "Free") : formatVnd(me.plan.price_vnd)}
                      </dd>
                    </div>
                    <div>
                      <dt>{t("Gói có hiệu lực đến", "Plan valid until")}</dt>
                      <dd>
                        {me.subscription
                          ? formatDate(me.subscription.valid_until)
                          : t("Không có gói trả phí đang hiệu lực", "No active paid plan")}
                      </dd>
                    </div>
                    {Object.entries(me.usage).map(([kind, usage]) => (
                      <div key={kind}>
                        <dt>{t(`${usageLabels[kind] ?? kind} còn lại hôm nay`, `${usageLabels[kind] ?? kind} left today`)}</dt>
                        <dd>
                          {usage.remaining}/{usage.limit}
                        </dd>
                      </div>
                    ))}
                  </dl>
                  <p className="text-sm leading-7 text-[var(--muted)]">
                    {t(
                      "Mỗi yêu cầu được nhận thành công tính vào hạn mức ngày. Đặt lại lúc 00:00 giờ Việt Nam.",
                      "Every accepted request counts toward the daily limit, which resets at 00:00 Vietnam time.",
                    )}
                  </p>
                </div>
              </Panel>
            </div>

            <div className="flex flex-wrap items-center gap-3">
              <Link href="/account/orders" className="btn-secondary">
                {t("Lịch sử đơn hàng", "Order history")}
              </Link>
              <Link href="/account/payments" className="btn-secondary">
                {t("Lịch sử giao dịch", "Payment history")}
              </Link>
            </div>
          </>
        ) : null}
      </div>
    </AppShell>
  );
}
