"use client";
import Link from "next/link";
import { useEffect, useSyncExternalStore, type ReactNode } from "react";
import { api, ApiError } from "@/lib/api/client";
import type { Me } from "@/lib/api/types";
import { accountStyles } from "@/components/account/styles";
import { rememberPurchase } from "@/lib/purchase-intent";

type Session = { state: "idle" | "loading" | "ready" | "anonymous" | "error"; profile?: Me; error?: Error };
const initial: Session = { state: "idle" };
let current: Session = initial;
const subscribers = new Set<() => void>();
function set(value: Session) { current = value; subscribers.forEach(fn => fn()); }

export async function loadSession() {
  if (current.state === "loading") return;
  set({ state: "loading" });
  try { set({ state: "ready", profile: await api.me() }); }
  catch (error) {
    set({ state: error instanceof ApiError && [401, 403].includes(error.status) ? "anonymous" : "error", error: error as Error });
  }
}
export function useSession() {
  const session = useSyncExternalStore(fn => { subscribers.add(fn); return () => { subscribers.delete(fn); }; }, () => current, () => initial);
  useEffect(() => { if (current.state === "idle") void loadSession(); }, []);
  return session;
}
const card = "panel account-card [padding:24px] min-w-0 [&_>_p]:[line-height:1.7] [&_>_p]:[margin:12px_0] [&_h1]:[font-size:clamp(24px,4vw,36px)] [&_h1]:[margin:14px_0] [&_h2]:[font-size:19px] [&_h2]:[margin:10px_0] [&_h3]:[font-size:16px] max-[640px]:[padding:18px] [background:var(--surface)] [border-width:1px] [border-style:solid] [border-color:var(--border)] [border-radius:4px] overflow-hidden";
export function Guard({ children }: { children: ReactNode }) {
  const session = useSession();
  if (session.state === "idle" || session.state === "loading") return <p role="status">Đang kiểm tra phiên đăng nhập…</p>;
  if (session.state === "error") return <section className={card}><p role="alert">{session.error?.message}</p><button className={accountStyles.buttonSecondary} onClick={() => void loadSession()}>Thử lại</button></section>;
  if (session.state !== "ready") return <section className={card}><h1>Cần đăng nhập</h1><p>Đăng nhập để quản lý tài khoản và mua gói phân tích.</p><Link className={accountStyles.buttonPrimary} onClick={() => { const match = location.pathname.match(/^\/orders\/([a-zA-Z0-9-]+)$/); if (match) rememberPurchase("order", match[1]); }} href="/login">Đăng nhập</Link></section>;
  // Key tránh dùng lại trạng thái riêng tư khi đổi tài khoản.
  return <div key={session.profile!.id}>{children}</div>;
}
export { card as accountCard };
