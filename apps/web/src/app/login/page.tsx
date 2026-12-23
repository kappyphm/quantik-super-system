"use client";

import Image from "next/image";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState, type FormEvent } from "react";
import {
  demoExchange,
  errorMessage,
  googleStart,
  setSession,
} from "@/lib/api";
import { useLoggedIn } from "@/components/app-shell";
import { nextOrDefault, rememberNext } from "@/lib/next-path";
import { LocaleToggle } from "@/components/locale-toggle";
import { Aurora } from "@/components/aurora";
import { useDocumentLang, useT, type Translate } from "@/lib/i18n";

function errorText(code: string, t: Translate): string {
  switch (code) {
    case "backend":
      return t("chua_ket_noi_duoc_may_chu_dang_nhap");
    case "GOOGLE_NOT_CONFIGURED":
      return t("dang_nhap_google_chua_duoc_cau_hinh");
    case "GOOGLE_PROFILE_INVALID":
      return t("khong_lay_duoc_thong_tin_tai_khoan_google_vui_lo");
    case "GOOGLE_EMAIL_UNVERIFIED":
      return t("email_google_chua_duoc_xac_minh");
    case "GOOGLE_CODE_MISSING":
    case "GOOGLE_CALLBACK_INVALID":
      return t("dang_nhap_google_chua_hoan_tat_vui_long_thu_lai");
    default:
      return t("dang_nhap_google_chua_hoan_tat_hoac_da_het_han_v");
  }
}

function LoginContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const loggedIn = useLoggedIn();
  const t = useT();
  useDocumentLang();
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const next = nextOrDefault(searchParams.get("next"));
  const urlError = searchParams.get("error");
  const urlErrorText = urlError ? errorText(urlError, t) : null;

  useEffect(() => {
    if (loggedIn) router.replace(next);
  }, [loggedIn, next, router]);

  async function onGoogle() {
    if (busy) return;
    setBusy(true);
    setError(null);
    try {
      const response = await googleStart();
      if (!response.authorization_url) {
        setError(t("dang_nhap_google_chua_duoc_cau_hinh"));
        return;
      }
      const url = new URL(response.authorization_url);
      if (url.origin !== "https://accounts.google.com") {
        setError(t("dia_chi_dang_nhap_khong_hop_le"));
        return;
      }
      rememberNext(next);
      window.location.href = url.href;
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  async function onDemoSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy || !code.trim()) return;
    setBusy(true);
    setError(null);
    try {
      const response = await demoExchange(code.trim());
      setSession(response.access_token, response.account.id, response.refresh_token);
      router.replace(next);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="terminal flex min-h-screen items-center justify-center p-4" data-theme="dark">
      <Aurora />
      <section className="panel shadow-[0_24px_80px_#0007] w-[min(100%,460px)] p-9 max-[640px]:px-[22px] max-[640px]:py-[26px]">
        <div className="mb-[26px] flex items-center justify-between gap-3 text-2xl font-semibold">
          <span className="flex items-center gap-3">
            <Image
              src="/quantik-logo.jpg"
              width={38}
              height={38}
              alt=""
              className="rounded"
              priority
            />
            <span>
              Quan<span className="text-[var(--accent)]">Tik</span>
            </span>
          </span>
          <LocaleToggle className="tracking-normal" />
        </div>
        <h1 className="my-3.5 text-[26px] font-normal">{t("dang_nhap_he_thong")}</h1>
        <p className="my-3 text-[13px] leading-7 text-[var(--muted)]">
          {t("mot_tai_khoan_de_truy_cap_thi_truong_va_phan_tic")}
        </p>
        {urlErrorText ? (
          <div role="alert" className="notice negative">
            {urlErrorText}
          </div>
        ) : null}
        {error ? (
          <div role="alert" className="notice negative">
            {error}
          </div>
        ) : null}
        <form
          className="my-[22px] grid gap-[18px]"
          onSubmit={(event) => {
            event.preventDefault();
            void onGoogle();
          }}
        >
          <button type="submit" className="btn-primary min-h-[46px] w-full" disabled={busy}>
            {busy ? t("dang_ket_noi") : t("tiep_tuc_voi_google")}
          </button>
        </form>
        <details className="mt-4">
          <summary className="cursor-pointer text-sm text-[var(--muted)]">
            {t("dung_ma_demo_cho_may_trai_nghiem")}
          </summary>
          <form className="my-[22px] grid gap-[18px]" onSubmit={onDemoSubmit}>
            <label className="field">
              <span>{t("ma_demo_do_quan_tri_cap")}</span>
              <input
                autoComplete="off"
                maxLength={128}
                required
                value={code}
                onChange={(event) => setCode(event.target.value)}
              />
            </label>
            <button
              type="submit"
              className="btn-secondary min-h-[46px] w-full"
              disabled={busy || code.trim().length === 0}
            >
              {t("vao_tai_khoan_demo")}
            </button>
            <p className="text-sm text-[var(--muted)]">
              {t("tai_khoan_demo_dung_chung_cho_khach_tham_quan_kh")}
            </p>
          </form>
        </details>
        <Link href="/" className="text-xs text-[var(--muted)] hover:underline">
          ← {t("ve_trang_chu")}
        </Link>
      </section>
    </div>
  );
}

function LoadingFallback() {
  const t = useT();
  return (
    <div className="terminal flex min-h-screen items-center justify-center" data-theme="dark">
      <Aurora />
      <p role="status">{t("dang_tai_2")}</p>
    </div>
  );
}

export default function LoginPage() {
  return (
    <Suspense
      fallback={<LoadingFallback />}
    >
      <LoginContent />
    </Suspense>
  );
}
