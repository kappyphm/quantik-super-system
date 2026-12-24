"use client";

import { loginHref } from "@/lib/next-path";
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

/** Plans that open the derivatives desk, as checked by /phai-sinh. */
const DESK_PLAN_CODES = new Set(["pro"]);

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
  const desk = DESK_PLAN_CODES.has(plan.code);
  const features = [
    { included: desk, text: desk ? t("goi_co_phong_phai_sinh") : t("goi_khong_gom_phong_phai_sinh") },
    ...(paid ? [{ included: true, text: t("mua_tiep_khong_mat_ngay") }] : []),
  ];
  return (
    <article
      className={`panel aurora-card p-6 ${
        paid ? "aurora-card-warm !border-[var(--accent)]" : ""
      }`}
    >
      {paid ? (
        <span className="absolute -top-px right-6 rounded-b-md bg-[var(--accent)] px-3 py-1 text-xs font-semibold text-[var(--accent-ink)]">
          {t("de_xuat")}
        </span>
      ) : null}
      {isCurrent ? (
        <span className="absolute -top-px left-6 rounded-b-md bg-[var(--raised)] px-3 py-1 text-xs font-semibold text-[var(--positive)]">
          {t("goi_hien_tai")}
        </span>
      ) : null}
      <span className="eyebrow">{plan.duration_days} {t("ngay")}</span>
      <h2 className="my-2.5 text-[19px] font-semibold">{plan.name}</h2>
      <strong
        className={`mt-5 mb-1 block text-[clamp(32px,4vw,44px)] font-semibold tracking-[-0.02em] ${
          paid ? "text-[var(--accent)]" : "text-[var(--text)]"
        }`}
      >
        {paid ? formatVnd(plan.price_vnd) : t("mien_phi")}
      </strong>
      {paid ? (
        <p className="text-sm text-[var(--muted)]">
          ≈ {formatVnd(Math.round(plan.price_vnd / Math.max(1, plan.duration_days) / 100) * 100)}/{t("ngay_2")}
        </p>
      ) : null}
      <dl className="facts">
        <div>
          <dt>{t("luot_phan_tich_moi_ngay")}</dt>
          <dd>{plan.analysis_quota}</dd>
        </div>
        <div>
          <dt>{t("luot_quet_loc_moi_ngay")}</dt>
          <dd>{plan.screening_quota}</dd>
        </div>
        <div>
          <dt>{t("phan_tich_chay_cung_luc")}</dt>
          <dd>{plan.active_limit}</dd>
        </div>
      </dl>
      <ul className="my-4 list-none space-y-2 p-0 text-sm leading-6">
        {features.map((feature) => (
          <li key={feature.text} className="flex gap-2">
            <span aria-hidden="true" className={feature.included ? "text-[var(--positive)]" : "text-[var(--muted)]"}>
              {feature.included ? "✓" : "–"}
            </span>
            {feature.text}
          </li>
        ))}
      </ul>
      {!paid ? (
        <>
          <p className="my-3 leading-7">{t("cap_tu_dong_cho_tai_khoan_moi_khong_can_thanh_to")}</p>
          <Link href={loggedIn ? "/account" : "/login"} className="btn-secondary">
            {loggedIn ? t("xem_quyen_su_dung_cua_toi") : t("dang_nhap_de_bat_dau")}
          </Link>
        </>
      ) : loggedIn ? (
        <button
          type="button"
          className="btn-primary w-full"
          disabled={buyingCode !== null}
          onClick={() => onBuy(plan)}
        >
          {buyingCode === plan.code ? t("dang_tao_don") : t("tiep_tuc_thanh_toan")}
        </button>
      ) : (
        <Link href={loginHref("/plans")} className="btn-primary w-full">
          {t("dang_nhap_de_mua")}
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
      title={t("goi_phan_tich")}
      description={t("goi_co_hieu_luc_theo_thoi_han_gioi_han_so_yeu_ca")}
    >
      <div className="flex flex-col gap-4">
        {error ? <ErrorNotice message={error} /> : null}
        {plans === null && !error ? <p role="status">{t("dang_tai_2")}</p> : null}
        {plans !== null && plans.length === 0 ? (
          <section className="panel p-6">
            <h2 className="mb-3 text-lg font-semibold">{t("goi_dich_vu_dang_duoc_cap_nhat")}</h2>
            <p className="leading-7">{t("hien_chua_co_goi_duoc_cong_bo_danh_sach_se_xuat")}</p>
            <p className="leading-7">{t("cac_goi_ban_da_mua_van_duoc_quan_ly_trong_tai_kh")}</p>
            <Link href="/account" className="text-link">
              {t("xem_tai_khoan_va_cac_ky_goi")}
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
        {plans !== null && plans.length > 0 ? (
          <p className="max-w-[80ch] text-sm leading-7 text-[var(--muted)]">{t("moi_goi_deu_gom")}</p>
        ) : null}
      </div>
    </AppShell>
  );
}
