"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  useEffect,
  useSyncExternalStore,
  type ReactNode,
} from "react";
import {
  AUTH_CHANGED_EVENT,
  clearSession,
  getToken,
  isAuthError,
} from "@/lib/api";

const NAV_ITEMS = [
  { href: "/screener", label: "Quét lọc" },
  { href: "/analysis", label: "Phân tích" },
  { href: "/plans", label: "Bảng giá" },
  { href: "/portfolio", label: "Danh mục" },
  { href: "/account", label: "Tài khoản" },
];

function subscribeAuth(callback: () => void): () => void {
  window.addEventListener("storage", callback);
  window.addEventListener(AUTH_CHANGED_EVENT, callback);
  return () => {
    window.removeEventListener("storage", callback);
    window.removeEventListener(AUTH_CHANGED_EVENT, callback);
  };
}

function getAuthSnapshot(): boolean {
  return Boolean(getToken());
}

function getServerAuthSnapshot(): boolean {
  return false;
}

export function useLoggedIn(): boolean {
  return useSyncExternalStore(subscribeAuth, getAuthSnapshot, getServerAuthSnapshot);
}

export function useRequireAuth(): boolean {
  const loggedIn = useLoggedIn();
  const router = useRouter();
  useEffect(() => {
    if (!loggedIn) router.replace("/login");
  }, [loggedIn, router]);
  return loggedIn;
}

export function redirectIfAuthError(
  error: unknown,
  router: { replace: (href: string) => void },
): boolean {
  if (!isAuthError(error)) return false;
  clearSession();
  router.replace("/login");
  return true;
}

export function ErrorNotice({ message }: { message: string }) {
  return (
    <p
      role="alert"
      className="rounded border border-red-300 bg-red-50 px-3 py-2 text-sm text-red-800 dark:border-red-800 dark:bg-red-950 dark:text-red-200"
    >
      {message}
    </p>
  );
}

export function AppShell({
  title,
  children,
}: {
  title: string;
  children: ReactNode;
}) {
  const loggedIn = useLoggedIn();
  const router = useRouter();

  function onLogout() {
    clearSession();
    router.push("/login");
  }

  return (
    <div className="flex min-h-full flex-1 flex-col">
      <header className="border-b border-zinc-200 dark:border-zinc-800">
        <div className="mx-auto flex w-full max-w-5xl flex-wrap items-center gap-4 px-4 py-3">
          <Link href="/" className="text-base font-semibold">
            Quantik
          </Link>
          <nav className="flex flex-wrap items-center gap-3 text-sm">
            {NAV_ITEMS.map((item) => (
              <Link key={item.href} href={item.href} className="hover:underline">
                {item.label}
              </Link>
            ))}
          </nav>
          <div className="ml-auto text-sm">
            {loggedIn ? (
              <button type="button" onClick={onLogout} className="hover:underline">
                Đăng xuất
              </button>
            ) : (
              <Link href="/login" className="hover:underline">
                Đăng nhập
              </Link>
            )}
          </div>
        </div>
      </header>
      <main className="mx-auto w-full max-w-5xl flex-1 px-4 py-8">
        <h1 className="mb-6 text-2xl font-semibold">{title}</h1>
        {children}
      </main>
    </div>
  );
}
