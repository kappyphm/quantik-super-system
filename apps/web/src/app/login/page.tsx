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

const ERROR_TEXT: Record<string, string> = {
  backend: "Chưa kết nối được máy chủ đăng nhập.",
  GOOGLE_NOT_CONFIGURED: "Đăng nhập Google chưa được cấu hình.",
  GOOGLE_CODE_MISSING: "Đăng nhập Google chưa hoàn tất. Vui lòng thử lại.",
  GOOGLE_EXCHANGE_FAILED:
    "Đăng nhập Google chưa hoàn tất hoặc đã hết hạn. Vui lòng thử lại.",
  GOOGLE_PROFILE_INVALID:
    "Không lấy được thông tin tài khoản Google. Vui lòng thử lại.",
  GOOGLE_EMAIL_UNVERIFIED: "Email Google chưa được xác minh.",
  GOOGLE_CALLBACK_INVALID: "Đăng nhập Google chưa hoàn tất. Vui lòng thử lại.",
};

function LoginContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const loggedIn = useLoggedIn();
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const urlError = searchParams.get("error");
  const urlErrorText = urlError
    ? (ERROR_TEXT[urlError] ??
      "Đăng nhập Google chưa hoàn tất hoặc đã hết hạn. Vui lòng thử lại.")
    : null;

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
        setError("Đăng nhập Google chưa được cấu hình.");
        return;
      }
      const url = new URL(response.authorization_url);
      if (url.origin !== "https://accounts.google.com") {
        setError("Địa chỉ đăng nhập không hợp lệ.");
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
        <div className="mb-[26px] flex items-center gap-3 text-2xl font-semibold tracking-[-1px]">
          <span>
            Quan<span className="text-[var(--accent)]">Tik</span>
          </span>
        </div>
        <h1 className="my-3.5 text-[26px] font-semibold">Đăng nhập hệ thống</h1>
        <p className="my-3 text-[13px] leading-7 text-[var(--muted)]">
          Một tài khoản để truy cập thị trường và phân tích Quant.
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
            {busy ? "Đang kết nối…" : "Tiếp tục với Google"}
          </button>
        </form>
        <details className="mt-4">
          <summary className="cursor-pointer text-sm text-[var(--muted)]">
            Dùng mã demo cho máy trải nghiệm
          </summary>
          <form className="my-[22px] grid gap-[18px]" onSubmit={onDemoSubmit}>
            <label className="field">
              <span>Mã demo do quản trị cấp</span>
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
              Vào tài khoản demo
            </button>
            <p className="text-sm text-[var(--muted)]">
              Tài khoản demo dùng chung cho khách tham quan, không giới hạn tính
              năng client và không tạo đơn thanh toán thật.
            </p>
          </form>
        </details>
        <Link href="/" className="text-xs text-[var(--muted)] hover:underline">
          ← Về trang chủ
        </Link>
      </section>
    </div>
  );
}

export default function LoginPage() {
  return (
    <Suspense
      fallback={
        <div className="terminal flex min-h-screen items-center justify-center" data-theme="dark">
          <p role="status">Đang tải…</p>
        </div>
      }
    >
      <LoginContent />
    </Suspense>
  );
}
