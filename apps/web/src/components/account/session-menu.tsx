"use client";
import Link from "next/link";
import { useSession } from "./session";

export function SessionMenu() {
  const session = useSession();
  if (session.state === "idle" || session.state === "loading") return <span className="text-xs text-[var(--muted)]">Đang xác thực…</span>;
  if (session.state !== "ready") return <Link className="text-sm text-[var(--accent)]" href="/login">Đăng nhập</Link>;
  return <details className="relative text-sm"><summary className="max-w-40 cursor-pointer truncate">{session.profile?.display_name || "Tài khoản"}</summary>
    <div className="absolute right-0 z-50 mt-3 w-64 rounded-[4px] border border-[var(--border)] bg-[var(--surface)] p-4 shadow-lg">
      <p className="mb-3 break-all text-xs text-[var(--muted)]">{session.profile?.email}</p>
      <Link className="block text-[var(--accent)]" href="/account">Tài khoản và gói sử dụng</Link>
    </div>
  </details>;
}
