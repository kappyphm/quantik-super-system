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
import { ExpiryReminder } from "@/components/plan-notice";
import { errorMessage, getMe, type MeResponse } from "@/lib/api";
import { useT } from "@/lib/i18n";
import { formatDate, formatVnd } from "@/lib/format";


export default function AccountPage() {
  const router = useRouter();
  const ready = useRequireAuth();
  const t = useT();
  const usageLabels: Record<string, string> = {
    analysis: t("phan_tich"),
    screening: t("quet_loc"),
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
      <AppShell title={t("tai_khoan")}>
        <LoginRequired />
      </AppShell>
    );
  }

  return (
    <AppShell
      title={t("tai_khoan")}
      actions={
        <Link href="/plans" className="btn-primary">
          {t("xem_cac_goi")}
        </Link>
      }
    >
      <div className="flex flex-col gap-5">
        {error ? <ErrorNotice message={error} /> : null}
        {me === null && !error ? <p role="status">{t("dang_tai_2")}</p> : null}

        <ExpiryReminder me={me} />

        {me ? (
          <>
            <div className="grid gap-5 [grid-template-columns:repeat(auto-fit,minmax(min(100%,320px),1fr))]">
              <Panel title={t("thong_tin_tai_khoan")}>
                <div className="p-6">
                  <h2 className="my-2.5 text-[19px] font-semibold">
                    {me.account.display_name || t("tai_khoan_cua_ban")}
                  </h2>
                  <dl className="facts">
                    <div>
                      <dt>Email</dt>
                      <dd>{me.account.email ?? t("chua_co_email_duoc_xac_minh")}</dd>
                    </div>
                    <div>
                      <dt>{t("ten_hien_thi")}</dt>
                      <dd>{me.account.display_name ?? t("chua_bo_sung")}</dd>
                    </div>
                    <div>
                      <dt>{t("phuong_thuc_dang_nhap")}</dt>
                      <dd>{me.account.is_demo ? t("ma_demo") : "Google"}</dd>
                    </div>
                  </dl>
                  <details>
                    <summary className="cursor-pointer text-sm">{t("ma_tai_khoan")}</summary>
                    <code className="text-xs break-all">{me.account.id}</code>
                  </details>
                </div>
              </Panel>

              <Panel title={t("quyen_su_dung")}>
                <div className="p-6">
                  <h2 className="my-2.5 text-[19px] font-semibold">{me.plan.name}</h2>
                  <dl className="facts">
                    <div>
                      <dt>{t("gia_goi")}</dt>
                      <dd>
                        {me.plan.price_vnd === 0 ? t("mien_phi") : formatVnd(me.plan.price_vnd)}
                      </dd>
                    </div>
                    <div>
                      <dt>{t("goi_co_hieu_luc_den")}</dt>
                      <dd>
                        {me.subscription
                          ? formatDate(me.subscription.valid_until)
                          : t("khong_co_goi_tra_phi_dang_hieu_luc")}
                      </dd>
                    </div>
                    {Object.entries(me.usage).map(([kind, usage]) => (
                      <div key={kind}>
                        <dt>{t("usage_remaining_today", { label: usageLabels[kind] ?? kind })}</dt>
                        <dd>
                          {usage.remaining}/{usage.limit}
                        </dd>
                      </div>
                    ))}
                  </dl>
                  <p className="text-sm leading-7 text-[var(--muted)]">
                    {t("moi_yeu_cau_duoc_nhan_thanh_cong_tinh_vao_han_mu")}
                  </p>
                </div>
              </Panel>
            </div>

            <div className="flex flex-wrap items-center gap-3">
              <Link href="/account/orders" className="btn-secondary">
                {t("lich_su_don_hang")}
              </Link>
              <Link href="/account/payments" className="btn-secondary">
                {t("lich_su_giao_dich")}
              </Link>
            </div>
          </>
        ) : null}
      </div>
    </AppShell>
  );
}
