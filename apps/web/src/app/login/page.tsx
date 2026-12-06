"use client";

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
import { LocaleToggle } from "@/components/locale-toggle";
import { useDocumentLang, useT, type Translate } from "@/lib/i18n";

function errorText(code: string, t: Translate): string {
  switch (code) {
    case "backend":
      return t("Chưa kết nối được máy chủ đăng nhập.", "Could not reach the sign-in server.");
    case "GOOGLE_NOT_CONFIGURED":
      return t("Đăng nhập Google chưa được cấu hình.", "Google sign-in is not configured.");
    case "GOOGLE_PROFILE_INVALID":
      return t(
        "Không lấy được thông tin tài khoản Google. Vui lòng thử lại.",
        "Could not read your Google account details. Please try again.",
      );
    case "GOOGLE_EMAIL_UNVERIFIED":
      return t("Email Google chưa được xác minh.", "Your Google email is not verified.");
    case "GOOGLE_CODE_MISSING":
    case "GOOGLE_CALLBACK_INVALID":
      return t(
        "Đăng nhập Google chưa hoàn tất. Vui lòng thử lại.",
        "Google sign-in was not completed. Please try again.",
      );
    default:
      return t(
        "Đăng nhập Google chưa hoàn tất hoặc đã hết hạn. Vui lòng thử lại.",
        "Google sign-in was not completed or has expired. Please try again.",
      );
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

  const urlError = searchParams.get("error");
  const urlErrorText = urlError ? errorText(urlError, t) : null;

  useEffect(() => {
    if (loggedIn) router.replace("/account");
  }, [loggedIn, router]);

  async function onGoogle() {
    if (busy) return;
    setBusy(true);
    setError(null);
    try {
      const response = await googleStart();
      if (!response.authorization_url) {
        setError(t("Đăng nhập Google chưa được cấu hình.", "Google sign-in is not configured."));
        return;
      }
      const url = new URL(response.authorization_url);
      if (url.origin !== "https://accounts.google.com") {
        setError(t("Địa chỉ đăng nhập không hợp lệ.", "Invalid sign-in address."));
        return;
      }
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
      router.replace("/account");
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="terminal flex min-h-screen items-center justify-center p-4" data-theme="dark">
      <section className="panel w-[min(100%,460px)] p-9 max-[640px]:px-[22px] max-[640px]:py-[26px]">
        <div className="mb-[26px] flex items-center justify-between gap-3 text-2xl font-semibold tracking-[-1px]">
          <span>
            Quan<span className="text-[var(--accent)]">Tik</span>
          </span>
          <LocaleToggle className="tracking-normal" />
        </div>
        <h1 className="my-3.5 text-[26px] font-semibold">{t("Đăng nhập hệ thống", "Sign in")}</h1>
        <p className="my-3 text-[13px] leading-7 text-[var(--muted)]">
          {t(
            "Một tài khoản để truy cập thị trường và phân tích Quant.",
            "One account for market access and Quant analysis.",
          )}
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
            {busy ? t("Đang kết nối…", "Connecting…") : t("Tiếp tục với Google", "Continue with Google")}
          </button>
        </form>
        <details className="mt-4">
          <summary className="cursor-pointer text-sm text-[var(--muted)]">
            {t("Dùng mã demo cho máy trải nghiệm", "Use a demo code for a showcase device")}
          </summary>
          <form className="my-[22px] grid gap-[18px]" onSubmit={onDemoSubmit}>
            <label className="field">
              <span>{t("Mã demo do quản trị cấp", "Demo code issued by an administrator")}</span>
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
              {t("Vào tài khoản demo", "Enter demo account")}
            </button>
            <p className="text-sm text-[var(--muted)]">
              {t(
                "Tài khoản demo dùng chung cho khách tham quan, không giới hạn tính năng client và không tạo đơn thanh toán thật.",
                "The demo account is shared by visitors, has every client feature and never creates real payment orders.",
              )}
            </p>
          </form>
        </details>
        <Link href="/" className="text-xs text-[var(--muted)] hover:underline">
          ← {t("Về trang chủ", "Back to home")}
        </Link>
      </section>
    </div>
  );
}

function LoadingFallback() {
  const t = useT();
  return (
    <div className="terminal flex min-h-screen items-center justify-center" data-theme="dark">
      <p role="status">{t("Đang tải…", "Loading…")}</p>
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
