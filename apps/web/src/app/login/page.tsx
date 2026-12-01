"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import { AppShell, ErrorNotice, useLoggedIn } from "@/components/app-shell";
import {
  clearSession,
  demoExchange,
  errorMessage,
  googleStart,
  setSession,
} from "@/lib/api";

export default function LoginPage() {
  const router = useRouter();
  const loggedIn = useLoggedIn();
  const [code, setCode] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [googleLoading, setGoogleLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function onDemoSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const response = await demoExchange(code.trim());
      setSession(response.access_token, response.account.id);
      router.push("/account");
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setSubmitting(false);
    }
  }

  async function onGoogle() {
    setError(null);
    setGoogleLoading(true);
    try {
      const response = await googleStart();
      if (response.authorization_url) {
        window.location.href = response.authorization_url;
        return;
      }
      setError("Đăng nhập Google chưa được cấu hình.");
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setGoogleLoading(false);
    }
  }

  function onLogout() {
    clearSession();
    router.refresh();
  }

  return (
    <AppShell title="Đăng nhập">
      {loggedIn ? (
        <div className="flex flex-col gap-4">
          <p>Bạn đã đăng nhập.</p>
          <div className="flex gap-3">
            <Link
              href="/account"
              className="rounded bg-zinc-900 px-4 py-2 text-sm font-medium text-white dark:bg-zinc-100 dark:text-zinc-900"
            >
              Vào tài khoản
            </Link>
            <button
              type="button"
              onClick={onLogout}
              className="rounded border border-zinc-300 px-4 py-2 text-sm dark:border-zinc-700"
            >
              Đăng xuất
            </button>
          </div>
        </div>
      ) : (
        <div className="flex max-w-md flex-col gap-6">
          {error ? <ErrorNotice message={error} /> : null}
          <form onSubmit={onDemoSubmit} className="flex flex-col gap-3">
            <label htmlFor="demo-code" className="text-sm font-medium">
              Mã demo
            </label>
            <input
              id="demo-code"
              type="text"
              value={code}
              onChange={(event) => setCode(event.target.value)}
              required
              autoComplete="off"
              className="rounded border border-zinc-300 px-3 py-2 dark:border-zinc-700 dark:bg-zinc-900"
            />
            <button
              type="submit"
              disabled={submitting || code.trim().length === 0}
              className="rounded bg-zinc-900 px-4 py-2 text-sm font-medium text-white disabled:opacity-50 dark:bg-zinc-100 dark:text-zinc-900"
            >
              {submitting ? "Đang đăng nhập..." : "Đăng nhập bằng mã demo"}
            </button>
          </form>
          <div className="flex items-center gap-3 text-sm text-zinc-500">
            <span className="h-px flex-1 bg-zinc-300 dark:bg-zinc-700" />
            hoặc
            <span className="h-px flex-1 bg-zinc-300 dark:bg-zinc-700" />
          </div>
          <button
            type="button"
            onClick={onGoogle}
            disabled={googleLoading}
            className="rounded border border-zinc-300 px-4 py-2 text-sm font-medium disabled:opacity-50 dark:border-zinc-700"
          >
            {googleLoading ? "Đang chuyển hướng..." : "Đăng nhập với Google"}
          </button>
        </div>
      )}
    </AppShell>
  );
}
