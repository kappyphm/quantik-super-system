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
import { formatDate, formatVnd } from "@/lib/format";

const USAGE_LABELS: Record<string, string> = {
  analysis: "Phân tích",
  screening: "Quét lọc",
};

export default function AccountPage() {
  const router = useRouter();
  const ready = useRequireAuth();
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
      <AppShell title="Tài khoản">
        <LoginRequired />
      </AppShell>
    );
  }

  return (
    <AppShell
      title="Tài khoản"
      actions={
        <Link href="/plans" className="btn-primary">
          Xem các gói
        </Link>
      }
    >
      <div className="flex flex-col gap-5">
        {error ? <ErrorNotice message={error} /> : null}
        {me === null && !error ? <p role="status">Đang tải…</p> : null}

        {me ? (
          <>
            <div className="grid gap-5 [grid-template-columns:repeat(auto-fit,minmax(min(100%,320px),1fr))]">
              <Panel title="Thông tin tài khoản">
                <div className="p-6">
                  <h2 className="my-2.5 text-[19px] font-semibold">
                    {me.account.display_name || "Tài khoản của bạn"}
                  </h2>
                  <dl className="facts">
                    <div>
                      <dt>Email</dt>
                      <dd>{me.account.email ?? "Chưa có email được xác minh"}</dd>
                    </div>
                    <div>
                      <dt>Tên hiển thị</dt>
                      <dd>{me.account.display_name ?? "Chưa bổ sung"}</dd>
                    </div>
                    <div>
                      <dt>Phương thức đăng nhập</dt>
                      <dd>{me.account.is_demo ? "Mã demo" : "Google"}</dd>
                    </div>
                  </dl>
                  <details>
                    <summary className="cursor-pointer text-sm">Mã tài khoản</summary>
                    <code className="text-xs break-all">{me.account.id}</code>
                  </details>
                </div>
              </Panel>

              <Panel title="Quyền sử dụng">
                <div className="p-6">
                  <h2 className="my-2.5 text-[19px] font-semibold">{me.plan.name}</h2>
                  <dl className="facts">
                    <div>
                      <dt>Giá gói</dt>
                      <dd>
                        {me.plan.price_vnd === 0 ? "Miễn phí" : formatVnd(me.plan.price_vnd)}
                      </dd>
                    </div>
                    <div>
                      <dt>Gói có hiệu lực đến</dt>
                      <dd>
                        {me.subscription
                          ? formatDate(me.subscription.valid_until)
                          : "Không có gói trả phí đang hiệu lực"}
                      </dd>
                    </div>
                    {Object.entries(me.usage).map(([kind, usage]) => (
                      <div key={kind}>
                        <dt>{USAGE_LABELS[kind] ?? kind} còn lại hôm nay</dt>
                        <dd>
                          {usage.remaining}/{usage.limit}
                        </dd>
                      </div>
                    ))}
                  </dl>
                  <p className="text-sm leading-7 text-[var(--muted)]">
                    Mỗi yêu cầu được nhận thành công tính vào hạn mức ngày. Đặt lại
                    lúc 00:00 giờ Việt Nam.
                  </p>
                </div>
              </Panel>
            </div>

            <div className="flex flex-wrap items-center gap-3">
              <Link href="/account/orders" className="btn-secondary">
                Lịch sử đơn hàng
              </Link>
              <Link href="/account/payments" className="btn-secondary">
                Lịch sử giao dịch
              </Link>
            </div>
          </>
        ) : null}
      </div>
    </AppShell>
  );
}
